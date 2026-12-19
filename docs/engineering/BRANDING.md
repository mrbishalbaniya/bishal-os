# Branding audit — why it looked like Debian (2026-12-19)

Visible Debian/stock surfaces found:
- Wallpaper: xfce4-desktop.xml only covered monitor0/1 workspace0;
  real connector names (Virtual-1 etc.) fell back to XFCE teal.
  desktop-base profile could also override with Debian default.
- Panel: no panel default shipped — stock XFCE panel, generic
  start icon (Debian swirl via icon theme start-here).
- Greeter: Materia-dark set, but no user image / indicators.
- Boot: isolinux title branded; no Plymouth splash at all.
- Installed desktop kept Install icon + WELCOME.txt (live leftovers).
- Wallpaper generator printed "Debian 12 • XFCE" on the image.
- No Bishal logo asset existed anywhere.

Fixes (local, unproven in ISO):
- Original Bishal logo SVG (navy/orange Sagarmatha peaks) installed as
  hicolor apps/bishal-os, places/start-here, places/distributor-logo,
  pixmaps/bishal-os, assets/logo.svg; os-release LOGO=bishal-os.
- Default top panel xml: Whisker button-icon=bishal-os, title
  "Bishal OS", tasklist/systray/clock/actions.
- Desktop xml: 10 monitor names x 4 workspaces -> Sagarmatha
  (sagarmatha-3d.jpg copied to bishal-os.jpg by hook when present);
  seeded into live user + skel; desktop-base alternatives
  (background/grub/login) set to Bishal wallpaper, profile patched.
- Greeter: Materia-dark, Sagarmatha background, Bishal default user
  image, hostname indicator.
- About Bishal OS launcher with Bishal icon.
- Firstboot removes Install icon + WELCOME on installed systems.
- Plymouth: plymouth + plymouth-themes (Bookworm 22.02.122-3,
  verified in Packages index 2026-12-19), script theme with logo
  opacity flash/pulse, initramfs hook, hook sets default theme.
  Needs splash bootarg (already quiet splash) + ISO boot test;
  SVG logo rendering by Plymouth script plugin is UNVERIFIED —
  may need PNG conversion if splash shows blank.
- Installer itself is Debian Installer (cannot rebrand upstream
  easily); boot menu labels already say Bishal OS. Hostname
  bishal-os, os-release Bishal OS verified in hook.

Honest status: nothing pushed, not in any built ISO. Next build must
screenshot boot splash, greeter, panel start icon, wallpaper,
installed desktop (no Install icon) before claiming fixed.

## Update 2026-12-19/20 — hook never ran on modern builder

UEFI run #6 (Bookworm live-build 1:20230502) still looked Debian:
modern live-build only executes `config/hooks/normal/*.hook.chroot`
(and `hooks/live/*`); the branding hook sat at the old
`config/hooks/9999-bishal-branding.chroot` path that only
live-build 3.0~a57 (BIOS workflow) globs, so it was silently
skipped — no os-release/greeter/panel/wallpaper seeding.
Fix: identical copy at
`build/config/hooks/normal/9999-bishal-branding.hook.chroot`;
each builder sees exactly one copy, hook is idempotent, and
`tests/test_branding.py` asserts byte-identity. Hook also now
chmods `bishal-ai` (theme/profile already covered; connector
pushes strip exec bits, profile runs from autostart).
`dconf-cli` + `dconf-service` + `libglib2.0-bin` added to the
core list (reaches Light; verified Bookworm main 2026-12-19)
so bishal-profile Plank settings actually apply.
Unproven until next ISO boots with branded greeter/panel/desktop
screenshots.
