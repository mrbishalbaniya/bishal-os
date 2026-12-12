# Bishal OS — UI/UX Report

Date: 2026-12-13.

## Strengths

- XFCE: light, fast, familiar panel/taskbar model, good for VMs.
- Premium Nepal wallpaper set (7 original 1920×1080 SVGs:
  Sagarmatha, Pashupatinath, Pokhara, Annapurna, Lumbini, Bhaktapur,
  Rhododendron) shipped in `/usr/share/backgrounds/bishal-os/`.
- Phase 1: wallpaper title block moved to the right side so left-side
  desktop icons no longer cover it (generation verified; desktop
  render still to verify in a build).
- Phase 1: boot menu branded "Bishal OS 1.0 (Sagarmatha)" with
  Live / Install labels (unverified in a build).

## Weaknesses

- Stock Greybird theme + elementary-xfce icons; no designed visual
  system, no consistent accent colour across greeter/desktop/apps.
- No dark mode offering.
- Panel layout is XFCE default; no designed launcher/dock decision.
- LightDM greeter minimally branded (background + theme names only).
- No first-boot welcome/setup app; a `WELCOME.txt` on the desktop is
  the entire onboarding.
- Installer is stock Debian Installer: capable, not beginner-led.
- No update notifier or software centre in core list.

## Principles for Phase 4

Professional hierarchy, consistent spacing/icons, readable type,
subtle animation only, light + dark modes, never beauty at the cost
of responsiveness. Any theme work must be tested at 1280×800
(VirtualBox default) and 1920×1080, with screenshots reviewed before
claiming improvement.
