#!/usr/bin/env bash
set -euo pipefail
root=$1
suite="$root/dists/stable"
key=$N624_APT_FINGERPRINT
[[ "$key" =~ ^([A-F0-9]{40}|[A-F0-9]{64})$ && -n "$APT_SIGNING_KEY" ]]
private=$APT_SIGNING_KEY
unset APT_SIGNING_KEY
work=$(mktemp -d)
export GNUPGHOME="$work/key"
cleanup() {
  if [[ -d "$GNUPGHOME" ]]; then
    gpgconf --kill gpg-agent || true
    rm -rf -- "$GNUPGHOME"
  fi
}
trap 'cleanup; rm -rf -- "$work"' EXIT
mkdir -m 700 "$GNUPGHOME"
printf '%s\n' "$private" | gpg --batch --import
unset private
gpg --batch --export "$key" > "$work/public.gpg"
gpg --batch --no-tty --local-user "$key" --output "$suite/InRelease" --clearsign "$suite/Release"
gpg --batch --no-tty --local-user "$key" --armor --output "$suite/Release.gpg" --detach-sign "$suite/Release"
cleanup
export GNUPGHOME="$work"
verify() {
  gpgv --status-fd 1 --keyring "$work/public.gpg" "$@" |
    awk -v key="$key" '$1=="[GNUPG:]" && $2=="VALIDSIG" {count++; primary=$NF}
      END {exit !(count==1 && primary==key)}'
}
verify --output "$work/verified" "$suite/InRelease"
cmp "$work/verified" "$suite/Release"
verify "$suite/Release.gpg" "$suite/Release"
{
  printf '%s\n' 'Types: deb' 'URIs: https://apt.n624.jp/latex-renderer' 'Suites: stable' \
    'Components: main' 'Architectures: amd64 arm64' 'Signed-By:'
  gpg --batch --no-default-keyring --keyring "$work/public.gpg" --armor --export "$key" | sed 's/^$/./;s/^/ /'
} > "$root/n624-latex.sources"
touch "$root/.nojekyll"
printf '%s\n' '<!doctype html><meta charset="utf-8"><title>n624-latex APT repository</title><a href="n624-latex.sources">APT repository source file</a>' > "$root/index.html"
echo "attempt=$GITHUB_RUN_ATTEMPT" >> "$GITHUB_OUTPUT"
echo "inrelease=$(sha256sum "$suite/InRelease" | cut -d' ' -f1)" >> "$GITHUB_OUTPUT"
