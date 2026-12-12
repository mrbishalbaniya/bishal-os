from PIL import Image, ImageDraw, ImageFont
import math
W, H = 1920, 1080
img = Image.new("RGB", (W, H))
px = img.load()
# dark blue-violet vertical gradient with subtle radial glow
for y in range(H):
    t = y / H
    r = int(10 + 18*t)
    g = int(14 + 22*t)
    b = int(34 + 44*t)
    for x in range(0, W, 4):
        # radial glow centered upper-middle
        dx = (x - W*0.62) / W; dy = (y - H*0.42) / H
        d = math.sqrt(dx*dx + dy*dy)
        glow = max(0.0, 1.0 - d*1.6)
        rr = min(255, r + int(46*glow)); gg = min(255, g + int(38*glow)); bb = min(255, b + int(88*glow))
        for k in range(4):
            if x+k < W: px[x+k, y] = (rr, gg, bb)
d = ImageDraw.Draw(img, "RGBA")
# mountain silhouette (Sagarmatha / Everest hint)
import random
random.seed(7)
base = H
pts = [(0, H)]
x = 0
while x < W:
    pts.append((x, H - random.randint(180, 520)))
    x += random.randint(120, 260)
pts.append((W, H))
d.polygon(pts, fill=(8, 12, 28, 255))
# snow caps
for (x0, y0) in [(p[0], p[1]) for p in pts[1:-1]]:
    d.polygon([(x0-70, y0+90), (x0, y0), (x0+70, y0+90)], fill=(225, 232, 245, 255))
try:
    f_big = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 150)
    f_small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 46)
    f_tiny = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 30)
except Exception:
    f_big = f_small = f_tiny = ImageFont.load_default()
# Title block on the right: XFCE desktop icons sit on the left.
d.text((1800, 120), "Bishal OS", font=f_big, fill=(245, 247, 255, 255), anchor="ra")
d.text((1800, 300), "Sagarmatha  •  1.0", font=f_small, fill=(150, 190, 255, 255), anchor="ra")
d.text((1800, 380), "Debian 12  •  XFCE  •  Built for VirtualBox", font=f_tiny, fill=(170, 180, 205, 255), anchor="ra")
d.rectangle([1500, 470, 1800, 478], fill=(90, 140, 255, 255))
import os
import sys

out = sys.argv[1] if len(sys.argv) > 1 else "bishal-os.jpg"
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
img.save(out, quality=92)
print(f"wallpaper written to {out}")
