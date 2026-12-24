#!/usr/bin/env python3
"""bloodnet demo film — 36 s, 1920x1080@60. Cold open, channel diagram, console, RDB flow, scanner, benchmark cards, end card.

Needs Pillow + numpy, and ffmpeg for the full render.
  python film.py stills            # write 32 preview stills to ./stills
  python film.py full              # render ./video_only.mp4 (FFMPEG=/path/to/ffmpeg to override; FILM_WORKERS=N)
  python audio.py audio.wav        # synthesise the 36 s soundtrack
  ffmpeg -i video_only.mp4 -i audio.wav -c:v libx264 -preset medium -b:v 3300k -c:a aac -b:a 160k -movflags +faststart -shortest demo.mp4
"""
import os, sys, math, random, time, subprocess, shutil
from PIL import Image, ImageDraw, ImageFilter
import filmlib as F
from filmlib import (W, H, FPS, BG, WHITE, RED, RED_HOT, DEEP_RED, GREEN, GREEN_HOT, GRAY, DIM, PANEL, EDGE,
                  clamp01, seg, eo, ei, eio, back, lerp, mix, hrand, font, glow_paste, paste_text, txt, draw_drop,
                  draw_sparks, new_bg, GLITCH_WINDOWS, SHAKES, FLASHES, add_hit)

DUR = 36.0
NFRAMES = int(DUR * FPS)
BASE = os.path.dirname(os.path.abspath(__file__))
F.SHAKES.clear(); F.FLASHES.clear(); GLITCH_WINDOWS.clear()

T0, T1, T2, T3, T4, T5, T6 = 0.0, 3.4, 8.4, 14.6, 19.6, 27.4, 30.4

# ---------------------------------------------------------------- hits & glitch windows
add_hit(0.86, 20, 0.35)                     # answers box
add_hit(2.62, 46, 0.6, 0.45, WHITE, 0.4)    # 1.5 MB slam
add_hit(2.92, 14, 0.18)
add_hit(3.02, 14, 0.18)
add_hit(3.12, 14, 0.18)
add_hit(3.22, 14, 0.18)
add_hit(3.32, 26, 0.4, 0.3, WHITE, 0.5)     # cut to S1
add_hit(3.42, 28, 0.45, 0.35, WHITE, 0.45)
add_hit(4.75, 16, 0.3)                      # sealed box
add_hit(5.30, 18, 0.3)                      # H1
add_hit(6.05, 18, 0.3)                      # H2
add_hit(7.00, 26, 0.4, 0.35, GREEN_HOT, 0.3)  # lock ok
add_hit(7.55, 44, 0.6, 0.55, RED_HOT, 0.5)  # BadTag
add_hit(8.40, 28, 0.45, 0.32, WHITE, 0.45)  # cut S2
add_hit(8.55, 22, 0.35, 0.25, WHITE, 0.35)
add_hit(9.15, 14, 0.25)                     # list result
add_hit(12.23, 18, 0.3)                     # roundtrip
add_hit(13.57, 30, 0.45, 0.3, GREEN_HOT, 0.35)  # scan summary
add_hit(14.60, 28, 0.45, 0.32, WHITE, 0.45) # cut S3
add_hit(15.95, 22, 0.35)                    # redis keys ok
add_hit(17.05, 20, 0.3, 0.0)
add_hit(18.35, 16, 0.3)                     # persist ok
add_hit(19.60, 28, 0.45, 0.32, WHITE, 0.45) # cut S4
add_hit(20.25, 26, 0.4)                     # scanner headline
add_hit(21.30, 26, 0.4, 0.25, WHITE, 0.3)   # counter lock
add_hit(23.30, 34, 0.5, 0.3, WHITE, 0.35)   # cards phase
add_hit(23.52, 22, 0.35)
add_hit(23.74, 22, 0.35)
add_hit(23.96, 22, 0.35)
add_hit(24.62, 30, 0.45, 0.3, WHITE, 0.3)   # values locked
add_hit(27.40, 30, 0.45, 0.32, WHITE, 0.45) # cut S5
add_hit(28.20, 24, 0.35)                    # number lands
add_hit(30.40, 42, 0.65, 0.45, WHITE, 0.45) # end card
add_hit(31.20, 18, 0.3)                     # check pop
add_hit(31.90, 16, 0.3)

GLITCH_WINDOWS += [
    (0.84, 1.02, 0.8, 0.7), (2.60, 2.86, 1.1, 0.85), (2.90, 3.34, 0.6, 0.3),
    (3.38, 3.62, 1.2, 0.9), (7.50, 8.10, 1.5, 0.9), (8.38, 8.64, 1.1, 0.85),
    (13.54, 13.88, 0.9, 0.7), (14.58, 14.84, 1.1, 0.85), (19.58, 19.84, 1.1, 0.85),
    (23.28, 24.05, 0.8, 0.6), (27.38, 27.65, 1.1, 0.85), (30.38, 30.72, 1.1, 0.8),
]

# ---------------------------------------------------------------- hud
SECTIONS = [(T0, "COLD OPEN"), (T1, "THE CHANNEL"), (T2, "THE CONSOLE"), (T3, "THE SPREADER"), (T4, "THE ENGINES"), (T5, "THE PROOF"), (T6, "BLOODNET")]

def hud(img, t, alpha=1.0):
    d = ImageDraw.Draw(img, "RGBA")
    sec = SECTIONS[0][1]
    num = "00"
    for i, (st, name) in enumerate(SECTIONS):
        if t >= st: sec = name; num = "%02d" % i
    a = int(255 * alpha)
    cw = (230, 230, 235, int(150 * alpha)); cr = (230, 30, 42, int(210 * alpha)); cd = (120, 120, 126, int(190 * alpha))
    m, L = 34, 26
    for (x, y, sx, sy) in [(m, m, 1, 1), (W - m, m, -1, 1), (m, H - m, 1, -1), (W - m, H - m, -1, -1)]:
        d.line((x, y, x + sx * L, y), fill=cr, width=3); d.line((x, y, x, y + sy * L), fill=cr, width=3)
    # top-left brand
    d.rectangle((58, 50, 70, 62), fill=RED + (a,))
    txt(d, "BLOODNET", 82, 56, 24, (245, 242, 234, a), "bold", "lm")
    txt(d, "v0.0.22 · 127.0.0.1", 232, 57, 19, cd, "reg", "lm")
    # top-right rec + timecode
    if int(t * 2) % 2 == 0:
        d.ellipse((W - 276, 49, W - 262, 63), fill=(235, 30, 42, a))
    txt(d, "REC", W - 254, 57, 21, cw, "bold", "lm")
    ff = int((t % 1.0) * FPS); ss = int(t) % 60; mm = int(t) // 60
    txt(d, f"00:{mm:02d}:{ss:02d}:{ff:02d}", W - 70, 57, 20, cd, "reg", "rm")
    # bottom-left chapter
    txt(d, f"{num} / {sec}", 58, H - 52, 20, cr, "bold", "lm")
    txt(d, "linux x86_64 · loopback capture", W - 58, H - 52, 19, cd, "reg", "rm")

# ---------------------------------------------------------------- terminal with scroll + toasts
def draw_cmd_prefix(d, x, y, text, n, f, col=WHITE):
    if text.startswith("bloodnet>"):
        pre = "bloodnet>"
        d.text((x, y), pre, font=f, fill=RED_HOT, anchor="lm")
        rest = text[len(pre):]
        shown = rest[:max(0, n - len(pre))]
        d.text((x + f.getlength(pre), y), shown, font=f, fill=col, anchor="lm")
        return x + f.getlength(pre) + f.getlength(shown)
    if text.startswith("$ "):
        d.text((x, y), "$", font=f, fill=RED_HOT, anchor="lm")
        shown = text[2:max(2, n)]
        d.text((x + f.getlength("$ "), y), shown, font=f, fill=col, anchor="lm")
        return x + f.getlength("$ ") + f.getlength(shown)
    shown = text[:n]
    d.text((x, y), shown, font=f, fill=col, anchor="lm")
    return x + f.getlength(shown)

def terminal2(img, x, y, w, h, title, lines, t, t0, cps=120, size=24, flash=0.0, pop=1.0):
    """lines: (start_offset, text, color, kind) kind in cmd|out|ok|err|dim. Returns nothing."""
    if pop <= 0: return
    sc = back(pop, 1.8)
    if sc < 0.999:
        # scale about center by drawing onto temp? simple alpha+pseudo scale: skip scale, fade in
        pass
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    x = int(x); y = int(y); w = int(w); h = int(h)
    d.rounded_rectangle((x, y, x + w, y + h), radius=20, fill=(9, 11, 14, 243), outline=(52, 56, 66, 255), width=2)
    f = font(size, "bold"); fr = font(size, "reg")
    lh = int(size * 1.62)
    top = y + 58
    # compute visibility / scroll
    started = []
    for i, ln in enumerate(lines):
        s_i = t0 + ln[0]
        if t >= s_i:
            started.append(i)
    max_vis = (h - 74) // lh
    first = max(0, len(started) - max_vis)
    frac = 0.0
    if first > 0:
        s_first = t0 + lines[started[first]][0]
        frac = eo(seg(t, s_first, s_first + 0.11))
    shift = int((1.0 - frac) * lh) if first > 0 else 0
    for rank, i in enumerate(started):
        if rank < first: continue
        st, text, col, kind = lines[i]
        lt = t - (t0 + st)
        yy = top + (rank - first) * lh + shift
        if yy < y + 50 or yy > y + h - 14: continue
        n = len(text) if kind != "cmd" else min(len(text), int(lt * cps) + 1)
        tx = x + 34
        if kind == "cmd":
            cx = draw_cmd_prefix(d, tx, yy, text, n, f, WHITE)
            active = n < len(text) or (not any(lines[j][0] > st for j in started) and int(lt * 3) % 2 == 0)
            if n < len(text) and int(lt * 12) % 2 == 0:
                d.rectangle((cx + 3, yy - size * 0.52, cx + size * 0.56, yy + size * 0.48), fill=WHITE + (210,))
        else:
            ff = fr if col in (WHITE, GRAY) else f
            d.text((tx, yy), text, font=ff, fill=col + (255,), anchor="lm")
    # title bar over content
    d.rounded_rectangle((x, y, x + w, y + 44), radius=20, fill=(17, 20, 26, 255))
    d.rectangle((x + 2, y + 24, x + w - 2, y + 44), fill=(17, 20, 26, 255))
    d.line((x, y + 44, x + w, y + 44), fill=(48, 52, 62, 255), width=2)
    for i, c in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        d.ellipse((x + 24 + i * 26, y + 15, x + 40 + i * 26, y + 31), fill=c + (255,))
    d.text((x + w // 2, y + 22), title, font=font(20, "reg"), fill=GRAY + (255,), anchor="mm")
    if flash > 0.01:
        d.rounded_rectangle((x, y, x + w, y + h), radius=20, outline=mix(GREEN, (255, 255, 255), 0.4) + (255,), width=5)
    img.paste(ov.convert("RGB"), (0, 0), ov)

def toast(img, cx, cy, text, sub, t, start, col=GREEN, w=470, icon="check"):
    p = seg(t, start, start + 0.26)
    if p <= 0: return
    s = back(p, 1.7)
    x0 = int(cx - w / 2 + (1 - s) * 120); y0 = cy - 42; w2 = w; h2 = 84
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    d.rounded_rectangle((x0, y0, x0 + w2, y0 + h2), radius=16, fill=(12, 14, 18, 242), outline=col + (255,), width=3)
    glow_paste(ov, x0 + 44, y0 + 42, 120, col, 0.55)
    if icon == "check":
        d.line([(x0 + 28, y0 + 44), (x0 + 40, y0 + 56), (x0 + 60, y0 + 30)], fill=col + (255,), width=6, joint="curve")
    else:
        d.ellipse((x0 + 30, y0 + 30, x0 + 58, y0 + 58), outline=col + (255,), width=5)
        d.ellipse((x0 + 39, y0 + 39, x0 + 49, y0 + 49), fill=col + (255,))
    d.text((x0 + 78, y0 + 28), text, font=font(27, "bold"), fill=WHITE + (255,), anchor="lm")
    d.text((x0 + 78, y0 + 59), sub, font=font(19, "reg"), fill=GRAY + (255,), anchor="lm")
    img.paste(ov.convert("RGB"), (0, 0), ov)

# ---------------------------------------------------------------- beat 0
def beat0(t):
    img = new_bg(t, dust=0.7)
    d = ImageDraw.Draw(img)
    # full-width port grid, ignites with the line
    cols, rows = 60, 30
    gx0, gy0, dx, dy = 70, 430, 30, 19
    sweep_y = 380 + int(seg(t, 0.0, 3.4) * 760)
    for r in range(rows):
        for c in range(cols):
            idx = r * cols + c
            h = hrand("p2", idx)
            x = gx0 + c * dx + (10 if r % 2 else 0); y = gy0 + r * dy
            if y > 1060: continue
            hit = y < sweep_y
            if hit and h < 0.72:
                flick = hrand("pf", idx, int(t * 5))
                if flick < 0.45:
                    col = mix(BG, RED_HOT if hrand("pc", idx) < 0.55 else WHITE, 0.40 + 0.5 * flick * 2)
                    rr = 2.0 + 2.4 * hrand("pr", idx)
                    d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=col)
                else:
                    d.ellipse((x - 1.1, y - 1.1, x + 1.1, y + 1.1), fill=(30, 30, 34))
            else:
                d.ellipse((x - 1.1, y - 1.1, x + 1.1, y + 1.1), fill=(24, 24, 28))
    d.line((40, sweep_y, W - 40, sweep_y), fill=mix(BG, RED_HOT, 0.65), width=2)
    if t < 2.34:
        paste_text(img, [[("Every port", "w")], [("answers.", "box")]], 106, 230, t, start=0.04, dur=0.22)
        draw_sparks(img, t, 0.86, W * 0.57, 360, n=26, colors=[RED_HOT, WHITE, RED], spread=780, dur=0.75, seed=101)
        # falling drop
        if t > 0.25:
            p = seg(t, 0.25, 1.05)
            if p < 1: draw_drop(img, 1560, lerp(-260, 760, p * p), 300, gaze=(-0.7, 0.8), squash=1.25)
            else:
                k = seg(t, 1.05, 2.0)
                draw_drop(img, 1560, 760 + 90 * k, 300 * (1 + 0.25 * (1 - eo(k))), gaze=(-0.7, -0.4), squash=1 - 0.18 * (1 - eo(k)))
        txt(d, "scanning 127.0.0.1 ...", W - 70, 1012, 22, DIM, "reg", "rm")
    elif t < 2.90:
        paste_text(img, [[("One binary.", "w")]], 104, 250, t, start=2.34, dur=0.18)
        paste_text(img, [[("1.5 MB", "r")]], 224, 560, t, start=2.62, dur=0.16, rot=-3.0)
        paste_text(img, [[("no C  ·  no GC  ·  49/49 tests  ·  one Blood package", "dim")]], 30, 760, t, start=2.66, dur=0.2, pop=False)
        draw_sparks(img, t, 2.62, W * 0.5, 560, n=36, colors=[RED_HOT, WHITE, RED], spread=1150, dur=0.9, seed=102)
        txt(d, "bloodnet · 13,314 lines of Blood", 70, 1012, 22, DIM, "reg")
        draw_drop(img, 250, 880, 170, gaze=(0.8, -0.1), blink=1.0 if hrand("b0", int(t * 6)) < 0.2 else 0.0, tilt=8 * math.sin(t * 9))
        d2 = ImageDraw.Draw(img)
        txt(d2, "scanning 127.0.0.1 ...", W - 70, 1012, 22, DIM, "reg", "rm")
    else:
        # rapid word montage 2.90 .. 3.40: five chaotic flash cards
        words = [("SEALED", "box"), ("SCANNED", "w"), ("SPREAD", "box"), ("PERSISTED", "w"), ("NO C", "r")]
        lt = t - 2.90
        idx = min(len(words) - 1, int(lt / 0.1))
        wd, st = words[idx]
        bob = 18 * math.sin(t * 62 + idx)
        rot = [-4, 3, -2, 5, -5][idx]
        paste_text(img, [[(wd, st)]], 210, 520 + bob, t, start=2.90 + idx * 0.1, dur=0.075, rot=rot, pop=True)
        draw_sparks(img, t, 2.90 + idx * 0.1, W * 0.5, 520, n=18, colors=[RED_HOT, WHITE], spread=900, dur=0.3, seed=103 + idx)
        txt(d, "!! chaos !!", W // 2, 760, 26, RED_HOT, "bold", "mm")
    hud(img, t)
    return img

# ---------------------------------------------------------------- beat 1 (channel diagram)
def beat1(t):
    lt = t - T1
    img = new_bg(t, dust=0.4)
    tile = F.A["hexrain"]
    off = int((t * 170) % H)
    img.paste(tile.crop((0, H - off, W, H - off + H)), (0, 0), tile.crop((0, H - off, W, H - off + H)))
    glow_paste(img, W * 0.5, H * 0.52, 1500, RED, 0.13)
    d = ImageDraw.Draw(img)
    paste_text(img, [[("Every frame is", "w")], [("sealed.", "box")]], 104, 190, t, start=T1 + 0.06, dur=0.2, rot=-1.2)
    draw_sparks(img, t, 4.75, W * 0.58, 280, n=24, colors=[RED_HOT, WHITE], spread=820, dur=0.7, seed=111)
    # wire
    wy = 650; xl, xr = 520, 1400
    d.line((xl, wy, xr, wy), fill=(64, 66, 76), width=4)
    for k in range(23):
        xx = xl + (xr - xl) * k // 22
        d.line((xx, wy - 8, xx, wy + 8), fill=(40, 42, 50), width=2)
    # left node: bot with drop head
    glow_paste(img, 300, 660, 380, RED, 0.30)
    d.ellipse((170, 560, 430, 820), fill=(10, 11, 14), outline=(170, 20, 32), width=5)
    txt(d, "BOT", 300, 760, 34, WHITE, "bold", "mm")
    txt(d, "w1", 300, 800, 22, GRAY, "reg", "mm")
    draw_drop(img, 300, 600, 150, gaze=(0.8, 0.0), blink=1.0 if hrand("b1", int(t * 5)) < 0.15 else 0.0, tilt=5 * math.sin(t * 5))
    # right node: C2 server
    glow_paste(img, 1620, 660, 380, RED, 0.26)
    d.rounded_rectangle((1490, 560, 1750, 760), radius=26, fill=(10, 11, 14), outline=(170, 20, 32), width=5)
    for k in range(3):
        d.line((1520, 600 + k * 34, 1720, 600 + k * 34), fill=(60, 62, 72), width=4)
        d.ellipse((1532, 594 + k * 34, 1544, 606 + k * 34), fill=RED_HOT if k == 0 else (70, 70, 80))
    txt(d, "C2", 1620, 735, 34, WHITE, "bold", "mm")
    txt(d, "127.0.0.1:4444", 1620, 805, 22, GRAY, "reg", "mm")
    # packet along wire
    def packet(text, p, y, col, bg=(12, 14, 18)):
        if p <= 0 or p >= 1: return
        cx = lerp(xl, xr, p); cy = y + math.sin(p * math.pi) * -34
        w = int(font(22, "bold").getlength(text)) + 30
        a = int(255 * clamp01(min(p, 1 - p) * 8))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dd = ImageDraw.Draw(ov)
        dd.rounded_rectangle((cx - w / 2, cy - 22, cx + w / 2, cy + 22), radius=12, fill=bg + (235,), outline=col + (a,), width=3)
        dd.text((cx, cy), text, font=font(22, "bold"), fill=col + (a,), anchor="mm")
        img.paste(ov.convert("RGB"), (0, 0), ov)
    # handshake: H1 bot->c2 at 5.1, H2 c2->bot at 5.7, lock at 6.9
    if 5.05 <= t < 5.75: packet("H1|9f3a7c4e…", seg(t, 5.05, 5.65), wy - 60, RED_HOT)
    if 5.70 <= t < 6.40: packet("H2|4c07e1b9…", 1 - seg(t, 5.70, 6.30), wy - 60, WHITE)
    # continuous secure frames after 6.6
    if t > 6.55:
        for k in range(4):
            ph = ((t - 6.55) * 0.62 + k * 0.25) % 1.0
            if k % 2 == 0: packet("S1|%d|%04x…" % (k, int(hrand("fr", k, int(t * 3)) * 65535)), ph, wy - 62 + (k % 2) * 36, GREEN_HOT)
            else: packet("S1|%d|%04x…" % (k, int(hrand("fr", k, int(t * 3)) * 65535)), 1 - ph, wy + 62 - (k % 2) * 36, WHITE)
    # lock badge on wire center
    p = seg(t, 6.45, 6.95)
    if p > 0:
        lk = back(p, 2.2)
        cx, cy = 960, wy
        glow_paste(img, cx, cy, 240 * lk, GREEN, 0.7 * clamp01(p))
        d.ellipse((cx - 46 * lk, cy - 46 * lk, cx + 46 * lk, cy + 46 * lk), fill=(8, 10, 12), outline=GREEN_HOT, width=5)
        if p > 0.5:
            d.arc((cx - 20, cy - 30, cx + 20, cy + 12), 180, 360, fill=GREEN_HOT, width=6)
            d.rounded_rectangle((cx - 26, cy - 6, cx + 26, cy + 30), radius=7, fill=GREEN_HOT)
            d.ellipse((cx - 5, cy + 6, cx + 5, cy + 16), fill=(8, 10, 12))
    # attacker frame flying in from top and shattering
    if 7.15 <= t < 7.6:
        p = seg(t, 7.15, 7.52)
        px = 960 + 60 * math.sin(p * 3); py = lerp(330, wy - 30, p)
        w = 380
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dd = ImageDraw.Draw(ov)
        dd.rounded_rectangle((px - w / 2, py - 26, px + w / 2, py + 26), radius=12, fill=(30, 6, 9, 240), outline=RED_HOT + (255,), width=4)
        dd.text((px, py), "S1|0|deadbeef…  REPLAY", font=font(24, "bold"), fill=RED_HOT + (255,), anchor="mm")
        img.paste(ov.convert("RGB"), (0, 0), ov)
    if t >= 7.52:
        draw_sparks(img, t, 7.52, 960, wy - 20, n=54, colors=[RED_HOT, RED, WHITE], spread=1400, dur=1.1, seed=112)
        p2 = seg(t, 7.52, 7.72)
        paste_text(img, [[("BadTag", "box"), ("  connection dropped", "r")]], 50, 905, t, start=7.52, dur=0.16, rot=-2.0)
        paste_text(img, [[("wrong key  →  nothing opens.", "dim")]], 30, 1002, t, start=7.75, dur=0.2, pop=False)
    # captions under wire
    if 5.0 <= t < 6.4:
        txt(d, "H1 / H2 fresh nonces  →  salt  →  k_c2s, k_s2c", W // 2, 800, 26, GRAY, "reg", "mm")
        txt(d, "BLAKE3 derive-key", W // 2, 840, 22, DIM, "reg", "mm")
    if t >= 6.4:
        txt(d, "ChaCha20-Poly1305  ·  per-direction counters  ·  replay rejected", W // 2, 850, 26, GRAY, "reg", "mm")
    hud(img, t)
    return img

# ---------------------------------------------------------------- beat 2 (console)
def beat2(t):
    lt = t - T2
    img = new_bg(t, dust=0.6, glow=1.0)
    lines = [
        (0.00, 'bloodnet> list', WHITE, "cmd"),
        (0.42, '  w1  web-01  linux/x86_64  tasks=0', WHITE, "out"),
        (0.50, '  w2  web-01  linux/x86_64  tasks=0', WHITE, "out"),
        (0.58, '  w3  web-01  linux/x86_64  tasks=0', WHITE, "out"),
        (0.66, '  3 bot(s) online', GREEN, "ok"),
        (0.95, 'bloodnet> all id -un; uname -sr; echo hi-from-$(hostname)-$$', WHITE, "cmd"),
        (1.62, '[<] w1 #1 ok', GRAY, "dim"),
        (1.69, 'uid=1001(ops) gid=1001(ops) groups=1001(ops),27(sudo),990(docker)', WHITE, "out"),
        (1.77, 'Linux 6.8.0-51-generic', WHITE, "out"),
        (1.85, 'hi-from-web-01-247247', WHITE, "out"),
        (2.12, 'bloodnet> put w1 .../payload.txt /tmp/payload.txt', WHITE, "cmd"),
        (2.58, '[<] w1 #4 ok  ·  wrote 29 bytes to /tmp/payload.txt', GRAY, "dim"),
        (2.85, 'bloodnet> get w2 /tmp/hello.txt .../hello.roundtrip.txt', WHITE, "cmd"),
        (3.30, '[<] w2 #6 saved .../hello.roundtrip.txt (35 bytes)', GRAY, "dim"),
        (3.48, 'ROUNDTRIP IDENTICAL', GREEN, "ok"),
        (3.85, 'bloodnet> scan w1 127.0.0.1 1 65535', WHITE, "cmd"),
        (4.62, 'OPEN 127.0.0.1:2323   ·   :4444   ·   :6399   ·   :18080   ·   :19002   ·   :19003  (+3)', WHITE, "out"),
        (4.82, 'summary: scanned=65535 open=9 refused=65525 timeout=0 error=0 elapsed_ms=664.281 ports_per_sec=98655.6', GREEN, "ok"),
    ]
    flash = 1.0 if 13.50 <= t < 14.25 else 0.0
    terminal2(img, 120, 150, 1680, 790, "operator@c2 — telnet 127.0.0.1 2323 — authenticated", lines, t, T2 + 0.35, cps=135, size=25, flash=flash, pop=seg(t, T2, T2 + 0.22))
    draw_sparks(img, t, 13.57, 1300, 800, n=30, colors=[GREEN_HOT, WHITE, GREEN], spread=1000, dur=0.9, seed=121)
    # toasts sliding in over the console edge
    toast(img, 1620, 230, "3 bots online", "w1 · w2 · w3  linux/x86_64", t, T2 + 0.95, GREEN, icon="dot")
    toast(img, 1620, 310, "ROUNDTRIP IDENTICAL", "put → get · 35 bytes · sha match", t, T2 + 3.95, RED_HOT, icon="check")
    toast(img, 1620, 390, "98,655 ports/s", "65,535 scanned in 664 ms", t, T2 + 5.2, GREEN, icon="check")
    draw_drop(img, 960, 1012, 122, gaze=(0.0, -0.3), blink=1.0 if hrand("b2", int(t * 5)) < 0.15 else 0.0, tilt=7 * math.sin(t * 6))
    hud(img, t)
    return img

# ---------------------------------------------------------------- beat 3 (spreader)
def beat3(t):
    lt = t - T3
    img = new_bg(t, dust=0.6, glow=1.2)
    d = ImageDraw.Draw(img)
    paste_text(img, [[("It writes. It ", "w"), ("spreads.", "box")]], 96, 178, t, start=T3 + 0.06, dur=0.2, rot=-1.2)
    draw_sparks(img, t, 15.95, W * 0.46, 255, n=26, colors=[GREEN_HOT, RED_HOT, WHITE], spread=950, dur=0.8, seed=131)
    lines = [
        (0.00, 'bloodnet> redis w1 127.0.0.1:6399 probe', WHITE, "cmd"),
        (0.48, 'redis 127.0.0.1:6399 6.2.20  protected_configs=  dir=/var/lib/redis', WHITE, "out"),
        (0.88, 'bloodnet> redis w1 127.0.0.1:6399 keys ~/.ssh/authorized_keys pub.txt', WHITE, "cmd"),
        (1.46, 'redis authorized_keys -> ~/.ssh/authorized_keys: payload=98B', GREEN, "ok"),
        (1.58, 'restored=true key_deleted=true', GREEN, "ok"),
        (1.95, '$ ssh-keygen -l -f authorized_keys', WHITE, "cmd"),
        (2.42, '256 SHA256:iBLIXH2DwK3rimviGS11uJtwjCJ1IeSupKGtqxwPLTw', GREEN, "ok"),
        (2.50, 'bloodnet-demo (ED25519)', GREEN, "ok"),
        (2.95, 'bloodnet> harden w1', WHITE, "cmd"),
        (3.35, 'harden: comm="kworker/u8:1" dumpable=0 tracer_pid=0', WHITE, "out"),
        (3.72, 'bloodnet> persist w1', WHITE, "cmd"),
        (4.10, 'persist: vectors=5 changed=5 unchanged=0 failed=0', GREEN, "ok"),
    ]
    terminal2(img, 80, 290, 1040, 610, "w1 — redis RDB — harden — persist", lines, t, T3 + 0.3, cps=120, size=22, flash=(1.0 if 15.9 <= t < 16.5 or 18.3 <= t < 18.9 else 0.0), pop=seg(t, T3 + 0.06, T3 + 0.26))
    # right card: chain
    px, py, pw, ph = 1170, 290, 670, 610
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dd = ImageDraw.Draw(ov)
    dd.rounded_rectangle((px, py, px + pw, py + ph), radius=20, fill=(9, 11, 14, 240), outline=(52, 56, 66), width=2)
    dd.text((px + 34, py + 46), "RDB-write chain", font=font(28, "bold"), fill=WHITE, anchor="lm")
    dd.text((px + pw - 34, py + 47), "Redis 6.2.20", font=font(21, "reg"), fill=GRAY, anchor="rm")
    steps = ["PING  →  PONG", "CONFIG SET dir <target>", "CONFIG SET dbfilename authorized_keys", "CONFIG SET rdbcompression no", 'SET payload  "\\n\\nssh-ed25519 AAAA…\\n\\n"', "SAVE", "restore config  ·  DEL key"]
    for i, st in enumerate(steps):
        si = 0.55 + i * 0.34
        if lt < si: continue
        yy = py + 100 + i * 44
        okc = GREEN if lt >= si + 0.08 else GRAY
        dd.rounded_rectangle((px + 32, yy - 14, px + 58, yy + 12), radius=6, outline=okc, width=3)
        if lt >= si + 0.08:
            dd.line([(px + 37, yy), (px + 44, yy + 7), (px + 54, yy - 8)], fill=okc, width=4, joint="curve")
        dd.text((px + 74, yy), st, font=font(22, "bold"), fill=WHITE if lt >= si + 0.08 else GRAY, anchor="lm")
    # file card inside right panel
    fy = py + 430
    if lt > 2.6:
        p = seg(lt, 2.6, 3.1)
        dd.rounded_rectangle((px + 28, fy, px + pw - 28, fy + 150), radius=14, fill=(14, 16, 20, 245), outline=mix(GRAY, GREEN_HOT, p), width=3)
        dd.text((px + 48, fy + 28), "~/.ssh/authorized_keys", font=font(22, "bold"), fill=WHITE, anchor="lm")
        dd.text((px + 48, fy + 62), "REDIS0009…junk…", font=font(19, "reg"), fill=DIM, anchor="lm")
        hl = mix(DIM, GREEN_HOT, clamp01(seg(lt, 2.9, 3.3)))
        dd.text((px + 48, fy + 92), "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5…  bloodnet-demo", font=font(19, "bold"), fill=hl, anchor="lm")
        dd.text((px + 48, fy + 122), "…junk… 0xFF+crc64", font=font(19, "reg"), fill=DIM, anchor="lm")
        if lt > 3.0:
            dd.text((px + pw - 48, fy + 28), "VALID ✓", font=font(20, "bold"), fill=GREEN_HOT, anchor="rm")
    img.paste(ov.convert("RGB"), (0, 0), ov)
    # little drop inspector
    draw_drop(img, 1800, 990, 112, gaze=(-0.9, -0.3), blink=1.0 if hrand("b3", int(t * 5)) < 0.15 else 0.0, tilt=-6 * math.sin(t * 5))
    hud(img, t)
    return img

# ---------------------------------------------------------------- beat 4 (engines)
def beat4(t):
    img = new_bg(t, dust=0.5, glow=1.2)
    d = ImageDraw.Draw(img)
    if t < 23.3:
        lt = t - T4
        paste_text(img, [[("Every port. ", "w"), ("0.66 s.", "box")]], 92, 176, t, start=T4 + 0.1, dur=0.2, rot=-1.2)
        # scanner grid left
        cols, rows = 46, 26
        gx0, gy0, dx, dy = 96, 380, 23, 18
        sy = gy0 + int(eo(seg(lt, 0.35, 1.35)) * (rows * dy + 10))
        for r in range(rows):
            for c in range(cols):
                idx = r * cols + c; h = hrand("pg", idx)
                x = gx0 + c * dx + (7 if r % 2 else 0); y = gy0 + r * dy
                if y < sy and h < 0.78:
                    fl = hrand("pgf", idx, int(t * 6))
                    col = mix(BG, RED_HOT if hrand("pgc", idx) < 0.5 else WHITE, 0.3 + 0.55 * fl)
                    rr = 1.8 + 2.0 * hrand("pgr", idx)
                    d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=col)
                else:
                    d.ellipse((x - 1.2, y - 1.2, x + 1.2, y + 1.2), fill=(26, 26, 30))
        if lt < 1.6:
            d.line((80, sy, 1140, sy), fill=mix(BG, RED_HOT, 0.7), width=2)
            glow_paste(img, 610, sy, 500, RED_HOT, 0.25)
        # open markers with callout boxes
        opens = [(39, 12, "2323"), (22, 6, "4444"), (30, 21, "6399"), (35, 4, "18080")]
        for k, (c, r, lab) in enumerate(opens):
            stt = T4 + 0.85 + k * 0.16
            if t >= stt:
                x = gx0 + c * dx + (7 if r % 2 else 0); y = gy0 + r * dy
                p = back(seg(t, stt, stt + 0.2), 2.2)
                rr = 9 + 3 * math.sin(t * 9 + k)
                d.ellipse((x - rr, y - rr, x + rr, y + rr), outline=RED_HOT, width=3)
                d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=WHITE)
                box_w = 132; bx = x + 26; by = y - 18
                d.rounded_rectangle((bx, by, bx + box_w * min(1.0, p), by + 36), radius=8, fill=(210, 20, 32), outline=(255, 120, 128), width=2)
                if p > 0.6:
                    txt(d, "OPEN:" + lab, bx + 12, by + 19, 21, WHITE, "bold", "lm")
        # right stats
        val = int(98655 * eio(seg(lt, 0.35, 1.5)))
        paste_text(img, [[(f"{val:,}", "r")]], 150, 470, t, start=T4 + 0.35, dur=0.2, cx=1490)
        paste_text(img, [[("ports / second", "w")]], 44, 590, t, start=T4 + 0.75, dur=0.2, pop=False, cx=1490)
        for k, (s, col) in enumerate([("65,535 ports scanned", WHITE), ("664 ms wall  ·  0 errors", GRAY), ("2048 connects in flight", WHITE), ("banner grabbed: telnet admin", GREEN_HOT)]):
            if lt > 1.35 + k * 0.16:
                p = seg(lt, 1.35 + k * 0.16, 1.55 + k * 0.16)
                txt(d, ("> " if col == GREEN_HOT else "· ") + s, 1280, 650 + k * 42, 26, col, "bold" if col == GREEN_HOT else "reg", "lm")
        draw_sparks(img, t, 21.3, 1490, 520, n=30, colors=[RED_HOT, WHITE], spread=950, dur=0.8, seed=141)
        draw_drop(img, 1790, 920, 150, gaze=(-0.8 + 0.8 * seg(lt, 0.4, 1.3), 0.2), blink=1.0 if hrand("b4a", int(t * 6)) < 0.15 else 0.0, tilt=8 * math.sin(t * 8))
    else:
        lt = t - 23.3
        paste_text(img, [[("Then it ", "w"), ("hits hard.", "box")]], 92, 170, t, start=23.3 + 0.02, dur=0.2, rot=1.2)
        cards = [
            (110, "UDP FLOOD", 472832, "pps", "512 B payload · 230.9 MiB/s", RED_HOT, 0.22, "udp"),
            (700, "TCP CONNECT", 39372, "conn/s", "2048 in flight · 0 failures", WHITE, 0.44, "tcp"),
            (1290, "HTTP GET", 76929, "req/s", "16 conns × pipeline 16", GREEN_HOT, 0.66, "http"),
        ]
        for ci, (cx, name, target, unit, sub, col, off, storm) in enumerate(cards):
            st = T4 + 3.7 + off  # 23.3 + off
            pp = seg(t, st, st + 0.26)
            if pp <= 0: continue
            s = back(pp, 2.0)
            x0 = cx; y0 = 330 + int((1 - s) * 500); cw = 520; ch = 480
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dd = ImageDraw.Draw(ov)
            dd.rounded_rectangle((x0, y0, x0 + cw, y0 + ch), radius=22, fill=(10, 12, 16, 242), outline=col + (230,), width=4)
            glow_paste(ov, x0 + cw // 2, y0 + 130, 520, col, 0.20)
            dd.text((x0 + 34, y0 + 44), name, font=font(34, "bold"), fill=WHITE, anchor="lm")
            dd.text((x0 + cw - 34, y0 + 45), f"0{ci + 1}", font=font(26, "reg"), fill=DIM, anchor="rm")
            # storm particles in lower half (animated inside card)
            rnd_seed = ci * 100
            for k in range(34):
                if storm == "udp":
                    ph = (hrand("s", storm, k) + t * (0.5 + 0.7 * hrand("sp", storm, k))) % 1.0
                    px = x0 + 30 + ph * (cw - 60); py = y0 + 250 + (hrand("sy", k) - 0.5) * 60 + 12 * math.sin(t * 9 + k)
                elif storm == "tcp":
                    kk = (k + int(t * 4)) % 34
                    px = x0 + 30 + hrand("s", storm, kk) * (cw - 60); py = y0 + 300 + (hrand("sy", storm, kk) - 0.5) * 150
                else:
                    ph = (hrand("s", storm, k) + t * (1.0 + hrand("sp", storm, k))) % 1.0
                    px = x0 + cw - 30 - ph * (cw - 60); py = y0 + 238 + ((k % 7) * 22) + 5 * math.sin(t * 11 + k)
                a = 0.25 + 0.5 * hrand("sa", k)
                rr = 2 + 2.5 * hrand("sr", k)
                dd.ellipse((px - rr, py - rr, px + rr, py + rr), fill=mix((10, 12, 16), col, a) + (255,))
            # big counter
            cp = seg(t, st + 0.12, st + 0.75)
            val = int(target * (eio(cp) if cp > 0 else 0))
            dd.text((x0 + 34, y0 + 128), f"{val:,}", font=font(72, "bold"), fill=WHITE + (255,), anchor="lm")
            dd.text((x0 + 36, y0 + 204), unit, font=font(32, "bold"), fill=col + (255,), anchor="lm")
            dd.text((x0 + 36, y0 + 250), sub, font=font(22, "reg"), fill=GRAY + (255,), anchor="lm")
            # progress bar
            bp = eio(cp)
            dd.rounded_rectangle((x0 + 36, y0 + ch - 42, x0 + cw - 36, y0 + ch - 26), radius=8, fill=(32, 34, 40, 255))
            if bp > 0.02:
                dd.rounded_rectangle((x0 + 36, y0 + ch - 42, x0 + 36 + int((cw - 72) * bp), y0 + ch - 26), radius=8, fill=col + (255,))
            img.paste(ov.convert("RGB"), (0, 0), ov)
            if pp > 0.2:
                draw_sparks(img, t, st + 0.26, x0 + cw // 2, y0 + 300, n=20, colors=[col, WHITE], spread=700, dur=0.6, seed=142 + ci)
        txt(d, "standalone loopback benchmarks · shared 4-vCPU host · development runs", W // 2, 905, 24, DIM, "reg", "mm")
        draw_drop(img, 960, 975, 132, gaze=(math.sin(t * 5) * 0.8, -0.2), blink=1.0 if hrand("b4b", int(t * 6)) < 0.15 else 0.0, tilt=8 * math.sin(t * 7))
    hud(img, t)
    return img

# ---------------------------------------------------------------- beat 5 (13,314)
def beat5(t):
    lt = t - T5
    img = new_bg(t, dust=0.8, accent=RED)
    d = ImageDraw.Draw(img)
    val = int(13314 * eio(seg(lt, 0.08, 0.82)))
    size = int(340 * (0.86 + 0.14 * back(seg(lt, 0.0, 0.25), 2.0)))
    txt(d, f"{val:,}", W // 2, 400, size, WHITE, "bold", "mm")
    if lt < 0.92:
        bw = int(W * 0.46 * seg(lt, 0.08, 0.84))
        d.rectangle((W // 2 - bw // 2, 620, W // 2 + bw // 2, 632), fill=RED_HOT)
    paste_text(img, [[("lines of Blood. ", "w"), ("No C.", "box")]], 100, 760, t, start=T5 + 0.55, dur=0.22, rot=-1.5)
    draw_sparks(img, t, 28.2, W * 0.52, 400, n=34, colors=[RED_HOT, WHITE], spread=1200, dur=0.9, seed=151)
    txt(d, "49/49 tests  ·  1 package  ·  1.5 MB static binary", W // 2, 900, 32, GRAY, "reg", "mm")
    for k in range(2):
        x = 250 if k == 0 else 1690
        draw_drop(img, x, 900 + 20 * math.sin(t * 5 + k), 160, gaze=(math.sin(t * 5 + k), -0.2), blink=1.0 if hrand("b5", k, int(t * 4)) < 0.14 else 0.0, tilt=10 * math.sin(t * 4 + k * 2), squash=1 + 0.06 * math.sin(t * 8 + k))
    hud(img, t)
    return img

# ---------------------------------------------------------------- beat 6 (end card)
def beat6(t):
    lt = t - T6
    img = new_bg(t, dust=0.6, glow=1.6, accent=RED)
    glow_paste(img, W * 0.5, H * 0.45, 1600, RED, 0.22)
    p = seg(lt, 0.0, 0.4)
    dy = (1 - back(p, 1.8)) * 520
    bounce = abs(math.sin(lt * 5.5)) * 24 * (1 - 0.5 * seg(lt, 0.8, 3.2))
    draw_drop(img, 322, 462 + dy - bounce, 320, gaze=(0.85, 0.04 * math.sin(lt * 5)), blink=1.0 if (0.4 < lt % 1.3 < 0.5) else 0.0, tilt=6 * math.sin(lt * 3.0), squash=1 + 0.05 * math.sin(lt * 9))
    paste_text(img, [[("bloodnet", "w")]], 204, 438, t, start=T6 + 0.03, dur=0.24, cx=1072, rot=-1.0)
    pc = seg(lt, 0.78, 1.08)
    if pc > 0:
        s = int(170 * back(pc, 2.3))
        ck = F.A["check"].resize((max(2, s), max(2, s)), Image.LANCZOS)
        img.paste(ck, (1548, 296), ck)
        draw_sparks(img, t, T6 + 0.78, 1633, 386, n=26, colors=[GREEN_HOT, WHITE, GREEN], spread=760, dur=0.8, seed=161)
    paste_text(img, [[("The first botnet written in Blood.", "w")]], 58, 664, t, start=T6 + 0.5, dur=0.24)
    paste_text(img, [[("Built in Blood. ", "dim"), ("So is this film.", "g")]], 36, 748, t, start=T6 + 0.95, dur=0.24, pop=False)
    txt(ImageDraw.Draw(img), "MIT  ·  docs/demo.mp4  ·  docs/film/  ·  49/49 tests", W // 2, 1008, 24, DIM, "reg", "mm")
    # late-arriving drops
    for k in range(3):
        st = T6 + 0.45 + k * 0.18
        pp = seg(t, st, st + 0.35)
        if pp <= 0: continue
        x = [190, 1730, 1580][k] + 28 * math.sin(t * 4 + k)
        y = [842, 850, 912][k] + (1 - back(pp, 1.7)) * 620 - abs(math.sin(t * 6 + k)) * 34
        draw_drop(img, x, y, [170, 150, 122][k], gaze=(math.sin(t * 5 + k), 0.2 * math.cos(t * 4 + k)), blink=1.0 if hrand("b6", k, int(t * 3)) < 0.12 else 0.0, tilt=12 * math.sin(t * 3.4 + k), squash=1 + 0.08 * math.sin(t * 8 + k))
    hud(img, t, alpha=0.55)
    return img

BEATS = [(T0, beat0), (T1, beat1), (T2, beat2), (T3, beat3), (T4, beat4), (T5, beat5), (T6, beat6)]

def render_frame(idx):
    t = idx / FPS
    fn = BEATS[0][1]
    for (st, f) in BEATS:
        if t >= st: fn = f
    img = fn(t)
    # end-card HUD is dimmer; global fade handled by finish_frame (which uses F's fade windows? it uses module DUR in film) -> call parts manually
    img = F.camera(img, t)
    gs = 0.0
    for (a, b, strength, prob) in GLITCH_WINDOWS:
        if a <= t < b and hrand("g", idx, int(a * 10)) < prob:
            gs = max(gs, strength)
    if gs > 0: img = F.glitch(img, idx, gs)
    from PIL import ImageChops
    for (ht, dur, col, strength) in F.FLASHES:
        dt = t - ht
        if 0 <= dt < 0.09 and dt < dur:
            dx = int(6 * (1 - dt / 0.09) * max(1.0, strength * 2))
            if dx >= 1: img = F.rgb_split(img, dx)
            a = strength * (1 - dt / 0.09) ** 2
            img = Image.blend(img, Image.new("RGB", (W, H), col), min(0.75, a))
    gr2 = ImageChops.offset(F.A["grain"], idx * 37 % W, idx * 53 % H)
    img = img.convert("RGBA"); img.alpha_composite(gr2); img = img.convert("RGB")
    fade = min(seg(t, 0.0, 0.3), 1 - seg(t, DUR - 0.8, DUR - 0.06))
    if fade < 0.999:
        img = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), img, fade)
    return img

def render_still(t, path):
    idx = int(t * FPS)
    Image.frombytes("RGB", (W, H), render_frame(idx).tobytes()).save(path, quality=92)

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "full"
    F.init_assets()
    if mode == "stills":
        outdir = os.path.join(BASE, "stills"); os.makedirs(outdir, exist_ok=True)
        times = [0.7, 1.3, 2.0, 2.8, 3.5, 4.4, 5.5, 6.9, 7.4, 7.9, 9.0, 10.4, 11.8, 12.6, 13.6, 15.2, 16.4, 17.6, 18.8, 19.4, 20.6, 21.6, 22.9, 23.9, 24.9, 26.6, 28.3, 29.6, 31.0, 32.2, 33.4, 35.0]
        for i, t in enumerate(times):
            render_still(t, os.path.join(outdir, f"s_{i:02d}_{t:.1f}.jpg"))
        print("stills", len(times))
        return
    from multiprocessing import Pool
    ff = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
    out = os.environ.get("VIDEO_OUT") or os.path.join(BASE, "video_only.mp4")
    cmd = [ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    workers = int(os.environ.get("FILM_WORKERS", "0")) or min(8, os.cpu_count() or 4)
    with Pool(workers) as pool:
        for k, img in enumerate(pool.imap(render_frame, range(NFRAMES), chunksize=3)):
            proc.stdin.write(img.tobytes())
            if k % 240 == 0: print(f"frame {k}/{NFRAMES} {time.time()-t0:.1f}s", flush=True)
    proc.stdin.close(); proc.wait()
    print("video done", round(time.time() - t0, 1), "rc", proc.returncode)

if __name__ == "__main__":
    main()
