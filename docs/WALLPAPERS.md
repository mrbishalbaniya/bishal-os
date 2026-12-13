# Premium Nepal wallpapers

Bishal OS ships a premium Nepal wallpaper set — original vector
designs (1920x1080 SVG), so they stay crisp at any resolution and
live in Git as text. XFCE can use SVG wallpapers directly.

| Wallpaper | Theme | File |
|---|---|---|
| Sagarmatha | Everest, blue-violet night | `assets/wallpapers/sagarmatha.svg` |
| Pashupatinath | Kathmandu Valley pagodas at dusk, prayer flags | `assets/wallpapers/pashupatinath.svg` |
| Pokhara | Phewa Lake and Machhapuchhre at dawn | `assets/wallpapers/pokhara.svg` |
| Annapurna | Annapurna range with prayer flags | `assets/wallpapers/annapurna.svg` |
| Lumbini | Peace pagoda at dawn, birthplace of Buddha | `assets/wallpapers/lumbini.svg` |
| Bhaktapur | Durbar Square heritage, terracotta dusk | `assets/wallpapers/bhaktapur.svg` |
| Rhododendron | National flower, spring hills | `assets/wallpapers/rhododendron.svg` |

## In the ISO

The same files ship in the image at:

```
/usr/share/backgrounds/bishal-os/
```

Pick one in XFCE: **Settings -> Desktop -> Background**, or right-click
the desktop -> **Desktop Settings**.

## Regenerate

```bash
python3 scripts/make_wallpapers.py assets/wallpapers
python3 scripts/make_wallpaper.py bishal-os.jpg   # default 1920x1080 JPG
```

## 3D-art wallpapers (2026-12-14)

12 photorealistic 3D 1920x1080 JPGs in
`build/config/includes.chroot/usr/share/backgrounds/bishal-os/`:
sagarmatha-3d, pokhara-3d, pashupatinath-3d, bhaktapur-3d, lumbini-3d,
annapurna-rhododendron-3d, kathmandu-night-3d, himalaya-abstract-3d,
everest-milkyway-3d, rara-lake-3d, boudhanath-3d, chitwan-3d.
Binary JPGs are local build assets (connector pushes text only).
