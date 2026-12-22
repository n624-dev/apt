#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
tools=$PWD
work=$(mktemp -d)
export GNUPGHOME="$work/g" GITHUB_OUTPUT="$work/output" GITHUB_RUN_ATTEMPT=1
trap 'gpgconf --kill gpg-agent; rm -rf -- "$work"' EXIT
mkdir -m700 "$GNUPGHOME"
mkdir -p "$work/site/pool" "$work/pkg/DEBIAN"
cd "$work/site"
suite=dists/stable
for arch in amd64 arm64; do
  printf '%s\n' 'Package: n624-latex' 'Version: 1.7.2' "Architecture: $arch" \
    'Maintainer: Example <test@example.invalid>' 'Description: test' > ../pkg/DEBIAN/control
  dpkg-deb --root-owner-group --build ../pkg pool >/dev/null
  base=$suite/main/binary-$arch
  mkdir -p "$base/by-hash/"{SHA256,SHA512}
  apt-ftparchive packages pool | awk -v arch="$arch" 'BEGIN{RS="";ORS="\n\n"} $0 ~ "Architecture: " arch' > "$base/Packages"
  gzip -c "$base/Packages" > "$base/Packages.gz"
  for index in "$base"/Packages*; do
    cp "$index" "$base/by-hash/SHA256/$(sha256sum "$index" | cut -d' ' -f1)"
    cp "$index" "$base/by-hash/SHA512/$(sha512sum "$index" | cut -d' ' -f1)"
  done
done
{
  printf '%s\n' 'Origin: n624-dev' 'Label: n624-latex' 'Suite: stable' 'Codename: stable' \
    'Architectures: amd64 arm64' 'Components: main' 'Acquire-By-Hash: yes'
  (cd "$suite" && apt-ftparchive release .)
} > ../Release
mv ../Release "$suite"
export PREVIOUS_VERSION=1.7.2 RELEASE_TAG=v1.7.2 RECOVERY=false
validate() { python3 -I "$tools/validate.py" "$PWD"; }
reject() { if validate 2>/dev/null; then echo "Accepted $1"; exit 1; fi; }
for date in 'Thu, 31 Dec 2099 12:00:00 +0000' 'not a real calendar date'; do
  sed -i "s/^Date:.*/Date: $date/" "$suite/Release"
  validate
  if grep -Fxq "Date: $date" "$suite/Release"; then exit 1; fi
  grep -q '^Date: ' "$suite/Release"
done
RELEASE_TAG=v1.7.3 reject version
PREVIOUS_VERSION=1.7.3 reject downgrade
PREVIOUS_VERSION=1.7.3 RECOVERY=true validate
for file in "$suite/Release" "$base"/Packages* "$base"/by-hash/*/* pool/*.deb; do
  printf x >> "$file"
  reject "$file"
  truncate -s -1 "$file"
done
ln -s pool link
reject symlink
rm link
touch extra
reject extra
rm extra
mv pool/*amd64.deb ../missing
reject architecture
mv ../missing pool/n624-latex_1.7.2_amd64.deb
validate
gpg --batch --passphrase "" --quick-generate-key "Temporary APT test" ed25519 sign 1d
N624_APT_FINGERPRINT=$(gpg --with-colons --fingerprint | awk -F: '/^fpr:/ {print $10;exit}')
export N624_APT_FINGERPRINT
APT_SIGNING_KEY="$(gpg --batch --armor --export-secret-keys)" bash "$tools/sign.sh" "$PWD"
grep -qx "inrelease=$(sha256sum "$suite/InRelease" | cut -d' ' -f1)" "$GITHUB_OUTPUT"
grep -q '^ -----BEGIN PGP PUBLIC KEY BLOCK-----' n624-latex.sources
