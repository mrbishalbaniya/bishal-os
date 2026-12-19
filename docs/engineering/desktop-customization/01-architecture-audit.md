# 01 — Desktop architecture audit (2026-12-19)

Evidence: repo package lists, `includes.chroot`, branding hook,
`docs/THEMES.md`, `docs/engineering/DESKTOP-UIUX-AUDIT-2026-12-13.md`,
and the Bookworm main index. Local tree note: theme files are
untracked locally but were pushed as `4f01447`; README/EDITIONS/
RELEASE_STATUS local edits match pushed `5e9f39d`; the local
`build-iso.yml` modification is stale vs remote (edition input
`8327d6c`/`8f31f48`, UEFI workflow `731071a`/`a9a507c`).

## What the desktop is

| Layer | Reality |
|---|---|
| DE | XFCE 4.18 via `xfce4` metapackage (core list, every edition). Depends: xfce4-panel, xfce4-session, xfce4-settings, xfdesktop4, xfwm4, thunar, xfce4-appfinder, xfce4-terminal (separate), xfconf |
| WM + compositor | Xfwm4 4.18.0 — one process, built-in X11 compositor (shadows, transparency, vsync). No picom/compton installed; running one would require disabling Xfwm4 compositing |
| Display server | X11 only. No Wayland session, no Wayland compositor. LightDM `user-session=xfce`, autologin live user |
| Panel | xfce4-panel 4.18.2, **stock layout** — no `xfce4-panel.xml` default in repo. Proven screenshots: light top panel + bottom dock-like panel (both stock XFCE panels; there is no separate dock program) |
| Dock | **None installed.** The bottom bar in screenshots is a second xfce4-panel. No plank/cairo-dock/latte in any list |
| Menu | Whisker Menu plugin now in core list (theme system); stock Applications menu until panel layout is configured |
| Notifications | xfce4-notifyd (recommends of `xfce4`; `LB_APT_RECOMMENDS=true`) |
| File manager | Thunar (stock config; no custom actions/view defaults in repo) |
| Terminal | xfce4-terminal 1.0.4 + 3 Bishal colorschemes + skel terminalrc + prompt script |
| Login | LightDM + lightdm-gtk-greeter, theme Materia-dark, elementary-xfce icons, Inter 10 (branding hook) |
| Lock screen | Not configured in repo (no xfce4-screensaver — absent from Bookworm main — no light-locker declared; whatever arrives transitively is unverified) |
| Boot splash | None declared (no plymouth in lists); `quiet splash` bootappend only |
| Sounds | No sound theme declared |

## Theme / icon / cursor / font state (after `4f01447`, unbuilt)

- GTK: Materia (default dark), Arc, Greybird — core list, explicit.
- Icons: Papirus (Full/core, 202 MB), elementary-xfce (all editions).
- Cursor: Adwaita named in xsettings + gtk settings.ini; the
  `adwaita-icon-theme` package itself is only transitive
  (greeter recommends) — a declared cursor package is still missing.
- Fonts: Inter UI, JetBrains Mono, Noto UI core.
- Switcher: `bishal-theme` (dark/light/arc-dark/arc-light/greybird +
  accent) writing xfconf xsettings + xfwm4 theme + gtk-3.0
  settings.ini/gtk.css + terminalrc; Settings launcher opens a
  terminal menu. No GUI app, no panel/dock/wallpaper/cursor control,
  no undo/backup, no Qt settings.
- Defaults: system xsettings.xml (Materia-dark) + hook-written
  xfce4-desktop.xml wallpaper (workspace0, limited monitors).
- Wallpapers: 7 SVG + 12 JPG in includes.chroot (JPGs untracked
  locally, in GitHub `assets/wallpapers/`; inclusion in a built ISO
  still unverified).

## Configuration architecture

- **xfconf** is the native API: channels `xsettings`, `xfwm4`,
  `xfce4-panel`, `xfce4-desktop`, `xfce4-session`,
  `xfce4-keyboard-shortcuts`, `xfce4-notifyd`, `thunar`. System
  defaults belong in
  `/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/*.xml`; per-user values
  in `~/.config/xfce4/xfconf/...` override them. Only `xsettings.xml`
  (includes) and `xfce4-desktop.xml` (hook) exist today.
- GTK3: `~/.config/gtk-3.0/settings.ini` + `gtk.css` overrides.
  GTK4/libadwaita apps largely ignore GTK3 themes (honor dark
  preference + accent partially) — consistency limit, must be stated
  in UI copy.
- Qt5/Qt6: nothing configured. Qt apps follow their own style
  (Fusion default) unless qt5ct/qt6ct + Kvantum or adwaita-qt is
  added and `QT_QPA_PLATFORMTHEME` set. Full/DevSec ships Qt Creator
  etc., so this gap is visible there.
- Panel layouts: xfconf `xfce4-panel` channel (panels, plugins,
  positions). Switching layouts = writing a whole channel snapshot +
  `xfce4-panel -r`. Plugin `.desktop` files must exist or panel
  shows broken items — profile apply must check dependencies first.
- Plank (if adopted): `~/.config/plank/dock1/settings` (GSettings/
  dconf schema `net.launchpad.plank.dock.settings`) + launchers in
  `~/.config/plank/dock1/launchers/*.dockitem`. Separate config
  world from xfconf; profile engine must write both.
- Greeter: `/etc/lightdm/lightdm-gtk-greeter.conf` (root-owned;
  user changes need polkit/admin — personalization app must treat
  login/boot as admin sections, not per-user).
- Plymouth/boot: initramfs rebuild required; admin + rebuild risk —
  last phase, optional.

## Honest XFCE/X11 limits (do not promise)

1. **No real background blur.** Xfwm4 compositor: shadows,
   transparency, fade. Picom can fake blur (dual_kawase) on X11 at
   GPU/CPU cost and replaces Xfwm4 compositing; still not
   macOS/Win11 acrylic, and breaks some vsync/tearing behavior.
   Panel/dock transparency without blur = see-through, not frosted.
2. **No global menu.** `vala-panel-appmenu` + GTK appmenu modules
   exist in Bookworm but coverage is patchy (GTK3 only, many apps
   export nothing, Qt/Firefox/LibreOffice inconsistent). A top bar
   can look macOS-like; it cannot be a true macOS menu bar.
3. **No overview/Expose.** No GNOME Activities, no KDE Present
   Windows equivalent in stock XFCE. `alttab`/`wmctrl` hacks are not
   a product feature. Window switching = Alt-Tab + tasklist.
4. **No desktop widgets** (KDE/GNOME-extension style). Conky can
   draw desktop text/widgets as a separate process — optional,
   fragile across resolutions.
5. **Rounded corners / button shapes** come from the Xfwm4 theme
   assets, not a radius slider. Custom radius = generating/editing
   xfwm4 theme pixmaps per profile. GTK CSD apps draw their own
   decorations and ignore xfwm4 buttons (button order via
   `Gtk/DecorationLayout` only where honored).
6. **Animations** are minimal: Xfwm4 fade/zoom for minimize is
   basic; no genie effect, no dock magnification in xfce4-panel.
   Plank has zoom/magnification + bounce; cairo-dock has more
   effects but drags gnome-settings-daemon.
7. **Per-workspace wallpaper**: xfdesktop supports per-monitor,
   not reliably per-workspace in 4.18. Slideshow exists in
   xfdesktop (timed backdrop list) — usable.
8. **Hot corners / gestures**: not native. `xdotool` corner scripts
   are fragile; skip or mark experimental.
9. **Snap layouts**: Xfwm4 tile-to-edge/corner via drag + keyboard
   exists; no Win11 snap-layout picker UI.
10. **Multi-monitor dock/panel**: xfce4-panel per-monitor panels
    work; Plank is single-dock, primary-monitor oriented.
11. **HiDPI/per-display scaling**: X11 global scale only
    (xfce4-settings display scale + font DPI); no per-display
    fractional scaling like Wayland.
12. **Theme import safety**: GTK/icon/cursor themes are data, but
    `gtk.css` and icon `index.theme` must be validated; never run
    scripts from packages (directive rule). Import = copy to
    `~/.themes`/`~/.icons` after metadata validation.

## Keep-or-replace decision

Keep XFCE for 1.0. Replacing with GNOME/KDE/Wayland would
invalidate proven install/boot evidence, grow Light far beyond
1.56 GB, and still not give macOS/Win11 behavior. The profiles are
therefore **XFCE-native interpretations**, named "-inspired", with
the limits above shown in the personalization UI itself.
