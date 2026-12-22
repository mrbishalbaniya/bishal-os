# Bishal OS — Release Status (single source of truth)

Last updated: 2026-12-21 (Asia/Kathmandu)
Verdict: **NOT READY — Gate 1 passed, both editions are
clean-install-proven in QEMU/BIOS, and Light UEFI is
clean-install-proven in QEMU/OVMF (runs #7/#9); Secure Boot,
VirtualBox, physical hardware, security proof and publication
are still unproven.**
Rule: never close a bug because code changed; close only after reproducing
the original failure and demonstrating corrected behaviour. Never optimize
an unverified installation. No specialist silently overrides another.

## Current build
- Repository: https://github.com/mrbishalbaniya/bishal-os (main)
- Latest verified ISOs: Light run #35 (head `8f31f48`), artifact
  `bishal-os-1.0-light-amd64-iso`, ISO 1,562,378,240 bytes,
  downloadable from the signed-in Actions run until 2026-12-25 —
  https://github.com/mrbishalbaniya/bishal-os/actions/runs/50348420554
  and Full Pack run #33, ISO 4,599,054,336 bytes —
  https://github.com/mrbishalbaniya/bishal-os/actions/runs/49991270715
  (Actions artifacts expire seven days after the build and need a
  GitHub sign-in; the Full ISO also exceeds GitHub's 2 GiB
  release-asset limit, so there is no public direct download link
  yet — see Publication gate.)
- The old hand-patched local ISO (2.19 GiB, installer fails BUG-002)
  is superseded. Do not release it.

## How we got here (runs #30–#32)
- Runs #16–#29 all failed; run #29 wrote a 4,374 MB ISO image, then
  failed on missing `isohybrid` in the chroot. Fix: patch
  `lb_binary_iso` to queue `syslinux-utils` for the chroot
  (`scripts/patch-live-build.sh`).
- **Run #30** (2026-12-14) — first successful cloud ISO,
  artifact 4,580,522,892 bytes.
  https://github.com/mrbishalbaniya/bishal-os/actions/runs/49205992114
  Clean-install test FAILED at the GRUB step (BUG-002 reproduced):
  EFI grub/shim packages in the live filesystem made the BIOS
  grub-installer's purge fail, and `grub-pc` was not in the image.
  Boot menu also broken (64-bit EFI syslinux modules on a BIOS
  bootloader); hostname defaulted to `debian`.
- Fix `a73ff2d`: pre-install `grub-pc`, drop EFI grub/shim from the
  live filesystem, use BIOS syslinux modules with a build-time check,
  hostname defaults to `bishal-os`.
- **Run #31** (2026-12-14) — ISO built, artifact 4,519,293,920 bytes.
  https://github.com/mrbishalbaniya/bishal-os/actions/runs/49268935977
  Install completed through GRUB and the disk booted to the login
  screen, but login was locked: `bishal-firstboot` unconditionally
  locked the `bishal` account, which is the installer's own account
  when the user is named `bishal`.
- Fix `3385f84`: firstboot never locks the sole installer account;
  if the password still matches the live default it is expired,
  forcing a change at first login.
- **Run #32** (2026-12-15) — ISO built (above). Gate 1 closing test
  PASSED 2026-12-16: one uninterrupted clean install in QEMU
  (BIOS, fresh 20 GB disk, guided installer, user `bishal`,
  zero manual repair), installation complete 04:19 UTC, disk-only
  boot, login accepted with forced password change, XFCE desktop
  reached 04:29 UTC.

## Gates
| Gate | Work | Exit requirement | Status |
|---|---|---|---|
| 1 Build + clean install | Cloud build, BUG-001/BUG-002, firstboot lockout | Successful build; one uninterrupted clean install + disk boot + login + desktop, no repair | **PASS** (run #32, 2026-12-16; second Full install run #33, 2026-12-17; first Light install run #35, 2026-12-18) |
| 2 Security verification | SEC-001 | Reproducible evidence live credential neutralized | PARTIAL: forced password change proven on run #32 install; full security proof still open |
| 3 Hardware | UEFI, VirtualBox, physical PCs | Boot + install proven on each | NOT STARTED — BIOS/QEMU only so far |
| 4 Critical fixes | fix_packages.py retire, edition selection, AppArmor root cause | Code review + regression pass | IDENTIFIED |
| 5 Performance | Initrd size, recommends, boot timeout | Before/after, no regressions | QUEUED |
| 6 Visual polish | Dark panel, design system, wallpapers in ISO | Consistent UI, acceptable resources | QUEUED (approvals pending) |
| 7 Publication | Permanent ISO host, release process | Public download + checksums + release notes | NOT STARTED — ISO is a signed-in Actions artifact only |
| 8 Release assessment | Full regression | Independent review + approval | NOT READY |

## Known issues still open
- BIOS-only; UEFI/Secure Boot unsupported. EFI packages were removed
  from the live filesystem because they broke BIOS installation;
  UEFI needs a builder upgrade and its own test (see UEFI.md).
- Zero physical hardware tested; VirtualBox untested.
- DHCP falls through to static addressing in QEMU user-net tests;
  cause not yet diagnosed.
- `scripts/fix_packages.py` still exists in the repo and CI still
  requires it; retirement is an outstanding decision.
- AppArmor service failure, cause unconfirmed.
- Greeter UX nit: during forced password change, the
  current-password prompt is not labelled distinctly.

## Specialist audits (docs/engineering/, 2026-12-13)
Phase0, Architecture, Security (26 findings), Performance, UI/UX,
Boot/Installer, QA, Package, Hardware, Maintenance, Product/Release,
Independent Code Review (18 findings), Data Safety, Technology Research.
336-question FAQ: OS-QUESTIONS-336.md.
Note: audit findings predate runs #30–#32; build/install conclusions
in them are superseded by the evidence above.

## Outstanding approvals
- UI: dark single-panel/dock removal, theme/icon/font packages,
  Whisker Menu evaluation, SVG default wallpaper.
- Core contents: GIMP/full LibreOffice keep or optional; hub vs gh.
- Firmware/microcode/bluez/upower package additions.
- UEFI builder upgrade (approval-gated).
- fix_packages.py retirement.
- License choice (MIT added 2026-12-16 pending author's confirmation).

## Next step
Second clean install (repeatability), then VirtualBox test, then
UEFI builder work. No performance/visual work before Gates 2–4.


## Update 2026-12-16
Gate 1 PASSED: run #32 ISO, one uninterrupted clean install, zero manual repair, disk-only boot, login as bishal, forced password change, XFCE desktop. Overall verdict still NOT READY: UEFI, VirtualBox, physical hardware, security proof, second install, publication pending. Editions decision: Full Pack + Light; drivers for most PCs queued.

## Update 2026-12-17
- Full/Light edition switch pushed as `b61202d`; CI package-check fix
  pushed via GitHub web UI as `bdfc5b9`; CI #74 passed (16s).
- Driver/firmware list pushed as `adb5fb8`: 16 packages in
  `hardware.list.chroot`, enabled in both editions, verified in
  Debian 12 Bookworm; CI #75 passed.
- **Run #33** (Full Pack + drivers) PASSED: 46m30s, artifact
  `bishal-os-1.0-amd64-iso`, ISO 4,599,054,336 bytes,
  SHA-256 `b17aa38e7b8d7f8af77d7e5451c3f878ef2c2c3abc75d3e5b3c90e23d1b5fdaf`.
  Run: https://github.com/mrbishalbaniya/bishal-os/actions/runs/49991270715
- **Second clean install PASSED 2026-12-17**: run #33 ISO, fresh
  20 GB QEMU BIOS disk, uninterrupted, zero manual repair, GRUB to
  /dev/vda, installation complete 17:05 UTC, disk-only boot, login
  with forced password change, XFCE desktop 17:18 UTC. This closes
  the "second clean install owed" item from Gate 1. Attempt 1 was
  killed by a host runtime restart at ~38% copy (host fault, not
  an ISO defect) and was retried on a fresh disk.
- Overall verdict still **NOT READY**: UEFI, VirtualBox, physical
  hardware, full security proof, and permanent publication remain
  unproven. Light edition is implemented (45 declared packages:
  29 core + 16 hardware) but no Light ISO had been built yet (superseded
  2026-12-18, run #35 below); the
  Build ISO workflow still needs an `edition` dispatch input
  (workflow files cannot be pushed through the connector, so this
  goes through the signed-in GitHub web UI) before a Light build
  can be dispatched without flipping the repository state.
- Known installer-firmware gap: `LB_FIRMWARE_BINARY="false"`, so
  firmware is in the installed/live filesystem via the hardware
  list but is not offered to debian-installer itself. On real
  laptops that need Wi-Fi firmware during installation this can
  still block network setup in the installer; changing it needs
  its own build + install test, not a silent flip.

## Update 2026-12-18/19 — Light edition proven
- Light workflow `edition` input (full|light, default full) applied
  via the GitHub web UI as `8327d6c`. Run #34 (edition=light)
  failed fast: `Permission denied` running `scripts/select-edition.sh`
  (not executable in the checkout). Fixed via the web UI as `8f31f48`
  (run it with `sh scripts/select-edition.sh`); no guess rerun — the
  fatal log line named the cause.
- **Run #35** (edition=light, head `8f31f48`) PASSED 2026-12-18:
  artifact `bishal-os-1.0-light-amd64-iso`, 1,557,590,524 bytes,
  expires 2026-12-25T17:34:59Z, signed-in Actions artifact only.
  ISO inside: 1,562,378,240 bytes (~1.45 GiB, inside the
  ~1.2–1.5 GB Light target), SHA-256
  `98c39f05eb4e71be0059d5c0f38f1fdb0ac217d5c29b7256626bb84bf95ad9b2`,
  checksum verified after download.
  Run: https://github.com/mrbishalbaniya/bishal-os/actions/runs/50348420554
- **First Light clean install PASSED 2026-12-18** (attempt 3, fresh
  20 GB QEMU BIOS disk, zero manual repair, no preseed): GRUB to
  /dev/vda, installation complete 21:47 UTC uninterrupted, disk-only
  boot, LightDM greeter hostname `bishal-os`, login accepted, forced
  password change, XFCE desktop 21:58 UTC. Attempts 1–2 were killed
  by host runtime restarts (host fault, no ISO defect observed).
- Both editions are now build- and clean-install-proven in QEMU/BIOS:
  Full Pack runs #32/#33, Light run #35.
- Caveats, unchanged: installed desktop wallpaper is the teal XFCE
  default (greeter is branded, desktop is not), the "Install Bishal
  OS" icon remains on the installed desktop, DHCP falls through to
  static addressing in QEMU user-net, `LB_FIRMWARE_BINARY="false"`
  means the installer itself gets no firmware packages, and UEFI,
  VirtualBox, physical hardware, full security proof and permanent
  publication remain unproven. Overall verdict still **NOT READY**
  for release.

## Update 2026-12-20/21 — UEFI Light proven, Plymouth v4 gate pending
- Separate manual UEFI workflow (debian:bookworm container, modern
  live-build, dual BIOS+UEFI, firmware-binary true) added via the
  GitHub web UI as `731071a`; proven BIOS workflow untouched.
  Bootloader fix: no grub package ships in the live filesystem;
  grub-pc and grub-efi come from separate ISO pool lists, so neither
  firmware's installer must purge the other bootloader.
- **UEFI Light run #7 PASS 2026-12-20**: uninterrupted clean install
  on fresh 20 GB OVMF disk, zero manual repair, GRUB EFI passed,
  installation complete, disk-only UEFI boot, branded greeter,
  login with forced password change, XFCE desktop.
- **UEFI Light run #8 PARTIAL 2026-12-20**: host restart killed the
  VM during finish-install; installation-complete never seen.
  Disk-only UEFI boot proved panel logo/title, MOTD and greeter
  branding fixes; Plymouth logo not visible (defect).
- **UEFI Light run #9 PASS 2026-12-20** (attempt 2): uninterrupted
  installation complete, disk-only UEFI boot, Plymouth logo visible,
  branded greeter/panel/MOTD/desktop. Caveat: zeroed OVMF_VARS meant
  no NVRAM entry at first; entry created and normal reboot proven.
- Plymouth premium v4 (approved by Bishal) pushed as `4ba15ef`;
  UEFI Light run #13 ISO downloaded and checksum-verified
  (2,120,302,592 bytes). Install gate **not started** as of
  2026-12-21: host RAM below the >2.5 GiB needed for a QEMU gate
  run, so v4 is unproven in a booted ISO.
- Icon system + macOS profile v2 pushed 2026-12-21 as `808330d`
  (CI success): Numix Circle default in all editions, pinned
  checksum-verified free icon packs per profile. Unproven in a
  rebuilt ISO.
- Official website live on GitHub Pages from `docs/` on main;
  every push to main redeploys it.
- Web run (Codespaces, emulated, private, temporary): install to
  "Installation complete" and disk-only boot to desktop proven
  2026-12-21. Permanent public link still needs a KVM host.
- Still unproven: Secure Boot, VirtualBox, physical hardware,
  BIOS regression install after the pool-only bootloader change,
  full security runtime proof, permanent ISO hosting.
  Overall verdict still **NOT READY** for release.
## Update 2026-12-21 late — Sagarmatha suite, Nepal Plus, build #17
- Sagarmatha suite pushed to `main` 2026-12-21, each with tests:
  AI safe tool registry/diagnostics/memory/knowledge `95a59dc`;
  Automation Engine structured workflows/templates/scheduler
  `f7b9ac8`; Security Center firewall preview/ports/AppArmor/
  scan/quarantine `1a7371d`; Software Center real APT metadata
  and safe install preview `8c8687a`; Hardware Manager sysfs
  detection/driver-firmware status `2758082`. These are real
  CLI tools with desktop launchers, not a GUI dashboard; no fake
  security score, ratings, or inference is claimed.
- Nepali localization pushed `a8566b0` (locale, IBus romanized/
  traditional, Devanagari fonts, BS calendar verified
  2026-12-21 = Poush 6, 2083); Nepal identity + Nepal Hub
  pushed `bc528b5` (verified holiday dataset, 28 official
  services, offline emergency numbers, no credential handling).
- Nepal Plus pushed `b0e8a15`: offline Nepali OCR
  (tesseract-ocr-nep declared), load-shedding structure with
  mandatory source provenance (no schedule invented),
  remittance calculator, offline-maps links/cache design,
  school-mode profile. Tests 16/16 at push time.
- AI engine: llama.cpp v1.2.0 + Sagarmatha Lite/Standard model pins pushed
  `9d089f6`; build workflow added via web UI `d93694e` and
  run #1 dispatched (50799859035). Engine artifact, model
  download, and offline inference are **unverified** — no
  inference claim until a real model answers offline in a VM.
- **UEFI Light build #17 SUCCEEDED 2026-12-21** (16m04s,
  commit `b0e8a15`, so it contains the Sagarmatha suite,
  Nepali/Nepal Hub, and Nepal Plus):
  https://github.com/mrbishalbaniya/bishal-os/actions/runs/50807294632
  Artifact `bishal-os-1.0-light-uefi-amd64-iso`, about 2 GB,
  digest `sha256:271104a671308ab35a5022ab70b28fc51825ceae3a27d344ba8650dcdf8cb52d`,
  signed-in Actions artifact only. Builds #14/#15/#16 are
  superseded; do not gate them.
- **Install gate for build #17 NOT started**: host RAM
  available was about 147 MiB at 18:42 NPT, 1.5 GiB at
  20:00, 566 MiB at 22:33, 309 MiB at 23:08, and 374 MiB
  at the last check — all below the >2.5 GiB needed for a
  QEMU gate run. A 30-minute watch retargeted to run #17
  starts the gate only when the build has succeeded (it has)
  and RAM frees. Build success is not a gate PASS.
- Still unproven: build #17 clean install + Plymouth v4
  animation + Sagarmatha/Nepali/Nepal Plus in a booted ISO,
  security runtime proof, Secure Boot, VirtualBox, physical
  hardware, BIOS regression install, permanent ISO hosting.
  Overall verdict still **NOT READY** for release.
- Late 2026-12-21: build #17 ISO artifact downloaded locally
  (2,145,367,347 bytes, digest as above); UEFI workflow
  renamed to **BOS Build** (`c00c418`); Full edition build
  #18 dispatched (run 50859859994) at Bishal's request, result
  pending at this writing. Host RAM available was 166 MiB at
  23:38 NPT, so the install gate is still not started.
