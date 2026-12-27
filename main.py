# Variant a - penguin lighthouse night shift (pure stdlib)
"""Penguin lighthouse night-shift picture. Pure Python stdlib PNG writer."""
import math, os, random, struct, zlib

W = H = 1024
INK = (16, 24, 48)

def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

class Canvas:
    def __init__(self):
        self.buf = bytearray(W * H * 3)
    def px(self, x, y, c, a=1.0):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            if a >= 1.0:
                self.buf[i:i+3] = bytes(c)
            else:
                for k in range(3):
                    self.buf[i+k] = int(self.buf[i+k] * (1-a) + c[k] * a)
    def hline(self, x0, x1, y, c, a=1.0):
        x0 = max(0, int(x0)); x1 = min(W-1, int(x1)); y = int(y)
        if x1 < x0 or not (0 <= y < H):
            return
        if a >= 1.0:
            i = (y * W + x0) * 3
            self.buf[i:i+(x1-x0+1)*3] = bytes(c) * (x1-x0+1)
        else:
            for x in range(x0, x1+1):
                self.px(x, y, c, a)
    def vgrad(self, y0, y1, top, bot):
        for y in range(y0, y1+1):
            self.hline(0, W-1, y, lerp(top, bot, (y-y0)/max(1, y1-y0)))
    def rect(self, x0, y0, x1, y1, c, a=1.0):
        for y in range(int(y0), int(y1)+1):
            self.hline(x0, x1, y, c, a)
    def rrect(self, x0, y0, x1, y1, r, c, a=1.0):
        self.rect(x0+r, y0, x1-r, y1, c, a)
        self.rect(x0, y0+r, x1, y1-r, c, a)
        for cx, cy in ((x0+r, y0+r), (x1-r, y0+r), (x0+r, y1-r), (x1-r, y1-r)):
            self.ellipse(cx, cy, r, r, c, a)
    def ellipse(self, cx, cy, rx, ry, c, a=1.0):
        for y in range(int(cy-ry), int(cy+ry)+1):
            t = (y-cy)/ry
            if abs(t) > 1: continue
            dx = rx * math.sqrt(1-t*t)
            self.hline(cx-dx, cx+dx, y, c, a)
    def rellipse(self, cx, cy, rx, ry, ang, c, a=1.0):
        """Rotated ellipse, degrees, with 1px soft edge."""
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        R = int(max(rx, ry)) + 2
        for y in range(int(cy-R), int(cy+R)+1):
            for x in range(int(cx-R), int(cx+R)+1):
                dx, dy = x-cx, y-cy
                u = (dx*ca + dy*sa)/rx; v = (-dx*sa + dy*ca)/ry
                d = u*u + v*v
                if d <= 1.0:
                    self.px(x, y, c, a)
                elif d <= 1.12:
                    self.px(x, y, c, a*0.45)
    def poly(self, pts, c, a=1.0):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys))+1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]; x1, y1 = pts[(i+1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y-y0)*(x1-x0)/(y1-y0))
            xs.sort()
            for i in range(0, len(xs)-1, 2):
                self.hline(xs[i], xs[i+1], y, c, a)
    def capsule(self, x0, y0, x1, y1, r, c, a=1.0):
        vx, vy = x1-x0, y1-y0
        L2 = vx*vx + vy*vy or 1
        for y in range(int(min(y0, y1)-r-1), int(max(y0, y1)+r+2)):
            for x in range(int(min(x0, x1)-r-1), int(max(x0, x1)+r+2)):
                t = max(0.0, min(1.0, ((x-x0)*vx + (y-y0)*vy)/L2))
                dx, dy = x-(x0+t*vx), y-(y0+t*vy)
                d = math.hypot(dx, dy)
                if d <= r:
                    self.px(x, y, c, a)
                elif d <= r+1.2:
                    self.px(x, y, c, a*0.45)
    def line(self, pts, r, c, a=1.0, close=False):
        seq = list(pts) + ([pts[0]] if close else [])
        for i in range(len(seq)-1):
            self.capsule(seq[i][0], seq[i][1], seq[i+1][0], seq[i+1][1], r, c, a)
    def ring(self, cx, cy, rx, ry, wdt, c, a=1.0, a0=0, a1=360):
        pts = []
        steps = max(24, int(abs(a1-a0)/4))
        for i in range(steps+1):
            t = math.radians(a0 + (a1-a0)*i/steps)
            pts.append((cx+rx*math.cos(t), cy+ry*math.sin(t)))
        self.line(pts, wdt/2, c, a)
    def bez(self, p0, p1, p2, p3, n=28):
        out = []
        for i in range(n+1):
            t = i/n; u = 1-t
            out.append((u**3*p0[0]+3*u*u*t*p1[0]+3*u*t*t*p2[0]+t**3*p3[0],
                        u**3*p0[1]+3*u*u*t*p1[1]+3*u*t*t*p2[1]+t**3*p3[1]))
        return out
    def save(self, path):
        raw = bytearray()
        for y in range(H):
            raw.append(0)
            raw += self.buf[y*W*3:(y+1)*W*3]
        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data +
                    struct.pack(">I", zlib.crc32(tag+data) & 0xffffffff))
        png = (b"\x89PNG\r\n\x1a\n" +
               chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
               chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
               chunk(b"IEND", b""))
        with open(path, "wb") as f:
            f.write(png)

# ---------- shared storybook helpers ----------
def stars(cv, seed, ymax=640, n=150):
    rng = random.Random(seed)
    for _ in range(n):
        x, y = rng.uniform(8, 1016), rng.uniform(8, ymax)
        r = rng.choice((1.6, 1.6, 2.4, 3.2))
        cv.ellipse(x, y, r, r, (255, 244, 200), rng.uniform(0.35, 0.95))
    for _ in range(14):  # sparkle stars
        x, y = rng.uniform(30, 994), rng.uniform(25, ymax-60)
        s = rng.uniform(7, 13)
        cv.poly([(x, y-s), (x+s*0.22, y-s*0.22), (x+s, y), (x+s*0.22, y+s*0.22),
                 (x, y+s), (x-s*0.22, y+s*0.22), (x-s, y), (x-s*0.22, y-s*0.22)],
                (255, 240, 190), 0.9)

def moon(cv, cx, cy, r, sky):
    pts = []
    for i in range(41):  # outer arc, top -> left -> bottom
        t = math.radians(-62 - 236*i/40)
        pts.append((cx + r*math.cos(t), cy + r*math.sin(t)))
    for i in range(41):  # inner arc back up
        t = math.radians(62 + 236*i/40)
        pts.append((cx + r*0.42 + r*0.88*math.cos(t), cy + r*0.88*math.sin(t)))
    cv.poly(pts, (255, 240, 196))
    cv.ring(cx-r*0.48, cy+r*0.02, r*0.20, r*0.14, 4, (190, 150, 90), 1, 15, 165)

def sea(cv, y0, top, bot, seed=7, foam=(170, 220, 235)):
    cv.vgrad(y0, H-1, top, bot)
    rng = random.Random(seed)
    for row in range(7):
        y = y0 + 26 + row*38
        if y > 1000: break
        for _ in range(9):
            x = rng.uniform(0, 980); ln = rng.uniform(34, 96)
            pts = [(x+ln*i/40, y + 5*math.sin(i/40*math.pi)) for i in range(41)]
            cv.line(pts, 3.2, foam, 0.20 + 0.05*row)

def glow(cv, cx, cy, r, c=(255, 205, 105)):
    for i in range(24, 0, -1):
        cv.ellipse(cx, cy, r*i/24, r*i/24*0.92, c, 0.021)

def beam(cv, x, y, tx, ty, spread, c=(255, 214, 120)):
    dx, dy = tx-x, ty-y
    L = math.hypot(dx, dy); nx, ny = -dy/L, dx/L
    for i, (f, a) in enumerate(((1.0, 0.10), (0.72, 0.12), (0.45, 0.14))):
        s = spread*f
        cv.poly([(x, y), (tx+nx*s, ty+ny*s), (tx-nx*s, ty-ny*s)], c, a)

def zzz(cv, x, y, s, c=(200, 225, 255)):
    for i in range(3):
        k = s*(0.62 + 0.34*i); ox, oy = x + i*s*0.95, y - i*s*0.85
        cv.line([(ox, oy), (ox+k, oy), (ox, oy+k), (ox+k, oy+k)], max(3, k*0.13), c, 0.92)

def lighthouse(cv, cx, base_y, lamp_y, wb, stripe_a, stripe_b, roof):
    """Tiny lighthouse; returns lamp centre. Tower from lamp_y+58 to base_y."""
    top_y = lamp_y + 62
    wt = wb*0.62
    stripes = 5
    for i in range(stripes):
        y0 = top_y + (base_y-top_y)*i/stripes
        y1 = top_y + (base_y-top_y)*(i+1)/stripes
        w0 = wt + (wb-wt)*i/stripes; w1 = wt + (wb-wt)*(i+1)/stripes
        cv.poly([(cx-w0/2, y0), (cx+w0/2, y0), (cx+w1/2, y1), (cx-w1/2, y1)],
                stripe_a if i % 2 == 0 else stripe_b)
    cv.line([(cx-wt/2, top_y), (cx-wb/2, base_y)], 5, INK)
    cv.line([(cx+wt/2, top_y), (cx+wb/2, base_y)], 5, INK)
    # door + warm window
    dw = wb*0.30
    cv.rrect(cx-dw/2, base_y-92, cx+dw/2, base_y, dw/2, (70, 44, 66))
    cv.ellipse(cx, base_y-92, dw/2, dw/2, (70, 44, 66))
    cv.ellipse(cx+dw*0.28, base_y-46, 5, 5, (255, 205, 105))
    wy = top_y + (base_y-top_y)*0.34
    cv.ellipse(cx, wy, wb*0.15, wb*0.17, INK)
    cv.ellipse(cx, wy, wb*0.11, wb*0.13, (255, 214, 120))
    cv.capsule(cx, wy-wb*0.13, cx, wy+wb*0.13, 3, INK)
    # gallery platform + railing
    gw = wt*1.55
    cv.rrect(cx-gw/2, lamp_y+44, cx+gw/2, lamp_y+64, 8, (52, 58, 92))
    for i in range(9):
        x = cx-gw/2+8 + (gw-16)*i/8
        cv.capsule(x, lamp_y+18, x, lamp_y+46, 3, (52, 58, 92))
    cv.capsule(cx-gw/2, lamp_y+18, cx+gw/2, lamp_y+18, 3.5, (52, 58, 92))
    # lamp room
    lw = wt*1.02
    cv.rrect(cx-lw/2, lamp_y-46, cx+lw/2, lamp_y+46, 10, INK)
    cv.rrect(cx-lw/2+7, lamp_y-39, cx+lw/2-7, lamp_y+39, 8, (255, 222, 130))
    cv.ellipse(cx, lamp_y, lw*0.30, 34, (255, 248, 205))
    cv.ellipse(cx, lamp_y, lw*0.17, 22, (255, 255, 240))
    for fx in (-0.25, 0.25):
        cv.capsule(cx+lw*fx, lamp_y-39, cx+lw*fx, lamp_y+39, 3.5, INK)
    # roof cone + finial
    cv.poly([(cx-lw*0.72, lamp_y-42), (cx+lw*0.72, lamp_y-42), (cx, lamp_y-118)], roof)
    cv.line([(cx-lw*0.72, lamp_y-42), (cx, lamp_y-118), (cx+lw*0.72, lamp_y-42)], 5, INK)
    cv.capsule(cx, lamp_y-118, cx, lamp_y-134, 4, INK)
    cv.ellipse(cx, lamp_y-142, 10, 10, (255, 205, 105))
    cv.ellipse(cx, lamp_y-142, 10, 10, INK, 0.0)
    return (cx, lamp_y)

def flipper(cv, x0, y0, x1, y1, wdt, c=(30, 38, 66)):
    mx, my = (x0+x1)/2, (y0+y1)/2
    ang = math.degrees(math.atan2(y1-y0, x1-x0))
    L = math.hypot(x1-x0, y1-y0)
    cv.rellipse(mx, my, L/2, wdt/2, ang, c)
    cv.ellipse(x1, y1, wdt*0.34, wdt*0.34, c)

def penguin_body(cv, cx, cy, s, belly=(255, 250, 238), feet=True):
    """Body centred cx,cy; s=1 -> ~190 wide, 300 tall incl. head. Returns face centre."""
    # feet
    for fx in ((-52, 52) if feet else ()):
        cv.rellipse(cx+fx*s, cy+148*s, 46*s, 17*s, -8 if fx < 0 else 8, (245, 150, 55))
        cv.rellipse(cx+fx*s, cy+148*s, 46*s, 17*s, -8 if fx < 0 else 8, INK, 0.0)
    cv.ellipse(cx, cy, 98*s, 142*s, INK)                    # outline
    cv.ellipse(cx, cy, 92*s, 136*s, (34, 44, 76))           # body
    cv.ellipse(cx, cy+52*s, 63*s, 84*s, belly)             # belly
    cv.ellipse(cx, cy-78*s, 66*s, 58*s, belly)             # face patch
    return (cx, cy-78*s)

def penguin_face(cv, cx, cy, s, look=0, sleepy=0.55, beak_open=False):
    """cx,cy = face centre. look: -1..1 pupil shift. sleepy: lid droop 0..1."""
    for ex in (-30, 30):
        cv.ellipse(cx+ex*s, cy-8*s, 15*s, 17*s, (255, 255, 255))
        cv.ellipse(cx+ex*s+look*6*s, cy-4*s, 7.5*s, 9*s, INK)
        cv.ellipse(cx+ex*s+look*6*s+3*s, cy-8*s, 2.6*s, 2.6*s, (255, 255, 255))
        # droopy lid
        lid_y = cy-21*s + sleepy*19*s
        cv.poly([(cx+ex*s-14*s, cy-24*s), (cx+ex*s+14*s, cy-24*s),
                 (cx+ex*s+14*s, lid_y), (cx+ex*s-14*s, lid_y)], (255, 250, 238))
        cv.capsule(cx+ex*s-13*s, lid_y, cx+ex*s+13*s, lid_y, 2.6*s, INK)
    for chx in (-48, 48):  # cheeks
        cv.ellipse(cx+chx*s, cy+16*s, 13*s, 8*s, (255, 150, 140), 0.55)
    # beak
    if beak_open:
        cv.poly([(cx-17*s, cy+8*s), (cx+17*s, cy+8*s), (cx, cy+30*s)], (245, 150, 55))
        cv.ellipse(cx, cy+20*s, 9*s, 6*s, (160, 70, 60))
    else:
        cv.poly([(cx-18*s, cy+6*s), (cx+18*s, cy+6*s), (cx, cy+27*s)], (245, 150, 55))
        cv.capsule(cx-18*s, cy+6*s, cx+18*s, cy+6*s, 2.5*s, (200, 105, 40))

def nightcap(cv, cx, cy, s, c, flop=1):
    """cy = top of head. Floppy cap, pompom clear of the face."""
    f = flop
    raw = (cv.bez((-58, 14), (-44, -50), (28, -64), (56, -8)) +
           cv.bez((56, -8), (104, -2), (122, 26), (112, 56)) +
           cv.bez((112, 56), (84, 34), (64, 26), (56, 20)) +
           [(-58, 14)])
    pts = [(cx + f*x*s, cy + y*s) for x, y in raw]
    cv.poly(pts, c)
    cv.line(pts, 4*s, INK, 1, close=True)
    cv.rrect(cx-62*s, cy-4*s, cx+62*s, cy+20*s, 11*s, (255, 250, 238))
    cv.ellipse(cx+f*112*s, cy+64*s, 17*s, 17*s, (255, 250, 238))
    cv.ring(cx+f*112*s, cy+64*s, 17*s, 17*s, 4*s, INK, 0.25)

def scarf(cv, cx, cy, s, c, tail=1):
    cv.rrect(cx-58*s, cy-14*s, cx+58*s, cy+16*s, 14*s, c)
    pts = (cv.bez((cx+30*s*tail, cy+8*s), (cx+96*s*tail, cy+6*s), (cx+104*s*tail, cy+48*s), (cx+84*s*tail, cy+88*s)) +
           cv.bez((cx+84*s*tail, cy+88*s), (cx+56*s*tail, cy+72*s), (cx+40*s*tail, cy+48*s), (cx+34*s*tail, cy+30*s)))
    cv.poly(pts, c)
    cv.line(pts, 3.5*s, INK, 0.55, close=True)
    for i in range(4):  # fringe
        x = cx + (62+8*i)*s*tail
        cv.capsule(x, cy+82*s, x+4*s*tail, cy+100*s, 3*s, c)

def mug(cv, cx, cy, s, c=(220, 80, 80)):
    cv.rrect(cx-30*s, cy-26*s, cx+30*s, cy+30*s, 9*s, c)
    cv.ring(cx+38*s, cy+2*s, 16*s, 19*s, 9*s, c, 1, -80, 80)
    cv.ellipse(cx, cy-26*s, 30*s, 9*s, (120, 72, 44))       # cocoa
    cv.ellipse(cx-8*s, cy-28*s, 11*s, 6*s, (255, 250, 238)) # marshmallow
    for dx in (-14, 10):  # steam
        pts = [(cx+dx*s + 9*s*math.sin(i/6*math.pi*1.4), cy-44*s - i*11*s) for i in range(7)]
        cv.line(pts, 3.4*s, (255, 255, 255), 0.75)

def boat(cv, cx, cy, s, hull, sail_c, cap_c, flip=1):
    """Sleepy little boat, waterline at cy."""
    cv.ellipse(cx, cy+34*s, 95*s, 13*s, (255, 220, 150), 0.14)  # reflection glow
    # mast + sail (sail droops like a blanket)
    cv.capsule(cx, cy-118*s, cx, cy+6*s, 5*s, (96, 64, 48))
    pts = (cv.bez((cx+4*s*flip, cy-112*s), (cx+78*s*flip, cy-84*s), (cx+82*s*flip, cy-30*s), (cx+58*s*flip, cy-6*s)) +
           [(cx+4*s*flip, cy-6*s)])
    cv.poly(pts, sail_c)
    cv.line(pts, 4*s, INK, 0.8, close=True)
    # sleepy eye on sail
    cv.ring(cx+38*s*flip, cy-58*s, 13*s, 9*s, 4.5*s, INK, 1, 15, 165)
    cv.ellipse(cx+52*s*flip, cy-38*s, 9*s, 6*s, (255, 150, 140), 0.6)
    # hull
    hull_pts = (cv.bez((cx-92*s, cy-8*s), (cx-80*s, cy+34*s), (cx-40*s, cy+46*s), (cx, cy+46*s)) +
                cv.bez((cx, cy+46*s), (cx+48*s, cy+46*s), (cx+84*s, cy+30*s), (cx+96*s, cy-14*s)) +
                [(cx+78*s, cy-8*s), (cx-74*s, cy-8*s)])
    cv.poly(hull_pts, hull)
    cv.line(hull_pts, 4.5*s, INK, 1, close=True)
    cv.capsule(cx-78*s, cy+8*s, cx+82*s, cy+8*s, 4*s, (255, 250, 238), 0.85)
    # porthole light
    cv.ellipse(cx-34*s*flip, cy+20*s, 10*s, 10*s, INK)
    cv.ellipse(cx-34*s*flip, cy+20*s, 7*s, 7*s, (255, 214, 120))
    # nightcap on mast top
    pts = (cv.bez((cx-20*s, cy-112*s), (cx-6*s, cy-146*s), (cx+26*s, cy-148*s), (cx+34*s, cy-124*s)) +
           cv.bez((cx+34*s, cy-124*s), (cx+52*s, cy-112*s), (cx+50*s, cy-92*s), (cx+40*s, cy-84*s)) +
           cv.bez((cx+40*s, cy-84*s), (cx+18*s, cy-102*s), (cx-6*s, cy-102*s), (cx-20*s, cy-112*s)))
    cv.poly(pts, cap_c)
    cv.rrect(cx-22*s, cy-118*s, cx+24*s, cy-104*s, 7*s, (255, 250, 238))
    cv.ellipse(cx+40*s, cy-80*s, 10*s, 10*s, (255, 250, 238))

def rock(cv, cx, cy, rx, ry, c=(62, 74, 104)):
    pts = []
    rng = random.Random(42)
    for i in range(14):
        t = math.pi * i/13
        pts.append((cx - rx*math.cos(t), cy - ry*math.sin(t)*(0.82+rng.uniform(0, 0.3))))
    cv.ellipse(cx, cy+34, rx*0.97, ry*0.62, c)
    pts += [(cx+rx*0.9, cy+86), (cx-rx*0.9, cy+86)]
    cv.poly(pts, c)
    cv.line(pts[:14], 5, INK)
    # snowy cap
    pts2 = [(cx-rx*0.72, cy-ry*0.52), (cx-rx*0.3, cy-ry*0.92), (cx+rx*0.25, cy-ry*0.95),
            (cx+rx*0.66, cy-ry*0.55), (cx+rx*0.3, cy-ry*0.38), (cx-rx*0.25, cy-ry*0.42)]
    cv.poly(pts2, (238, 246, 252), 0.92)

def finish(cv):
    out = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out, exist_ok=True)
    cv.save(os.path.join(out, "entry.png"))

def draw():
    cv = Canvas()
    cv.vgrad(0, 700, (13, 28, 64), (43, 74, 122))
    stars(cv, 11, 650)
    moon(cv, 876, 136, 54, (18, 36, 74))
    sea(cv, 700, (18, 58, 94), (8, 36, 64), seed=5)
    beam(cv, 445, 360, 800, 790, 125)
    glow(cv, 445, 360, 235)
    for i in range(5):  # lamp glitter path on water
        cv.ellipse(560 + i*68, 742 + i*30, 44 - i*4, 7, (255, 214, 120), 0.16)
    rock(cv, 360, 842, 345, 108)
    boat(cv, 800, 800, 1.08, (28, 128, 138), (255, 246, 224), (220, 80, 80))
    zzz(cv, 852, 618, 27)
    boat(cv, 118, 922, 0.60, (150, 70, 96), (240, 232, 250), (70, 140, 170), flip=-1)
    lighthouse(cv, 445, 805, 360, 168, (232, 92, 84), (255, 246, 224), (28, 96, 110))
    # alarm clock at the penguin's feet: 3 a.m.
    cv.ellipse(372, 790, 37, 37, INK); cv.ellipse(372, 790, 31, 31, (255, 246, 224))
    cv.ellipse(344, 758, 13, 13, (245, 180, 70)); cv.ellipse(400, 758, 13, 13, (245, 180, 70))
    cv.capsule(372, 790, 372, 768, 4, INK); cv.capsule(372, 790, 356, 798, 4, INK)
    cv.capsule(352, 820, 344, 838, 5, INK); cv.capsule(392, 820, 400, 838, 5, INK)
    # penguin, nearly as tall as the tiny lighthouse
    flipper(cv, 300, 565, 398, 438, 52)                 # far arm reaching up
    fx, fy = penguin_body(cv, 225, 578, 1.32)
    scarf(cv, 225, 548, 1.22, (220, 70, 74), tail=-1)
    flipper(cv, 152, 605, 112, 652, 50)                 # cocoa arm
    mug(cv, 100, 672, 1.12, (70, 140, 190))
    # giant match lighting the lamp
    cv.capsule(398, 438, 452, 374, 8, (196, 140, 84))
    flame = (cv.bez((452, 378), (428, 340), (442, 308), (462, 282)) +
             cv.bez((462, 282), (484, 318), (482, 354), (466, 380)))
    cv.poly(flame, (245, 130, 45))
    cv.ellipse(458, 344, 13, 24, (255, 214, 90))
    cv.ellipse(458, 356, 7, 13, (255, 250, 210))
    penguin_face(cv, fx, fy, 1.32, look=1, sleepy=0.62)
    nightcap(cv, 225, 402, 1.24, (96, 82, 186), flop=-1)
    return cv

if __name__ == "__main__":
    finish(draw())
