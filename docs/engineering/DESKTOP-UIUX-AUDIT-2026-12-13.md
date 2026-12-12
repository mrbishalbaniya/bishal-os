# Bishal OS — Desktop UI/UX Audit and Design System Proposal

Date: 2026-12-13. Status: **read-only audit + proposal. Nothing in
§3–§14 is implemented unless explicitly marked IMPLEMENTED.**
No desktop, package, or configuration changes were made for this
report; major changes require approval per the implementation rules.

Evidence: `build/config/hooks/9999-bishal-branding.chroot`,
`build/config/package-lists/bishal-os.list.chroot` (31 core
packages), `assets/wallpapers/` + `docs/WALLPAPERS.md`,
`docs/engineering/UI_UX_REPORT.md`, and real QEMU screenshots in
`~/workspace/your_files/bishal-os-screenshots/` (07 greeter, 08
desktop, 10 settings, 12 applications menu; binaries are not in Git,
see `docs/SCREENSHOTS.md`). Screenshots predate the Phase 1
right-side wallpaper title, so they show the old left-side title.

## 1. Desktop audit report

**What is actually configured (IMPLEMENTED, in repo):**

- Desktop: `xfce4` metapackage + `xfce4-terminal`, `thunar`,
  `mousepad`, `lightdm`, `lightdm-gtk-greeter` (core list). Everything
  else — panel, session, Xfwm4, settings manager, notifications,
  power manager, screensaver/lock — arrives transitively via the
  metapackage; no package is named explicitly for them.
- Greeter: hook writes `/etc/lightdm/lightdm.conf` (autologin live
  user `bishal`, session `xfce`, greeter `lightdm-gtk-greeter`) and
  `lightdm-gtk-greeter.conf` with only three keys: background
  `/usr/share/backgrounds/bishal-os.jpg`, `theme-name=Greybird`,
  `icon-theme-name=elementary-xfce`.
- Wallpaper: hook writes one xfconf channel,
  `/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml`,
  setting `last-image` for `monitor0`/`monitor1`, `workspace0` only.
  The default JPG is generated at build time by
  `scripts/make_wallpaper.py` (workflow step); it is not in Git.
- Desktop icons: hook creates `Install Bishal OS.desktop`
  (also copied to `/etc/skel/Desktop`) and `WELCOME.txt` in the live
  user's Desktop. `WELCOME.txt` is **not** in `/etc/skel`, so fresh
  installed users do not get it (good) but also get no onboarding.
- First boot: `bishal-firstboot` removes autologin lines and locks
  the live password on installed systems (simulation-tested only;
  see SECURITY-AUDIT-2026-12-13.md SEC-001).

**What is not configured at all:** panel layout/plugins, Xfwm4
theme/compositor, GTK theme for the session (only the greeter names
Greybird), icon/cursor theme for the session, fonts, keyboard
shortcuts, notifications, screensaver/screen lock, Thunar defaults,
default applications/MIME, autostart, display scaling. The desktop
is therefore Debian/XFCE defaults plus wallpaper and greeter
background. There is no `/etc/skel/.config/xfce4` tree in the repo.

**Screenshot findings (actual running system):**

- 08 desktop: light stock panel (top) + bottom dock over a dark
  blue-violet wallpaper — the light chrome and dark backdrop read as
  two different products. Left desktop icons (Floppy Disk, Trash,
  File System, Home, WELCOME.txt, truncated "Install Bishal …")
  cover the old left-side "Bishal OS" title (the "B" is hidden).
  Phase 1 moved the title right in generation; desktop render of
  that fix is still unverified in a build.
- 08: "Floppy Disk" icon in a VM with no floppy — XFCE removable/
  volume icons are unfiltered defaults. Workspace switcher is four
  grey blocks; top-right shows volume/bell/clock/username but no
  visible network indicator in the capture; clock shows full date +
  time in two lines, crowding the panel.
- 07 greeter: branded background, but a plain white Greybird card,
  generic avatar, empty username field (no user list/name shown),
  hostname `bishal-os` centred in a dark top bar, clock/power/
  accessibility icons top-right. Functional, not yet "Bishal OS".
- 10 settings: stock XFCE Settings Manager; icon styles visibly mix
  (flat blue, glossy bell, multicolour swatches) — elementary-xfce
  coverage is partial, fallbacks come from other themes.
- 12 menu: stock XFCE applications menu (no search field; categories
  Accessories/Graphics/Internet/Multimedia/Office/System), small
  mixed-style icons, "About Xfce" and "Log Out" as top-level items.
  Firefox first-run shows Mozilla data-sharing prompt — no
  first-run policy is shipped.

**Inconsistencies/risks:**

1. Theme/icon names are referenced (greeter) but `greybird-gtk-theme`
   / elementary-xfce packages are **not named in the core list**;
   they arrive via metapackage dependencies/recommends. If recommends
   are ever disabled, the greeter silently falls back. Verify with
   `dpkg -l` in a built image before relying on either name.
2. Wallpaper xfconf covers only workspace0 and two monitors;
   additional workspaces/monitors get XFCE defaults, and per-user
   xfconf (created on first login) can override the system file —
   fresh-user behaviour must be tested, not assumed.
3. Light theme + dark wallpaper + white greeter card: no shared
   accent colour anywhere in session chrome.
4. No dark variant, no high-contrast option, no documented
   accessibility defaults (§13).
5. Onboarding is a text file; no welcome app, update notifier, or
   software centre (already noted in UI_UX_REPORT.md).

## 2. Existing theme analysis

- **Greybird** (greeter only, by name): a light grey GTK theme from
  the Xfce/Shimmer project; competent and maintained upstream, but
  visually generic and light-only in effect here. The session theme
  is whatever XFCE/Debian defaults select — screenshots show the
  same light grey family, so greeter and session happen to match by
  default, not by design.
- **elementary-xfce**: flat, muted icon set; incomplete coverage for
  settings/apps, hence the mixed fallbacks in screenshot 10.
- **Cursor**: unconfigured (X11/Adwaita default). **Fonts**:
  unconfigured; wallpaper generators use DejaVu Sans
  (`scripts/make_wallpaper.py`), and the desktop presumably falls
  back to DejaVu Sans via fontconfig defaults — unverified in image.
- **Wallpapers** are the strongest identity asset: 7 original
  1920×1080 SVGs (1.8–7.3 KB each), blue-violet Sagarmatha default
  (`#0a0e22`→`#2b2f6e` sky, `#96beff` accent text, `#f5f7ff` title).
  The design system below is derived from these existing colours so
  chrome matches artwork already shipped.

## 3. Bishal OS design system (PROPOSED)

Principles: dark blue-violet identity, blue accent, minimal
gradients/blur/transparency/shadow, one panel, no decorative
widgets, Nepal inspiration in wallpaper/branding only — never in
control shapes or icon metaphors. Ship as version-controlled config
(§10), not a forked theme, in the first iteration: a small GTK CSS
override + xfconf defaults on top of a maintained base theme
(Greybird-dark variant if present in the image, else Adwaita-dark;
verify package availability in Bookworm before choosing). A custom
"Bishal" GTK/Xfwm4 theme is a later phase only if overrides prove
insufficient.

## 4. Color palette (PROPOSED)

Derived from `assets/wallpapers/sagarmatha.svg`. Contrast ratios
computed with the WCAG relative-luminance formula for this report.

| Role | Hex | On background | Contrast |
|---|---|---|---|
| Primary background | `#141A2E` | — | — |
| Secondary background | `#1D2440` | — | — |
| Surface | `#232B4D` | — | — |
| Elevated surface | `#2B3460` | — | — |
| Border | `#3A4470` | — | decorative |
| Text primary | `#F5F7FF` | `#141A2E` | 16.1:1 |
| Text secondary | `#C7CEE6` | `#141A2E` | 11.0:1 |
| Text disabled | `#8A94B8` | `#141A2E` | 5.8:1 |
| Accent (blue) | `#3B5BDB` | white text on it | 5.7:1 |
| Accent secondary (violet) | `#5B4BC4` | white text on it | 6.5:1 |
| Accent text/links | `#96BEFF` | `#141A2E` | 9.1:1 |
| Success | `#2ECC71` | `#141A2E` | 8.2:1 |
| Warning | `#FFB020` | `#141A2E` | 9.4:1 |
| Error | `#FF6B6B` | `#141A2E` | 6.2:1 |
| Information | `#96BEFF` | `#141A2E` | 9.1:1 |

All text pairings exceed WCAG AA 4.5:1; primary/secondary exceed
AAA 7:1. A light variant keeps `#F5F7FF` surfaces with `#1A1E2E`
text (15.5:1) and the same accents (`#3B5BDB` on white 5.7:1,
`#5B4BC4` on white 6.5:1). Accent is for selection, focus rings,
active workspace and primary buttons only — not large fills.
Rhododendron red is reserved for wallpaper art, not UI semantics,
to avoid clashing with error red.

## 5. Typography specification (PROPOSED)

Minimal families, all standard Debian packages (verify exact names
in the Bookworm index at implementation): UI/headings **Noto Sans**
or keep **DejaVu Sans** (already the wallpaper font and likely
present); monospace **DejaVu Sans Mono**; Devanagari coverage
**Noto Sans Devanagari** for Nepali text. Do not ship Inter/Roboto
etc. without confirming Debian availability and licence — one UI
family + one mono + Devanagari fallback is enough.

Sizes (96 DPI baseline): panel/menu 10 pt, UI body 10–11 pt,
headings 13/16/20 pt semibold, window title 10 pt semibold,
terminal 11 pt mono, greeter clock 28 pt light. Line spacing 1.2.
Fontconfig: antialias on, hinting slight, RGB subpixel only if
detected — ship `fonts.conf` defaults via `/etc/fonts/local.conf`
only after testing in VM screenshots.

## 6. Icon strategy (PROPOSED)

Keep one family: retain **elementary-xfce** short-term (already
referenced), but name its package explicitly in the core list and
audit coverage for Settings, panel plugins and core apps; fill gaps
only with same-style icons, never mixed glossy/flat sets. Evaluate
Papirus (dark variant) as the alternative if coverage gaps persist —
decision by screenshot comparison at 16/22/32/48 px, not taste.
Symbolic (monochrome) icons in panel/tray, full-colour in menu and
file manager. Cursor: one neutral theme (e.g. Adwaita/Breeze —
verify Debian package), 24 px default, larger sizes available for
accessibility. App icons stay upstream (Firefox, LibreOffice, GIMP,
VLC); do not redraw third-party branding.

## 7. Desktop layout proposal (PROPOSED)

- **One top panel, 32 px**, dark surface `#1D2440`: left —
  Applications menu button (Bishal mountain glyph + "Applications"
  optional text), window buttons; centre — nothing (no widgets);
  right — workspace switcher (4, accent for active), system tray
  (network, audio, battery only if present, notifications), clock
  `HH:MM` + date on hover/calendar popover, user/session menu.
  Remove the bottom dock by default (duplicates panel launchers);
  offer it as an opt-in panel profile. This is a visible change —
  needs approval and before/after screenshots.
- **Menu:** stock XFCE menu short-term; evaluate Whisker Menu
  (search, favourites) as a package addition — approval required.
  No duplicate entries; categories stay freedesktop-standard.
- **Desktop icons:** Home, Trash, and (live only) Install Bishal OS.
  Hide Floppy/File System volume icons by default via xfconf
  `xfce4-desktop` icon settings; installed systems must not show
  the installer icon (cleanup step to verify — currently the
  launcher is also in `/etc/skel/Desktop`, so installed fresh users
  likely still see it: **bug to fix in implementation phase**).
- **Windows:** Xfwm4 theme matching palette, 28–32 px title bar,
  buttons right (min/max/close), focus border accent, compositor on
  with shadows off or minimal, no transparency/blur. Tiling via
  Xfwm4 defaults; shortcuts documented (Super key opens menu —
  verify no conflict).
- **Thunar:** icon view default, sidebar Places + devices, single
  click off, thumbnails on, archive integration via `file-roller`
  (already core). No custom file manager.

Spacing/dimensions: 4 px grid; panel 32 px; tray icon 22 px; menu
icon 24 px, row padding 6×10 px; dialog padding 16 px; control
height 32 px; corner radius 6 px (windows 8 px top); focus ring
2 px accent; shadow only under menus/dialogs, subtle.

## 8. Login screen proposal (PROPOSED)

Keep `lightdm-gtk-greeter` (light, maintained). Configure:
Sagarmatha background (dark, right-side title clear of the centred
card), dark theme matching §4, user list shown with names/avatars
(no manual username typing for known users), clock, keyboard-layout
and accessibility indicators, session selector defaulting to XFCE,
error feedback in error colour with text (not colour alone).
**Installed systems: no autologin** — already the design via
`bishal-firstboot`; this must be proven in the clean-install test
before any release claim (SEC-001). Live session may keep autologin
for evaluation, clearly a live-only behaviour. Do not expose the
live password anywhere on the greeter.

## 9. Wallpaper strategy

IMPLEMENTED: 7 original Nepal SVGs in
`/usr/share/backgrounds/bishal-os/` (Sagarmatha, Pashupatinath,
Pokhara, Annapurna, Lumbini, Bhaktapur, Rhododendron), 1920×1080,
tiny files, original vector art — licensing clean. Default JPG
generated from `scripts/make_wallpaper.py`.
PROPOSED: make the Sagarmatha SVG itself the default (crisp at any
resolution, no build-time JPG step) after verifying XFCE/librsvg
rendering in the image; keep title block right-side (Phase 1) and
ensure left icon column sits on dark, low-detail area in every
wallpaper; add one abstract blue-violet geometric variant and one
light variant for the light theme; test icon-label contrast on each
(white text + shadow on dark art passes; verify per wallpaper).
Same artwork family across greeter, desktop, installer and docs;
boot menu already branded (Phase 1, unverified in build).

## 10. XFCE configuration plan (PROPOSED)

Version-control defaults as files, not hook heredocs, under
`build/config/includes.chroot/`:

- `etc/xdg/xfce4/xfconf/xfce-perchannel-xml/` — `xfce4-panel.xml`,
  `xfce4-desktop.xml` (extend beyond workspace0/monitor0-1),
  `xsettings.xml` (theme, icon, cursor, font), `xfwm4.xml`,
  `xfce4-keyboard-shortcuts.xml`, `xfce4-notifyd.xml`,
  `xfce4-power-manager.xml`, `thunar.xml` where applicable.
- `etc/skel/.config/xfce4/` only for files xfconf cannot express;
  prefer system xfconf defaults so existing users are never
  overwritten and fresh users inherit automatically.
- Move greeter/desktop heredocs out of
  `9999-bishal-branding.chroot` into includes files so diffs are
  reviewable; hook keeps identity/user/security steps only.
- Name theme/icon/font packages explicitly in
  `bishal-os.list.chroot` (approval: package-list change).
- Every config change ships with before/after screenshots at
  1280×800 and 1920×1080 (per UI_UX_REPORT.md) and a fresh-user
  login test.

## 11. Application consistency report

Core apps are GTK-family (Thunar, Mousepad, Firefox ESR,
LibreOffice+`libreoffice-gtk3`, GIMP, VLC, GNOME Calculator,
File Roller, Pavucontrol) — a single GTK theme can cover most.
Known unavoidable differences: Firefox/LibreOffice/GIMP/VLC keep
their own internal styling/toolbars; GNOME Calculator may follow
libadwaita-ish styling on newer versions — document, don't force.
Gaps: no image viewer/editor naming consistency check, no default
apps/MIME config in repo (XFCE defaults decide), Firefox first-run
data prompt unconfigured, no update notifier/software centre,
DevSec edition will add many menu entries — category hygiene and
menu search matter more there. PROPOSED: ship
`mimeapps.list` defaults + `xfce4-mime-settings` verification,
Firefox policy to skip first-run prompts (verify ESR policy support),
and an "About Bishal OS" entry pointing to
`/usr/share/bishal-os/README` instead of only "About Xfce".

## 12. Accessibility report

Current: stock XFCE accessibility (keyboard navigation, focus
indicators from theme, display scaling via Settings) — nothing
configured or tested; contrast of light theme on dark wallpaper is
fine for panel text but desktop icon labels over bright wallpaper
areas are unverified. PROPOSED: palette meets AA/AAA (§4); visible
2 px focus ring; minimum 10 pt UI text, scaling tested at
100/125/150%; high-contrast theme option documented in Settings;
reduced motion = compositor animations off by default; keyboard-only
walkthrough (menu, panel, settings, logout) in test plan; screen
reader (Orca) not in core list — state honestly, offer as optional
install, do not claim support untested. Greeter accessibility icon
already present in screenshot 07 — keep it enabled.

## 13. Performance impact report

Current desktop is light by construction: XFCE + stock panel/dock,
idle RAM ~396–554 MiB in QEMU TCG (see PERFORMANCE-AUDIT-2026-12-13;
emulation, not hardware). Proposed changes are config/CSS/icon
level: expected impact near zero; removing the bottom dock saves a
panel instance. Risks to avoid: blur/transparency (Xfwm4 compositor
cost on old GPUs/VMs), large icon themes (disk + cache), extra
panel plugins/widgets, animated wallpapers. Any theme package added
must report installed size; wallpaper SVGs are already negligible
(≤7.3 KB). Measure idle RAM + login-to-desktop time before/after in
the same VM config; revert cosmetic changes with measurable cost.

## 14. Implementation roadmap

1. **Verify foundations (no visual change):** confirm theme/icon/
   font packages actually in image; fresh-user defaults test;
   installer-icon-on-installed-system bug (§7); right-side title
   render. Screenshots as evidence.
2. **Config-as-files:** move greeter/desktop config to includes;
   add panel/xsettings/xfwm4 xfconf defaults implementing §4–§7
   (dark panel, one panel, icon filtering, clock format).
   Approval needed: panel/dock change, package-list additions.
3. **Greeter + menu:** §8 greeter config; Whisker Menu evaluation
   with screenshots; Firefox first-run policy; default apps/MIME.
4. **Polish:** light variant, abstract wallpaper, About entry,
   welcome/onboarding decision (app vs. improved first-login
   document), accessibility pass (§12).
5. **Only if justified:** custom Bishal GTK/Xfwm4 theme package.
Each step: small diff, screenshots 1280×800 + 1920×1080, fresh-user
test, Core + DevSec menu check, rollback = revert config files.

## 15. Testing report / plan

Done for this audit: repo/config inspection, package-list review,
screenshot review (07/08/10/12), contrast computation (§4). Not
done: any runtime theme/font/package verification inside a built
image, fresh-user login, multi-monitor, scaling, screen lock,
logout/shutdown dialogs, battery indicator (no battery in QEMU),
DevSec desktop. Those are unverified, not passing.

Plan per implementation step: clean VM install (once BUG-001/002
close) → first login greeter (no autologin) → desktop/panel/menu/
tray (network, audio, battery-if-present) → Thunar, Settings,
notifications, lock/logout/shutdown/reboot → resolution change
1280×800 ↔ 1920×1080, scaling 100/125/150% → fresh second user
defaults → Core and DevSec editions → screenshot set archived with
the change. Missing hardware (battery, Wi-Fi) must show no broken
indicators.

**Approval requested before implementation:** (a) dark panel +
single-panel layout (dock removal), (b) explicit theme/icon/font
package additions, (c) Whisker Menu evaluation, (d) SVG default
wallpaper replacing generated JPG.
