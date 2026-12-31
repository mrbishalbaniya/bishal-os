"""Bishal OS premium wallpaper: dark Himalaya glass, prayer-flag accent.
Layered translucent ridges, aurora glow, stars, glass peak facets.
No giant text (modern desktop); small wordmark bottom-right only."""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import math, os, random, sys
W,H=1920,1080
img=Image.new("RGB",(W,H)); px=img.load()
for y in range(H):
    t=y/H
    for x in range(0,W,2):
        # deep navy -> violet -> teal horizon
        r=int(6+14*t+10*math.sin(t*3.14)); g=int(10+20*t); b=int(28+52*t)
        dx=(x-W*0.68)/W; dy=(y-H*0.34)/H; d=math.sqrt(dx*dx+dy*dy)
        glow=max(0.0,1-d*1.5)**2
        r=min(255,r+int(38*glow)); g=min(255,g+int(52*glow)); b=min(255,b+int(96*glow))
        # warm dawn kiss left horizon
        dx2=(x-W*0.12)/W; dy2=(y-H*0.72)/H; d2=math.sqrt(dx2*dx2+dy2*dy2)
        warm=max(0.0,1-d2*2.2)**2
        r=min(255,r+int(72*warm)); g=min(255,g+int(30*warm))
        for k in range(2):
            if x+k<W: px[x+k,y]=(r,g,b)
img=img.filter(ImageFilter.GaussianBlur(2))
d=ImageDraw.Draw(img,"RGBA"); random.seed(11)
for _ in range(420):
    x,y=random.uniform(0,W),random.uniform(0,H*0.62); s=random.uniform(0.6,2.2); a=random.randint(40,200)
    d.ellipse([x-s,y-s,x+s,y+s],fill=(220,232,255,a))
# aurora ribbons
for i,(col,off) in enumerate([((64,224,208,42),0),((96,140,255,36),70),((180,120,255,26),140)]):
    pts=[]
    for x in range(0,W+40,40):
        y=150+off+90*math.sin(x/W*4.2+i*1.3)+40*math.sin(x/W*9+i)
        pts.append((x,y))
    d.line(pts,fill=col,width=54-i*10)
img=img.filter(ImageFilter.GaussianBlur(18)); d=ImageDraw.Draw(img,"RGBA")
# moon
d.ellipse([1560,96,1652,188],fill=(238,244,255,235))
d.ellipse([1592,84,1676,176],fill=(18,24,58,255))
def ridge(base,amp,seed,fill,snow=True):
    random.seed(seed); pts=[(0,H)]; peaks=[]; x=-40
    while x<W+40:
        y=base-random.uniform(amp*0.35,amp); pts.append((x,y)); peaks.append((x,y))
        x+=random.randint(130,280); pts.append((x,base-random.uniform(0,amp*0.25)))
    pts.append((W,H)); d.polygon(pts,fill=fill)
    if snow:
        for x,y in peaks:
            if y<base-amp*0.55:
                d.polygon([(x-88,y+64),(x,y),(x+88,y+64),(x+30,y+44),(x,y+66),(x-32,y+42)],fill=(232,240,252,200))
                d.polygon([(x,y),(x+88,y+64),(x+30,y+44),(x,y+66)],fill=(168,196,235,150))
ridge(900,430,3,(26,38,84,150))
ridge(980,520,5,(16,26,64,185))
ridge(1060,610,7,(8,14,38,235))
# glass facet highlights on front ridge
random.seed(9)
for _ in range(26):
    x=random.uniform(0,W); y=random.uniform(620,1020); w=random.uniform(60,220)
    d.polygon([(x,y),(x+w,y-24),(x+w*0.6,y+44)],fill=(120,180,255,18))
# prayer flags string bottom-left, subtle Nepali accent
cols=[(52,110,246),(245,247,255),(220,60,60),(52,180,90),(245,190,40)]
p0,p1=(70,880),(620,790)
for i in range(18):
    t=i/17; x=p0[0]+(p1[0]-p0[0])*t; y=p0[1]+(p1[1]-p0[1])*t+46*math.sin(t*3.14)
    c=cols[i%5]; d.polygon([(x,y),(x+24,y+3),(x+22,y+32),(x+2,y+29)],fill=c+(205,))
d.line([(p0[0],p0[1]-4),(345,858),(p1[0],p1[1]-4)],fill=(220,228,245,120),width=2)
try:
    f=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",34)
    fs=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",21)
except Exception:
    f=fs=ImageFont.load_default()
d.text((1830,980),"Bishal OS",font=f,fill=(240,245,255,225),anchor="ra")
d.text((1830,1022),"Sagarmatha 1.0",font=fs,fill=(160,190,235,205),anchor="ra")
out=sys.argv[1] if len(sys.argv)>1 else "bishal-os.jpg"
os.makedirs(os.path.dirname(os.path.abspath(out)),exist_ok=True)
img.save(out,quality=93); print(f"wallpaper written to {out}")
