"""filmlib — drawing toolkit for the bloodnet demo film (PIL + numpy).

Everything here is deterministic: `hrand(*key)` gives the same number for the
same key in every worker process, so frames rendered in parallel match.
"""
import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageFilter

W, H, FPS = 1920, 1080, 60
BASE = os.path.dirname(os.path.abspath(__file__))
FONT_BOLD = os.path.join(BASE, "fonts", "SpaceMono-Bold.ttf")
FONT_REG = os.path.join(BASE, "fonts", "SpaceMono-Regular.ttf")

BG = (7, 8, 10)
WHITE = (244, 242, 236)
RED = (214, 24, 36)
RED_HOT = (255, 52, 62)
DEEP_RED = (74, 8, 14)
GREEN = (48, 198, 104)
GREEN_HOT = (62, 238, 128)
GRAY = (172, 174, 182)
DIM = (116, 118, 126)
PANEL = (14, 16, 20)
EDGE = (50, 54, 64)

SHAKES = []          # (t, amplitude_px, duration_s)
FLASHES = []         # (t, duration_s, color, strength)
GLITCH_WINDOWS = []  # (start, end, strength, probability)
A = {}               # generated assets: grain, hexrain, check


# ------------------------------------------------------------------ math
def clamp01(x):
    return 0.0 if x < 0.0 else 1.0 if x > 1.0 else float(x)


def lerp(a, b, t):
    return a + (b - a) * t


def seg(t, a, b):
    if b == a:
        return 1.0 if t >= b else 0.0
    return clamp01((t - a) / (b - a))


def eo(x):
    x = clamp01(x)
    return 1.0 - (1.0 - x) ** 3


def ei(x):
    x = clamp01(x)
    return x ** 3


def eio(x):
    x = clamp01(x)
    return 4.0 * x ** 3 if x < 0.5 else 1.0 - (-2.0 * x + 2.0) ** 3 / 2.0


def back(x, s=1.70158):
    x = clamp01(x)
    c3 = s + 1.0
    return 1.0 + c3 * (x - 1.0) ** 3 + s * (x - 1.0) ** 2


def mix(c1, c2, t):
    t = clamp01(t)
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


_MASK = (1 << 64) - 1
_tok = {}


def _tok_seed(s):
    v = _tok.get(s)
    if v is None:
        h = 1469598103934665603
        for ch in s.encode("utf-8"):
            h = ((h ^ ch) * 1099511628211) & _MASK
        v = _tok[s] = h
    return v


def _splitmix(z):
    z = (z + 0x9E3779B97F4A7C15) & _MASK
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _MASK
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _MASK
    return (z ^ (z >> 31)) & _MASK


def hrand(*args):
    """Deterministic pseudo-random float in [0, 1) for a tuple of str/int/float keys."""
    h = 0x243F6A8885A308D3
    for a in args:
        if isinstance(a, str):
            z = _tok_seed(a)
        elif isinstance(a, float):
            z = int(a * 1000.0) & _MASK
        else:
            z = int(a) & _MASK
        h = _splitmix(h ^ _splitmix(z))
    return (h >> 11) / float(1 << 53)


def add_hit(t, amp=0.0, dur=0.3, flash=0.0, col=WHITE, extra=0.0):
    """Register a camera hit at time t: shake (amp px, dur s) and optional flash."""
    SHAKES.append((t, amp, dur))
    if flash > 0.0:
        FLASHES.append((t, 0.09, col, flash))


# ------------------------------------------------------------------ fonts & text
_fonts = {}


def font(size, weight="reg"):
    key = (int(size), weight)
    f = _fonts.get(key)
    if f is None:
        f = ImageFont.truetype(FONT_BOLD if weight == "bold" else FONT_REG, int(size))
        _fonts[key] = f
    return f


def txt(d, text, x, y, size, color, weight="reg", anchor="lm"):
    d.text((x, y), text, font=font(size, weight), fill=color, anchor=anchor)


# ------------------------------------------------------------------ glow
_glow_cache = {}


def _glow_mask(size, alpha):
    key = (size, alpha)
    m = _glow_cache.get(key)
    if m is None:
        n = 160
        c = (n - 1) / 2.0
        yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
        r = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / c
        a = np.clip(1.0 - r, 0.0, 1.0) ** 2.3 * (255.0 * alpha)
        m = Image.fromarray(a.astype(np.uint8), "L").resize((size, size), Image.BILINEAR)
        _glow_cache[key] = m
    return m


def glow_paste(img, cx, cy, size, color, alpha):
    alpha = clamp01(alpha)
    if alpha <= 0.004:
        return
    size = max(8, int(size) // 8 * 8)
    aq = max(1, int(round(alpha * 10))) / 10.0
    m = _glow_mask(size, aq)
    x = int(round(cx - size / 2.0))
    y = int(round(cy - size / 2.0))
    img.paste(tuple(color[:3]), (x, y), m)


# ------------------------------------------------------------------ generated assets
_bg_base = None


def _base_bg():
    global _bg_base
    if _bg_base is None:
        yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
        xx = np.linspace(-1.0, 1.0, W, dtype=np.float32)[None, :]
        top = np.array([12, 12, 15], np.float32)
        bot = np.array([4, 4, 6], np.float32)
        v = top[None, None, :] * (1.0 - yy[..., None]) + bot[None, None, :] * yy[..., None]
        rad = np.sqrt((xx * 0.70) ** 2 + ((yy - 0.42) * 1.30) ** 2)
        vig = np.clip(1.18 - rad * 0.98, 0.30, 1.0)[..., None]
        img = np.clip(v * vig, 0, 255).astype(np.uint8)
        _bg_base = Image.fromarray(img, "RGB")
    return _bg_base


def _make_check():
    ss = 4
    n = 512
    layer = Image.new("RGBA", (n * ss, n * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pts = [(int(0.16 * n * ss), int(0.56 * n * ss)), (int(0.41 * n * ss), int(0.81 * n * ss)), (int(0.86 * n * ss), int(0.19 * n * ss))]
    w = int(0.115 * n * ss)
    d.line(pts, fill=GREEN_HOT + (255,), width=w, joint="curve")
    for (px, py) in (pts[0], pts[-1]):
        d.ellipse((px - w // 2, py - w // 2, px + w // 2, py + w // 2), fill=GREEN_HOT + (255,))
    glow = layer.filter(ImageFilter.GaussianBlur(w * 0.55))
    out = Image.new("RGBA", (n * ss, n * ss), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(glow)
    out.alpha_composite(layer)
    return out.resize((n, n), Image.LANCZOS)


def init_assets():
    """Build the generated assets once per process (grain, hexrain tile, check mark)."""
    if A:
        return
    rng = np.random.default_rng(20261225)
    g = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    ga = np.clip(np.abs(g) * 9.0, 0, 20).astype(np.uint8)
    val = np.where(g > 0, 255, 0).astype(np.uint8)
    A["grain"] = Image.fromarray(np.dstack([val, val, val, ga]), "RGBA")

    # hex rain: a W x 2H tile whose content repeats every H so it scrolls seamlessly
    hr = Image.new("RGBA", (W, 2 * H), (0, 0, 0, 0))
    d = ImageDraw.Draw(hr)
    f = font(26, "reg")
    hexc = "0123456789abcdef"
    col_i, x = 0, 24
    while x < W - 12:
        yy = int(hrand("hr", col_i) * 70)
        while yy < H + 30:
            tok = "".join(hexc[int(hrand("ht", col_i, yy) * 16) % 16] for _ in range(4))
            r = hrand("hc", col_i, yy)
            a = hrand("ha", col_i, yy)
            if r < 0.60:
                col = (170, 172, 180, int(12 + 24 * a))
            elif r < 0.93:
                col = (236, 56, 68, int(24 + 40 * a))
            else:
                col = (255, 96, 102, int(64 + 44 * a))
            for wrap in (-H, 0, H):
                d.text((x, yy + wrap), tok, font=f, fill=col)
            yy += 44 + int(34 * hrand("hs", col_i, yy))
        x += 138 + int(86 * hrand("hx", col_i))
        col_i += 1
    A["hexrain"] = hr
    A["check"] = _make_check()
    _base_bg()


# ------------------------------------------------------------------ background
def new_bg(t, dust=0.5, glow=0.0, accent=RED):
    if not A:
        init_assets()
    img = _base_bg().copy()
    if glow > 0.0:
        glow_paste(img, W * 0.5, H * 0.46, int(1700 * min(1.35, 0.8 + 0.35 * glow)), accent, 0.17 * glow)
    if dust > 0.0:
        d = ImageDraw.Draw(img, "RGBA")
        n = int(95 * dust)
        for k in range(n):
            px = (hrand("dx", k) * W + t * (4.0 + 12.0 * hrand("dv", k))) % W
            py = (hrand("dy", k) * H + math.sin(t * 0.55 + k * 1.3) * 7.0) % H
            rr = 0.8 + 1.7 * hrand("dr", k)
            a = hrand("da", k)
            if hrand("dc", k) < 0.22:
                col = RED_HOT + (int(64 + 80 * a),)
            else:
                col = (206, 206, 214, int(26 + 64 * a))
            d.ellipse((px - rr, py - rr, px + rr, py + rr), fill=col)
    return img


# ------------------------------------------------------------------ animated display text
_STYLES = {
    # style: (weight, color, box_color)
    "w":   ("bold", WHITE, None),
    "box": ("bold", WHITE, RED),
    "r":   ("bold", RED_HOT, None),
    "dim": ("reg", (150, 152, 160), None),
    "g":   ("bold", GREEN_HOT, None),
}


def _run(text, style, size):
    weight, color, boxcol = _STYLES.get(style, _STYLES["w"])
    f = font(size, weight)
    asc, desc = f.getmetrics()
    tw = int(math.ceil(f.getlength(text)))
    natural_w = tw + 12
    th = asc + desc + 12
    im = Image.new("RGBA", (natural_w, th), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((6, 6), text, font=f, fill=color + (255,), anchor="la")
    return im, boxcol, th


def _text_block(lines, size):
    padx = int(round(size * 0.22))
    pady = int(round(size * 0.13))
    gap = max(2, int(round(size * 0.09)))
    rad = max(4, int(round(size * 0.16)))
    laid = []
    for runs in lines:
        items, lw, lh = [], 0, 0
        for (text, style) in runs:
            im, boxcol, th = _run(text, style, size)
            if boxcol is not None:
                lw += im.width - 12 + 2 * padx
                lh = max(lh, th + 2 * pady)
            else:
                lw += im.width - 12
                lh = max(lh, th)
            items.append((im, boxcol, th))
        laid.append((items, int(math.ceil(lw)), lh))
    bw = max(l[1] for l in laid) + 8
    bh = sum(l[2] for l in laid) + gap * (len(laid) - 1) + 8
    canvas = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    y = 4
    for (items, lw, lh) in laid:
        x = (bw - lw) // 2
        for (im, boxcol, th) in items:
            adv = im.width - 12
            if boxcol is not None:
                d.rounded_rectangle((x, y, x + adv + 2 * padx, y + lh - 1), radius=rad, fill=boxcol + (255,))
            canvas.alpha_composite(im, (x - 6 + (padx if boxcol is not None else 0), y + (lh - th) // 2 - 2))
            x += adv + (2 * padx if boxcol is not None else 0)
        y += lh + gap
    return canvas


def paste_text(img, lines, size, y, t, start, dur, rot=0.0, pop=True, cx=None):
    """Animated display text block drawn at font `size` px, centred at (cx or W/2, y).
    `lines` is a list of lines, each a list of (text, style) runs; style is one of
    w (white bold), box (white bold on a red box), r (red bold), dim (grey), g (green)."""
    p = seg(t, start, start + dur)
    if p <= 0.0:
        return
    if not A:
        init_assets()
    size = int(size)
    canvas = _text_block(lines, size)
    if pop:
        sc = 0.80 + 0.20 * back(p, 2.2)
        dy = (1.0 - back(p, 1.7)) * 46.0
        alpha = clamp01(p * 2.4)
    else:
        sc = 1.0
        dy = (1.0 - eo(p)) * 18.0
        alpha = eo(p)
    if abs(sc - 1.0) > 0.004:
        nw, nh = max(1, int(round(canvas.width * sc))), max(1, int(round(canvas.height * sc)))
        canvas = canvas.resize((nw, nh), Image.BICUBIC)
    if alpha < 0.996:
        a = canvas.getchannel("A").point(lambda v: int(v * alpha))
        canvas.putalpha(a)
    if abs(rot) > 0.01:
        canvas = canvas.rotate(rot, resample=Image.BICUBIC, expand=True)
    cxm = W * 0.5 if cx is None else cx
    dx = int(round(cxm - canvas.width / 2.0))
    dyi = int(round(y + dy - canvas.height / 2.0))
    if img.mode == "RGBA":
        img.alpha_composite(canvas, (max(0, dx), max(0, dyi)))
    else:
        img.paste(canvas, (dx, dyi), canvas)


# ------------------------------------------------------------------ the drop mascot
def _drop_layer(size, gaze, blink, squash):
    w = size * 0.56 / math.sqrt(max(0.2, squash))
    h = size * 0.64 * squash
    pad = int(0.26 * max(w, h)) + 10
    LW, LH = int(round(w + 2 * pad)), int(round(h + 2 * pad))
    SS = 2
    lw, lh = LW * SS, LH * SS
    cx, cy = lw / 2.0, lh / 2.0
    ww, hh = w * SS, h * SS
    tip = (cx, cy - hh / 2.0)
    R = ww / 2.0 * 0.985
    bc = (cx, cy + hh / 2.0 - R)
    dcen = bc[1] - tip[1]
    phi = math.acos(max(-1.0, min(1.0, R / dcen)))
    ang_r = -math.pi / 2.0
    a1 = ang_r + phi
    a2 = ang_r - phi + 2.0 * math.pi
    pts = [tip]
    for i in range(65):
        a = a1 + (a2 - a1) * i / 64.0
        pts.append((bc[0] + R * math.cos(a), bc[1] + R * math.sin(a)))
    mask = Image.new("L", (lw, lh), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)

    yy, xx = np.mgrid[0:lh, 0:lw].astype(np.float32)
    base = np.array([226, 32, 46], np.float32)
    dark = np.array([92, 6, 18], np.float32)
    lite = np.array([255, 94, 102], np.float32)
    vb = np.clip((yy - (cy - hh * 0.08)) / (hh * 0.60), 0.0, 1.0)
    rgb = base[None, None, :] * (1.0 - 0.74 * vb[..., None]) + dark[None, None, :] * (0.74 * vb[..., None])
    hx, hy = bc[0] - 0.26 * ww, bc[1] - 0.16 * hh
    hi = np.clip(1.0 - np.sqrt(((xx - hx) / (0.80 * ww)) ** 2 + ((yy - hy) / (0.78 * hh)) ** 2), 0.0, 1.0) ** 1.7
    rgb = rgb + (lite[None, None, :] - rgb) * (hi * 0.55)[..., None]
    # the pointed tip sits a little deeper in shadow
    tk = np.clip((bc[1] - 0.80 * R - yy) / (0.55 * hh), 0.0, 1.0)
    rgb = rgb * (1.0 - 0.24 * tk[..., None])
    alpha = np.asarray(mask, dtype=np.float32)
    rgba = np.dstack([np.clip(rgb, 0, 255), alpha]).astype(np.uint8)
    layer = Image.fromarray(rgba, "RGBA").resize((LW, LH), Image.LANCZOS)

    # eyes (drawn at final resolution)
    k = LW / float(lw)
    ex_c, ey_c = cx * k, (tip[1] + 0.545 * hh) * k
    er = 0.205 * ww * k
    gx, gy = gaze
    gl = math.hypot(gx, gy)
    if gl > 1.0:
        gx, gy = gx / gl, gy / gl
    d = ImageDraw.Draw(layer)
    for sgn in (-1.0, 1.0):
        ex = ex_c + sgn * 0.195 * ww * k
        if blink > 0.5:
            d.ellipse((ex - er, ey_c - er, ex + er, ey_c + er), fill=(168, 16, 30, 255))
            d.arc((ex - er * 0.78, ey_c - er * 0.55, ex + er * 0.78, ey_c + er * 0.55), 15, 165, fill=(46, 4, 10, 255), width=max(2, int(er * 0.22)))
            continue
        d.ellipse((ex - er, ey_c - er, ex + er, ey_c + er), fill=(252, 250, 246, 255))
        px, py = ex + gx * er * 0.42, ey_c + gy * er * 0.42
        pr = er * 0.46
        d.ellipse((px - pr, py - pr, px + pr, py + pr), fill=(14, 12, 14, 255))
        gr = er * 0.15
        d.ellipse((px - pr * 0.55 - gr, py - pr * 0.55 - gr, px - pr * 0.55 + gr, py - pr * 0.55 + gr), fill=(252, 250, 246, 255))
    return layer


def draw_drop(img, x, y, size, gaze=(0.0, 0.0), blink=0.0, tilt=0.0, squash=1.0):
    """The blood-drop mascot. (x, y) is its centre; `size` scales height (~0.64*size)."""
    if not A:
        init_assets()
    layer = _drop_layer(size, gaze, blink, squash)
    if abs(tilt) > 0.05:
        layer = layer.rotate(tilt, resample=Image.BICUBIC, expand=True)
    dx = int(round(x - layer.width / 2.0))
    dy = int(round(y - layer.height / 2.0))
    if img.mode == "RGBA":
        img.alpha_composite(layer, (max(0, dx), max(0, dy)))
    else:
        img.paste(layer, (dx, dy), layer)


# ------------------------------------------------------------------ particles
def draw_sparks(img, t, t0, cx, cy, n=24, colors=None, spread=900.0, dur=0.8, seed=1):
    dt = t - t0
    if dt < 0.0 or dt >= dur:
        return
    if colors is None:
        colors = [RED_HOT, WHITE]
    p = dt / dur
    d = ImageDraw.Draw(img, "RGBA")
    for k in range(n):
        ang = 2.0 * math.pi * hrand("spa", seed, k)
        spd = 0.22 + 0.78 * hrand("sps", seed, k)
        dist = eo(p) * spread * (0.12 + 0.52 * spd)
        px = cx + math.cos(ang) * dist
        py = cy + math.sin(ang) * dist * 0.82 + 46.0 * p * p * hrand("spg", seed, k)
        col = colors[int(hrand("spc", seed, k) * len(colors)) % len(colors)]
        rr = (2.0 + 3.6 * hrand("spr", seed, k)) * (1.0 - 0.72 * p)
        a = int(255 * (1.0 - p) ** 1.25)
        if rr < 0.4 or a <= 4:
            continue
        # short streak toward the origin
        tx = px - math.cos(ang) * rr * 2.6 * (0.4 + p)
        ty = py - math.sin(ang) * rr * 2.6 * (0.4 + p)
        d.line((tx, ty, px, py), fill=col + (int(a * 0.75),), width=max(1, int(rr * 0.9)))
        d.ellipse((px - rr, py - rr, px + rr, py + rr), fill=col + (a,))


# ------------------------------------------------------------------ camera & glitch
def camera(img, t):
    ox = oy = 0.0
    for (ht, amp, dur) in SHAKES:
        dt = t - ht
        if 0.0 <= dt < dur:
            k = (1.0 - dt / dur) ** 2
            ox += amp * k * math.sin(dt * 86.0 + ht * 11.0)
            oy += amp * k * 0.72 * math.cos(dt * 68.0 + ht * 5.0)
    ix, iy = int(round(ox)), int(round(oy))
    if ix == 0 and iy == 0:
        return img
    out = Image.new("RGB", (W, H), (4, 4, 6))
    out.paste(img, (ix, iy))
    return out


def rgb_split(img, dx):
    dx = int(dx)
    if dx == 0:
        return img
    r, g, b = img.split()
    r = ImageChops.offset(r, dx, 0)
    b = ImageChops.offset(b, -dx, 0)
    return Image.merge("RGB", (r, g, b))


def glitch(img, idx, strength):
    out = img.copy()
    nb = 3 + int(strength * 3)
    for b in range(nb):
        y0 = int(hrand("gy", idx, b) * (H - 4))
        bh = int(10 + hrand("gh", idx, b) * 84 * strength)
        dx = int((hrand("gd", idx, b) - 0.5) * 2.0 * 150.0 * strength)
        if dx == 0 or bh <= 1:
            continue
        y1 = min(H, y0 + bh)
        band = out.crop((0, y0, W, y1))
        band = ImageChops.offset(band, dx, 0)
        out.paste(band, (0, y0))
    return rgb_split(out, max(1, int(round(1 + 4 * strength))))
