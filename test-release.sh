#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
RUNNER_TEMP=$(mktemp -d)
trap 'rm -rf -- "$RUNNER_TEMP"' EXIT
export RUNNER_TEMP GITHUB_OUTPUT="$RUNNER_TEMP/outputs"
export RELEASE_TAG=v2.0.0 VERIFY_ONLY=false RELEASE_ID=42
SOURCE_COMMIT=$(printf 'a%.0s' {1..40})
ARCHIVE_SHA256=$(printf archive | sha256sum | cut -d' ' -f1)
export SOURCE_COMMIT ARCHIVE_SHA256 ARCHIVE=latex-renderer-server-2.0.0-managed.tar.gz
gh() {
  case "$1 $2" in
    "api repos/n624-dev/latex-renderer/releases/tags/$RELEASE_TAG")
      jq -n --arg tag "$RELEASE_TAG" --arg name "$ARCHIVE" --arg hash "$ARCHIVE_SHA256" \
        --argjson candidate "$VERIFY_ONLY" \
        '{id:42,tag_name:$tag,draft:false,immutable:true,prerelease:$candidate,
          assets:[{name:$name,digest:("sha256:"+$hash)}]}' | jq "${CHANGE:-.}" ;;
    "api repos/n624-dev/latex-renderer/git/ref/tags/$RELEASE_TAG")
      jq -n --arg sha "$SOURCE_COMMIT" '{type:"tag",sha:$sha}' ;;
    "api repos/n624-dev/latex-renderer/git/tags/$SOURCE_COMMIT")
      jq -n --arg sha "${RESOLVED:-$SOURCE_COMMIT}" '{type:"commit",sha:$sha}' ;;
    "release download")
      printf archive > "$RUNNER_TEMP/$ARCHIVE" ;;
    "attestation verify")
      [[ "$*" == *"--signer-workflow n624-dev/latex-renderer/.github/workflows/server-release.yml --source-ref refs/tags/$RELEASE_TAG --source-digest $SOURCE_COMMIT --predicate-type https://slsa.dev/provenance/v1 --deny-self-hosted-runners" ]] ;;
    *) exit 1 ;;
  esac
}
export -f gh
bash verify-release.sh select
grep -qx "sha256=$ARCHIVE_SHA256" "$GITHUB_OUTPUT"
bash verify-release.sh confirm
for change in '.tag_name="v1.0.0"' '.immutable=false' '.draft=true' '.prerelease=true' '.id=43' \
    '.assets+=.assets' '.assets[0].digest="sha256:"+("0"*64)'; do
  if CHANGE=$change bash verify-release.sh confirm; then exit 1; fi
done
if RESOLVED="${SOURCE_COMMIT/a/b}" bash verify-release.sh confirm; then exit 1; fi
export RELEASE_TAG=v2.0.0-rc.1 VERIFY_ONLY=true ARCHIVE=latex-renderer-server-2.0.0-rc.1-managed.tar.gz
bash verify-release.sh select
if bash verify-release.sh confirm; then exit 1; fi
workflow=.github/workflows/publish-apt.yml
grep -Fq "if: \${{ !inputs.verify_only }}" "$workflow"
grep -Fq 'needs: [release, prepare, sign]' "$workflow"
grep -Fq 'needs: [release, sign, publish]' "$workflow"
test "$(grep -c 'secrets.APT_SIGNING_KEY' "$workflow")" = 1
if grep -E 'uses: ' "$workflow" | grep -Ev '@[0-9a-f]{40} '; then exit 1; fi
sign=$(sed -n '/^  sign:/,/^  publish:/p' "$workflow")
if grep -Eq 'latex-renderer-source|repository: n624-dev/latex-renderer|node ' <<<"$sign"; then exit 1; fi
[[ "$sign" == *'digest-mismatch: error'*'python3 -I validate.py'*'verify-release.sh confirm'*'bash sign.sh'* ]]
grep -Fq 'python3 -I previous.py check' "$workflow"
grep -Fq "test \"\$SIGNED_ATTEMPT\" = \"\$GITHUB_RUN_ATTEMPT\"" "$workflow"
python3 -B test-previous.py
