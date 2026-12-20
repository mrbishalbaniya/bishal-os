#!/usr/bin/env python3
"""Generate Bishal OS Plymouth premium splash assets (RGBA PNGs).

Outputs into build/config/includes.chroot/usr/share/plymouth/themes/bishal-os/:
  glow.png      soft radial blue glow behind the logo
  wordmark.png  "BISHAL OS" + "SAGARMATHA" text (transparent)
  bar-track.png progress bar track (rounded, translucent)
  bar-fill.png  progress bar fill (blue -> orange gradient, rounded)
  dot.png       shimmer / loading dot (radial)

All PNGs are RGBA (color type 6) -- the Plymouth script plugin
needs that (run #8 lesson). The branding hooks embed these files
base64 because the connector push route is text-only; re-run this
script and refresh the hook heredocs if the design changes.
"""
import math
import pathlib

from PIL import Image, ImageDraw, ImageFont

THEME = (pathlib.Path(__file__).resolve().parents[1]
         / "build/config/includes.chroot/usr/share/plymouth/themes/bishal-os")
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def radial(size, inner, outer_alpha=0):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = img.load()
    c = size / 2.0
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - c, y - c) / c
            if d >= 1.0:
                continue
            a = int(inner[3] * (1.0 - d) ** 2.2)
            px[x, y] = (inner[0], inner[1], inner[2], max(outer_alpha, a))
    return img


def rounded_bar(w, h, painter):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    painter(img)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=255)
    img.putalpha(mask.point(lambda a, m=mask: a))  # keep painter alpha shape below
    # combine: alpha = min(painter alpha, mask)
    alpha = Image.composite(img.split()[3], Image.new("L", (w, h), 0), mask)
    img.putalpha(alpha)
    return img


def main():
    THEME.mkdir(parents=True, exist_ok=True)

    # Soft blue glow with a warm heart (brand blue + sun orange tint)
    glow = radial(256, (64, 110, 255, 150))
    warm = radial(256, (255, 150, 40, 55))
    glow.alpha_composite(warm)
    glow.save(THEME / "glow.png", optimize=True)

    # Wordmark: letterspaced title + subtitle, transparent
    wm = Image.new("RGBA", (880, 220), (0, 0, 0, 0))
    d = ImageDraw.Draw(wm)
    title = "B I S H A L   O S"
    f_title = ImageFont.truetype(FONT_BOLD, 92)
    tw = d.textlength(title, font=f_title)
    d.text(((880 - tw) / 2, 18), title, font=f_title, fill=(245, 248, 255, 255))
    # orange accent rule
    d.rounded_rectangle([880 / 2 - 90, 138, 880 / 2 + 90, 146], radius=4,
                        fill=(255, 140, 0, 255))
    sub = "S A G A R M A T H A"
    f_sub = ImageFont.truetype(FONT, 40)
    sw = d.textlength(sub, font=f_sub)
    d.text(((880 - sw) / 2, 162), sub, font=f_sub, fill=(165, 185, 225, 255))
    wm.save(THEME / "wordmark.png", optimize=True)

    # Progress track: translucent white
    def paint_track(img):
        ImageDraw.Draw(img).rectangle([0, 0, img.width, img.height],
                                      fill=(255, 255, 255, 42))
    rounded_bar(640, 16, paint_track).save(THEME / "bar-track.png", optimize=True)

    # Progress fill: blue -> orange gradient
    def paint_fill(img):
        px = img.load()
        for x in range(img.width):
            t = x / max(1, img.width - 1)
            r = int(45 + (255 - 45) * t)
            g = int(110 + (140 - 110) * t)
            b = int(255 + (0 - 255) * t)
            for y in range(img.height):
                px[x, y] = (r, g, b, 255)
    rounded_bar(640, 16, paint_fill).save(THEME / "bar-fill.png", optimize=True)

    # Shimmer / loading dot
    radial(64, (255, 190, 90, 255)).save(THEME / "dot.png", optimize=True)

    for name in ("glow.png", "wordmark.png", "bar-track.png", "bar-fill.png", "dot.png"):
        p = THEME / name
        im = Image.open(p)
        print(name, im.size, im.mode, p.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
