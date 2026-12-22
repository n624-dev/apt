#!/usr/bin/env bash
set -euo pipefail
repo=n624-dev/latex-renderer
core='(0|[1-9][0-9]*)'
pattern="^v$core\\.$core\\.$core"
if [[ "$VERIFY_ONLY" == true ]]; then
  [[ "$RELEASE_TAG" =~ $pattern-rc\.[1-9][0-9]*$ ]]
else
  [[ "$VERIFY_ONLY" == false && "$RELEASE_TAG" =~ $pattern$ ]]
fi
release=$(gh api "repos/$repo/releases/tags/$RELEASE_TAG")
jq -e --arg tag "$RELEASE_TAG" --argjson candidate "$VERIFY_ONLY" '
  .tag_name == $tag and .immutable == true and .draft == false and .prerelease == $candidate
' <<<"$release" >/dev/null
id=$(jq -er .id <<<"$release")
object=$(gh api "repos/$repo/git/ref/tags/$RELEASE_TAG" --jq .object)
for _ in 1 2 3 4; do
  [[ "$(jq -er .type <<<"$object")" == tag ]] || break
  sha=$(jq -er .sha <<<"$object")
  [[ "$sha" =~ ^[0-9a-f]{40}$ ]]
  object=$(gh api "repos/$repo/git/tags/$sha" --jq .object)
done
commit=$(jq -er 'select(.type == "commit") | .sha' <<<"$object")
[[ "$id" =~ ^[1-9][0-9]*$ && "$commit" =~ ^[0-9a-f]{40}$ ]]
asset=$(jq -ec '[.assets[] | select(.name | test("^latex-renderer-server-.*\\.tar\\.gz$"))] | select(length == 1) | .[0]' <<<"$release")
name=$(jq -er .name <<<"$asset")
digest=$(jq -er .digest <<<"$asset")
[[ "$name" =~ ^latex-renderer-server-[a-z0-9.-]+\.tar\.gz$ && "$digest" =~ ^sha256:[a-f0-9]{64}$ ]]
if [[ "$1" == confirm ]]; then
  [[ "$VERIFY_ONLY" == false && "$id" == "$RELEASE_ID" && "$commit" == "$SOURCE_COMMIT" &&
     "$name" == "$ARCHIVE" && "${digest#sha256:}" == "$ARCHIVE_SHA256" ]]
  exit
fi
[[ "$1" == select ]]
gh release download "$RELEASE_TAG" --repo "$repo" --pattern "$name" --dir "$RUNNER_TEMP"
[[ "$(sha256sum "$RUNNER_TEMP/$name" | cut -d' ' -f1)" == "${digest#sha256:}" ]]
gh attestation verify "$RUNNER_TEMP/$name" --repo "$repo" \
  --signer-workflow "$repo/.github/workflows/server-release.yml" \
  --source-ref "refs/tags/$RELEASE_TAG" --source-digest "$commit" \
  --predicate-type https://slsa.dev/provenance/v1 --deny-self-hosted-runners
printf 'tag=%s\nid=%s\ncommit=%s\narchive=%s\nsha256=%s\n' \
  "$RELEASE_TAG" "$id" "$commit" "$name" "${digest#sha256:}" >> "$GITHUB_OUTPUT"
