#!/bin/sh
# Build Bishal OS apt packages deterministically and (re)generate signed indexes.
# Signing key is NEVER in this repo: set GNUPGHOME to the maintainer's private
# keyring (key 20C8DA709F9876D2160B62598CA59BF193768C19) and pass --sign.
# Without --sign only pool .debs + unsigned indexes are produced (CI mode:
# CI verifies .deb hashes against the committed signed Packages and publishes
# pool/ only, so an unsigned index can never replace the signed one).
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
OUT=${APT_OUT:-$ROOT/docs/apt}
SIGN=0; [ "${1:-}" = "--sign" ] && SIGN=1
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-1766419200}
PKGS="bishal-os-keyring bishal-branding bishal-themes bishal-nepali nepal-hub sagarmatha-ai bishal-desktop bishal-update bishal-security"
mkdir -p "$OUT/pool/main" "$OUT/dists/sagarmatha/main/binary-amd64"
STAGE=$(mktemp -d); trap 'rm -rf "$STAGE"' EXIT
for pkg in $PKGS; do
  cp -r "$ROOT/packaging/apt/$pkg" "$STAGE/$pkg"
  if [ "$pkg" = bishal-os-keyring ]; then
    # Real keyring: public key (armored + dearmored) generated from the
    # committed public key, never from any private material.
    mkdir -p "$STAGE/$pkg/usr/share/keyrings" "$STAGE/$pkg/etc/apt/keyrings"
    cp "$ROOT/docs/apt/bishal-os.asc" "$STAGE/$pkg/etc/apt/keyrings/bishal-os.asc"
    gpg --batch --yes --dearmor -o "$STAGE/$pkg/usr/share/keyrings/bishal-os.gpg" \
        "$ROOT/docs/apt/bishal-os.asc"
  fi
  find "$STAGE/$pkg" -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
  # Normalize modes fully: a+rX kept group-write under maintainer umask 007
  # (664/775) vs CI umask 022 (644/755), so tar bytes/hashes differed.
  chmod -R u=rwX,go=rX "$STAGE/$pkg"
  ver=$(sed -n 's/^Version: //p' "$STAGE/$pkg/DEBIAN/control")
  dpkg-deb --root-owner-group --build "$STAGE/$pkg" \
      "$OUT/pool/main/${pkg}_${ver}_all.deb" >/dev/null
done
cd "$OUT"
apt-ftparchive packages pool/main > dists/sagarmatha/main/binary-amd64/Packages
# No Packages.gz: index stays text-only so maintainer can push signed
# indexes via text connector; apt fetches uncompressed Packages fine.
rm -f dists/sagarmatha/main/binary-amd64/Packages.gz
apt-ftparchive \
  -o APT::FTPArchive::Release::Origin="Bishal OS" \
  -o APT::FTPArchive::Release::Label="Bishal OS" \
  -o APT::FTPArchive::Release::Suite="sagarmatha" \
  -o APT::FTPArchive::Release::Codename="sagarmatha" \
  -o APT::FTPArchive::Release::Architectures="amd64" \
  -o APT::FTPArchive::Release::Components="main" \
  -o APT::FTPArchive::Release::Description="Bishal OS updates" \
  release dists/sagarmatha > dists/sagarmatha/Release
if [ "$SIGN" = 1 ]; then
  : "${GNUPGHOME:?set GNUPGHOME to maintainer private keyring for --sign}"
  gpg --batch --yes --pinentry-mode loopback --clearsign \
      -o dists/sagarmatha/InRelease dists/sagarmatha/Release
  gpg --batch --yes --pinentry-mode loopback -abs \
      -o dists/sagarmatha/Release.gpg dists/sagarmatha/Release
fi
echo "apt repo built in $OUT (sign=$SIGN)"
