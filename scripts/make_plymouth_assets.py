#!/usr/bin/env python3
"""Generate Bishal OS Plymouth premium splash assets v2 (RGBA PNGs).

Artist polish v2 (2026-12-21): the v1 logo tile showed a hard
square box against the background. V2 is a floating transparent
mark (mountains only) with a separate sun sprite that blooms in,
a faint mountain-ridge/stars backdrop for depth, refined
typography, and a thinner progress bar. No loading dots -- the
bar carries the motion, like premium boot splashes.

Outputs into build/config/includes.chroot/usr/share/plymouth/themes/bishal-os/:
  mark.png      transparent mountain mark (no tile, no sun)
  sun.png       orange sun disc with soft halo (blooms in)
  glow.png      large soft radial light behind the mark
  ridge.png     faint layered mountain silhouette + stars (bottom)
  wordmark.png  "BISHAL OS" + rule + "SAGARMATHA" (transparent)
  bar-track.png progress track (thin, rounded, translucent)
  bar-fill.png  progress fill (blue -> orange gradient, rounded)
  dot.png       soft leading-edge glow for the progress fill

All PNGs are RGBA (color type 6) -- the Plymouth script plugin
needs that (run #8 lesson). The branding hooks embed these files
base64 because the connector push route is text-only; re-run this
script and refresh the hook heredocs if the design changes.
"""
import math
import pathlib
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

THEME = (pathlib.Path(__file__).resolve().parents[1]
         / "build/config/includes.chroot/usr/share/plymouth/themes/bishal-os")


def font(name, size):
    for base in ("/usr/share/fonts/truetype/noto/", "/usr/share/fonts/truetype/dejavu/"):
        p = pathlib.Path(base + name)
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)


def radial(size, inner, power=2.4):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = img.load()
    c = size / 2.0
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - c, y - c) / c
            if d >= 1.0:
                continue
            a = int(inner[3] * (1.0 - d) ** power)
            px[x, y] = (inner[0], inner[1], inner[2], a)
    return img


def gradient_polygon(size, points, top, bottom):
    """Polygon filled with a vertical gradient (supersampled canvas)."""
    grad = Image.new("RGBA", size)
    px = grad.load()
    ys = [p[1] for p in points]
    y0, y1 = min(ys), max(ys)
    for y in range(size[1]):
        t = min(1.0, max(0.0, (y - y0) / max(1.0, y1 - y0)))
        col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(4))
        for x in range(size[0]):
            px[x, y] = col
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).polygon(points, fill=255)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.paste(grad, (0, 0), mask)
    return out


def make_mark():
    # Supersample 4x for clean anti-aliased edges, then downscale.
    S = 4
    size = (512 * S, 512 * S)
    img = Image.new("RGBA", size, (0, 0, 0, 0))

    def P(points):
        return [(x * S, y * S) for x, y in points]

    # Soft shadow under the baseline
    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse(P([(60, 388), (452, 428)]), fill=(2, 4, 18, 130))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(14 * S)))

    # Right peak (behind): pale faces
    img.alpha_composite(gradient_polygon(
        size, P([(238, 384), (338, 212), (452, 384)]),
        (244, 248, 255, 255), (168, 188, 232, 255)))
    img.alpha_composite(gradient_polygon(
        size, P([(338, 212), (452, 384), (356, 384)]),
        (196, 212, 246, 255), (128, 152, 214, 255)))
    # Left peak (front): deep blue left face, icy right face
    img.alpha_composite(gradient_polygon(
        size, P([(62, 384), (192, 146), (332, 384)]),
        (86, 128, 255, 255), (28, 58, 168, 255)))
    img.alpha_composite(gradient_polygon(
        size, P([(192, 146), (332, 384), (222, 384)]),
        (238, 244, 255, 255), (150, 176, 230, 255)))
    # Snow caps
    d = ImageDraw.Draw(img)
    d.polygon(P([(192, 146), (216, 190), (196, 178), (182, 196), (168, 188)]),
              fill=(255, 255, 255, 255))
    d.polygon(P([(338, 212), (356, 244), (340, 234), (328, 248), (320, 240)]),
              fill=(255, 255, 255, 240))
    # Orange baseline, gradient, rounded ends
    base = Image.new("RGBA", size, (0, 0, 0, 0))
    bp = base.load()
    for x in range(62 * S, 452 * S):
        t = (x - 62 * S) / (390 * S)
        col = (int(255 - 15 * t), int(166 - 46 * t), int(36 - 36 * t), 255)
        for y in range(396 * S, 406 * S):
            bp[x, y] = col
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [62 * S, 396 * S, 452 * S, 406 * S], radius=5 * S, fill=255)
    base.putalpha(Image.composite(base.split()[3], Image.new("L", size, 0), mask))
    img.alpha_composite(base)
    return img.resize((512, 512), Image.LANCZOS)


def make_sun():
    size = 256
    img = radial(size, (255, 150, 40, 120), power=2.8)
    # Disc with vertical gradient + soft edge
    disc = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    px = disc.load()
    c = size / 2.0
    r = 46
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - c, y - c)
            if d > r + 2:
                continue
            t = min(1.0, max(0.0, (y - (c - r)) / (2 * r)))
            col = (int(255 - 10 * t), int(176 - 56 * t), int(58 - 58 * t))
            a = 255 if d <= r - 1 else int(255 * max(0.0, (r + 2 - d) / 3))
            px[x, y] = (*col, a)
    img.alpha_composite(disc)
    return img


def make_ridge():
    W, H = 1600, 420
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # Faint stars, denser near the top, seeded for reproducibility
    rng = random.Random(20261221)
    stars = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stars)
    for _ in range(140):
        x = rng.uniform(0, W)
        y = rng.uniform(0, H * 0.62) ** 1.15 / (H * 0.62) ** 0.15
        r = rng.choice([1, 1, 1, 1.6, 2.2])
        a = int(rng.uniform(16, 78) * (1 - y / H))
        sd.ellipse([x - r, y - r, x + r, y + r], fill=(210, 224, 255, a))
    img.alpha_composite(stars.filter(ImageFilter.GaussianBlur(0.6)))
    # Back ridge: lighter, hazier
    back = [(0, 300), (180, 238), (340, 282), (520, 196), (700, 268),
            (880, 214), (1060, 286), (1240, 224), (1420, 280), (1600, 240),
            (1600, H), (0, H)]
    img.alpha_composite(gradient_polygon(
        (W, H), back, (38, 58, 122, 105), (16, 26, 66, 150)))
    # Front ridge: darker silhouette
    front = [(0, 356), (220, 296), (430, 342), (640, 272), (850, 340),
             (1050, 288), (1260, 348), (1440, 306), (1600, 344),
             (1600, H), (0, H)]
    img.alpha_composite(gradient_polygon(
        (W, H), front, (18, 30, 76, 205), (6, 10, 32, 235)))
    return img


def tracked_text(draw, cx, y, text, fnt, tracking, fill):
    widths = [draw.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + tracking * (len(text) - 1)
    x = cx - total / 2
    for ch, w in zip(text, widths):
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += w + tracking
    return total


def make_wordmark():
    S = 2
    W, H = 880 * S, 210 * S
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Elegant medium weight, moderate tracking (v1 was heavy/wide)
    tracked_text(d, W / 2, 8 * S, "BISHAL OS",
                 font("NotoSans-Medium.ttf", 66 * S), 16 * S,
                 (238, 243, 255, 255))
    # Thin orange rule
    d.rounded_rectangle([W / 2 - 34 * S, 104 * S, W / 2 + 34 * S, 107 * S],
                        radius=2 * S, fill=(255, 140, 20, 255))
    # Small refined subtitle, wider tracking
    tracked_text(d, W / 2, 128 * S, "SAGARMATHA",
                 font("NotoSans-Light.ttf", 30 * S), 13 * S,
                 (148, 168, 214, 255))
    return img.resize((880, 210), Image.LANCZOS)


def rounded_bar(w, h, painter):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    painter(img)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=255)
    alpha = Image.composite(img.split()[3], Image.new("L", (w, h), 0), mask)
    img.putalpha(alpha)
    return img


def main():
    THEME.mkdir(parents=True, exist_ok=True)
    make_mark().save(THEME / "mark.png", optimize=True)
    make_sun().save(THEME / "sun.png", optimize=True)
    # Large soft light: blue heart, faint warm core, low alpha
    glow = radial(512, (62, 104, 255, 118), power=2.6)
    glow.alpha_composite(radial(512, (255, 150, 50, 34), power=3.2))
    glow.save(THEME / "glow.png", optimize=True)
    make_ridge().save(THEME / "ridge.png", optimize=True)
    make_wordmark().save(THEME / "wordmark.png", optimize=True)

    def paint_track(img):
        ImageDraw.Draw(img).rectangle([0, 0, img.width, img.height],
                                      fill=(255, 255, 255, 30))
    rounded_bar(640, 12, paint_track).save(THEME / "bar-track.png", optimize=True)

    def paint_fill(img):
        px = img.load()
        stops = [(0.0, (64, 122, 255)), (0.62, (122, 110, 246)), (1.0, (255, 140, 20))]
        for x in range(img.width):
            t = x / max(1, img.width - 1)
            for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
                if t0 <= t <= t1:
                    u = (t - t0) / (t1 - t0)
                    col = tuple(int(c0[i] + (c1[i] - c0[i]) * u) for i in range(3))
                    break
            for y in range(img.height):
                # Soft top highlight
                hi = 26 if y < img.height // 3 else 0
                px[x, y] = (min(255, col[0] + hi), min(255, col[1] + hi),
                            min(255, col[2] + hi), 255)
    rounded_bar(640, 12, paint_fill).save(THEME / "bar-fill.png", optimize=True)

    radial(64, (255, 190, 90, 255), power=2.2).save(THEME / "dot.png", optimize=True)

    for name in ("mark.png", "sun.png", "glow.png", "ridge.png", "wordmark.png",
                 "bar-track.png", "bar-fill.png", "dot.png"):
        p = THEME / name
        im = Image.open(p)
        print(name, im.size, im.mode, p.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
