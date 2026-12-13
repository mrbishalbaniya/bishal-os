# CI/CD Release Pipeline — how other distros do it

Research 2026-12-14. Pattern used by Debian-live derivatives and
GitHub-Actions distros:

1. Build inside a container matching the target release
   (debian:bookworm), never Ubuntu host tools. Our runs #16-27 failed
   because Ubuntu live-build 3.0~a57 (2014) patches vs Bookworm packages.
2. Stages: lint/test -> build ISO -> smoke boot (QEMU) -> install test
   -> checksum/sign -> artifact -> tagged release only after gates pass.
3. Matrix editions (core/devsec), cache apt, free disk, upload log always.
4. Release: SHA256SUMS, notes, known limitations; ISO >2GiB cannot be
   GitHub release asset, use artifact/external host + checksum in release.

## Implementation plan for Bishal OS
- build-iso.yml: container debian:bookworm, apt install live-build
  (Bookworm version, UEFI capable), remove patch-live-build.sh need.
- Add QEMU smoke job: boot ISO, screenshot/serial marker, timeout gate.
- Tag release gated on smoke+install jobs.
Workflow files cannot be pushed by connector; edit via GitHub web UI
after current run finishes. Validate YAML whole-file before commit.
