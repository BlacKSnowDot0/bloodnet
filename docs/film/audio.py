#!/usr/bin/env python3
"""Soundtrack for bloodnet film v2 (36 s, 120 BPM, 48 kHz stereo)."""
import numpy as np, math, wave, random

SR = 48000; DUR = 36.0; N = int(DUR * SR)
rng = np.random.default_rng(2026)
L = np.zeros(N); R = np.zeros(N)
BEAT = 0.5; STEP = 0.125

def add(sig, start, gain=1.0, pan=0.0):
    i0 = int(max(0.0, start) * SR)
    if i0 >= N: return
    n = min(len(sig), N - i0)
    gl = gain * math.cos((pan + 1) * math.pi / 4); gr = gain * math.sin((pan + 1) * math.pi / 4)
    L[i0:i0 + n] += sig[:n] * gl; R[i0:i0 + n] += sig[:n] * gr

def tt(d): return np.arange(int(d * SR)) / SR
def nz(n): return rng.standard_normal(n)
def filt(x, k=16): return np.convolve(x, np.ones(k) / k, mode="same")

def kick(amp=1.0):
    t = tt(0.40)
    f = 44 + 100 * np.exp(-t * 30)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return (np.sin(ph) * np.exp(-t * 12) + np.exp(-t * 900) * 0.35 * nz(len(t))) * amp

def subdrop(amp=1.0):
    t = tt(0.9); f = 38 + 30 * np.exp(-t * 5); ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 4.2) * amp

def boom(amp=1.0):
    t = tt(1.5); f = 32 + 74 * np.exp(-t * 15); ph = 2 * np.pi * np.cumsum(f) / SR
    low = np.sin(ph) * np.exp(-t * 3.2)
    mid = np.sin(2 * np.pi * 90 * t) * np.exp(-t * 13) * 0.4
    burst = filt(nz(len(t)), 26) * np.exp(-t * 10) * 1.1
    return (low * 0.95 + mid + burst * 0.55) * amp

def snare(amp=1.0):
    t = tt(0.26); n = nz(len(t)); n = n - np.concatenate([[0], n[:-1]])
    return (n * np.exp(-t * 25) * 0.75 + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 34) * 0.5) * amp

def hat(amp=1.0, decay=105.0):
    t = tt(0.085); n = nz(len(t)); n = n - np.concatenate([[0], n[:-1]]); n = n - np.concatenate([[0], n[:-1]])
    return n * np.exp(-t * decay) * amp

def crash(amp=1.0):
    t = tt(1.1); n = nz(len(t)); n = n - np.concatenate([[0], n[:-1]])
    return n * np.exp(-t * 4.5) * amp * 0.6

def bass_note(freq, dur, amp=1.0):
    t = tt(dur)
    saw = 2 * ((freq * t) % 1.0) - 1
    sig = saw * 0.55 + np.sign(np.sin(2 * np.pi * freq * t)) * 0.18 + np.sin(2 * np.pi * freq * t) * 0.5
    env = np.minimum(1.0, t / 0.006) * np.exp(-t * 3.0) * (1 - np.exp(-np.maximum(0, dur - t) * 120))
    return np.tanh(sig * 1.5) * env * amp

def pluck(freq, dur=0.34, amp=1.0):
    t = tt(dur)
    sig = np.sin(2 * np.pi * freq * t) + 0.4 * np.sin(2 * np.pi * freq * 2 * t) * np.exp(-t * 18) + 0.25 * np.sin(2 * np.pi * freq * 3 * t) * np.exp(-t * 26)
    return sig * np.minimum(1.0, t / 0.004) * np.exp(-t * 11) * amp

def bell(freq, dur=2.3, amp=1.0):
    t = tt(dur); out = np.zeros(len(t))
    for ratio, a, d in [(1.0, 1.0, 2.8), (2.76, 0.45, 4.2), (5.40, 0.22, 6.5), (8.93, 0.10, 9.0)]:
        out += a * np.sin(2 * np.pi * freq * ratio * t) * np.exp(-t * d)
    return out * np.minimum(1.0, t / 0.002) * amp

def riser(dur, amp=1.0, base=160.0):
    t = tt(dur); p = t / dur
    f = base * (1 + 6.0 * p ** 2)
    chirp = np.sin(2 * np.pi * np.cumsum(f) / SR) * p ** 1.6 * 0.35
    return (chirp + nz(len(t)) * p ** 2.6 * 0.35) * amp

def tick(amp=1.0):
    t = tt(0.02); f = 1600 + 1100 * rng.random()
    return (np.sin(2 * np.pi * f * t) * np.exp(-t * 400) + nz(len(t)) * np.exp(-t * 700) * 0.4) * amp

def pad(freqs, dur, amp=1.0):
    t = tt(dur); out = np.zeros(len(t))
    for i, f in enumerate(freqs):
        det = 1 + (i - 1) * 0.002
        out += np.sin(2 * np.pi * f * det * t) + 0.35 * np.sin(2 * np.pi * f * 2 * det * t + i) + 0.18 * np.sin(2 * np.pi * f * 3 * det * t)
    env = np.minimum(1.0, t / 0.5) * np.minimum(1.0, (dur - t) / 0.4)
    return out * env * amp / len(freqs)

# ------------------------------------------------------------------ drums & bass (3.5 .. 35.2)
kick_env = np.zeros(N)
beat_times = [3.5 + i * BEAT for i in range(64)]
for i, bt in enumerate(beat_times):
    if bt > 35.0: break
    add(kick(1.0), bt, gain=0.70)
    i0 = int(bt * SR); n = min(int(0.26 * SR), N - i0)
    if n > 0: kick_env[i0:i0 + n] = np.maximum(kick_env[i0:i0 + n], np.exp(-np.arange(n) / SR * 13))
for i, bt in enumerate(beat_times):
    if i % 2 == 1 and bt < 35.0:
        add(snare(1.0), bt, gain=0.27, pan=0.05)
step = STEP; k = 0; bt = 3.5
while bt < 35.2:
    hi_energy = (14.5 <= bt < 27.4) or (30.4 <= bt < 34.8)
    acc = (0.15 if k % 4 == 2 else (0.075 if k % 4 == 0 else 0.05)) * (1.25 if hi_energy else 1.0)
    if hi_energy and k % 8 == 6: acc = 0.20; decay = 55
    else: decay = 110
    add(hat(acc, decay), bt, gain=1.0, pan=0.35 * math.sin(k))
    bt += step; k += 1
# snare rolls into boundaries
for (bnd, ln) in [(3.4, 0.5), (8.4, 0.5), (14.6, 0.75), (19.6, 0.5), (23.3, 0.5), (27.4, 0.75), (30.4, 0.75)]:
    n = int(ln / 0.0625)
    for j in range(n):
        x = bnd - ln + j * 0.0625
        add(snare(1.0), x, gain=0.10 + 0.22 * (j / max(1, n - 1)), pan=0.0)
# crashes on section starts
for (ct, g) in [(3.4, 0.32), (8.4, 0.26), (14.6, 0.3), (19.6, 0.3), (23.3, 0.24), (30.4, 0.36)]:
    add(crash(1.0), ct, gain=g, pan=0.1)

roots = [55.0, 55.0, 65.41, 49.0, 55.0, 55.0, 73.42, 82.41, 55.0, 55.0, 65.41, 49.0, 55.0, 55.0, 73.42, 82.41, 55.0, 55.0, 65.41, 49.0]
bass_mix = np.zeros(N); b = 3.5; bi = 0
while b < 35.0:
    f = roots[int((b - 3.5) // 2.0) % len(roots)]
    hi = (14.5 <= b < 27.4) or (b >= 30.4)
    pat = [0, 0, 0, 12, 0, 0, 7, 0] if (bi // 8) % 2 == 0 else [0, 0, 12, 0, 0, 7, 0, 12]
    ff = f * (2 ** ((pat[bi % 8] + (12 if hi and bi % 8 == 5 else 0)) / 12.0))
    note = bass_note(ff, BEAT / 2 * 0.92, 1.0)
    i0 = int(b * SR)
    if i0 < N:
        n = min(len(note), N - i0); bass_mix[i0:i0 + n] += note[:n]
    b += BEAT / 2; bi += 1
bass_mix *= (1 - 0.55 * kick_env)
add(bass_mix, 0.0, gain=0.35)

# pads
chords = [
    (0.0, 3.4, [55.0, 110.0, 164.81, 220.0], 0.26),
    (3.4, 2.6, [110.0, 164.81, 220.0, 261.63], 0.18),
    (6.0, 2.4, [98.0, 146.83, 220.0, 261.63], 0.18),
    (8.4, 3.1, [110.0, 164.81, 220.0, 329.63], 0.18),
    (11.5, 3.1, [110.0, 164.81, 261.63, 329.63], 0.18),
    (14.6, 2.5, [130.81, 196.0, 261.63, 329.63], 0.18),
    (17.1, 2.5, [98.0, 146.83, 220.0, 261.63], 0.18),
    (19.6, 3.7, [110.0, 164.81, 220.0, 261.63, 329.63], 0.19),
    (23.3, 4.1, [98.0, 146.83, 220.0, 261.63, 293.66], 0.19),
    (27.4, 3.0, [110.0, 164.81, 220.0, 261.63, 329.63], 0.22),
    (30.4, 4.4, [110.0, 164.81, 220.0, 261.63, 329.63, 440.0], 0.26),
]
for (st, du, fr, gn) in chords:
    sig = pad(fr, du, 1.0); i0 = int(st * SR); n = min(len(sig), N - i0)
    if n > 0:
        pe = kick_env[i0:i0 + n]
        p = sig[:n] * (1 - 0.35 * pe) * gn
        L[i0:i0 + n] += p * 0.95; R[i0:i0 + n] += np.roll(p, 110) * 0.95

# arps / plucks
arp = [440.0, 523.25, 659.25, 587.33, 880.0, 659.25, 523.25, 493.88]
for (a, bnd, gain, octave) in [(3.4, 8.3, 0.11, 0), (8.4, 14.5, 0.10, 0), (14.6, 19.5, 0.11, 1), (19.6, 23.2, 0.12, 1), (23.3, 27.3, 0.12, 1), (27.4, 30.3, 0.12, 0), (30.4, 34.8, 0.11, 1)]:
    x = a; k = 0
    while x < bnd:
        f = arp[(k * 3 + k // 8) % len(arp)] * ((2 * octave) if octave else 1.0)
        sig = pluck(f, 0.33, 1.0)
        pan = 0.6 if k % 2 == 0 else -0.6
        add(sig, x, gain=gain, pan=pan)
        add(sig, x + 0.1875, gain=gain * 0.4, pan=-pan)
        add(sig, x + 0.375, gain=gain * 0.18, pan=pan)
        x += STEP; k += 1

# intro heartbeat
for ht in (0.12, 0.55, 0.95, 1.45, 1.85):
    add(subdrop(1.0), ht, gain=0.75 if ht < 1.5 else 0.5)

# risers before cuts
for bnd in [3.4, 5.0, 6.4, 8.4, 14.6, 19.6, 23.3, 27.4, 30.4]:
    add(riser(0.55, 1.0, 150 + 20 * (int(bnd) % 3)), bnd - 0.55, gain=0.30)
add(riser(1.0, 1.0, 240), 29.4, gain=0.34)

# impacts
HITS = [(0.86, 0.35), (2.62, 0.95), (2.92, 0.2), (3.02, 0.2), (3.12, 0.2), (3.22, 0.2), (3.4, 0.8),
        (4.75, 0.4), (5.3, 0.5), (6.05, 0.5), (7.0, 0.75), (7.52, 0.95), (8.4, 0.8), (9.4, 0.35),
        (12.23, 0.5), (13.57, 0.9), (14.6, 0.85), (15.95, 0.6), (17.05, 0.6), (18.35, 0.5), (19.6, 0.85),
        (20.25, 0.55), (21.3, 0.75), (23.3, 0.95), (23.52, 0.55), (23.74, 0.55), (23.96, 0.55),
        (24.3, 0.5), (24.52, 0.5), (24.74, 0.75), (27.4, 0.9), (28.2, 0.85), (30.4, 1.3), (31.2, 0.65), (31.9, 0.5)]
for (ht, gn) in HITS:
    add(boom(1.0), ht, gain=0.50 * gn)

# bells
add(bell(1318.51, 1.0, 1.0), 7.0, gain=0.16, pan=0.2)
add(bell(1567.98, 1.0, 1.0), 13.57, gain=0.18, pan=-0.2)
add(bell(1760.0, 0.9, 1.0), 17.05, gain=0.15, pan=0.15)
for j, f in enumerate([880.0, 1318.51, 1760.0]):
    add(bell(f, 2.6, 1.0), 30.4 + j * 0.012, gain=0.28, pan=(j - 1) * 0.4)
for j, f in enumerate([880.0, 1318.51, 1760.0]):
    add(bell(f, 2.2, 1.0), 31.2 + j * 0.012, gain=0.26, pan=(j - 1) * 0.4)
for j in range(8):
    add(bell(1760.0 * (2 ** ((j * 5) / 12.0)), 0.5, 1.0), 31.6 + j * 0.055, gain=0.10, pan=(-1) ** j * 0.6)

# glitch: BadTag 7.52..8.05, cards 23.3..24.0 stutter
def glitch_burst(t0, dur, gain, seed):
    tg = tt(dur)
    r = np.random.default_rng(seed)
    gate = (np.sin(2 * np.pi * 31.0 * tg + seed) > 0.1).astype(np.float64)
    st = r.standard_normal(len(tg)) * 0.5 + np.sign(np.sin(2 * np.pi * (300 + 620 * ((tg * 19) % 1)) * tg)) * 0.35 + np.sin(2 * np.pi * 60.0 * tg) * 0.6
    return st * gate * np.minimum(1.0, tg / 0.008) * np.minimum(1.0, (dur - tg) / 0.03)
add(glitch_burst(7.52, 0.52, 1.0, 5), 7.52, gain=0.32, pan=-0.15)
add(glitch_burst(23.30, 0.14, 1.0, 9), 23.30, gain=0.20, pan=0.2)
add(glitch_burst(14.58, 0.10, 1.0, 11), 14.58, gain=0.18, pan=-0.2)
add(glitch_burst(27.38, 0.10, 1.0, 13), 27.38, gain=0.18, pan=0.15)

# typing ticks
r2 = random.Random(77)
for (a, bnd, rate) in [(8.75, 13.45, 22), (14.9, 19.05, 20), (10.6, 12.4, 12)]:
    x = a
    while x < bnd:
        add(tick(1.0), x, gain=0.05 * (0.6 + 0.6 * r2.random()), pan=r2.uniform(-0.5, 0.5))
        x += (1.0 / rate) * (0.55 + 0.9 * r2.random())

# final chord swell
add(pad([110.0, 164.81, 220.0, 261.63, 329.63, 440.0], 4.6, 1.0), 30.4, gain=0.40)

# ------------------------------------------------------------------ mix & master
x = np.stack([L, R], axis=1)
# simple stereo room delays
d1 = int(0.1875 * SR); d2 = int(0.375 * SR)
wet = np.zeros_like(x)
wet[d1:] += x[:-d1, ::-1] * 0.16
wet[d2:] += x[:-d2] * 0.08
x = x + wet
t = np.arange(N) / SR
env = np.minimum(1.0, t / 0.06) * np.clip((DUR - 0.05 - t) / 0.9, 0, 1)
x *= env[:, None]
x -= x.mean(axis=0, keepdims=True)
x = x - np.concatenate([np.zeros((1, 2)), x[:-1]], axis=0) * 0.12
x = np.tanh(x * 1.15) / math.tanh(1.15)
x = x / np.max(np.abs(x)) * 0.94
print("rms_db", round(20 * math.log10(float(np.sqrt(np.mean(x ** 2)))), 2))
pcm = (x * 32767.0).astype(np.int16)
import os, sys
_out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "audio.wav")
with wave.open(_out, "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
print("wrote", _out, len(pcm) / SR)
