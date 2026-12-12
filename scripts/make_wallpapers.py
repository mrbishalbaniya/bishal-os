#!/usr/bin/env python3
"""Generate the premium Nepal wallpaper set for Bishal OS as SVG.

Each wallpaper is a self-contained 1920x1080 SVG (text, so it can live
in Git and ship in the ISO; XFCE can use SVG wallpapers directly).
Run: python3 scripts/make_wallpapers.py [output-dir]
Default output: assets/wallpapers/
"""
import os
import sys

W, H = 1920, 1080


def header(title):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{title}">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{{sky_top}}"/>
      <stop offset="55%" stop-color="{{sky_mid}}"/>
      <stop offset="100%" stop-color="{{sky_low}}"/>
    </linearGradient>
    <radialGradient id="glow" cx="50%" cy="38%" r="55%">
      <stop offset="0%" stop-color="{{glow}}" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="{{glow}}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="lake" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{{lake_top}}"/>
      <stop offset="100%" stop-color="{{lake_low}}"/>
    </linearGradient>
  </defs>
  <rect width="{W}" height="{H}" fill="url(#sky)"/>
  <rect width="{W}" height="{H}" fill="url(#glow)"/>
'''


def footer(name, sub):
    return f'''  <text x="1800" y="150" text-anchor="end" font-family="DejaVu Sans, Arial, sans-serif" font-size="72" font-weight="bold" fill="#ffffff" fill-opacity="0.96">{name}</text>
  <text x="1800" y="205" text-anchor="end" font-family="DejaVu Sans, Arial, sans-serif" font-size="32" fill="#ffffff" fill-opacity="0.82">{sub}</text>
  <rect x="1580" y="232" width="220" height="6" fill="#ffffff" fill-opacity="0.75"/>
  <text x="1800" y="1028" text-anchor="end" font-family="DejaVu Sans, Arial, sans-serif" font-size="26" fill="#ffffff" fill-opacity="0.72">Bishal OS &#8226; Nepal</text>
</svg>
'''


def mountains(peaks, fill, snow="#ffffff", snow_opacity="0.92"):
    pts = " ".join(f"{x},{y}" for x, y in peaks)
    out = [f'  <polygon points="0,{H} {pts} {W},{H}" fill="{fill}"/>']
    for x, y in peaks:
        if y < 720:
            out.append(
                f'  <polygon points="{x-78},{y+96} {x},{y} {x+78},{y+96} '
                f'{x+34},{y+66} {x},{y+104} {x-34},{y+66}" '
                f'fill="{snow}" fill-opacity="{snow_opacity}"/>'
            )
    return "\n".join(out) + "\n"


def pagoda(cx, base, scale, fill, roof):
    """Stylised Nepali pagoda temple silhouette."""
    tiers = []
    widths = [340, 270, 200, 135]
    y = base
    for i, w in enumerate(widths):
        w = int(w * scale)
        h = int(58 * scale)
        tiers.append(f'  <rect x="{cx-w//2}" y="{y-h}" width="{w}" height="{h}" fill="{fill}"/>')
        rw = int((w + 150 * scale))
        tiers.append(
            f'  <polygon points="{cx-rw//2},{y-h} {cx},{y-h-int(72*scale)} '
            f'{cx+rw//2},{y-h}" fill="{roof}"/>'
        )
        y -= int(118 * scale)
    tiers.append(f'  <rect x="{cx-7}" y="{y-int(70*scale)}" width="14" height="{int(90*scale)}" fill="{roof}"/>')
    tiers.append(f'  <circle cx="{cx}" cy="{y-int(82*scale)}" r="{int(16*scale)}" fill="#f6c453"/>')
    return "\n".join(tiers) + "\n"


def prayer_flags(x0, y0, x1, y1, sag=90):
    colours = ["#2b6cb0", "#ffffff", "#c53030", "#2f855a", "#d69e2e"]
    out = [f'  <path d="M{x0},{y0} Q{(x0+x1)//2},{max(y0,y1)+sag} {x1},{y1}" '
           f'stroke="#ffffff" stroke-opacity="0.55" stroke-width="3" fill="none"/>']
    for i in range(18):
        t = i / 17
        x = int(x0 + (x1 - x0) * t)
        y = int((1-t)**2 * y0 + 2*(1-t)*t * (max(y0, y1) + sag) + t*t * y1)
        c = colours[i % len(colours)]
        out.append(f'  <rect x="{x}" y="{y}" width="34" height="44" rx="3" '
                   f'fill="{c}" fill-opacity="0.92" transform="rotate({int((t-0.5)*36)} {x} {y})"/>')
    return "\n".join(out) + "\n"


def sun(cx, cy, r, fill):
    return (f'  <circle cx="{cx}" cy="{cy}" r="{r*2}" fill="{fill}" fill-opacity="0.16"/>\n'
            f'  <circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}"/>\n')


WALLPAPERS = {}


def build(name, title, sub, palette, body):
    svg = header(title).format(**palette) + body + footer(name, sub)
    WALLPAPERS[name.lower().replace(" ", "-")] = svg


# 1. Pashupatinath, Kathmandu — dusk gold over pagoda roofs
p = dict(sky_top="#1a1033", sky_mid="#6b2d5b", sky_low="#e8875a", glow="#ffb36b",
         lake_top="#2b1b4a", lake_low="#120a2a")
body = sun(1420, 430, 86, "#ffd9a0")
body += mountains([(0, 760), (300, 620), (620, 740), (980, 600), (1320, 730), (1650, 630), (1920, 750)],
                  "#2a1a4a", snow_opacity="0.35")
body += pagoda(620, 1080, 1.25, "#160b2e", "#0d0620")
body += pagoda(1180, 1080, 0.85, "#1d0f3a", "#120826")
body += pagoda(1520, 1080, 0.6, "#241245", "#180c30")
body += prayer_flags(120, 300, 860, 240)
build("Pashupatinath", "Pashupatinath Kathmandu Nepal wallpaper",
      "Kathmandu Valley &#8226; dusk", p, body)

# 2. Pokhara, Phewa Lake + Machhapuchhre — dawn reflection
p = dict(sky_top="#0b2a4a", sky_mid="#2e6ea6", sky_low="#f2c48d", glow="#ffe3b3",
         lake_top="#2e6ea6", lake_low="#0b2a4a")
body = sun(960, 470, 72, "#fff0d6")
body += mountains([(0, 700), (360, 520), (700, 660), (960, 330), (1220, 660), (1560, 520), (1920, 700)],
                  "#173d63")
body += f'  <rect x="0" y="760" width="{W}" height="320" fill="url(#lake)"/>\n'
body += mountains([(0, 820), (360, 900), (700, 845), (960, 1010), (1220, 845), (1560, 900), (1920, 820)],
                  "#bcd9f2", snow_opacity="0")
body += '  <polygon points="760,930 1160,930 1060,975 860,975" fill="#0a1f38"/>\n'
body += '  <rect x="948" y="868" width="10" height="66" fill="#0a1f38"/>\n'
body += '  <polygon points="958,868 958,928 1035,928" fill="#ffffff" fill-opacity="0.88"/>\n'
build("Pokhara", "Pokhara Phewa Lake Machhapuchhre Nepal wallpaper",
      "Phewa Lake &#8226; Machhapuchhre", p, body)

# 3. Annapurna prayer flags — premium alpine blue
p = dict(sky_top="#071633", sky_mid="#17457e", sky_low="#7fb2e0", glow="#bcd9ff",
         lake_top="#17457e", lake_low="#071633")
body = sun(1620, 250, 54, "#ffffff")
body += mountains([(0, 680), (280, 430), (560, 620), (860, 380), (1160, 610), (1460, 420), (1760, 630), (1920, 560)],
                  "#10294f")
body += mountains([(0, 900), (340, 720), (720, 860), (1080, 700), (1440, 870), (1920, 760)],
                  "#081a36", snow_opacity="0.55")
body += prayer_flags(60, 520, 980, 430, sag=120)
body += prayer_flags(940, 430, 1880, 540, sag=120)
build("Annapurna", "Annapurna prayer flags Nepal wallpaper",
      "Annapurna Range &#8226; prayer flags", p, body)

# 4. Lumbini — peace, lotus dawn
p = dict(sky_top="#123524", sky_mid="#2e7d5b", sky_low="#f4d58a", glow="#fff0b3",
         lake_top="#2e7d5b", lake_low="#123524")
body = sun(960, 520, 96, "#fff3cf")
body += mountains([(0, 780), (420, 680), (900, 760), (1400, 670), (1920, 780)],
                  "#1d4d38", snow_opacity="0")
# peace pagoda dome
body += '  <path d="M660,900 A300,300 0 0 1 1260,900 Z" fill="#f7f3e8"/>\n'
body += '  <rect x="620" y="900" width="680" height="42" fill="#e8dfc8"/>\n'
body += '  <rect x="946" y="548" width="28" height="86" fill="#c9a227"/>\n'
body += '  <polygon points="960,492 918,556 1002,556" fill="#c9a227"/>\n'
body += f'  <rect x="0" y="942" width="{W}" height="138" fill="#143d2a"/>\n'
for cx in (300, 480, 1440, 1640):
    body += (f'  <path d="M{cx-58},1008 Q{cx},948 {cx+58},1008 Q{cx},1032 {cx-58},1008 Z" '
             f'fill="#f2a7bb"/>\n')
build("Lumbini", "Lumbini peace pagoda Nepal wallpaper",
      "Birthplace of Buddha &#8226; dawn", p, body)

# 5. Bhaktapur Durbar — terracotta heritage
p = dict(sky_top="#2b1207", sky_mid="#8a3b12", sky_low="#e8a04c", glow="#ffcf87",
         lake_top="#8a3b12", lake_low="#2b1207")
body = sun(430, 420, 78, "#ffe0ae")
body += mountains([(0, 800), (500, 700), (1020, 790), (1500, 690), (1920, 800)],
                  "#4a2110", snow_opacity="0.18")
body += pagoda(960, 1080, 1.55, "#2b1207", "#1c0a03")
body += pagoda(430, 1080, 0.8, "#3a1a0a", "#260f04")
body += pagoda(1500, 1080, 0.8, "#3a1a0a", "#260f04")
body += prayer_flags(180, 330, 820, 270)
build("Bhaktapur", "Bhaktapur Durbar Square Nepal wallpaper",
      "Durbar Square &#8226; heritage", p, body)

# 6. Rhododendron hills — national flower, spring
p = dict(sky_top="#1d0f2e", sky_mid="#5b2a6e", sky_low="#e56b8a", glow="#ffb3c6",
         lake_top="#5b2a6e", lake_low="#1d0f2e")
body = sun(1500, 360, 66, "#ffe3ec")
body += mountains([(0, 720), (360, 500), (720, 680), (1080, 470), (1440, 670), (1920, 540)],
                  "#33184a")
body += mountains([(0, 940), (420, 780), (900, 910), (1380, 770), (1920, 900)],
                  "#1d0f2e", snow_opacity="0.4")
for cx, cy, r in [(240, 930, 46), (360, 985, 60), (1560, 950, 54), (1700, 1000, 66), (640, 1010, 42)]:
    for dx, dy in [(-r, 0), (r, 0), (0, -r), (0, r), (0, 0)]:
        body += f'  <circle cx="{cx+dx//2}" cy="{cy+dy//2}" r="{r//2}" fill="#e5486c" fill-opacity="0.92"/>\n'
    body += f'  <circle cx="{cx}" cy="{cy}" r="{max(10, r//4)}" fill="#ffd166"/>\n'
build("Rhododendron", "Rhododendron hills Nepal wallpaper",
      "National flower &#8226; spring hills", p, body)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "assets/wallpapers"
    os.makedirs(out, exist_ok=True)
    for slug, svg in sorted(WALLPAPERS.items()):
        path = os.path.join(out, f"{slug}.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(svg)
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
