# Run Bishal OS in your browser — GitHub Codespaces (no new account, no card)

For Bishal: you already have the only account this needs — GitHub.

## The one click (after these files are pushed to `main`)

1. Open <https://github.com/mrbishalbaniya/bishal-os> → green **Code**
   button → **Codespaces** tab → **Create codespace on main**.
2. Wait. The setup script runs automatically: it downloads the run #9
   ISO (UEFI gate PASS, 2026-12-20) using your GitHub login, installs the
   VM stack (QEMU/nginx/noVNC, no Docker) and starts Bishal OS Web.
3. Port **8080** forwards automatically and opens in your browser.
   Login is printed at the end of the setup log
   (`bishal` / generated password, also in `web/.web-password`).
4. In the web UI pick **Live** or **Install**, press start, and the
   desktop streams into the page with mouse + keyboard.

## Honest limits

- **Temporary, not hosting.** The link lives only while the codespace
  runs. Stop/delete the codespace when done.
- **Free quota:** personal GitHub Free includes 120 Codespaces
  core-hours/month (about 30 hours on the 4-core machine this config
  requests) and storage quota (64 GB machine requested). Delete the codespace after the
  session so storage stops counting.
- **Slow.** Codespaces has no `/dev/kvm`, so QEMU emulates (TCG) — same
  speed class as the Muse sandbox, not a real PC. Boot takes minutes.
- **Private by default.** The forwarded port is visible only to you
  while logged in to GitHub. Making it public is your deliberate
  choice in the Ports tab; the web login still applies.
- **Unproven until first run.** The script is syntax-checked and the
  web stack is unit-tested (8/8), but no codespace has run this yet —
  first creation is the proof.

For a permanent public link, use the Oracle/GCP route in
[DEPLOY-CLOUD.md](DEPLOY-CLOUD.md) instead.
