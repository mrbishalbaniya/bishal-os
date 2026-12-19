# 03 — Profiles and phased plan (2026-12-19)

Design rule: profiles are **data** (xfconf snapshots + plank config
+ theme/icon/cursor/font/wallpaper/terminal tokens), applied by one
engine with backup/undo. No profile installs a second shell, panel
or compositor. Missing components degrade with a named fallback,
never a broken panel.

## The six profiles on XFCE reality

### F. Bishal Signature (default, build first)
Materia-dark/light + Papirus/elementary + Inter + single top panel
(Whisker, tasklist, status, clock) or top+Plank variant, Sagarmatha
wallpaper, Bishal terminal. Navy `#141A2E`, accent `#3B5BDB`,
violet `#5B4BC4`, orange `#F08C00` (existing palette). This is the
identity; other profiles are options, not the brand.

### A. macOS-inspired
Top xfce4-panel (Whisker-as-Apple-menu substitute, windowck title,
status icons, clock, user menu via actions plugin) + Plank bottom
centered, magnification, auto-hide, trash dockitem + Orchis or
Materia-light/dark + Papirus + breeze/Adwaita cursor + rofi
Spotlight binding. Honest gaps shown in UI: no global menu, no
genie animation, no frosted blur (transparency only, picom
optional), traffic-light buttons only via xfwm4 theme assets +
DecorationLayout where CSD apps honor it.

### B. Windows 11-inspired
Single bottom xfce4-panel, centered Whisker + tasklist (panel
centering via expanding separators — approximate, not true
centering), clock right, system tray, Materia/Arc light-dark,
Papirus, snap tiling shortcuts documented. Gaps: no snap-layout
picker, no Widgets board, no acrylic, taskbar grouping limited
(xfce4-docklike absent from Bookworm).

### C. GNOME-inspired
Minimal top panel (Activities label opening appfinder/rofi,
clock center, status right), no dock or Plank left auto-hide,
Adwaita icons + Cantarell/Inter, dark preference. Gaps: no
overview/workspaces UI, no libadwaita consistency guarantee.

### D. KDE-inspired
Bottom panel with Whisker (kickoff-like), tasklist, tray, clock;
Breeze GTK + breeze icons/cursor (Full only, size), qt5ct/Kvantum
for Qt apps. Gaps: no Plasma widgets, no KWin effects/rules,
Latte rejected (drags Plasma). Name it "KDE-inspired", never KDE.

### E. elementary-inspired
Top panel minimal + Plank bottom (its native dock), elementary
icons, Inter, light theme. Closest to native XFCE+Plank reality;
fewest compromises.

All profiles: dark/light variants where the GTK theme has them,
accent via generated gtk.css (existing mechanism), wallpaper from
the Sagarmatha collection, terminal scheme paired, cursor + size,
font + size, panel/dock position variants stored per profile.

## Personalization Center (target architecture)

- One GTK3 app (python3-gi is in Bookworm; Light currently has no
  declared python3 — edition decision required) or, lighter, a
  `bishal-theme` engine + xfce4-settings integration. Sections per
  directive §1 map to: profiles, GTK/xfwm4 theme, icons, cursor,
  wallpaper (xfdesktop), panel/dock, fonts, accent/tokens,
  effects preset, terminal, sounds, login (admin), boot (admin,
  last), import/export.
- Every apply: snapshot current xfconf channels + plank + gtk
  config to `~/.config/bishal-os/appearance-backups/<timestamp>/`,
  apply, verify (read back xfconf, check panel plugins exist),
  one-click Undo/Restore Defaults. Live preview = apply-on-select
  with undo, not fake mockups.
- Design tokens: one JSON token file per profile (colors, fonts,
  radii where assets allow) generating gtk.css accent, terminal
  palette, plank theme colors, greeter colors (admin). Contrast
  checked programmatically (WCAG AA for text tokens) before apply.
- Theme packages: `.bishal-theme` zip of token JSON + metadata +
  optional wallpaper; import validates schema, rejects scripts/
  executables, previews tokens, installs to user dirs only.
- AI integration later: natural-language request → profile/token
  proposal → preview → approval → same engine apply/undo. The AI
  never writes xfconf directly.

## Phases (each independently testable; ISO test per phase)

1. **Audit** — this report. Done 2026-12-19, awaiting approval.
2. **Engine core**: extend `bishal-theme` to profile apply/backup/
   undo, cursor, wallpaper, panel snapshot; declare adwaita-icon-
   theme + plank + orchis + breeze-cursor (edition-gated);
   system xfconf defaults for panel/xfwm4/xsettings. Test: temp-
   HOME functional tests + next ISO boot/install + screenshots.
3. **Design tokens**: token JSON, gtk.css/terminal/plank
   generation, contrast checker, accent/scheduled dark mode
   (systemd user timer). Test: token round-trip, contrast cases.
4. **Icon/cursor manager**: list/preview/switch, per-folder icon
   via Thunar/gio metadata, cache refresh, import validation.
5. **Wallpaper engine**: collection picker, per-monitor,
   xfdesktop slideshow, schedule; video wallpaper explicitly
   rejected for 1.0 (resource cost, xfdesktop cannot).
6. **Window decoration**: xfwm4 theme variants (button order/
   shape via generated assets), shadow/transparency xfconf,
   focus/inactive opacity. No radius slider promise.
7. **Dock/panel**: Plank integration, panel layout snapshots,
   position/size/auto-hide, single-dock rule (panel dock OR
   Plank, never both competing).
8. **Profiles A–F** as data + switcher UI section; each profile
   screenshot-tested dark+light on Full and Light (fallback path).
9. **Effects presets**: Battery/Balanced/Beautiful/Max mapping to
   Xfwm4 compositor flags; picom only in Max, opt-in, with
   fallback if it fails to start. Perf measured, not asserted.
10. **AI personalization**: proposal/approval flow on the engine.
11. **Import/export**: package format, validation, share/restore.
12. **Hardening**: accessibility (contrast, big-cursor, reduced
    motion = effects off), low-end test (2 GB VM), profile-switch
    stress (A→B→…→F→Signature, undo each), clean-install test.

Sequencing guardrail: phases 2–8 must not jump the release gates
(UEFI run #2, theme ISO proof, security runtime, hardware). Visual
work lands in normal builds and is proven like everything else:
build → install → login → screenshot, caveats in the same message.

## Decisions needed from Bishal

1. Approve XFCE-native profiles (no shell replacement) — yes/no.
2. Plank as the one dock — yes/no.
3. Personalization app: Python GTK3 GUI (adds python3 to Light)
   vs extended CLI + settings launcher for 1.0.
4. Signature default layout: single top panel, or top panel +
   bottom Plank.
