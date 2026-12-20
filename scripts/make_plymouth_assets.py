#!/usr/bin/env python3
"""Generate Bishal OS Plymouth premium splash assets v3 (RGBA PNGs).

Artist polish v3 (2026-12-21): Bishal saw v2 and asked for more.
V2 was clean but flat vector clip-art: plain sun disc, polygonal
ridge, speckly stars, logo-on-dark-background composition.

V3 is a cinematic dawn over Sagarmatha, still calm/readable:
layered ridges with aerial perspective and mist bands, dawn sky
(deep navy -> violet -> warm horizon) with vignette and sparse
stars fading toward the horizon, hero peaks with multi-facet
light/shadow, dawn-lit snow and rim light, sun as a glowing orb
with halo, refined light-weight wordmark with hairlines, and a
hairline dawn-gradient progress bar.

Outputs into build/config/includes.chroot/usr/share/plymouth/themes/bishal-os/:
  sky.png        dawn sky: gradient, horizon glow, vignette, stars
  ridge-far.png  hazy far ridge + mist (aerial perspective)
  ridge.png      near ridge silhouette, darker/sharper, rim light
  mark.png       hero peaks, transparent, dawn-lit snow
  sun.png        glowing orb with halo (blooms in)
  glow.png       large soft dawn light behind the mark
  wordmark.png   "BISHAL OS" + hairlines + "SAGARMATHA"
  bar-track.png  progress track (hairline, rounded, translucent)
  bar-fill.png   progress fill (dawn gradient, rounded)
  dot.png        soft leading-edge glow for the progress fill

All PNGs are RGBA (color type 6) -- the Plymouth script plugin
needs that (run #8 lesson). The branding hooks embed these files
base64 because the connector push route is text-only; re-run this
script and refresh the hook heredocs if the design changes.
"""
import math
import pathlib
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

THEME = (pathlib.Path(__file__).resolve().parents[1]
         / "build/config/includes.chroot/usr/share/plymouth/themes/bishal-os")


def font(name, size):
    for base in ("/usr/share/fonts/truetype/noto/", "/usr/share/fonts/truetype/dejavu/"):
        p = pathlib.Path(base + name)
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)


def lerp(c0, c1, t):
    return tuple(c0[i] + (c1[i] - c0[i]) * t for i in range(len(c0)))


def radial(size, inner, power=2.4, cx=0.5, cy=0.5, squash=1.0):
    """Soft radial light, numpy (fast at large sizes)."""
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    d = np.hypot((x - size * cx) / (size / 2.0),
                 (y - size * cy) / (size / 2.0 * squash))
    a = np.clip(1.0 - d, 0.0, 1.0) ** power * inner[3]
    arr = np.zeros((size, size, 4), dtype=np.uint8)
    arr[..., 0], arr[..., 1], arr[..., 2] = inner[0], inner[1], inner[2]
    arr[..., 3] = a.astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def gradient_polygon(size, points, top, bottom):
    """Polygon filled with a vertical gradient (supersampled canvas)."""
    h = size[1]
    ys = [p[1] for p in points]
    y0, y1 = min(ys), max(ys)
    t = np.clip((np.arange(h) - y0) / max(1.0, y1 - y0), 0, 1)
    grad = np.zeros((h, size[0], 4), dtype=np.uint8)
    for i in range(4):
        grad[..., i] = (top[i] + (bottom[i] - top[i]) * t)[:, None]
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).polygon(points, fill=255)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.paste(Image.fromarray(grad, "RGBA"), (0, 0), mask)
    return out


def make_sky():
    W, H = 1280, 720
    # Vertical dawn gradient: deep navy zenith -> violet -> warm horizon
    stops = [(0.00, (3, 5, 20)), (0.38, (7, 11, 38)), (0.60, (15, 19, 56)),
             (0.76, (32, 28, 78)), (0.88, (66, 42, 88)), (0.96, (122, 62, 78)),
             (1.00, (168, 88, 62))]
    t = np.linspace(0, 1, H)
    arr = np.zeros((H, W, 4), dtype=np.float64)
    for i in range(3):
        arr[..., i] = np.interp(t, [s[0] for s in stops],
                                [s[1][i] for s in stops])[:, None]
    arr[..., 3] = 255
    # Warm dawn bloom low on the horizon, slightly right of center
    # (behind where the sun rises), plus a cool counter-glow left.
    y, x = np.mgrid[0:H, 0:W].astype(np.float64)
    for (cx, cy, rx, ry, col, gain) in [
            (0.565 * W, 0.97 * H, 0.46 * W, 0.30 * H, (255, 138, 60), 0.40),
            (0.565 * W, 0.95 * H, 0.20 * W, 0.14 * H, (255, 186, 110), 0.34),
            (0.30 * W, 0.62 * H, 0.42 * W, 0.40 * H, (52, 84, 190), 0.16)]:
        d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
        g = np.exp(-d * 2.2) * gain
        for i in range(3):
            arr[..., i] += (col[i] - arr[..., i]) * g
    # Vignette: darken corners so the eye lands on the mark
    d = ((x - W / 2) / (0.72 * W)) ** 2 + ((y - H * 0.46) / (0.72 * H)) ** 2
    arr[..., :3] *= (1.0 - 0.42 * np.clip(d - 0.35, 0, 1))[..., None]
    # Fine dither noise kills gradient banding on real panels
    bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6],
                      [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float64)
    dither = np.tile(bayer, (H // 4 + 1, W // 4 + 1))[:H, :W]
    arr[..., :3] += ((dither / 15.0) - 0.5)[:, :, None] * 3.2
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")
    # Sparse elegant stars, fading out toward the dawn horizon.
    # Few, small, varied warmth; a handful get a soft cross glint.
    stars = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stars)
    r = random.Random(7101)
    for _ in range(150):
        sx = r.uniform(0, W)
        sy = H * (r.random() ** 1.7) * 0.66          # denser up high
        fade = max(0.0, 1.0 - sy / (H * 0.68))
        warm = r.random() < 0.22
        col = (255, 226, 196) if warm else (214, 228, 255)
        rad = r.choice([0.7, 0.9, 0.9, 1.2, 1.6])
        a = int(r.uniform(38, 150) * fade)
        sd.ellipse([sx - rad, sy - rad, sx + rad, sy + rad], fill=(*col, a))
        if rad >= 1.6 and fade > 0.72:               # rare glint
            gl = rad * 4.2
            sd.line([sx - gl, sy, sx + gl, sy], fill=(*col, int(a * 0.32)), width=1)
            sd.line([sx, sy - gl, sx, sy + gl], fill=(*col, int(a * 0.32)), width=1)
    img.alpha_composite(stars.filter(ImageFilter.GaussianBlur(0.7)))
    return img


def smooth_ridge_line(W, base, amp, seed, peaks):
    """Organic ridgeline: sum of sines + smoothed noise, no polygon look."""
    rng = np.random.default_rng(seed)
    x = np.linspace(0, 1, W)
    line = np.full(W, float(base))
    for freq, phase, weight in peaks:
        line -= amp * weight * np.maximum(0, np.sin(2 * math.pi * freq * x + phase)) ** 2.6
    noise = rng.normal(0, 1, W)
    kernel = np.exp(-0.5 * (np.arange(-40, 41) / 13.0) ** 2)
    kernel /= kernel.sum()
    line += np.convolve(noise, kernel, mode="same") * amp * 0.52
    return line


def make_ridge_layer(W, H, line, top, bottom, mist_alpha, rim=None):
    """Fill below a ridgeline with gradient; mist band above it."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pts = [(i, float(line[i])) for i in range(0, W, 4)] + [(W, H), (0, H)]
    img.alpha_composite(gradient_polygon((W, H), pts, top, bottom))
    if rim:  # dawn rim light tracing the crest
        crest = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cd = ImageDraw.Draw(crest)
        cd.line([(i, float(line[i])) for i in range(0, W, 3)],
                fill=rim, width=3)
        img.alpha_composite(crest.filter(ImageFilter.GaussianBlur(2.2)))
    # Mist: soft horizontal haze hugging the crest, denser in valleys
    mist = np.zeros((H, W, 4), dtype=np.uint8)
    yy = np.arange(H)[:, None]
    dist = yy - line[None, :]
    band = np.exp(-((dist + 18) / 46.0) ** 2) * mist_alpha
    mist[..., 0], mist[..., 1], mist[..., 2] = 196, 205, 238
    mist[..., 3] = band.astype(np.uint8)
    img.alpha_composite(Image.fromarray(mist, "RGBA")
                        .filter(ImageFilter.GaussianBlur(6)))
    return img


def make_ridges():
    W, H = 1280, 520
    far_line = smooth_ridge_line(W, 352, 128, 41,
                                 [(2.2, 0.4, 0.75), (4.7, 2.1, 0.4), (9.0, 5.0, 0.16)])
    far = make_ridge_layer(W, H, far_line,
                           (44, 56, 112, 96), (20, 28, 72, 146),
                           mist_alpha=17, rim=(255, 190, 140, 22))
    near_line = smooth_ridge_line(W, 438, 104, 97,
                                  [(1.7, 2.6, 0.8), (3.9, 0.9, 0.45), (8.2, 3.4, 0.15)])
    near = make_ridge_layer(W, H, near_line,
                            (22, 30, 72, 228), (4, 6, 24, 250),
                            mist_alpha=16, rim=(255, 168, 110, 52))
    return far, near


def make_mark():
    # Supersample 3x; canvas 768. Hero peaks integrated into the
    # dawn scene: multi-facet faces, warm snow, rim light, base mist.
    S = 3
    W = H = 768  # design canvas; output downscaled below
    size = (W * S, H * S)
    img = Image.new("RGBA", size, (0, 0, 0, 0))

    def P(points):
        return [(x * S, y * S) for x, y in points]

    # --- Right peak (behind, dawn side): lavender faces, warm snow
    img.alpha_composite(gradient_polygon(size, P([(368, 580), (548, 252), (716, 580)]),
                                         (226, 222, 246, 255), (116, 124, 196, 255)))
    img.alpha_composite(gradient_polygon(size, P([(548, 252), (716, 580), (586, 580)]),
                                         (246, 206, 196, 255), (150, 118, 168, 255)))
    img.alpha_composite(gradient_polygon(size, P([(548, 252), (612, 420), (586, 580), (520, 430)]),
                                         (238, 196, 188, 255), (168, 130, 176, 255)))
    # --- Main peak: deep blue shadow face, icy centre, dawn right face
    img.alpha_composite(gradient_polygon(size, P([(56, 580), (322, 128), (560, 580)]),
                                         (72, 112, 238, 255), (20, 42, 132, 255)))
    img.alpha_composite(gradient_polygon(size, P([(322, 128), (560, 580), (392, 580)]),
                                         (232, 240, 255, 255), (128, 158, 222, 255)))
    img.alpha_composite(gradient_polygon(size, P([(322, 128), (436, 356), (392, 580), (330, 372)]),
                                         (206, 222, 252, 255), (104, 134, 204, 255)))
    # Shadow sub-facets on the blue face (rock structure, not flat)
    img.alpha_composite(gradient_polygon(size, P([(322, 128), (330, 372), (252, 580), (196, 392)]),
                                         (58, 92, 210, 255), (16, 34, 112, 255)))
    img.alpha_composite(gradient_polygon(size, P([(196, 392), (252, 580), (140, 580)]),
                                         (44, 76, 186, 255), (14, 30, 100, 255)))
    # Warm light spill low on the dawn faces
    spill = radial(768, (255, 150, 84, 92), power=2.6, cx=0.78, cy=0.62)
    spill = spill.resize(size, Image.BILINEAR)
    spill.putalpha(Image.composite(spill.split()[3], Image.new("L", size, 0),
                                   img.split()[3]))
    img.alpha_composite(spill)

    # --- Snow caps: jagged, dawn-pink on the lit side
    d = ImageDraw.Draw(img)
    d.polygon(P([(322, 128), (356, 196), (338, 184), (330, 214), (314, 188),
                 (300, 208), (284, 182)]), fill=(255, 252, 250, 255))
    d.polygon(P([(322, 128), (356, 196), (338, 184), (330, 214)]),
              fill=(255, 216, 196, 255))
    d.polygon(P([(548, 252), (578, 306), (560, 296), (550, 318), (538, 298),
                 (524, 312), (514, 292)]), fill=(255, 240, 232, 255))
    d.polygon(P([(548, 252), (578, 306), (560, 296), (550, 318)]),
              fill=(255, 204, 178, 255))

    # --- Rim light along the dawn edges
    rim = Image.new("RGBA", size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(rim)
    rd.line(P([(322, 128), (560, 580)]), fill=(255, 196, 150, 170), width=3 * S)
    rd.line(P([(548, 252), (716, 580)]), fill=(255, 186, 140, 150), width=3 * S)
    rd.line(P([(322, 128), (56, 580)]), fill=(168, 196, 255, 90), width=2 * S)
    img.alpha_composite(rim.filter(ImageFilter.GaussianBlur(2.4 * S)))

    # --- Rock texture: fine noise clipped to the silhouette
    rng = np.random.default_rng(31337)
    tex = np.zeros((size[1], size[0], 4), dtype=np.uint8)
    n = rng.normal(0, 13, (size[1] // 3, size[0] // 3))
    n = np.kron(n, np.ones((3, 3)))
    tex[..., 0] = tex[..., 1] = tex[..., 2] = np.clip(128 + n, 0, 255)
    tex[..., 3] = 17
    tex_img = Image.fromarray(tex, "RGBA")
    tex_img.putalpha(Image.composite(tex_img.split()[3],
                                     Image.new("L", size, 0), img.split()[3]))
    img.alpha_composite(tex_img)

    # --- Base mist so the mark sits IN the scene, not on it
    mist = radial(768, (205, 214, 244, 52), power=2.2, cx=0.5, cy=0.5, squash=0.20)
    mist = mist.resize(size, Image.BILINEAR)
    mist = mist.transform(size, Image.AFFINE, (1, 0, 0, 0, 1, -int(0.30 * size[1])),
                          resample=Image.BILINEAR)
    img.alpha_composite(mist.filter(ImageFilter.GaussianBlur(6 * S)))
    return img.resize((640, 640), Image.LANCZOS)


def make_sun():
    # Glowing orb: white-gold core, orange limb, layered halo,
    # faint horizontal dawn streak. Canvas 384, disc r=52.
    size = 384
    img = radial(size, (255, 132, 44, 110), power=2.7)
    img.alpha_composite(radial(size, (255, 176, 92, 120), power=4.2))
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    c = size / 2.0
    d = np.hypot(x - c, y - c)
    r = 44.0
    t = np.clip(d / r, 0, 1)
    core = np.array([255, 246, 224], dtype=np.float64)
    mid = np.array([255, 196, 102], dtype=np.float64)
    limb = np.array([255, 122, 32], dtype=np.float64)
    col = np.where((t < 0.55)[..., None],
                   core + (mid - core) * (t / 0.55)[..., None],
                   mid + (limb - mid) * ((t - 0.55) / 0.45)[..., None])
    # Light falls from upper-left: brighten that quadrant of the disc
    col *= (1.0 + 0.10 * np.clip(((c - x) + (c - y)) / (2 * r), -1, 1))[..., None]
    alpha = np.clip((r + 2.5 - d) / 5.0, 0, 1) * 255
    disc = np.dstack([np.clip(col, 0, 255), alpha]).astype(np.uint8)
    img.alpha_composite(Image.fromarray(disc, "RGBA"))
    # Faint horizontal streak (dawn lens glow), very subtle
    streak = np.zeros((size, size, 4), dtype=np.uint8)
    sy = np.exp(-((y - c) / 5.0) ** 2) * np.exp(-((x - c) / (size * 0.34)) ** 2)
    streak[..., 0], streak[..., 1], streak[..., 2] = 255, 178, 104
    streak[..., 3] = (sy * 24).astype(np.uint8)
    img.alpha_composite(Image.fromarray(streak, "RGBA")
                        .filter(ImageFilter.GaussianBlur(2)))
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
    # Light-weight wordmark, hairline-flanked micro subtitle,
    # one small orange diamond as the only accent.
    S = 2
    W, H = 960 * S, 216 * S
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    tracked_text(d, W / 2, 6 * S, "BISHAL OS",
                 font("NotoSans-Light.ttf", 72 * S), 26 * S,
                 (242, 246, 255, 255))
    # Orange diamond accent under the wordmark
    cx, cy, r = W / 2, 118 * S, 7 * S
    d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)],
              fill=(255, 140, 20, 255))
    # Subtitle with hairlines either side
    sub_w = tracked_text(d, W / 2, 142 * S, "SAGARMATHA",
                         font("NotoSans-Light.ttf", 29 * S), 17 * S,
                         (172, 190, 228, 255))
    ly = 142 * S + 17 * S
    gap = 34 * S
    for x0, x1 in [(W / 2 - sub_w / 2 - gap - 92 * S, W / 2 - sub_w / 2 - gap),
                   (W / 2 + sub_w / 2 + gap, W / 2 + sub_w / 2 + gap + 92 * S)]:
        d.line([x0, ly, x1, ly], fill=(150, 170, 220, 130), width=2 * S)
    return img.resize((960, 216), Image.LANCZOS)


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
    make_sky().save(THEME / "sky.png", optimize=True)
    far, near = make_ridges()
    far.save(THEME / "ridge-far.png", optimize=True)
    near.save(THEME / "ridge.png", optimize=True)
    make_mark().save(THEME / "mark.png", optimize=True)
    make_sun().save(THEME / "sun.png", optimize=True)
    # Dawn light behind the mark: warm heart inside violet-blue air
    glow = radial(512, (86, 96, 230, 96), power=2.7)
    glow.alpha_composite(radial(512, (255, 148, 66, 58), power=3.4, cx=0.60, cy=0.44))
    glow.save(THEME / "glow.png", optimize=True)
    make_wordmark().save(THEME / "wordmark.png", optimize=True)

    def paint_track(img):
        ImageDraw.Draw(img).rectangle([0, 0, img.width, img.height],
                                      fill=(255, 255, 255, 34))
    rounded_bar(720, 10, paint_track).save(THEME / "bar-track.png", optimize=True)

    def paint_fill(img):
        # Dawn gradient: first light blue -> violet -> sunrise orange
        stops = [(0.0, (86, 140, 255)), (0.45, (140, 116, 248)),
                 (0.78, (238, 116, 130)), (1.0, (255, 150, 44))]
        px = img.load()
        for x in range(img.width):
            t = x / max(1, img.width - 1)
            for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
                if t0 <= t <= t1:
                    col = lerp(c0, c1, (t - t0) / (t1 - t0))
                    break
            for y in range(img.height):
                hi = 30 if y < img.height // 3 else 0
                px[x, y] = tuple(min(255, int(col[i]) + hi) for i in range(3)) + (255,)
    rounded_bar(720, 10, paint_fill).save(THEME / "bar-fill.png", optimize=True)

    radial(72, (255, 196, 110, 255), power=2.1).save(THEME / "dot.png", optimize=True)

    total = 0
    for name in ("sky.png", "ridge-far.png", "ridge.png", "mark.png", "sun.png",
                 "glow.png", "wordmark.png", "bar-track.png", "bar-fill.png",
                 "dot.png"):
        p = THEME / name
        im = Image.open(p)
        total += p.stat().st_size
        print(name, im.size, im.mode, p.stat().st_size, "bytes")
    print("TOTAL embedded assets:", total, "bytes")


if __name__ == "__main__":
    main()
