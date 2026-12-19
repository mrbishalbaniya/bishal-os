# 02 — Bookworm package verification (2026-12-19)

Method: parsed the actual Debian 12 Bookworm **main** amd64
`Packages.gz` index already on disk
(`~/workspace/bishal-os/bookworm-main-Packages.gz`, 63,436
packages). Versions/sizes below are from that index, not memory.
"Installed" = index Installed-Size. Only main was checked;
contrib/non-free/non-free-firmware were not re-downloaded for this
audit, and nothing proposed here needs them. No third-party repos.

## Docks and panels

| Package | Version | Installed | Verdict |
|---|---|---|---|
| plank | 0.11.89-4+b1 | 0.5 MB | **Adopt** — light, GTK3, magnification, auto-hide, positions, themes; elementary's dock |
| cairo-dock | 3.4.1+git20201103 | ~21 KB + core/plugins | Reject default — depends gnome-settings-daemon, dated, heavy plugin tree |
| latte-dock | 0.10.9-1 | 7 MB + Plasma | Reject — depends plasma-desktop/framework; KDE profile only if Plasma ever ships |
| docky | — | — | **Absent** from Bookworm |
| xfce4-docklike-plugin | — | — | **Absent** (would have been ideal taskbar grouping) |
| xfce4-panel | 4.18.2-1 | 3.9 MB | Already in (via xfce4) |
| xfce4-whiskermenu-plugin | 2.7.2-1 | 0.9 MB | Already in core list |
| lxqt-panel | 1.2.1-1 | 2.5 MB | Reject — second panel ecosystem |
| vala-panel-appmenu | 0.7.6+dfsg1-4+b1 | 0.2 MB | Optional experiment only; patchy global-menu coverage |
| xfce4-windowck-plugin | 0.5.1-1+b1 | 0.6 MB | Optional — window title/buttons in panel (macOS-ish top bar) |

Panel plugins verified present for top-bar/status use:
xfce4-pulseaudio-plugin 0.4.5, xfce4-power-manager 4.18.1 +
-plugins, xfce4-battery-plugin, xfce4-datetime-plugin,
xfce4-weather-plugin, xfce4-systemload-plugin, xfce4-genmon-plugin,
xfce4-places-plugin, xfce4-xkb-plugin, xfce4-clipman,
xfce4-taskmanager. xfce4-statusnotifier-plugin and
xfce4-screensaver are **absent** (status icons ride the panel's
built-in systray/statusnotifier in 4.18 — verify at build test).

## GTK themes

| Package | Version | Installed | Note |
|---|---|---|---|
| materia-gtk-theme | 20210322-1 | 8.4 MB | In core; default |
| arc-theme | 20221218-1 | 8.4 MB | In core |
| greybird-gtk-theme | 3.23.2-1 | 5.4 MB | In core |
| orchis-gtk-theme | 2023-01-25-1 | 9.7 MB | **Candidate** — modern, macOS-adjacent flat look, dark/light |
| numix-gtk-theme | 2.6.7-6 | 2.3 MB | Optional, dated |
| breeze-gtk-theme | 5.27.5-2 | 1.5 MB | KDE-profile GTK side |
| blackbird/bluebird-gtk-theme | 0.4 / 1.3 | 0.9 / 6.2 MB | Optional XFCE-native |
| yaru-theme-gtk | 22.10.3-1 | 28 MB | Reject — Ubuntu branding |

WhiteSur/Fluent GTK themes: **absent** (upstream-only; importing
would need licence-checked vendoring, not a repo).

## Icon themes

| Package | Version | Installed | Note |
|---|---|---|---|
| papirus-icon-theme | 20230104-2 | 202 MB | In theme list (Full/core) |
| elementary-xfce-icon-theme | 0.17-1 | 16 MB | In core; Light |
| elementary-icon-theme | 7.2.0-1 | 35 MB | elementary-profile candidate |
| breeze-icon-theme | 5.103.0-1 | 32 MB | KDE profile |
| adwaita-icon-theme | 43-1 | 21 MB | GNOME profile; also cursor source — declare explicitly |
| numix-icon-theme / -circle | 20230220 / 22.11.05 | 48 / 21 MB | Optional |
| faba-icon-theme | 4.3-1 | 10 MB | Optional, clean flat |
| suru-icon-theme | 20.05.1-3 | 14 MB | Optional |
| faenza / moka / obsidian / paper / deepin | various | 87–222 MB | Reject — size/age |
| yaru-theme-icon | 22.10.3-1 | 109 MB | Reject — Ubuntu branding |
| tela / fluent / whitesur icons | — | — | **Absent** from Bookworm |

## Cursors

| Package | Version | Installed | Note |
|---|---|---|---|
| adwaita-icon-theme (cursor) | 43-1 | 21 MB | Current named cursor; declare it |
| breeze-cursor-theme | 5.27.5-2 | 5.6 MB | **Candidate** — clean light/dark, KDE profile |
| dmz-cursor-theme | 0.4.5 | 3.6 MB | Classic white/black |
| xcursor-themes | 1.0.5-1 | 3.7 MB | Misc |
| bibata-cursor-theme | 2.0.3-4 | **442 MB** | Reject for ISO — absurd size; user-installable later |
| oxygencursors / comixcursors | old | 97 / 42 MB | Reject — size/age |
| big-cursor | 3.16 | 26 KB | Accessibility option |

## Fonts

Present: fonts-inter (in), fonts-jetbrains-mono (in),
fonts-noto-ui-core (in), fonts-noto, fonts-noto-mono,
fonts-noto-color-emoji 10.7 MB (candidate — emoji coverage),
fonts-firacode, fonts-hack, fonts-roboto (metapackage),
fonts-lato 11.8 MB, fonts-open-sans, fonts-cantarell (GNOME
profile), fonts-dejavu-core, fonts-liberation2,
fonts-crosextra-carlito/caladea.
Absent: fonts-ibm-plex, fonts-source-sans, fonts-ubuntu,
fonts-cascadia-code. (Directive's IBM Plex / Source Sans 3 would
need vendoring with licence check — skip for 1.0, Inter covers it.)

## Effects, wallpaper, misc

| Package | Version | Note |
|---|---|---|
| picom | 9.1-1 | Optional Beautiful/Max preset only; replaces Xfwm4 compositing, blur fake, perf cost. compton is transitional dummy |
| conky | 1.18.3-1 | Optional widgets; off by default |
| variety | 0.8.10-1 | Wallpaper changer candidate; xfdesktop slideshow may suffice |
| nitrogen/feh/xwallpaper | present | Reject — xfdesktop owns wallpaper |
| redshift / gammastep | 1.12 / 2.0.9 | Night-light candidate (X11 redshift) |
| rofi | 1.7.3 | Spotlight-style launcher candidate for macOS/GNOME profiles |
| synapse | 0.2.99.4 | Older launcher, reject vs rofi |
| ulauncher / albert / xfdashboard / skippy-xd | — | **Absent** |
| sound-theme-freedesktop | 0.8-2 | System sounds candidate |
| libcanberra-gtk3-module | 0.30-10 | Sound event playback |
| wmctrl / xdotool | present | Profile scripting helpers, not user features |

## Qt consistency

qt5ct 1.5, qt6ct 0.7, qt5-style-kvantum 1.0.7 +
qt5-style-kvantum-themes 5.4 MB, adwaita-qt 1.4.2 / adwaita-qt6,
breeze 5.27.5 (72 MB, full KDE style — Full only if KDE profile).
Candidate: qt5ct+qt6ct+Kvantum (Full), adwaita-qt (Light-safe).

## Login / boot

lightdm-gtk-greeter 2.0.8 (current), slick-greeter 1.6.1
(candidate — prettier, python3-gi; test before adopting),
lightdm-webkit2-greeter **absent**, sddm/gdm3 present but
replacing LightDM is unjustified. plymouth 22.02.122 +
plymouth-themes present — boot splash possible, admin/initramfs
risk, final phase.

## Size discipline

Light is 1.56 GB proven. Every profile package must be edition-
gated like Papirus: core additions ≤ ~10 MB installed (plank,
orchis, breeze-cursor, adwaita explicit, emoji font decision),
heavy sets (Papirus 202 MB, breeze 72 MB, elementary icons 35 MB)
Full/core only, with automatic fallback in Light — the existing
`bishal-theme` pattern.
