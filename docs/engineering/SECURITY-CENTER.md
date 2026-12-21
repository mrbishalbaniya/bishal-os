# Sagarmatha Security Center

Local implementation, not yet proven in a built ISO/VM. CLI +
terminal launcher (`sagarmatha-security`); no GUI dashboard is
claimed (`python3-gi` is not declared in the image).

## What exists

- Modular tree `/usr/share/bishal-os/security/{firewall,malware,
  vulnerability,intrusion-detection,network-monitor,
  application-security,permissions,audit,updates,recovery,
  ai-analysis}/`
- `status` — evidence lines: ufw config/live state, AppArmor kernel
  + profile counts, exposed listening ports (`ss`), security-origin
  upgradable packages with installed/candidate versions (`apt list
  --upgradable`, simulation only), failed-login count from
  `/var/log/auth.log`, scanner presence. **No security score.**
- `firewall preview allow|deny|limit <port> [tcp|udp]` — exact ufw
  commands + rollback. Preview only; applying is a deliberate root
  action, so the tool can never lock the user out.
- `scan <home-path> [--tool clamav|yara]` — real clamscan/YARA when
  installed; honest "not installed (Full edition)" otherwise.
  Findings are reported, never auto-deleted. YARA needs reviewed
  rules at `security/malware/rules.yar` (none bundled yet).
- `quarantine add|list|restore` — manifest-tracked move (sha256,
  0600), reversible, `--yes` required, home-confined.
- `explain port 22|apparmor|firewall|cve|secure` — deterministic
  EN/NE explanations over the same evidence; no model required.
- Local audit history `~/.local/share/bishal-os/security/
  history.jsonl` (0600). No telemetry, no network calls.

## Packages (verified Bookworm)

Core (every edition): `ufw`, `apparmor`, `apparmor-utils`.
Full security-tools: `clamav`, `rkhunter`, `chkrootkit`, `lynis`,
`fail2ban`, `auditd`, and `yara` 4.2.3-4 (bookworm main, verified
2026-12-21 via packages.debian.org). Light therefore has firewall +
AppArmor + status/ports/updates/auth, and reports scanners as not
installed instead of faking results.

## Limits / owed proof

- No GUI, no live threat-intel, no CVE database lookup: vulnerability
  view is apt security-origin data only, so a CVE is never reported
  without installed-vs-candidate version evidence.
- rkhunter/chkrootkit/lynis are declared and detected, not wrapped
  in scan commands yet (their output needs root + baseline care).
- EICAR/QEMU scan proof, AppArmor enforce proof on installed disk,
  and firewall-active proof belong to the Gate 3 runtime check
  (`scripts/security-runtime-check.sh`) after rebuild + install.
