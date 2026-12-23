# Bishal OS — Improvement Research (2026-12-23)

Ranked by impact/effort for the target user: old Windows laptop in Nepal,
2–8 GB RAM, HDD or small SSD, unreliable power/internet, Nepali-first.
Current state checked in `build/config/package-lists/`: has
power-profiles-daemon, thermald, fwupd, unattended-upgrades. Missing:
zram, earlyoom/systemd-oomd config, TLP, Orca, Timeshift, needrestart.

## Ranked list

| # | Improvement | Impact | Effort | Concrete implementation |
|---|---|---|---|---|
| 1 | zram swap | High (2–4 GB RAM, AI model + browser) | Low | `systemd-zram-generator` + `/etc/systemd/zram-generator.conf`: `zram-size = min(ram / 2, 4096)`, `compression-algorithm = zstd`; sysctl `vm.swappiness=180`, `vm.page-cluster=0`, `vm.watermark_scale_factor=125`. Fedora default since 33; no disk swap needed, hibernation not supported on zram (keep small swapfile only if hibernate wanted). |
| 2 | OOM guard | High (freeze = "OS broken" for new users) | Low | `earlyoom` (simple, process-level, predictable on XFCE) `-m 5 -s 10 --avoid '^(systemd\|lightdm\|xfce4-session)$' --prefer '^(firefox\|llama-server)$'`. Or systemd-oomd (PSI, cgroup-level, needs per-unit opt-in). Pick ONE, never both. Pair with zram. |
| 3 | Boot audit in gate | High | Low | Gate captures `systemd-analyze time/blame/critical-chain` + plot SVG as evidence every build; budget: userspace < 15 s on HDD VM, graphical.target critical-chain tracked. Fix dependency, not blame number (blame misleads; critical-chain is the real path). Usual suspects: NetworkManager-wait-online, apt-daily at boot, fwupd refresh, man-db trigger. |
| 4 | needrestart + reboot notice | High (security actually applied) | Low | Install `needrestart`, list mode `$nrconf{restart} = 'l';`, panel notification when `/run/reboot-required` exists or services run old libraries. Installed update != applied until restart/reboot. |
| 5 | Snapshot before update | High (rollback trust) | Medium | Timeshift rsync mode on ext4 (works everywhere, hard-link incremental), snapshot in `bishal-update` before apt transaction, keep 3, exclude home. Btrfs mode only if installer later offers @/@home layout. Snapshot is not a backup — say so in UI. |
| 6 | Battery: TLP on XFCE | Medium-High | Low | XFCE has no PPD integration, so TLP wins on old laptops (USB autosuspend, SATA link power, Wi-Fi power save, charge thresholds on ThinkPad/ASUS/Lenovo). Must mask power-profiles-daemon — running both conflicts. Keep PPD only if a profile GUI toggle is shipped; decide one. Test: powertop idle W before/after on real laptop. |
| 7 | Calamares installer option | High UX | Medium-High | Debian live images ship Calamares beside debian-installer: guided partitioning, simple LUKS, one user screen — far easier for first-time Nepali users. Keep d-i for advanced/unattended/gate. Cost: Qt deps in ISO, branding config, new gate path. Do after Debian 13 rebase. |
| 8 | Debian 13 rebase | High (kernel 6.12 LTS, Xfce 4.20, systemd 257, Python 3.13) | High | Already the market-research blocker before public 1.0. Newer Wi-Fi/GPU firmware for revival laptops, /tmp on tmpfs (watch low-RAM: cap size), APT 3.0. One rebase + full gate re-run; do before Calamares/snapshot layout work so it is done once. |
| 9 | Accessibility pack | Medium (inclusion, schools) | Low | `orca` + `speech-dispatcher` + `at-spi2-core`, Super+Alt+S toggle, high-contrast theme + large-text profile in theme GUI, xfce4 accessibility settings surfaced in Nepal Hub. XFCE a11y is basic (GTK-inherited); Orca works via AT-SPI. Nepali voice via Meena/espeak-ne through speech-dispatcher module later. |
| 10 | fstrim + fwupd timers | Medium | Low | Enable `fstrim.timer` (weekly periodic TRIM, not continuous discard). fwupd already shipped: enable `fwupd-refresh.timer`, show firmware updates in Software Center, never auto-flash. |
| 11 | AI latency (next after Silero) | Medium | Medium | Already: Silero VAD, first-clause TTS, ack cache, prompt-cache freeze. Next: model eval harness candidates (Qwen3.5-0.8B/2B, Sathi), ngram speculative decoding A/B (`--spec-type ngram-simple`), Nepali imatrix Q4_K_M, sherpa-onnx KWS wake word "Hey Sagarmatha", PipeWire AEC barge-in test on real laptop. Measure p50/p95, cold/warm. |
| 12 | Nepali completeness | Medium | Medium | ne_NP full XFCE/Firefox/LibreOffice l10n audit (untranslated strings list), Roman Nepali input default on first boot, BS calendar in panel clock, Nepali spellcheck (hunspell-ne already), offline Nepali help pages in Nepal Hub. |
| 13 | Old-laptop revival kit | Medium | Medium | First-boot hardware report (RAM/disk/battery health via upower, SMART via smartmontools), "Revival mode" profile: compositor off, animations off, zram on, TLP on, AI Lite tier, browser tab limit hint. Driver/firmware checklist per common Nepal laptops (old Intel Wi-Fi, Realtek). |
| 14 | Security hardening verify | Medium | Medium | AppArmor enforce audit (`aa-status`), fail2ban only if SSH on, USBGuard optional, Secure Boot test, LUKS guided in installer, signed apt repo already live — add `apt-listchanges` + changelog in update UI. |

## Order to implement

1. Quick wins in one ISO: zram + earlyoom + needrestart + fstrim/fwupd timers + boot-analyze gate evidence.
2. Battery decision (TLP vs PPD) + real-laptop powertop test.
3. Timeshift snapshot in bishal-update.
4. Accessibility pack.
5. Debian 13 rebase, then Calamares option.
6. AI candidate eval + wake word.

## Sources

- systemd-analyze man (freedesktop): https://www.freedesktop.org/software/systemd/man/252/systemd-analyze.html
- zram setup / Fedora default / sysctl values: https://forgepc.co.uk/how-to/how-to-set-up-zram-linux
- earlyoom vs systemd-oomd: https://www.bigiron.cc/guides/oom-killer-fired-what-just-happened
- TLP vs power-profiles-daemon on XFCE: https://www.bigiron.cc/guides/linux-laptop-power-management-tlp-vs-power-profiles-daemon
- Calamares on Debian live: https://wiki.debian.org/DebianInstall
- Timeshift rsync/Btrfs rollback: https://linuxmind.dev/2026/12/06/timeshift-system-snapshots-rollback-linux/
- Orca/AT-SPI accessibility: https://linuxjunkies.org/guides/linux-accessibility-setup
- Debian 13 release (kernel 6.12, Xfce 4.20): https://www.debian.org/releases/stable/release-notes/whats-new.html
- fstrim periodic TRIM: https://wiki.archlinux.org/title/Solid_state_drive
- needrestart / reboot-required: https://www.bigiron.cc/guides/needrestart-and-reboot-policy-what-an-update-actually-needs

Vendor/blog numbers are author-reported; measure on real hardware before
claiming gains. Overall status remains NOT READY until physical gates pass.
