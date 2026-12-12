# Bishal OS — Package & Dependency Audit (2026-12-13)

Read-only audit. No package lists changed. Sizes/versions not guessed:
where Debian metadata was not available in this sandbox, marked unmeasured.

## 1. Complete package inventory
Declared (direct) packages, re-verified this audit by counting
`build/config/package-lists/*.list.chroot` (comments/blanks excluded):
Core `bishal-os.list.chroot` **31**, Dev `dev-tools.list.chroot` **109**,
Security `security-tools.list.chroot` **89**, UEFI `uefi.list.chroot` **3**.
Total **232 declared, 232 unique, 0 duplicates** (`sort | uniq -d` empty).
Installed Core image: **1,307 packages** (neofetch, QEMU installed system) —
so ~1,276 are transitive (dependencies/recommends of the 31 + live-build
base: kernel, systemd, live-boot, firmware). Full transitive inventory
with versions/sizes: **unmeasured** — requires `dpkg-query -W` dump from a
clean built image; that dump is a required build artifact (see §15).

## 2. Core package report (31)
Desktop: xfce4 (metapackage), xfce4-terminal, thunar, mousepad, lightdm,
lightdm-gtk-greeter. Apps: firefox-esr, libreoffice, libreoffice-gtk3, vlc,
gimp, gnome-calculator, file-roller. System: network-manager,
network-manager-gnome, pulseaudio, pavucontrol, htop, neofetch, curl, git,
vim, debian-installer-launcher, sudo, ca-certificates, zip, unzip, aspell,
aspell-en, ufw, unattended-upgrades. Every entry has a stated purpose;
git/vim/curl in Core is a deliberate basic-admin choice, not DevSec leakage.
Largest qualitative contributors: libreoffice, gimp, firefox-esr, vlc,
xfce4 metapackage tree (sizes unmeasured, §14).

## 3. DevSec package report (109 + 89 + 3)
Dev: compilers/build (build-essential…shellcheck), languages/runtimes
(python3…mono-complete, incl. openjdk-17-jdk, golang, rustc/cargo),
editors/IDEs (neovim, emacs-nox, geany, codeblocks, qtcreator, meld,
kdiff3, sqlitebrowser), containers/DB/services (docker.io, docker-compose,
postgresql, mariadb-server, redis-server, ansible, vagrant, packer,
kubernetes-client, awscli, azure-cli), terminal/VCS (tmux, zsh, fish,
ripgrep, fd-find, bat, fzf, gh, subversion, mercurial…), dev libraries
(libssl-dev…qtbase5-dev). Security: network (nmap…ipv6toolkit), web
(sqlmap…bettercap), password (john, hashcat, hydra…), wireless
(aircrack-ng…wifite), MITM/enumeration (ettercap-text-only, python3-scapy/
impacket/pwntools…), forensics (binwalk, sleuthkit, autopsy…), privacy
(tor, proxychains4, macchanger), defence (chkrootkit, rkhunter, clamav,
lynis, fail2ban, auditd, aide, tripwire, debsecan…). UEFI: grub-efi-amd64-bin,
grub-efi-amd64-signed, shim-signed (preparation only, ISO not UEFI-bootable).
All names verified against Bookworm indexes when lists were created;
only `nikto` is outside main (contrib). DevSec ISO **unbuilt** —
3.5–4.5 GB is an estimate, not a measurement.

## 4. Dependency graph
Declared → transitive via APT at build time; no lockfile/manifest exists,
so the graph is whatever Bookworm resolves on build day (reproducibility
gap). `LB_APT_RECOMMENDS="true"` (`build/config/common`) pulls Recommends
— larger image, and the probable path by which conflicting/extra packages
entered the shipped image (see §5); targeted recommends audit recommended,
not global off (recommends carry real functionality, e.g. firmware,
gvfs backends). Suggested packages are not installed by default.
Metapackages (xfce4, libreoffice, build-essential, ruby-full, mono-complete,
erlang, ghc, r-base, octave) each pull large trees — intentional in DevSec,
review-worthy in Core (xfce4, libreoffice). No dependency cycles or
unresolved declared dependencies are known; proof requires a clean build
with `apt-get check` + `dpkg --audit` gates (§15).

## 5. Conflict report — BUG-002 (proven, not assumed)
Evidence (`~/workspace/bishal-os/INSTALL_REPORT.md`, reproduced 3× in QEMU):
installer GRUB step failed because the shipped squashfs has broken apt/dpkg
state — 5 unmet dependencies, **both `libreoffice-core` and
`libreoffice-core-nogui` installed** (`Conflicts:` each other, so any target
apt install fails, including grub-pc), 44 dpkg `.list` files corrupted
(first line `/` instead of `/.`), 74 missing `:amd64` dpkg info files.
Root cause is the hand-patched local build process producing an
inconsistent package state — **not** package selection: the declared lists
contain no conflicting pair (`libreoffice` only; `-nogui` is not declared).
Minimal correction: clean reproducible rebuild + build-time
`apt-get check`/`dpkg --audit` gate failing the build; regression = clean
offline install twice with no manual repair. Do not remove LibreOffice to
hide this.

## 6. Duplicate application report
- Editors: Core mousepad (GUI) + vim (terminal) — complementary, keep.
  DevSec adds neovim, emacs-nox, geany, codeblocks, qtcreator — overlap is
  the point of a dev edition; each serves a distinct workflow. Optional
  trim candidate only with owner decision.
- Terminals: xfce4-terminal (Core); tmux/zsh/fish are shell/multiplexer,
  not duplicate terminals. Keep.
- Browsers: firefox-esr only. No duplicate.
- Media: vlc only in Core. Image: gimp (editor) — no lightweight viewer
  explicitly declared (ristretto likely transitive via xfce4; unverified).
- Monitors: htop only. File manager: thunar only. Archive: file-roller
  (+ zip/unzip CLI). PDF viewer: none declared (likely transitive).
- VCS: git (Core) + tig/gitk/git-gui/gh/hub/subversion/mercurial (DevSec)
  — hub vs gh overlap; hub is the trim candidate (unmaintained upstream
  focus), owner decision.
- DB clients/servers and multiple language toolchains in DevSec are
  edition purpose, not duplication.

## 7. Orphaned dependency report
Unmeasured: requires `deborphan`/`apt-get autoremove --dry-run` inside a
clean built image. Automatically-installed ≠ unnecessary. Add to §15 gates.

## 8. Security package audit
No CVE claims made: Debian backports mean upstream version ≠ vulnerability.
`debsecan` is in DevSec list for exactly this check on a built system;
run it (and check bookworm-security coverage) after clean build. Known
exposure surface is configuration, not packages: DevSec services
(docker.io, postgresql, mariadb-server, redis-server, tor) default
enablement/bind unverified (SEC-004). No third-party/unknown-origin
packages declared.

## 9. Package maintenance report
All declared packages are Debian Bookworm (main, + nikto contrib) with
security support via bookworm-security. Bookworm lifecycle: standard
support to ~2026, LTS thereafter — release migration needs its own plan,
not silent suite change. Heavy metapackages (mono-complete, ruby-full,
erlang, octave, r-base) are maintenance/size weight to re-justify per release.

## 10. Repository trust report
`LB_ARCHIVE_AREAS="main contrib non-free non-free-firmware"`
(`build/config/bootstrap`), `LB_APT_SECURE="true"`, `LB_SECURITY="false"`
with manual `includes.chroot/etc/apt/sources.list.d/bookworm-security.list`:
`deb http://deb.debian.org/debian-security bookworm-security main contrib
non-free non-free-firmware` (correct suite; signature verification by
Debian keyring, http transport is fine with signed Release metadata).
No `trusted=yes`, no Kali/Parrot/Ubuntu repos, no pinning, no third-party
keyrings — verified by grep in security audit. Firmware:
`LB_FIRMWARE_CHROOT="true"`, `LB_FIRMWARE_BINARY="false"` — non-free
firmware in live system, not in installer udeb pool (hardware-install
implication: some NICs may lack firmware during install; investigate).

## 11. License & redistribution review
Debian main/contrib packages are DFSG-free, redistributable with copyright
notices shipped in-image (`/usr/share/doc/*/copyright`). non-free and
non-free-firmware components (firmware blobs) carry vendor licences —
redistribution generally permitted by Debian's inclusion but terms vary
per package; document in release notes, keep copyright files intact.
`nikto` (contrib) depends on non-free-ish components per contrib policy.
Trademarks: Firefox ESR, LibreOffice, GIMP etc. shipped unmodified —
no misleading rebranding; Bishal OS branding must not imply Debian
endorsement. Wallpapers are original SVG (own licence to state).
Unresolved: formal licence manifest for release — generate from dpkg
copyright files at build time.

## 12. Classification summary
Essential (boot/kernel/systemd/networking/APT/sudo/ca-certificates/ufw/
unattended-upgrades + transitive base): never remove without full analysis.
Desktop: xfce4 tree, lightdm(+greeter), thunar, pulseaudio/pavucontrol,
network-manager(-gnome). Core apps: firefox-esr, libreoffice(+gtk3), vlc,
gimp, mousepad, gnome-calculator, file-roller, aspell(-en), htop, neofetch,
curl, git, vim, zip/unzip. Dev: §3 dev list. Security: §3 security list.
Optional candidates (owner decision): gimp/full libreoffice in Core,
hub, mono-complete, octave. Redundant: none proven. Build-only: live-build
toolchain itself is not in lists — verify no build deps leak via recommends
in clean image inventory.

## 13. Edition separation
Clean: Core list shared by both editions; DevSec = Core + dev + security
(+uefi in both currently — decide if UEFI pkgs belong in Core once builder
supports EFI). `scripts/select-edition.sh` toggles lists idempotently.
No Core-only/DevSec-only duplication. Both editions independently
installable in design; DevSec installability unproven (unbuilt).

## 14. ISO size & installed footprint contribution
Measured: Core ISO **2,353,004,544 bytes (2.19 GiB)**, squashfs 85.7% of
ISO, live initrd 84.8 MB, installed **4.6G/19G**, 1,307 packages.
Per-package download/installed/compressed contribution: **unmeasured**
(no local Bookworm metadata cache used; do not guess). Qualitative largest:
libreoffice tree, firefox-esr, gimp, vlc, xfce4 tree, firmware, kernel+
initrd. Two kernel versions of installer udebs in `/pool` (6.1.0-47/-50)
are hand-patched-build waste, expected gone in clean build. Method for
real numbers: `dpkg-query -W -f='${Installed-Size} ${Package}\n'` sorted,
plus squashfs listing, recorded per build.

## 15. Automated package validation (proposal)
CI/build gates: (1) list syntax + duplicate check (232 unique today);
(2) every declared name exists in Bookworm index for amd64; (3) clean
build fails on `apt-get check`/`dpkg --audit` non-zero (BUG-002 gate);
(4) emit package manifest (name, version, arch, installed-size, origin)
as build artifact for both editions; (5) diff manifest vs previous build,
flag unexpected removals/conflicts/count swings; (6) grep gate: no
`trusted=yes`, no non-Debian sources; (7) debsecan report artifact
(warning, not hard fail, reviewed manually).

## 16. Package change log / change-management template
Per change record: package, previous state, new state, reason, dependency
impact (reverse deps checked), edition impact, security impact, ISO size
impact (measured), installed footprint impact (measured), testing result.
Approval required: removing essential packages, replacing core components,
changing repository sources. One logical change at a time; changelog entry
in `docs/engineering/CHANGELOG.md`.

## 17. Regression test report
Current evidence: declared-list uniqueness PASS (this audit); name
existence verified at list creation (DevSec) — re-verify in CI; dependency
resolution in shipped image **FAIL** (BUG-002, §5); clean-build resolution,
orphans, per-package sizes, DevSec build/install: **NOT TESTED**.
Prioritized plan: (1) clean reproducible build + apt/dpkg gates closes
BUG-002 evidence; (2) manifest + size report; (3) recommends audit;
(4) owner decisions on optional Core weight (gimp/libreoffice) and hub;
(5) firmware-in-installer investigation; (6) licence manifest generation.
