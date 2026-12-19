# Desktop customization — audit and plan

Audit date: 2026-12-19. **Audit only: no code, package list, hook or
workflow was changed for this report.** Nothing here is implemented
beyond what already existed (the theme system in `docs/THEMES.md`,
pushed as `4f01447`, itself not yet ISO-proven).

- [01-architecture-audit.md](01-architecture-audit.md) — what the
  desktop actually is today: XFCE 4.18 / Xfwm4 / X11, panel, dock,
  theme/icon/cursor/font state, config mechanisms, honest limits.
- [02-bookworm-packages.md](02-bookworm-packages.md) — every dock,
  theme, icon, cursor, font and effects candidate checked against the
  real Debian 12 Bookworm main index (63,436 packages), with versions
  and installed sizes. Absent packages are named as absent.
- [03-profiles-and-phases.md](03-profiles-and-phases.md) — the six
  personality profiles (macOS / Windows 11 / GNOME / KDE /
  elementary / Bishal Signature) mapped to what XFCE can and cannot
  do, plus the 12-phase implementation plan with acceptance tests.

## Headline verdict

Keep XFCE/X11. It can credibly deliver: coordinated theme/icon/
cursor/font/wallpaper/terminal profiles, a top panel + Plank dock
(macOS/elementary shape), a centered taskbar (Windows shape), and a
minimal top bar (GNOME shape) — all switchable per user without
reinstall. It **cannot** credibly deliver: real background blur,
macOS global menu, GNOME overview, KDE widgets, Wayland gestures,
per-workspace wallpaper, or identical GTK/Qt/libadwaita theming.
Those need a different shell/compositor and are documented as
trade-offs, not promised. No desktop replacement is justified for
1.0: boot/install/UEFI/hardware gates outrank visuals, and XFCE is
the proven, lightweight base in runs #32/#33/#35.
