# Bishal OS apt repository

Live: https://mrbishalbaniya.github.io/bishal-os/apt (`sagarmatha main`),
signed-by `/etc/apt/keyrings/bishal-os.asc` (ISO) /
`/usr/share/keyrings/bishal-os.gpg` (keyring package).
Signing key: `20C8 DA70 9F98 76D2 160B 6259 8CA5 9BF1 9376 8C19`
(Bishal OS <getsajilodeal@outlook.com>). Private key is held offline by the
maintainer only — never in this repo, never in CI.

## Fixed 2026-12-23
`Packages` (8 pkgs, hashes of unpublished .debs), `Packages.gz` (9 pkgs,
hashes of the live pool) and `InRelease` (stale Packages.gz hash/size) were
mutually inconsistent, so `apt update` failed hash verification. Indexes were
regenerated from the actual pool (9 packages incl. bishal-security),
`Release`/`InRelease` re-signed (Packages.gz dropped from the signed
index — binary files cannot be pushed through the text connector; apt uses
the signed plain Packages) with the existing key. Verified: sandbox `apt-get update` with
signed-by keyring + package search/download.

## Real packages
`packaging/apt/<pkg>/` holds real package sources (keyring contains the
public key + sources list; security contains sysctl/nftables/ssh/auto-upgrade
defaults; update contains the one-click script). `scripts/build-apt-repo.sh`
builds them deterministically (reproducible: identical SHA-256 across runs)
and regenerates indexes; `--sign` (maintainer GNUPGHOME) signs them.
Verified locally: signed real repo `apt update` + `apt download
bishal-os-keyring` in a sandbox root.

## Publishing (safe alternative to CI signing)
CI must never hold the private key and must never publish unsigned indexes
(the old workflow did exactly that and caused the inconsistency). New flow:
1. Maintainer: `GNUPGHOME=<private> sh scripts/build-apt-repo.sh --sign`,
   commit `docs/apt/dists/**` (text) — .debs are binary, not committed here.
2. Apply `docs/engineering/publish-apt.yml.new` over
   `.github/workflows/publish-apt.yml` (web UI; app token cannot push
   workflows), dispatch it: CI rebuilds .debs deterministically, fails
   closed if any hash differs from the committed signed `Packages`, and
   publishes `pool/` only.
Until step 2 lands, do NOT dispatch the old workflow — it overwrites indexes
unsigned. The live pool currently contains the earlier stub .debs matching the
interim signed index; real .debs land with the first new-workflow run after
the maintainer commits real-package signed indexes.
