# Gate 3 — Security Runtime Proof Plan

Status: **PREPARED 2026-12-21, NOT YET RUN.** Config audit done and
defects fixed locally (below); runtime evidence still requires a
booted installed system. Host RAM was ~224 MiB available on
2026-12-21, below the >2.5 GiB needed for a VM gate, so no runtime
claim is made here. Overall OS remains NOT READY.

## Config audit findings (2026-12-21)

| Area | Finding | Action |
|---|---|---|
| Firstboot | Done-marker written even if lock/expire failed or could not be verified (false success; known live password could survive forever) | Fixed: failure/unverifiable = no marker, exit 1, retry next boot |
| Firstboot | Unreadable `/proc/cmdline` treated as "installed" | Fixed: fail safe, defer, no marker |
| Firstboot | Unreadable passwd/shadow silently skipped neutralisation | Fixed: defer / failure, no marker |
| Firewall | Hook edited ufw config only if files existed, silently; service enablement left to package preset | Fixed: hook enables `ufw.service`, warns loudly if config missing |
| AppArmor | `apparmor` declared in no package list; profile loading depended on transitive packages, early service failure undiagnosable | Fixed: `apparmor` + `apparmor-utils` 3.0.8-3 (Bookworm main, verified 2026-12-21) in core list; hook enables `apparmor.service` |
| Updates | `Remove-Unused-Kernel-Packages "true"` auto-purged the previous kernel with no kernel-update/rollback test | Fixed: `"false"` until that test is proven |
| Updates | Security-only origins, no auto-reboot, daily timers config | Already correct; verify at runtime |
| Live credential | Live user/sudo/autologin by design in live session; neutralised on installed first boot | Runtime proof below |

## Runtime test (run on installed disk, disk-only boot)

Prerequisite: fresh install of an ISO built after these fixes,
first boot completed, login done. Copy the checker in and run:

```sh
sudo sh scripts/security-runtime-check.sh 2>&1 | tee gate3-evidence.txt
```

Pass criteria (all must hold, evidence file + screenshots kept):

1. `firstboot-done` marker present; no `autologin-user=` in
   `/etc/lightdm/lightdm.conf`; greeter requires a password.
2. Live account neutralised: locked if another user exists, else
   password is not the live default (forced change proven).
3. `ufw status verbose`: active, deny incoming, allow outgoing,
   deny routed; `ufw.service` enabled.
4. AppArmor: kernel parameter `Y`, `aa-status` enabled with
   profiles loaded and processes in enforce mode,
   `apparmor.service` active, no failed units.
5. `unattended-upgrades` + `apt-daily{,-upgrade}.timer` enabled;
   `apt-config dump` shows security-only origins, no auto-reboot,
   previous kernel kept. Optional `BISHAL_SEC_DRYRUN=1` dry run.
6. Listening sockets reviewed: every non-loopback listener named
   and justified (Full edition services especially); polkit active.
7. Reboot once more and re-run: results identical (idempotent,
   marker/service state stable).

## Still unproven after this plan runs

Secure Boot, physical hardware, VirtualBox, BIOS regression install,
kernel-update + previous-kernel rollback, screen-lock behaviour,
DevSec service exposure under load. A config fix is not a runtime
proof; Gate 3 closes only on the evidence above.
