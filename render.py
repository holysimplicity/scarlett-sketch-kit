# Example scene "Flooding room": the whole scene is drawn in code, the character poses are cut-outs (cut/*.png).
# Run voice.py and prep.py first.
# Usage: python render.py               full render -> out/raw.mp4, then out/final.mp4 (loudness fixed)
#        python render.py --qa 1.2,5    single frames -> out/qa_<t>.png  (fast, use it while editing)
#        python render.py --sheet 24    contact sheet -> out/sheet.jpg
# The scene plan (water, camera, poses, overlays, sound) is the block after "SCENE PLAN".
# Word keys like wt(3, 'grate') find the moment a word is spoken, so timings follow the voice.
import json, math, sys, subprocess, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

HERE = Path(__file__).resolve().parent
OUT = HERE / 'out'; OUT.mkdir(exist_ok=True)
W, H, FPS = 1080, 1920, 30
S = 1.5                                 # scene supersampling (camera zooms stay sharp)
SW, SH = int(W * S), int(H * S)
RX0, RX1, CEIL, FLOOR = 70, 1010, 430, 1390
PPM = (FLOOR - CEIL) / 3.0              # px per meter (room is 3 m high)
GRATE_X = 560
def Ym(m): return FLOOR - m * PPM

# ---------------------------------------------------------------- fonts
# Windows has Bahnschrift and Ink Free built in. On Mac/Linux put free fonts into fonts/:
# Oswald (bold condensed, replaces Bahnschrift) and Caveat (handwriting, replaces Ink Free), both from fonts.google.com.
FONT_DIRS = [HERE / 'fonts', Path('C:/Windows/Fonts'), Path('/Library/Fonts'), Path('/System/Library/Fonts/Supplemental'),
             Path.home() / 'Library/Fonts', Path.home() / '.fonts', Path('/usr/share/fonts/truetype/dejavu')]
FALLBACK = {'bahnschrift.ttf': ['Oswald-Bold.ttf', 'Oswald-VariableFont_wght.ttf', 'Arial Narrow Bold.ttf', 'DejaVuSansCondensed-Bold.ttf'],
            'Inkfree.ttf': ['Caveat-VariableFont_wght.ttf', 'Caveat-Regular.ttf', 'Comic Sans MS.ttf', 'DejaVuSans.ttf']}
def find_font(file):
    for name in [file] + FALLBACK.get(file, []):
        for d in FONT_DIRS:
            if (d / name).exists(): return d / name, name == file
    return None, False
_fc = {}
def font(size, var='Bold Condensed', file='bahnschrift.ttf'):
    k = (size, var, file)
    if k not in _fc:
        p, native = find_font(file)
        if p is None:
            print('font not found:', file, '- using the default font (put Oswald/Caveat into fonts/)'); f = ImageFont.load_default(int(size))
        else:
            f = ImageFont.truetype(str(p), int(size))
            if var and native:
                try: f.set_variation_by_name(var)
                except Exception: pass
        _fc[k] = f
    return _fc[k]

# ---------------------------------------------------------------- data
LINES = json.loads((HERE / 'vo/lines.json').read_text(encoding='utf-8'))
WORDS = json.loads((HERE / 'vo/words.json').read_text(encoding='utf-8'))
t = 0.45; START = []                    # 0.45 s of silence before the first line
for L in LINES:
    START.append(t); t += L['dur'] + L.get('gap', 0.22)
TOTAL = t + 1.4
END = [START[i] + LINES[i]['dur'] for i in range(len(LINES))]
NEXT = START[1:] + [TOTAL]

def norm(w): return ''.join(c for c in w.lower() if c.isalnum())
def wt(i, key, which='s'):
    """global time of the first word in line i that contains key"""
    for w in WORDS[i]:
        if key in norm(w['w']): return START[i] + w[which]
    raise KeyError((i, key))

# ---------------------------------------------------------------- tracks (global keyframes, smoothstep between)
def ss(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)
class Track:
    def __init__(s): s.k = []
    def key(s, t, v): s.k.append((t, v)); return s
    def __call__(s, t):
        k = s.k
        if t <= k[0][0]: return k[0][1]
        for (t0, v0), (t1, v1) in zip(k, k[1:]):
            if t0 <= t < t1:
                if t1 - t0 < 1e-6: return v1
                p = ss((t - t0) / (t1 - t0))
                return tuple(a + (b - a) * p for a, b in zip(v0, v1)) if isinstance(v0, tuple) else v0 + (v1 - v0) * p
        return k[-1][1]

water = Track(); cam = Track()
def W_(t, v): water.key(t, v)
def C_(t, v): cam.key(t, v)
HOME = (540, 960, 1.0)

# pose track: list of (t, pose, x)   (x = feet centre in scene units; G = screen close-up)
POSE = []
def P_(t, pose, x=320): POSE.append((t, pose, x))

EVENTS = []      # (t, sfx kind)
OV = []          # overlays: dict(kind, t0, t1, ...)
def ov(kind, t0, t1, **kw): OV.append(dict(kind=kind, t0=t0, t1=t1, **kw))

# ================================================================ SCENE PLAN
# S0[i] = line i starts, E0[i] = line i ends, N0[i] = next line starts. W_ water level (m), C_ camera (x, y, zoom), P_ pose.
S0 = START; E0 = END; N0 = NEXT
# 0  $10M
W_(0, 0.12); C_(0, (540, 930, 1.06)); P_(0, 'A', 320)
ov('money', S0[0] - 0.1, N0[1]); EVENTS.append((S0[0] - 0.1, 'hit'))
# 1  floods every night -> water up over her head
C_(S0[1], (540, 930, 1.06)); C_(E0[1], (470, 1000, 1.18))
W_(wt(1, 'floods'), 0.12); W_(E0[1] + 0.15, 2.35)
# 2  size: hard cut, water gone
W_(N0[1], 0.0); C_(N0[1], HOME)
ov('dims', S0[2], N0[2])
# 3  grate: zoom to floor, timer, water +10 cm
C_(S0[3], HOME); C_(wt(3, 'grate') - 0.6, (560, 1250, 1.55)); C_(E0[3] - 0.2, (560, 1250, 1.55)); C_(N0[3], (540, 940, 1.04))
ov('timer', wt(3, 'midnight'), N0[3], y=250); EVENTS.append((wt(3, 'midnight'), 'tick'))
W_(wt(3, 'rises'), 0.0); W_(E0[3], 0.10)
# 4  night 1
ov('title', S0[4], N0[4], text='NIGHT 1', y=250, size=110, color=(200, 200, 205)); EVENTS.append((S0[4], 'hit'))
# 5  no doors (pose B)
P_(S0[5] - 0.1, 'B', 330)
ov('strike', wt(5, 'doors'), wt(5, 'windows'), text='DOORS', y=250)
ov('strike', wt(5, 'windows'), wt(5, 'concrete'), text='WINDOWS', y=250)
ov('title', wt(5, 'concrete'), N0[5], text='CONCRETE', y=250, size=96, color=(205, 200, 190))
for k in ('doors', 'windows'): EVENTS.append((wt(5, k), 'scratch'))
C_(S0[5], (540, 940, 1.04)); C_(E0[5], (480, 960, 1.14))
# 6-7  black: rules 3, item slots
ov('black', S0[6], N0[7])
ov('rules', S0[6], N0[6]); EVENTS.append((S0[6], 'hit'))
ov('circle', S0[7], N0[7], n='1', color=(40, 200, 255), y=230); EVENTS.append((S0[7], 'pop'))
ov('slots', S0[7], N0[7], y=760, items=[('bottle', wt(7, 'bottle'), 'BOTTLE'), ('wire', wt(7, 'wire'), 'WIRE'), ('lighter', wt(7, 'lighter'), 'LIGHTER')])
for k in ('bottle', 'wire', 'lighter'): EVENTS.append((wt(7, k), 'pop'))
# 8  rule 2 (back in the room)
C_(S0[8] - 0.01, (540, 1000, 1.08)); C_(E0[8], (540, 1060, 1.16))
ov('circle', S0[8], N0[8], n='2', color=(40, 200, 255), y=230); EVENTS.append((S0[8], 'pop'))
ov('xmark', wt(8, 'walls'), N0[8], x=860, y=820); ov('xmark', wt(8, 'grate'), N0[8], x=GRATE_X, y=FLOOR - 10)
for k in ('walls', 'grate'): EVENTS.append((wt(8, k), 'scratch'))
# 9  rule 3: water to the ceiling, you lose
P_(S0[9], 'A', 320)
ov('circle', S0[9], N0[9], n='3', color=(40, 200, 255), y=230); EVENTS.append((S0[9], 'pop'))
C_(S0[9], (540, 930, 1.0)); C_(N0[9], (540, 930, 1.0))
W_(S0[9] + 0.2, 0.10); W_(wt(9, 'lose') - 0.05, 3.0)
ov('lose', wt(9, 'lose'), N0[9]); EVENTS.append((wt(9, 'lose'), 'lose'))
# 10 plug with the bottle (pose C at the grate)
W_(N0[9], 0.10); P_(N0[9], 'C', 650)
C_(N0[9], (560, 1150, 1.3)); C_(E0[10], (560, 1180, 1.42))
T_KNOCK = wt(10, 'knocks'); EVENTS.append((T_KNOCK, 'whoosh'))
ov('bottle', N0[9], T_KNOCK + 1.2, tk=T_KNOCK)
# 11 night 7, waist deep (pose D)
P_(S0[11] - 0.05, 'D', 330); C_(S0[11] - 0.05, HOME)
W_(S0[11] - 0.05, 0.10); W_(S0[11] + 1.6, 1.0)
ov('title', S0[11], N0[11], text='NIGHT 7', y=250, size=110, color=(80, 210, 255), plate=True); EVENTS.append((S0[11], 'hit'))
C_(E0[11], (480, 900, 1.12))
# 12 float (pose E pointing up)
P_(S0[12] - 0.05, 'E', 360)
ov('circle', S0[12], N0[12], n='1', color=(255, 196, 40), y=230); EVENTS.append((S0[12], 'pop'))
C_(S0[12], (520, 900, 1.08)); C_(wt(12, 'float') - 0.3, (840, 620, 1.9)); C_(E0[12] - 0.4, (840, 620, 1.9)); C_(N0[12], (640, 900, 1.15))
ov('glow', wt(12, 'float'), E0[12])
# 13 click behind the wall (pose F listening at the right wall)
P_(S0[13] - 0.05, 'F', 780)
ov('circle', S0[13], N0[13], n='2', color=(255, 196, 40), y=230); EVENTS.append((S0[13], 'pop'))
ov('timer', wt(13, 'midnight'), N0[13], y=360); EVENTS.append((wt(13, 'midnight'), 'tick'))
T_CLICK = wt(13, 'clicks'); EVENTS.append((T_CLICK, 'click'))
ov('valve', T_CLICK, N0[13])
C_(S0[13], (660, 900, 1.15)); C_(T_CLICK, (820, 860, 1.35)); C_(S0[14] - 0.06, (820, 860, 1.35))
# 14-15 scratched note (close-up G)
P_(S0[14] - 0.05, 'G', 0)
ov('circle', S0[14], N0[14], n='3', color=(255, 196, 40), y=230); EVENTS.append((S0[14], 'pop'))
C_(S0[14] - 0.05, (560, 760, 1.7)); C_(N0[15], (560, 760, 1.7))
ov('note', S0[15] - 0.1, N0[15], t_end=E0[15]); EVENTS.append((S0[15] - 0.1, 'scratchlong'))
# 16 recap (pose D)
P_(N0[15], 'D', 330); C_(N0[15], (540, 940, 1.02)); C_(E0[16], (540, 940, 1.08))
ov('title2', S0[16], N0[16], a='30 NIGHTS', b='3 ITEMS', y=200); EVENTS.append((S0[16], 'hit'))
# 17 hold the grate and drown (pose C)
P_(S0[17] - 0.05, 'C', 650); C_(S0[17] - 0.05, (560, 1120, 1.25))
W_(wt(17, 'drown') - 0.1, 1.0); W_(E0[17] + 0.5, 3.0); EVENTS.append((wt(17, 'drown'), 'drown'))
# 18-19 black: what saves you
ov('black', N0[17], TOTAL)
ov('header', N0[17], TOTAL, text='WHAT SAVES YOU?', y=560); EVENTS.append((N0[17], 'hit'))
ov('slots', N0[17], TOTAL, y=820, numbered=True,
   items=[('bottle', N0[17] + 0.05, 'BOTTLE'), ('wire', N0[17] + 0.05, 'WIRE'), ('lighter', N0[17] + 0.05, 'LIGHTER')],
   hl=[wt(18, 'bottle'), wt(18, 'wire'), wt(18, 'lighter')])
for k in ('bottle', 'wire', 'lighter'): EVENTS.append((wt(18, k), 'pop'))
ov('answer', wt(19, 'answer'), TOTAL); EVENTS.append((wt(19, 'answer'), 'hit'))
W_(TOTAL, 3.0); C_(TOTAL, HOME)
water.k.sort(key=lambda a: a[0]); cam.k.sort(key=lambda a: a[0]); POSE.sort(key=lambda a: a[0])

def night(t): return 7 if t >= START[11] - 0.05 else 1

# ---------------------------------------------------------------- static art
def lerp(a, b, p): return tuple(int(x + (y - x) * p) for x, y in zip(a, b))

def build_wall():
    yy, xx = np.mgrid[0:SH, 0:SW].astype(np.float32) / S
    bg = np.zeros((SH, SW, 3), np.float32)
    # dark surroundings
    d = np.hypot((xx - 540) / 900, (yy - 900) / 1300)
    for c, v in enumerate((30, 32, 36)): bg[..., c] = v * (1.15 - 0.5 * d)
    # wall: lit from the lamp at the top centre
    inroom = (xx >= RX0) & (xx <= RX1) & (yy >= CEIL) & (yy <= FLOOR)
    light = np.clip(1.0 - np.hypot((xx - 540) / 820, (yy - (CEIL + 40)) / 1000), 0, 1) ** 0.9
    top, bot = np.array([200, 190, 170], np.float32), np.array([96, 94, 90], np.float32)
    wall = bot + (top - bot) * light[..., None]
    # panel seams + soft texture
    seam = ((yy - CEIL) % 118)
    wall -= (np.abs(seam - 1) < 1.6)[..., None] * 16
    wall += (np.abs(seam - 4) < 1.4)[..., None] * 6
    rng = np.random.default_rng(3)
    tex = rng.normal(0, 1, (SH // 6 + 1, SW // 6 + 1)).astype(np.float32)
    tex = np.asarray(Image.fromarray(tex).resize((SW, SH), Image.BICUBIC))
    wall += tex[..., None] * 3.0
    bg = np.where(inroom[..., None], wall, bg)
    # floor strip
    fl = (yy > FLOOR) & (yy < FLOOR + 26) & (xx >= RX0 - 8) & (xx <= RX1 + 8)
    bg = np.where(fl[..., None], np.array([58, 56, 54], np.float32), bg)
    # shade at the room edges (inner shadow)
    edge = np.minimum.reduce([xx - RX0, RX1 - xx, yy - CEIL, FLOOR - yy])
    sh = np.clip(1 - edge / 60, 0, 1) * inroom
    bg *= (1 - 0.35 * sh)[..., None]
    im = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8)).convert('RGBA')
    d = ImageDraw.Draw(im)
    s = lambda v: int(v * S)
    # lamp cord + bulb
    d.line([s(540), s(CEIL), s(540), s(CEIL + 34)], fill=(40, 40, 40), width=s(2))
    glow = Image.new('RGBA', im.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
    gd.ellipse([s(540 - 70), s(CEIL + 40 - 70), s(540 + 70), s(CEIL + 40 + 70)], fill=(255, 240, 200, 90))
    glow = glow.filter(ImageFilter.GaussianBlur(s(28))); im.alpha_composite(glow)
    d.ellipse([s(540 - 9), s(CEIL + 31), s(540 + 9), s(CEIL + 49)], fill=(255, 250, 230))
    # pipe outside the right wall, valve, arm to the float
    d.rectangle([s(RX1 + 18), s(CEIL + 70), s(RX1 + 34), s(FLOOR + 26)], fill=(70, 72, 76))
    d.rectangle([s(RX1 + 18), s(CEIL + 70), s(RX1 + 21), s(FLOOR + 26)], fill=(95, 98, 102))
    d.line([s(RX1 + 26), s(CEIL + 78), s(RX1 - 50), s(CEIL + 92)], fill=(150, 152, 156), width=s(5))
    d.line([s(RX1 - 50), s(CEIL + 92), s(905), s(CEIL + 70)], fill=(150, 152, 156), width=s(5))
    # grate
    d.rectangle([s(GRATE_X - 85), s(FLOOR - 3), s(GRATE_X + 85), s(FLOOR + 6)], fill=(36, 36, 38))
    for i in range(12):
        x = GRATE_X - 80 + i * 14.5
        d.rectangle([s(x), s(FLOOR - 1), s(x + 8), s(FLOOR + 4)], fill=(12, 12, 14))
    return im

def draw_float(im, glow=0.0):
    s = lambda v: int(v * S)
    cx, cy, r = 880, CEIL + 64, 40
    if glow > 0:
        g = Image.new('RGBA', im.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
        gd.ellipse([s(cx - r - 40), s(cy - r - 40), s(cx + r + 40), s(cy + r + 40)], fill=(255, 220, 120, int(150 * glow)))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(s(18))))
    ball = Image.new('RGBA', (s(2 * r), s(2 * r)), (0, 0, 0, 0))
    yy, xx = np.mgrid[0:ball.height, 0:ball.width].astype(np.float32)
    R = ball.width / 2; dx, dy = (xx - R) / R, (yy - R) / R
    inside = dx * dx + dy * dy <= 1
    sh = np.clip(1 - np.hypot(dx + 0.35, dy + 0.4) * 0.8, 0, 1)
    col = np.stack([175 + 75 * sh, 175 + 75 * sh, 172 + 72 * sh, inside * 255.0], -1)
    ball = Image.fromarray(col.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))
    im.alpha_composite(ball, (s(cx - r), s(cy - r)))

WALL = build_wall()

# ---------------------------------------------------------------- character
CUT = {k: Image.open(HERE / f'cut/{k}.png') for k in 'ABCDEFG'}
K_BODY = 528 / CUT['A'].height
PS = {k: CUT[k].resize((int(CUT[k].width * K_BODY * S), int(CUT[k].height * K_BODY * S)), Image.LANCZOS) for k in 'ABCDEF'}
G_H = 1250
PG = CUT['G'].resize((int(CUT['G'].width * G_H / CUT['G'].height), G_H), Image.LANCZOS)

def pose_at(t):
    cur = POSE[0]; prev = None
    for p in POSE:
        if p[0] <= t: prev, cur = cur, p
    return cur, prev

def draw_char(im, pose, x, t, t0, alpha=1.0):
    if pose == 'G': return
    src = PS[pose]
    age = t - t0
    sx = 1 + 0.008 * math.sin(t * 2.1)                       # breathing
    sy = 1 + 0.010 * math.sin(t * 2.1 + 0.4)
    settle = math.exp(-age * 9) * math.cos(age * 20) * 0.03 if age < 0.6 else 0
    sy += settle; sx -= settle * 0.6
    ang = 0.7 * math.sin(t * 1.3) + 0.3 * math.sin(t * 2.9)   # sway (deg)
    wl = water(t)
    bob = 4 * math.sin(t * 1.7) if wl > 0.9 else 0
    img = src.resize((max(1, int(src.width * sx)), max(1, int(src.height * sy))), Image.BICUBIC)
    img = img.rotate(ang, resample=Image.BICUBIC, expand=True, center=(img.width / 2, img.height))
    if alpha < 1: img.putalpha(img.getchannel('A').point(lambda v: int(v * alpha)))
    px = int(x * S - img.width / 2); py = int((FLOOR + 6 + bob) * S - img.height)
    # contact shadow
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    sd.ellipse([int((x - 90) * S), int((FLOOR - 6) * S), int((x + 90) * S), int((FLOOR + 12) * S)], fill=(0, 0, 0, int(90 * alpha)))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    im.alpha_composite(img, (px, py)) if px >= 0 and py >= 0 else im.paste(img, (px, py), img)

# ---------------------------------------------------------------- water
yy_room = None
def draw_water(im, t):
    h = water(t)
    if h <= 0.004: return
    s = lambda v: v * S
    amp = min(7.0, h * PPM * 0.35)
    xs = np.linspace(RX0, RX1, 120)
    base = Ym(h)
    surf = base + amp * (np.sin(xs / 61 + t * 2.3) * 0.6 + np.sin(xs / 23 - t * 3.1) * 0.3 + np.sin(xs / 140 + t * 1.1) * 0.4)
    surf = np.maximum(surf, CEIL + 2)
    top = int(max(CEIL, surf.min() - 2) * S); bot = int((FLOOR + 1) * S)
    x0, x1 = int(RX0 * S), int(RX1 * S)
    lw, lh = x1 - x0, bot - top
    if lh < 2: return
    mask = Image.new('L', (lw, lh), 0); md = ImageDraw.Draw(mask)
    pts = [(s(x) - x0, s(y) - top) for x, y in zip(xs, surf)] + [(lw, lh), (0, lh)]
    md.polygon(pts, fill=255)
    gy = np.linspace(0, 1, lh, dtype=np.float32)[:, None]
    depth = np.clip((np.arange(lh, dtype=np.float32)[:, None] + top - base * S) / (PPM * S * 1.6), 0, 1)
    col = np.zeros((lh, 1, 4), np.float32)
    col[..., 0] = 52 - 30 * depth; col[..., 1] = 135 - 55 * depth; col[..., 2] = 175 - 50 * depth
    col[..., 3] = 150 + 60 * depth
    layer = Image.fromarray(np.broadcast_to(col, (lh, lw, 4)).astype(np.uint8).copy(), 'RGBA')
    ld = ImageDraw.Draw(layer)
    # faint caustic lines
    for j in range(6):
        yj = base + 40 + j * 70 + 10 * math.sin(t * 0.7 + j)
        if yj > FLOOR - 10: break
        ptsj = [(s(x) - x0, s(yj + 4 * math.sin(x / 50 + t * 1.5 + j)) - top) for x in xs[::3]]
        ld.line(ptsj, fill=(150, 210, 240, 40), width=int(2 * S))
    # bubbles from the grate
    rising = max(0.0, (water(t + 0.1) - water(t - 0.1)) / 0.2)
    inten = min(1.0, 0.25 + rising * 2.5) + (0.8 if bubble_burst(t) else 0)
    rng = np.random.default_rng(11)
    N = 46
    for j in range(N):
        if j > N * inten: break
        sp = rng.uniform(90, 230); ph = rng.uniform(0, 1); jx = rng.normal(0, 26); r = rng.uniform(2.2, 6.5)
        dep = FLOOR - base
        if dep < 8: continue
        yb = FLOOR - 6 - ((t * sp + ph * 997) % dep)
        xb = GRATE_X + jx * (1 + (FLOOR - yb) / 160) + 6 * math.sin(t * 3 + j)
        ld.ellipse([s(xb - r) - x0, s(yb - r) - top, s(xb + r) - x0, s(yb + r) - top], outline=(215, 240, 255, 170), width=max(1, int(1.2 * S)))
    layer.putalpha(ImageChops.multiply(layer.getchannel('A'), mask))
    im.alpha_composite(layer, (x0, top))
    # surface highlight
    d = ImageDraw.Draw(im)
    d.line([(s(x), s(y)) for x, y in zip(xs, surf)], fill=(190, 235, 255, 230), width=int(2.4 * S))

def bubble_burst(t): return T_KNOCK <= t < T_KNOCK + 0.8

# ---------------------------------------------------------------- scene-space extras
def draw_scene_ov(im, t):
    s = lambda v: int(v * S)
    d = ImageDraw.Draw(im)
    for o in OV:
        if not (o['t0'] <= t < o['t1']): continue
        a = t - o['t0']; k = o['kind']
        if k == 'dims':
            p1 = ss(a / 0.8); p2 = ss((t - wt(2, 'ceiling')) / 0.8)
            Y0 = FLOOR - 26
            if p1 > 0:
                xa = RX0 + 20 + (RX1 - RX0 - 40) * p1
                d.line([s(RX0 + 20), s(Y0), s(xa), s(Y0)], fill=(255, 205, 40), width=s(3))
                if p1 > 0.95: tag(im, '3 × 3 M', (RX0 + RX1) / 2, Y0 - 30)
            if p2 > 0:
                ya = FLOOR - 20 - (FLOOR - CEIL - 40) * p2
                d.line([s(RX0 + 26), s(FLOOR - 20), s(RX0 + 26), s(ya)], fill=(255, 205, 40), width=s(3))
                if p2 > 0.95: tag(im, '3 M', RX0 + 80, (CEIL + FLOOR) / 2)
        elif k == 'xmark':
            p = ss(a / 0.25); x, y = o['x'], o['y']; r = 55
            d.line([s(x - r), s(y - r), s(x - r + 2 * r * p), s(y - r + 2 * r * p)], fill=(225, 40, 40), width=s(9))
            if a > 0.15:
                q = ss((a - 0.15) / 0.25)
                d.line([s(x + r), s(y - r), s(x + r - 2 * r * q), s(y - r + 2 * r * q)], fill=(225, 40, 40), width=s(9))
        elif k == 'bottle':
            tk = o['tk']
            if t < tk:
                bx, by, rot = GRATE_X - 10, FLOOR - 16, 90 + 3 * math.sin(t * 9)
            else:
                p = (t - tk) / 1.0
                bx, by, rot = GRATE_X - 10 - 300 * p, FLOOR - 16 - 820 * p + 700 * p * p, 90 - 900 * p
            ic = icon('bottle', 130).rotate(rot, expand=True, resample=Image.BICUBIC)
            ic = ic.resize((int(ic.width * S * 0.9), int(ic.height * S * 0.9)), Image.BICUBIC)
            im.alpha_composite(ic, (max(0, s(bx) - ic.width // 2), max(0, s(by) - ic.height // 2)))
        elif k == 'valve':
            p = math.exp(-a * 3)
            g = Image.new('RGBA', im.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
            gd.ellipse([s(RX1 + 26 - 60), s(720 - 60), s(RX1 + 26 + 60), s(720 + 60)], fill=(255, 60, 40, int(200 * p)))
            im.alpha_composite(g.filter(ImageFilter.GaussianBlur(s(16))))
        elif k == 'note':
            txt = ['It has to float up.', 'But the water never', 'gets to it in time.']
            full = sum(len(x) for x in txt)
            n = int(full * min(1, a / max(0.5, o['t_end'] - o['t0'])))
            f = font(40 * S, None, 'Inkfree.ttf')
            y = 520
            for line in txt:
                part = line[:max(0, n)]; n -= len(line)
                if part:
                    d.text((s(470) + 2, s(y) + 2), part, font=f, fill=(235, 228, 210, 150))
                    d.text((s(470), s(y)), part, font=f, fill=(58, 52, 46, 235))
                y += 54
    # the float (with optional glow)
    gl = 0
    for o in OV:
        if o['kind'] == 'glow' and o['t0'] <= t < o['t1']:
            gl = 0.6 + 0.4 * math.sin((t - o['t0']) * 6)
    draw_float(im, gl)

def tag(im, text, cx, cy):
    f = font(40 * S); d = ImageDraw.Draw(im)
    b = d.textbbox((0, 0), text, font=f); w, h = b[2] - b[0], b[3] - b[1]
    x, y = int(cx * S - w / 2), int(cy * S - h / 2)
    d.rounded_rectangle([x - 16, y - 12, x + w + 16, y + h + 16], radius=8, fill=(25, 25, 25, 230))
    d.text((x - b[0], y - b[1]), text, font=f, fill=(255, 205, 40))

# ---------------------------------------------------------------- icons
_ic = {}
def icon(kind, size, lit=False):
    k = (kind, size, lit)
    if k in _ic: return _ic[k]
    z = 4; Wd = size * z
    im = Image.new('RGBA', (Wd, Wd), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    u = Wd / 100
    if kind == 'bottle':
        d.rectangle([44 * u, 4 * u, 56 * u, 13 * u], fill=(40, 120, 240))
        d.polygon([(42 * u, 13 * u), (58 * u, 13 * u), (68 * u, 30 * u), (32 * u, 30 * u)], fill=(170, 200, 215, 200))
        d.rounded_rectangle([30 * u, 28 * u, 70 * u, 96 * u], radius=10 * u, fill=(170, 205, 220, 190), outline=(225, 240, 245), width=int(2 * u))
        d.rectangle([30 * u, 55 * u, 70 * u, 68 * u], fill=(40, 120, 240))
        d.rectangle([36 * u, 34 * u, 39 * u, 88 * u], fill=(240, 250, 255, 200))
    elif kind == 'wire':
        for j in range(5):
            o = j * 2.2 * u
            d.ellipse([14 * u + o, 22 * u + o, 86 * u - o * 0.3, 78 * u - o * 0.5], outline=(205, 205, 205), width=int(3.5 * u))
        d.line([80 * u, 60 * u, 94 * u, 84 * u], fill=(205, 205, 205), width=int(3.5 * u))
    elif kind == 'lighter':
        d.rounded_rectangle([34 * u, 40 * u, 66 * u, 96 * u], radius=6 * u, fill=(205, 35, 30))
        d.rectangle([36 * u, 30 * u, 64 * u, 42 * u], fill=(170, 170, 175))
        d.rectangle([52 * u, 24 * u, 60 * u, 31 * u], fill=(120, 120, 125))
        if lit:
            g = Image.new('RGBA', im.size, (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
            gd.ellipse([30 * u, -2 * u, 70 * u, 34 * u], fill=(255, 150, 40, 170))
            im.alpha_composite(g.filter(ImageFilter.GaussianBlur(6 * u)))
            d = ImageDraw.Draw(im)
            d.polygon([(48 * u, 4 * u), (56 * u, 18 * u), (54 * u, 26 * u), (44 * u, 26 * u), (42 * u, 18 * u)], fill=(255, 190, 60))
            d.polygon([(48 * u, 13 * u), (52 * u, 21 * u), (50 * u, 26 * u), (46 * u, 26 * u), (45 * u, 21 * u)], fill=(255, 245, 200))
    im = im.resize((size, size), Image.LANCZOS)
    _ic[k] = im; return im

# ---------------------------------------------------------------- screen overlays
def text_img(text, size, color, glow=None, stroke=0, var='Bold Condensed', file='bahnschrift.ttf'):
    f = font(size, var, file)
    b = f.getbbox(text, stroke_width=stroke)
    pad = int(size * 0.5)
    w, h = b[2] - b[0] + 2 * pad, b[3] - b[1] + 2 * pad
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.text((pad - b[0], pad - b[1]), text, font=f, fill=color, stroke_width=stroke, stroke_fill=(0, 0, 0))
    if glow:
        g = Image.new('RGBA', (w, h), (0, 0, 0, 0)); ImageDraw.Draw(g).text((pad - b[0], pad - b[1]), text, font=f, fill=glow)
        g = g.filter(ImageFilter.GaussianBlur(size * 0.12))
        base = Image.new('RGBA', (w, h), (0, 0, 0, 0)); base.alpha_composite(g); base.alpha_composite(g); base.alpha_composite(im)
        im = base
    return im

def place(fr, img, cx, cy, a=0.0, pop=True, fade=0.12):
    """paste img centred at (cx,cy) on screen; a = age of the element (pop-in)"""
    sc = 1.0
    if pop and a < 0.35:
        p = a / 0.35; sc = 0.55 + 0.45 * (1 - (1 - p) ** 3) + 0.12 * math.sin(p * math.pi)
    al = min(1.0, a / fade) if fade else 1.0
    if sc != 1.0: img = img.resize((max(1, int(img.width * sc)), max(1, int(img.height * sc))), Image.BICUBIC)
    if al < 1:
        img = img.copy(); img.putalpha(img.getchannel('A').point(lambda v: int(v * al)))
    x, y = int(cx - img.width / 2), int(cy - img.height / 2)
    fr.paste(img, (x, y), img) if (x < 0 or y < 0) else fr.alpha_composite(img, (x, y))

def plate(img, fill=(12, 14, 18, 215), pad=(30, 8), outline=None):
    w, h = img.width, img.height
    p = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(p)
    bx = img.getbbox()
    d.rounded_rectangle([bx[0] - pad[0], bx[1] - pad[1], bx[2] + pad[0], bx[3] + pad[1]], radius=10, fill=fill, outline=outline, width=3 if outline else 0)
    p.alpha_composite(img); return p

def slot_box(size, on=True, hl=False):
    im = Image.new('RGBA', (size + 20, size + 20), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if hl:
        g = Image.new('RGBA', im.size, (0, 0, 0, 0)); ImageDraw.Draw(g).rounded_rectangle([6, 6, size + 14, size + 14], radius=26, outline=(60, 210, 255, 255), width=10)
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(8)))
    d.rounded_rectangle([10, 10, size + 10, size + 10], radius=22, fill=(6, 10, 14, 255), outline=(40, 200, 255) if on else (30, 90, 110), width=5)
    return im

def draw_screen_ov(fr, t):
    for o in OV:
        if not (o['t0'] <= t < o['t1']): continue
        a = t - o['t0']; k = o['kind']
        if k == 'money':
            place(fr, plate(text_img('$10,000,000', 150, (255, 196, 40), glow=(255, 150, 0, 255)), fill=(20, 16, 8, 200)), 540, 250, a)
        elif k == 'timer':
            blink = (int(a * 2) % 2 == 0) or a > 2
            if blink: place(fr, plate(text_img('00:00', 96, (255, 60, 50), glow=(255, 0, 0, 220)), fill=(30, 6, 6, 230)), 540, o['y'], a)
        elif k == 'title':
            img = text_img(o['text'], o['size'], o['color'], glow=(o['color'] + (160,)) if o.get('plate') else None)
            if o.get('plate'): img = plate(img, fill=(10, 30, 40, 220))
            place(fr, img, 540, o['y'], a)
        elif k == 'strike':
            img = plate(text_img(o['text'], 96, (205, 200, 190)))
            d = ImageDraw.Draw(img); p = ss((a - 0.15) / 0.3)
            if p > 0:
                bx = img.getbbox(); yy = (bx[1] + bx[3]) // 2
                d.line([bx[0] + 10, yy + 6, bx[0] + 10 + (bx[2] - bx[0] - 20) * p, yy - 6], fill=(230, 40, 40), width=10)
            place(fr, img, 540, o['y'], a)
        elif k == 'title2':
            place(fr, text_img(o['a'], 104, (225, 225, 230), stroke=3), 540, o['y'], a)
            if a > 0.5: place(fr, text_img(o['b'], 104, (225, 225, 230), stroke=3), 540, o['y'] + 115, a - 0.5)
        elif k == 'circle':
            img = Image.new('RGBA', (200, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
            g = Image.new('RGBA', (200, 200), (0, 0, 0, 0)); ImageDraw.Draw(g).ellipse([40, 40, 160, 160], outline=o['color'] + (255,), width=10)
            img.alpha_composite(g.filter(ImageFilter.GaussianBlur(7)))
            d.ellipse([45, 45, 155, 155], fill=(8, 12, 16, 230), outline=o['color'], width=6)
            f = font(78); b = d.textbbox((0, 0), o['n'], font=f)
            d.text((100 - (b[0] + b[2]) / 2, 100 - (b[1] + b[3]) / 2), o['n'], font=f, fill=o['color'])
            place(fr, img, 540, o['y'], a)
        elif k == 'rules':
            place(fr, text_img('RULES', 150, (240, 240, 245)), 540, 760, a)
            if a > 0.25: place(fr, text_img('3', 330, (70, 215, 255), glow=(0, 170, 255, 255)), 540, 1010, a - 0.25)
        elif k == 'header':
            place(fr, text_img(o['text'], 120, (70, 215, 255), glow=(0, 170, 255, 255)), 540, o['y'], a)
        elif k == 'answer':
            place(fr, text_img('ANSWER IN PART 2', 104, (255, 196, 40), glow=(255, 140, 0, 255)), 540, 1240, a)
        elif k == 'slots':
            size = 250; gap = 22; x0 = 540 - (3 * size + 2 * gap) / 2 + size / 2
            hl = o.get('hl')
            cur = -1
            if hl:
                for j, th in enumerate(hl):
                    if t >= th: cur = j
            for j, (kind, tj, label) in enumerate(o['items']):
                cx = x0 + j * (size + gap)
                on = (cur == j) if hl else True
                place(fr, slot_box(size, on=(on or not hl), hl=(hl is not None and cur == j)), cx, o['y'], a, pop=False)
                if t >= tj:
                    lit = kind == 'lighter' and (not hl or cur == 2 or t >= wt(19, 'answer'))
                    ic = icon(kind, 200, lit)
                    if hl and cur != j: ic = ic.copy(); ic.putalpha(ic.getchannel('A').point(lambda v: v // 2))
                    place(fr, ic, cx, o['y'], t - tj)
                    lab = (f'{j + 1} ' if o.get('numbered') else '') + label
                    col = (240, 240, 240) if (not hl or cur == j) else (120, 125, 130)
                    place(fr, text_img(lab, 46, col), cx, o['y'] + size / 2 + 50, t - tj, pop=False)
        elif k == 'lose':
            red = Image.new('RGBA', (W, H), (160, 10, 10, 0))
            al = np.clip(np.linspace(0.55, 0.0, H) * min(1, a / 0.15), 0, 1)
            red.putalpha(Image.fromarray((np.broadcast_to(al[:, None], (H, W)) * 255).astype(np.uint8)))
            fr.alpha_composite(red)
            place(fr, text_img('YOU LOSE', 190, (255, 50, 40), glow=(255, 0, 0, 255)), 540, 960, a)

def hud(fr, t):
    d = ImageDraw.Draw(fr)
    d.rectangle([28, 34, 34, 96], fill=(40, 200, 255))
    d.rectangle([34, 34, 330, 96], fill=(10, 12, 16, 200))
    d.text((48, 40), 'WATER · ROOM 3×3×3', font=font(25), fill=(225, 225, 230))
    d.text((48, 68), f'NIGHT {night(t)} / 30 · $10,000,000', font=font(23, 'SemiBold Condensed'), fill=(60, 205, 255))

# ---------------------------------------------------------------- subtitles (word by word, chunks)
def build_chunks():
    ch = []
    for i, L in enumerate(LINES):
        sw = L['sub'].split(); ws = WORDS[i]
        if len(sw) == len(ws): times = [START[i] + w['s'] for w in ws]
        else:
            t0, t1 = START[i] + ws[0]['s'], START[i] + ws[-1]['e']
            tot = len(L['sub']); pos = 0; times = []
            for w in sw:
                times.append(t0 + (t1 - t0) * pos / tot); pos += len(w) + 1
        cur = []
        for j, (w, tw) in enumerate(zip(sw, times)):
            cur.append((w.upper(), tw))
            txt = ' '.join(x for x, _ in cur)
            if (w[-1] in '.,:?!' and len(cur) >= 2) or len(cur) >= 4 or len(txt) > 20 or j == len(sw) - 1:
                ch.append(cur); cur = []
        for k in range(len(ch)):
            pass
    out = []
    for k, c in enumerate(ch):
        t_end = ch[k + 1][0][1] if k + 1 < len(ch) else TOTAL
        out.append((c, c[0][1], min(t_end, c[-1][1] + 1.6)))
    return out
CHUNKS = build_chunks()

def subs(fr, t):
    for c, t0, t1 in CHUNKS:
        if not (t0 <= t < t1): continue
        f = font(70)
        words = [(w, tw) for w, tw in c if tw <= t + 0.02]
        if not words: return
        full = ' '.join(w for w, _ in c)
        d = ImageDraw.Draw(fr)
        tw_full = d.textlength(full, font=f)
        x = 540 - tw_full / 2; y = 1650
        for w, tw in words:
            a = t - tw; al = min(1, a / 0.09)
            img = text_img(w, 70, (250, 250, 250, int(255 * al)), stroke=0)
            sh = text_img(w, 70, (0, 0, 0, int(170 * al))).filter(ImageFilter.GaussianBlur(6))
            lw = d.textlength(w, font=f)
            dy = int(8 * (1 - min(1, a / 0.12)))
            pad = int(70 * 0.5)
            fr.alpha_composite(sh, (int(x - pad + 3), int(y - pad + 5 + dy)))
            fr.alpha_composite(img, (int(x - pad), int(y - pad + dy)))
            x += lw + d.textlength(' ', font=f)
        return

# ---------------------------------------------------------------- post
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (1 - 0.55 * np.clip(np.hypot((xx - 540) / 760, (yy - 900) / 1180) - 0.35, 0, 1) ** 1.4)[..., None]
GR = [np.random.default_rng(k).normal(0, 5, (H // 2, W // 2)).astype(np.float32) for k in range(6)]
GR = [np.asarray(Image.fromarray(g).resize((W, H), Image.BILINEAR))[..., None] for g in GR]

def shake(t):
    dx = dy = 0.0
    for tt, amp, dur in ((wt(9, 'lose'), 16, 0.5), (T_CLICK, 6, 0.25), (T_KNOCK, 7, 0.3), (wt(17, 'drown'), 9, 0.5)):
        a = t - tt
        if 0 <= a < dur:
            k = amp * (1 - a / dur)
            dx += k * math.sin(a * 71); dy += k * math.cos(a * 53)
    return dx, dy

def is_black(t):
    return any(o['kind'] == 'black' and o['t0'] <= t < o['t1'] for o in OV)

def frame(t):
    if is_black(t):
        sc = Image.new('RGBA', (W, H), (8, 10, 13, 255))
    else:
        im = WALL.copy()
        draw_scene_ov_pre = [o for o in OV]
        cur, prev = pose_at(t)
        draw_scene_ov(im, t)
        a = t - cur[0]
        if prev and a < 0.18 and prev[1] != cur[1] and abs(prev[2] - cur[2]) < 40:
            draw_char(im, prev[1], prev[2], t, prev[0], 1 - a / 0.18)
            draw_char(im, cur[1], cur[2], t, cur[0], a / 0.18)
        else:
            draw_char(im, cur[1], cur[2], t, cur[0])
        draw_water(im, t)
        cx, cy, z = cam(t)
        dx, dy = shake(t)
        cw, chh = W / z, H / z
        if dx or dy:                       # shake = tiny extra zoom so the box stays inside the canvas
            z2 = z * (1 + (abs(dx) + abs(dy)) * 2.2 / W); cw, chh = W / z2, H / z2
        cx = min(max(cx + dx, cw / 2), W - cw / 2); cy = min(max(cy + dy, chh / 2), H - chh / 2)
        box = ((cx - cw / 2) * S, (cy - chh / 2) * S, (cx + cw / 2) * S, (cy + chh / 2) * S)
        sc = im.resize((W, H), Image.BICUBIC, box=box)
        if cur[1] == 'G':
            a = t - cur[0]; p = ss(a / 0.35)
            sw = 1 + 0.006 * math.sin(t * 2.0)
            g = PG.resize((int(PG.width * sw), int(PG.height * sw)), Image.BICUBIC)
            g = g.rotate(0.8 * math.sin(t * 1.1), resample=Image.BICUBIC, expand=True)
            x = int(-260 - 500 * (1 - p)); y = H - g.height + 230
            sc.paste(g, (x, y), g)
    arr = np.asarray(sc.convert('RGB')).astype(np.float32)
    arr = arr * VIG
    fr = Image.fromarray(arr.clip(0, 255).astype(np.uint8)).convert('RGBA')
    draw_screen_ov(fr, t)
    hud(fr, t)
    subs(fr, t)
    arr = np.asarray(fr.convert('RGB')).astype(np.float32) + GR[int(t * 12) % 6]
    return arr.clip(0, 255).astype(np.uint8)

# ---------------------------------------------------------------- audio
SR = 48000
def build_audio():
    n = int(TOTAL * SR) + SR; mix = np.zeros(n, np.float32)
    rng = np.random.default_rng(5)
    tt = np.arange(n) / SR
    # drone
    drone = (np.sin(2 * np.pi * 48 * tt) * 0.5 + np.sin(2 * np.pi * 72.3 * tt) * 0.3 + np.sin(2 * np.pi * 96.7 * tt) * 0.12) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.07 * tt))
    mix += 0.035 * drone
    # water rush ~ rising speed
    br = np.cumsum(rng.normal(0, 1, n)).astype(np.float32); br -= np.convolve(br, np.ones(4801) / 4801, 'same'); br /= np.abs(br).max() + 1e-6
    lvl = np.array([max(0.0, (water(x + 0.05) - water(x - 0.05)) / 0.1) for x in np.arange(0, TOTAL + 1, 0.02)])
    env = np.interp(tt, np.arange(0, TOTAL + 1, 0.02), np.minimum(1, 0.05 + lvl * 0.6))
    wet = np.array([water(x) for x in np.arange(0, TOTAL + 1, 0.02)])
    env *= np.interp(tt, np.arange(0, TOTAL + 1, 0.02), (wet > 0.01) * 1.0)
    blk = np.array([is_black(x) for x in np.arange(0, TOTAL + 1, 0.02)])
    env *= 1 - np.interp(tt, np.arange(0, TOTAL + 1, 0.02), blk * 1.0)
    mix += 0.22 * br * env
    def put(t0, sig):
        i = int(t0 * SR); j = min(n, i + len(sig)); mix[i:j] += sig[:j - i]
    def tone(f0, f1, dur, dec):
        x = np.arange(int(dur * SR)) / SR; f = np.linspace(f0, f1, len(x))
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-x * dec)
    for te, k in EVENTS:
        if k == 'hit': put(te, 0.55 * tone(90, 40, 0.7, 6) + 0.12 * rng.normal(0, 1, int(0.7 * SR)) * np.exp(-np.arange(int(0.7 * SR)) / SR * 30))
        elif k == 'lose': put(te, 0.7 * tone(70, 30, 1.6, 2.2) + 0.25 * rng.normal(0, 1, int(1.6 * SR)) * np.exp(-np.arange(int(1.6 * SR)) / SR * 5))
        elif k == 'pop': put(te, 0.25 * tone(700, 380, 0.12, 30))
        elif k == 'tick':
            for q in range(3): put(te + q * 0.5, 0.18 * tone(1800, 1800, 0.04, 80))
        elif k == 'click':
            for q in (0, 0.07): put(te + q, 0.5 * rng.normal(0, 1, int(0.025 * SR)) * np.exp(-np.arange(int(0.025 * SR)) / SR * 250))
            put(te, 0.3 * tone(2600, 1900, 0.06, 60))
        elif k in ('scratch', 'scratchlong'):
            d = 0.35 if k == 'scratch' else 3.0
            ns = rng.normal(0, 1, int(d * SR)); ns = np.diff(ns, prepend=0)
            am = (0.5 + 0.5 * np.sin(2 * np.pi * 9 * np.arange(len(ns)) / SR)) * np.exp(-np.arange(len(ns)) / SR * (6 if k == 'scratch' else 0.8))
            put(te, (0.05 if k == 'scratch' else 0.03) * ns * am)
        elif k == 'whoosh':
            ns = rng.normal(0, 1, int(0.8 * SR)); x = np.arange(len(ns)) / SR
            put(te, 0.18 * np.convolve(ns, np.ones(30) / 30, 'same') * np.sin(np.pi * x / 0.8))
            for q in range(14): put(te + q * 0.03 + rng.uniform(0, 0.02), 0.08 * tone(rng.uniform(500, 1200), rng.uniform(900, 1800), 0.05, 60))
        elif k == 'drown':
            for q in range(30): put(te + q * 0.06 + rng.uniform(0, 0.04), 0.07 * tone(rng.uniform(300, 700), rng.uniform(600, 1400), 0.06, 50))
    # bubbles while water rises
    for x in np.arange(0, TOTAL, 0.09):
        r = max(0.0, (water(x + 0.05) - water(x - 0.05)) / 0.1)
        if r > 0.02 and not is_black(x) and rng.random() < min(0.9, 0.2 + r): put(x + rng.uniform(0, 0.08), 0.05 * tone(rng.uniform(350, 650), rng.uniform(700, 1300), 0.05, 70))
    mix *= 0.8
    # voice
    for i, L in enumerate(LINES):
        pcm = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(HERE / L['wav']), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
        v = np.frombuffer(pcm, np.float32)
        put(START[i], v * 1.0)
    import soundfile as sf
    sf.write(OUT / 'audio.wav', mix / max(1.0, np.abs(mix).max() / 0.95), SR)

# ---------------------------------------------------------------- main
if __name__ == '__main__':
    if '--qa' in sys.argv:
        for x in sys.argv[sys.argv.index('--qa') + 1].split(','):
            Image.fromarray(frame(float(x))).save(OUT / f'qa_{float(x):05.2f}.png'); print('qa', x)
    elif '--sheet' in sys.argv:
        n = int(sys.argv[sys.argv.index('--sheet') + 1]); cols = 8; rows = math.ceil(n / cols)
        sh = Image.new('RGB', (cols * 270, rows * 480))
        for k in range(n):
            tt = (k + 0.5) * TOTAL / n
            sh.paste(Image.fromarray(frame(tt)).resize((270, 480)), ((k % cols) * 270, (k // cols) * 480))
        sh.save(OUT / 'sheet.jpg', quality=88); print('sheet', round(TOTAL, 2))
    else:
        build_audio()
        json.dump(dict(start=START, end=END, total=TOTAL), open(OUT / 'timeline.json', 'w'), indent=1)
        nf = int(TOTAL * FPS)
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                              '-i', str(OUT / 'audio.wav'), '-c:v', 'libx264', '-crf', '17', '-preset', 'medium', '-pix_fmt', 'yuv420p',
                              '-c:a', 'aac', '-b:a', '192k', '-shortest', str(OUT / 'raw.mp4')], stdin=subprocess.PIPE)
        for k in range(nf):
            p.stdin.write(frame(k / FPS).tobytes())
            if k % 150 == 0: print(k, '/', nf, flush=True)
        p.stdin.close(); p.wait()
        # loudness for phones: about -14 LUFS, no clipping
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(OUT / 'raw.mp4'), '-c:v', 'copy', '-af',
                        'volume=8.5dB,acompressor=threshold=-22dB:ratio=4:attack=3:release=100:makeup=4,alimiter=limit=0.7:attack=1:release=30:level=false',
                        '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', str(OUT / 'final.mp4')], check=True)
        print('done', round(TOTAL, 2), '->', OUT / 'final.mp4')
