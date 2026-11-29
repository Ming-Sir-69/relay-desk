"""Relay Desk edition 03 - "Steady Hand".

44.000 s, 120 BPM, 4/4, 22 bars, G minor (Dorian colour at the end).
Lead: muted TX81Z FM electric piano (VCSL, CC0 samples, soft layers only).
Groove: dry acoustic kit from VCSL (gated concert bass drum, snare, cross-stick,
snare taps, darkened closed hi-hat, small shaker) plus a synthesised legato bass.
Glue: synthesised drawbar organ with a slow rotary.

Usage:  ai-python score.py [out.wav] [--stems DIR]
"""
import json
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 48000
DUR = 44.0
N = int(SR * DUR)
BAR = 2.0
STEP = BAR / 16
SWING = 0.006
LEAD = 0.015
rng = np.random.default_rng(20261129)


def T(bar, step=0.0):
    t = bar * BAR + step * STEP - LEAD
    if abs(step - round(step)) < 1e-9 and int(round(step)) % 2 == 1:
        t += SWING
    return t


# ---------------------------------------------------------------- utilities

def load(path):
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
        capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
    env = np.abs(x).max(1)
    on = int(np.argmax(env > env.max() * 0.05))
    return x[max(0, on - int(0.002 * SR)):]


def spectral(x, fn):
    n = len(x)
    nfft = 1 << int(np.ceil(np.log2(n)))
    f = np.fft.rfftfreq(nfft, 1 / SR)
    h = fn(np.maximum(f, 1e-3))
    X = np.fft.rfft(x, nfft, axis=0)
    if x.ndim == 2:
        h = h[:, None]
    return np.fft.irfft(X * h, nfft, axis=0)[:n]


def lp(fc, order=2):
    return lambda f: 1 / np.sqrt(1 + (f / fc) ** (2 * order))


def hp(fc, order=2):
    return lambda f: 1 / np.sqrt(1 + (fc / f) ** (2 * order))


def bell(fc, gain_db, width_oct):
    def h(f):
        d = np.log2(f / fc) / width_oct
        return 10 ** (gain_db * np.exp(-0.5 * d * d) / 20)
    return h


def chain(*fns):
    def h(f):
        out = np.ones_like(f)
        for fn in fns:
            out = out * fn(f)
        return out
    return h


def pan(mono_or_st, p):
    x = mono_or_st if mono_or_st.ndim == 2 else np.stack([mono_or_st, mono_or_st], 1)
    th = (p + 1) * np.pi / 4
    return x * np.array([np.cos(th), np.sin(th)]) * np.sqrt(2)


def add(buf, x, t):
    i = int(round(t * SR))
    if i >= len(buf):
        return
    if i < 0:
        x = x[-i:]
        i = 0
    n = min(len(x), len(buf) - i)
    buf[i:i + n] += x[:n]


def db(v):
    return 20 * np.log10(max(v, 1e-12))


def hum(ms):
    return rng.normal(0, ms / 1000)


# ---------------------------------------------------------------- samples

SMP = os.path.join(HERE, "samples")
EP = {}
for name, midi in (("C", 0), ("E", 4), ("Gs", 8)):
    for octv in (2, 3, 4, 5):
        for v in (1, 2):
            x = load(os.path.join(SMP, "ep", f"FMPiano_{name}{octv}_vl{v}.wav"))
            rms = np.sqrt((x[: int(0.4 * SR)] ** 2).mean())
            EP[(12 * (octv + 1) + midi, v)] = x / rms * 0.05
EP_ROOTS = sorted({k[0] for k in EP})


def kit(name):
    x = load(os.path.join(SMP, "kit", name + ".wav"))
    return x / np.abs(x).max()


KICK = [kit(f"BDrumNew_hit_v{v}_rr{r}_Sum") for v in (3, 5) for r in (1, 2)]
SNARE = {v: [kit(f"Snare3M_HitSN_v{v}_rr{r}_Mid") for r in (1, 2)] for v in (2, 3, 4, 5)}
XSTICK = [kit(f"Snare3M_Xstick_v2_rr{r}_Mid") for r in (1, 2)]
TAPS = [kit(f"Snare3M_taps_v4_rr{r}_Mid") for r in (1, 2)]
HAT = {v: [kit(f"HiHat_HitC_v{v}_rr{r}_Mid") for r in (1, 2)] for v in (1, 2, 3)}
SHAKER = [kit("Mid_ShakerDouble_Down_rr1"), kit("Mid_ShakerDouble_Up_rr1"),
          kit("Mid_ShakerDouble_Down_rr2"), kit("Mid_ShakerDouble_Up_rr2")]


def shaped(x, hold, tau, length):
    n = min(len(x), int(length * SR))
    t = np.arange(n) / SR
    env = np.where(t < hold, 1.0, np.exp(-(t - hold) / tau))
    fade = np.minimum(1, (n - np.arange(n)) / (0.01 * SR))
    return x[:n] * (env * fade)[:, None]


# ---------------------------------------------------------------- harmony

V_EP = {
    "Gm9": [58, 62, 65, 69], "Eb": [55, 58, 62, 65], "Cm9": [51, 55, 58, 62],
    "F69": [57, 60, 62, 67], "Cm11": [51, 53, 58, 62], "Ab": [60, 63, 67, 74, 75],
    "Bb": [58, 62, 65, 72], "Fsus": [60, 65, 67, 70], "Dsus": [55, 57, 60, 62],
    "Gm69": [58, 62, 64, 69], "EbG": [55, 58, 62, 65],
}
V_ORG = {
    "Gm9": [55, 58, 62, 65, 69], "Eb": [51, 55, 58, 62, 65], "Cm9": [48, 51, 55, 58, 62],
    "F69": [53, 57, 60, 62, 67], "Cm11": [48, 51, 53, 58, 62], "Ab": [51, 56, 60, 62, 67],
    "Bb": [53, 58, 62, 65, 72], "Fsus": [53, 58, 60, 65], "Dsus": [50, 55, 57, 60, 62],
    "Gm69": [55, 58, 62, 64, 69], "EbG": [55, 58, 62, 63, 70],
}

# ---------------------------------------------------------------- the score
# EP events: (bar, step, dur_steps, midi or chord name, velocity, pan)
ep = []


def mel(bar, notes, p=0.0, scale=1.0):
    for step, dur, m, v in notes:
        ep.append((bar, step, dur, m, v * scale, p))


def chord(bar, step, dur, name, v, top=None):
    ep.append((bar, step, dur, name, v, 0.0))
    if top is not None:
        ep.append((bar, step, dur, top, v * 1.1, 0.0))


HOOK_A = [(0, 2, 67, .62), (2, 1, 74, .50), (3, 1, 72, .45), (4, 3, 74, .60),
          (7, 3, 77, .66), (10, 2, 74, .52), (12, 2, 72, .62), (14, 2, 70, .52)]
HOOK_B = [(2, 2, 67, .50), (4, 2, 70, .55), (6, 4, 72, .62), (10, 2, 70, .50), (12, 4, 67, .56)]

# 0-4 intro: the hook alone, landing with the title at 2.25
mel(0, [(2, 2, 67, .52), (4, 1, 74, .46), (5, 1, 72, .42), (6, 3, 74, .55), (9, 3, 77, .58),
        (12, 2, 74, .50), (14, 2, 72, .50)])
mel(1, [(2, 10, 74, .72), (12, 2, 70, .42), (14, 2, 69, .40)])
chord(1, 2, 10, "Gm9", .52)
# 4-8 theme with the band; 5.5 inbox sits on the backbeat
mel(2, HOOK_A)
chord(2, 0, 6, "Gm9", .34)
chord(2, 12, 1.5, "Gm9", .55)
mel(3, HOOK_B)
chord(3, 0, 6, "Eb", .34)
# 8.0 triage: two stabs click into place
chord(4, 0, 2, "Cm9", .64, top=67)
chord(4, 3, 2, "Cm9", .60, top=70)
chord(4, 8, 4, "Cm9", .36)
chord(4, 14, 2, "Cm9", .32)
# 9-15 evidence: rising motif P lands at 11.5, its inversion L lands at 14.0
chord(5, 0, 4, "F69", .40)
mel(5, [(6, 2, 72, .50), (8, 2, 74, .55), (12, 4, 77, .70)])
chord(5, 12, 2, "F69", .48)
chord(6, 0, 4, "Gm9", .40)
chord(6, 6, 2, "Gm9", .32)
mel(6, [(10, 2, 77, .55), (12, 2, 74, .50), (14, 2, 72, .52)])
mel(7, [(0, 6, 70, .70)])
chord(7, 0, 6, "Eb", .50)
chord(7, 8, 8, "Cm11", .32)
# 15-21 risk: half time, falling line, 18.0 minor-second fork
mel(8, [(4, 2, 75, .45), (6, 6, 74, .42), (12, 4, 72, .40)])
chord(9, 0, 8, "Ab", .62)
mel(9, [(6, 2, 74, .36), (6, 2, 75, .34), (12, 2, 74, .29), (12, 2, 75, .27)])
chord(10, 0, 10, "EbG", .32)
# 21.5-26.7 review on a steady shot: the band steps back, the line keeps singing
chord(10, 12, 6, "Cm9", .38)
chord(11, 0, 14, "Eb", .30)
mel(11, [(2, 4, 67, .46), (6, 2, 70, .44), (8, 6, 72, .50), (14, 2, 70, .44)])
chord(12, 0, 8, "Fsus", .30)
mel(12, [(0, 8, 74, .50)])
# 25.0 approval: the harmony opens to B-flat
chord(12, 8, 8, "Bb", .55, top=77)
chord(13, 0, 4, "Eb", .38)
chord(13, 6, 2, "Eb", .30)
chord(13, 10, 4, "Eb", .34)
mel(13, [(12, 2, 70, .45), (14, 2, 72, .45)])
# 27-33 reversible preview: one line splits in two at 29.0 and rejoins at 32.0
chord(14, 0, 8, "Gm9", .30)
mel(14, [(0, 6, 74, .48)])
mel(14, [(8, 2, 74, .56), (10, 2, 77, .50), (12, 4, 79, .48)], p=-0.55)
mel(14, [(8, 2, 74, .56), (10, 2, 72, .50), (12, 4, 70, .48)], p=0.55)
chord(15, 0, 8, "Eb", .28)
mel(15, [(0, 6, 79, .46), (6, 4, 77, .46), (10, 4, 75, .44)], p=-0.55)
mel(15, [(0, 6, 70, .46), (6, 8, 72, .46)], p=0.55)
mel(16, [(0, 3, 74, .50)])
chord(16, 0, 3, "Cm9", .34)
# 33-39 the band returns; 36.0 close is the strongest arrival
chord(16, 8, 3, "Dsus", .55)
chord(16, 12, 2, "Dsus", .40)
mel(17, [(0, 2, 67, .62), (2, 1, 74, .52), (3, 1, 72, .48), (4, 3, 74, .62), (7, 3, 77, .68),
         (10, 2, 79, .62), (12, 2, 77, .60), (14, 2, 74, .58)])
chord(17, 0, 6, "Eb", .36)
chord(17, 8, 6, "F69", .40)
mel(18, [(0, 8, 79, .76)])
chord(18, 0, 8, "Gm9", .70, top=74)
chord(18, 10, 2, "Gm9", .40)
chord(18, 14, 2, "Gm9", .36)
chord(19, 0, 4, "Eb", .42)
chord(19, 6, 2, "Eb", .34)
# 39.5 audit: two short notes on the backbeat
mel(19, [(12, 1, 70, .56), (13, 2, 74, .52)])
chord(20, 0, 4, "Cm9", .38)
chord(20, 6, 2, "Cm9", .30)
chord(20, 8, 6, "F69", .38)
mel(20, [(12, 2, 70, .45), (14, 2, 72, .48)])
# 42.0 brand: the hook's head returns over G minor 6/9 and rings out
chord(21, 0, 16, "Gm69", .54)
mel(21, [(0, 2, 67, .62), (2, 1, 74, .50), (3, 1, 72, .45), (4, 12, 74, .58)])

# organ regions: (bar, step, end_bar, end_step, chord, level)
organ = [
    (0, 0, 2, 0, "Gm9", .50), (2, 0, 3, 0, "Gm9", .34), (3, 0, 4, 0, "Eb", .34),
    (4, 0, 5, 0, "Cm9", .34), (5, 0, 6, 0, "F69", .36), (6, 0, 7, 0, "Gm9", .34),
    (7, 0, 7, 8, "Eb", .40), (7, 8, 9, 0, "Cm11", .48), (9, 0, 10, 0, "Ab", .60),
    (10, 0, 10, 12, "EbG", .46), (10, 12, 11, 0, "Cm9", .44), (11, 0, 12, 0, "Eb", .46),
    (12, 0, 12, 8, "Fsus", .46), (12, 8, 13, 0, "Bb", .66), (13, 0, 14, 0, "Eb", .44),
    (14, 0, 15, 0, "Gm9", .34), (15, 0, 16, 0, "Eb", .34), (16, 0, 16, 8, "Cm9", .30),
    (16, 8, 17, 0, "Dsus", .40), (17, 0, 17, 8, "Eb", .40), (17, 8, 18, 0, "F69", .46),
    (18, 0, 19, 0, "Gm9", .50), (19, 0, 20, 0, "Eb", .40), (20, 0, 20, 8, "Cm9", .40),
    (20, 8, 21, 0, "F69", .46), (21, 0, 21, 13, "Gm69", .56),
]

# bass: (bar, step, dur_steps, midi, velocity, legato); written an octave up, sounds as notated - 12
bass = []


def bl(bar, notes):
    for n in notes:
        step, dur, m, v = n[:4]
        bass.append((bar, step, dur, m - 12, v, n[4] if len(n) > 4 else False))


bl(1, [(2, 14, 43, .75)])
bl(2, [(0, 5, 43, .90), (6, 2, 43, .70), (10, 2, 50, .78), (12, 1, 53, .70, True), (13, 3, 55, .74, True)])
bl(3, [(0, 5, 51, .90), (6, 2, 51, .70), (10, 3, 46, .78), (14, 2, 47, .60, True)])
bl(4, [(0, 3, 48, 1.0), (3, 2, 48, .80), (6, 2, 48, .70), (10, 2, 55, .75), (12, 2, 53, .70), (14, 2, 51, .70, True)])
bl(5, [(0, 5, 41, .90), (6, 2, 41, .70), (10, 2, 48, .78), (12, 4, 53, .88)])
bl(6, [(0, 5, 43, .90), (6, 2, 43, .70), (10, 2, 50, .78), (12, 2, 53, .70, True), (14, 2, 50, .70, True)])
bl(7, [(0, 6, 51, 1.0), (6, 2, 51, .70), (8, 20, 48, .75)])
bl(8, [(12, 4, 46, .60, True)])
bl(9, [(0, 16, 44, .95)])
bl(10, [(0, 12, 43, .75, True), (12, 4, 48, .70)])
bl(11, [(0, 14, 51, .66), (14, 2, 53, .50, True)])
bl(12, [(0, 8, 53, .62), (8, 8, 46, .92)])
bl(13, [(0, 5, 51, .85), (6, 2, 51, .65), (10, 2, 46, .70), (12, 2, 48, .65, True), (14, 2, 50, .65, True)])
bl(14, [(s, 1.4, 43 if s % 4 == 0 else 50, .9 if s == 8 else .70) for s in range(0, 16, 2)])
bl(15, [(s, 1.4, 51 if s % 4 == 0 else 46, .68) for s in range(0, 12, 2)] + [(12, 1.4, 48, .62)])
bl(16, [(0, 3, 48, .68), (8, 5, 50, .95), (14, 2, 50, .70)])
bl(17, [(0, 5, 51, .90), (6, 2, 51, .70), (8, 5, 53, .90), (14, 2, 53, .70)])
bl(18, [(0, 5, 43, 1.0), (6, 2, 43, .75), (10, 2, 50, .78), (12, 2, 53, .70, True), (14, 2, 55, .70, True)])
bl(19, [(0, 5, 51, .90), (6, 2, 51, .70), (10, 2, 46, .78), (12, 2, 51, .90), (14, 2, 47, .60, True)])
bl(20, [(0, 5, 48, .85), (6, 2, 48, .65), (8, 8, 53, .75)])
bl(21, [(0, 15, 43, .90)])

# drums: (bar, step, instrument, velocity)
drums = []


def hit(bar, step, inst, v):
    drums.append((bar, step, inst, v))


def groove_a(bar, from_step=0, to_step=16, snare=True, hats=True, skip=()):
    for s, v in ((0, .95), (6, .75), (10, .80)):
        if from_step <= s < to_step and s not in skip:
            hit(bar, s, "kick", v)
    if snare:
        for s, v in ((4, .80), (12, .85)):
            if from_step <= s < to_step:
                hit(bar, s, "snare", v)
        for s, v in ((7, .22), (15, .28)):
            if from_step <= s < to_step:
                hit(bar, s, "tap", v)
    if hats:
        for s in range(0, 16, 2):
            if from_step <= s < to_step:
                hit(bar, s, "hat", .62 if s % 4 == 2 else .46)
        if from_step <= 11 < to_step:
            hit(bar, 11, "hat", .30)


hit(1, 2, "kick", .70)
for s, v in zip(range(12, 16), (.14, .2, .27, .34)):
    hit(1, s, "tap", v)
groove_a(2, skip=(10,))
groove_a(3, skip=(10,))
groove_a(4)
groove_a(5, skip=(10,))
groove_a(6, 0, 12)
hit(2, 12, "snare", .88)
groove_a(7, 0, 8)
hit(7, 8, "kick", .55)
# half time
for b in (8, 9):
    hit(b, 0, "kick", .85 if b == 8 else .95)
    hit(b, 10, "kick", .45)
    hit(b, 8, "xstick", .60)
    for s in range(0, 16, 2):
        hit(b, s, "shaker", .40 if s % 4 else .30)
hit(9, 0, "snare", .70)
# 20-25: steps back but keeps time
hit(10, 0, "kick", .55)
hit(10, 8, "xstick", .50)
for s in range(0, 16, 2):
    hit(10, s, "shaker", .32)
for b in (11, 12):
    hit(b, 0, "kick", .38)
    hit(b, 8, "xstick", .40 if b == 11 else .0)
    for s in range(0, 8 if b == 12 else 16, 2):
        hit(b, s, "shaker", .30 if s % 4 else .24)
hit(12, 8, "kick", .72)
for s in range(8, 16):
    hit(12, s, "shaker", .26 + .02 * (s - 8) if s % 2 == 0 else .18)
# 26-32 preview groove: lighter kit, no backbeat snare
hit(13, 0, "kick", .62)
for b in (13, 14, 15):
    for s in range(6 if b == 13 else 0, 12 if b == 15 else 16):
        hit(b, s, "shaker", .40 if s % 2 == 0 else .26)
    for s in (4, 12):
        if (b, s) != (13, 4) and not (b == 15 and s == 12):
            hit(b, s, "xstick", .58)
    for s in ((6, 10) if b == 13 else (0, 10)):
        hit(b, s, "kick", .62)
hit(14, 8, "kick", .70)
# 32-33 rejoin, then the band
for s, v in zip(range(4, 8), (.18, .27, .36, .46)):
    hit(16, s, "tap", v)
hit(16, 8, "kick", .95)
hit(16, 8, "snare", .80)
hit(16, 10, "kick", .75)
hit(16, 12, "snare", .80)
for s in range(8, 16, 2):
    hit(16, s, "hat", .55)
groove_a(17, 0, 12)
hit(18, 0, "kick", 1.0)
hit(18, 0, "kickbig", .95)
hit(18, 0, "snare", .95)
groove_a(18, 2)
groove_a(19)
hit(19, 12, "snare", .88)
hit(19, 13, "tap", .42)
groove_a(20, 0, 8)
hit(20, 8, "kick", .50)
for s, v in zip(range(12, 16), (.18, .25, .32, .40)):
    hit(20, s, "tap", v)
hit(21, 0, "kick", .90)
hit(21, 0, "kickbig", .70)


# ---------------------------------------------------------------- instruments

def render_ep():
    out = np.zeros((N + SR, 2))
    for bar, step, dur, what, vel, p in ep:
        if vel <= 0:
            continue
        notes = V_EP[what] if isinstance(what, str) else [what]
        base_t = T(bar, step) + hum(5)
        length = dur * STEP
        for i, m in enumerate(notes):
            v = vel * (1 + rng.normal(0, 0.05))
            layer = 2 if v > 0.6 else 1
            root = min(EP_ROOTS, key=lambda r: abs(r - m))
            src = EP[(root, layer)]
            ratio = 2 ** ((m - root) / 12)
            rel = 0.10 + 0.08 * rng.random()
            n = int((length * 0.92 + rel) * SR)
            pos = np.arange(n) * ratio
            pos = pos[pos < len(src) - 1]
            y = np.stack([np.interp(pos, np.arange(len(src)), src[:, c]) for c in (0, 1)], 1)
            t = np.arange(len(y)) / SR
            off = length * 0.92
            env = np.where(t < off, 1.0, np.exp(-(t - off) / (rel / 3)))
            gain = (v ** 1.4) * (0.95 if layer == 1 else 0.62)
            strum = i * 0.007 if len(notes) > 1 else 0
            add(out, pan(y * env[:, None] * gain, p), base_t + strum)
    out = out[:N]
    out = spectral(out, chain(hp(90), lp(2900, 2), bell(350, 1.5, 1.2), bell(2200, -2.5, 0.8)))
    t = np.arange(N) / SR
    d = 0.0035 + 0.0012 * np.sin(2 * np.pi * 0.45 * t)
    idx = np.arange(N)
    wet_l = np.interp(idx - d * SR, idx, out[:, 0])
    wet_r = np.interp(idx - (0.007 - d) * SR, idx, out[:, 1])
    return out * 0.82 + np.stack([wet_l, wet_r], 1) * 0.28


def render_organ():
    out = np.zeros((N + SR, 2))
    t_all = np.arange(N + SR) / SR
    bars = [(0.5, .22), (1.0, 1.0), (1.5, .10), (2.0, .38), (3.0, .12)]
    for bar, step, eb, es, name, lvl in organ:
        t0, t1 = T(bar, step), T(eb, es)
        att, rel = 0.06, 0.18
        i0, i1 = max(0, int(t0 * SR)), int(min((t1 + rel) * SR, N + SR))
        t = t_all[i0:i1] - t0
        env = np.minimum(1, t / att) * np.where(t < t1 - t0, 1, np.exp(-(t - (t1 - t0)) / (rel / 3)))
        y = np.zeros(len(t))
        for m in V_ORG[name]:
            f = 440 * 2 ** ((m - 69) / 12) * (1 + rng.normal(0, 0.0006))
            ph = rng.random() * 2 * np.pi
            for mult, a in bars:
                if f * mult < 5000:
                    y += a * np.sin(2 * np.pi * f * mult * t_all[i0:i1] + ph * mult)
        out[i0:i1] += (y * env * lvl * 0.012)[:, None]
    out = out[:N]
    t = np.arange(N) / SR
    rot = 2 * np.pi * 0.72 * t
    idx = np.arange(N)
    l = np.interp(idx - (0.0009 + 0.0006 * np.sin(rot)) * SR, idx, out[:, 0]) * (1 + 0.16 * np.sin(rot))
    r = np.interp(idx - (0.0009 + 0.0006 * np.cos(rot)) * SR, idx, out[:, 1]) * (1 + 0.16 * np.cos(rot))
    out = np.stack([l, r], 1)
    return spectral(out, chain(hp(140, 2), lp(2400, 2)))


def render_bass(kicks):
    notes = sorted((T(b, s) + hum(4), d * STEP, m, v, leg) for b, s, d, m, v, leg in bass)
    pitch = np.full(N, 43.0)
    amp = np.zeros(N)
    bump = np.zeros(N)
    prev_m, level = None, 0.0
    for k, (t0, d, m, v, leg) in enumerate(notes):
        nxt = notes[k + 1][0] if k + 1 < len(notes) else DUR
        nxt_leg = notes[k + 1][4] if k + 1 < len(notes) else False
        i0 = int(t0 * SR)
        end_note = t0 + d
        rel = 0.06
        i_end = int(min(nxt if nxt_leg else min(nxt, end_note + rel), DUR) * SR)
        n = i_end - i0
        if n <= 0:
            continue
        t = np.arange(n) / SR
        if leg and prev_m is not None:
            g = np.clip(t / 0.055, 0, 1)
            g = g * g * (3 - 2 * g)
            pitch[i0:i_end] = prev_m + (m - prev_m) * g
            a = np.full(n, v * 0.95)
            k = min(int(0.03 * SR), n)
            a[:k] = np.linspace(level, v * 0.95, int(0.03 * SR))[:k]
            bump[i0:i_end] = 0.35 * v * np.exp(-t / 0.08)
        else:
            pitch[i0:i_end] = m
            atk = int(0.004 * SR)
            a = v * (0.82 + 0.18 * np.exp(-t / 0.18))
            a[:atk] = np.linspace(level * 0.3, a[atk], atk)
            bump[i0:i_end] = v * np.exp(-t / 0.11)
        if not nxt_leg:
            tail = t > d
            a[tail] *= np.exp(-(t[tail] - d) / (rel / 3))
        amp[i0:i_end] = a
        level = a[-1]
        prev_m = m
    f0 = 440 * 2 ** ((pitch - 69) / 12)
    phase = 2 * np.pi * np.cumsum(f0) / SR
    fc = f0 * 2.4 + 140 + 900 * bump
    y = 0.55 * np.sin(phase)
    for k in range(1, 40):
        fk = f0 * k
        x = fk / fc
        resp = 1 / np.sqrt((1 - x * x) ** 2 + (x / 0.85) ** 2)
        resp *= (fk < 9000)
        y += (1 / k) * (1 if k % 2 else 0.6) * resp * np.sin(k * phase)
    y = np.tanh(1.5 * y) / np.tanh(1.5) * amp
    duck = np.ones(N)
    for tk, vk in kicks:
        i = int(tk * SR)
        n = min(int(0.25 * SR), N - i)
        duck[i:i + n] *= 1 - 0.32 * vk * np.exp(-np.arange(n) / SR / 0.07)
    y = y * duck * 0.16
    return spectral(np.stack([y, y], 1), chain(hp(32, 2), lp(1800, 2), bell(90, 1.5, 0.8)))


def render_drums():
    bus = {k: np.zeros((N + SR, 2)) for k in ("kick", "snare", "xstick", "tap", "hat", "shaker")}
    rr = {}
    kicks = []
    for bar, step, inst, v in drums:
        if v <= 0:
            continue
        t = T(bar, step) + hum(3.5)
        v = v * (1 + rng.normal(0, 0.04))
        c = rr.get(inst, 0)
        rr[inst] = c + 1
        if inst == "kickbig":
            y = shaped(KICK[2 + c % 2], 0.06, 0.32, 1.4) * v ** 1.6 * 0.8
            add(bus["kick"], y, t)
            continue
        if inst == "kick":
            src = KICK[(2 if v > 0.8 else 0) + c % 2]
            y = shaped(src, 0.03, 0.11, 0.5) * v ** 1.6
            kicks.append((t, v))
        elif inst == "snare":
            layer = 5 if v > .9 else 4 if v > .75 else 3 if v > .55 else 2
            y = shaped(SNARE[layer][c % 2], 0.04, 0.12, 0.6) * v ** 1.5
        elif inst == "xstick":
            y = shaped(XSTICK[c % 2], 0.02, 0.08, 0.4) * v ** 1.4
        elif inst == "tap":
            y = shaped(TAPS[c % 2], 0.02, 0.07, 0.3) * v ** 1.3
        elif inst == "hat":
            layer = 2 if v > 0.55 else 1
            y = shaped(HAT[layer][c % 2], 0.01, 0.045, 0.25) * v ** 1.2
        else:
            y = SHAKER[c % 4] * v ** 1.2
        add(bus[inst], y, t)
    proc = {
        "kick": (chain(hp(38, 2), lp(1600, 2), bell(65, 3, 0.7), bell(400, -4, 1.0)), 0.0, 1.0),
        "snare": (chain(hp(140, 2), lp(5200, 2), bell(220, 2, 0.8)), 0.08, 1.0),
        "xstick": (chain(hp(250, 2), lp(4500, 2)), -0.18, 1.0),
        "tap": (chain(hp(200, 2), lp(4200, 2)), 0.05, 1.0),
        "hat": (chain(hp(700, 2), lp(4600, 4)), 0.28, 1.0),
        "shaker": (chain(hp(900, 2), lp(4000, 4)), -0.32, 1.0),
    }
    stems = {}
    for k, (fn, p, g) in proc.items():
        x = spectral(bus[k][:N].mean(1), fn)
        stems[k] = pan(x, p) * g
    return stems, kicks


def reverb_ir(seconds=1.4, seed=7):
    r = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    ir = np.zeros((n, 2))
    for c in (0, 1):
        noise = r.normal(0, 1, n)
        X = np.fft.rfft(noise)
        f = np.fft.rfftfreq(n, 1 / SR)
        y = np.zeros(n)
        for lo, hi, rt in ((0, 400, 1.1), (400, 1800, 0.95), (1800, 5000, 0.6), (5000, SR / 2, 0.3)):
            band = np.fft.irfft(X * ((f >= lo) & (f < hi)), n)
            y += band * np.exp(-6.9 * t / rt)
        ir[:, c] = y
    pre = int(0.014 * SR)
    ir = np.vstack([np.zeros((pre, 2)), ir])
    for d, g in ((0.011, .5), (0.019, .35), (0.027, .3)):
        ir[int(d * SR), :] += g * np.array([1, -0.6]) * (1 if d != 0.019 else -1)
    return ir / np.sqrt((ir ** 2).sum(0)).max()


def convolve(x, ir):
    n = len(x) + len(ir)
    nfft = 1 << int(np.ceil(np.log2(n)))
    out = np.zeros((len(x), 2))
    for c in (0, 1):
        out[:, c] = np.fft.irfft(np.fft.rfft(x[:, c], nfft) * np.fft.rfft(ir[:, c], nfft), nfft)[: len(x)]
    return out


def compress(x, thr_db, ratio, att=0.01, rel=0.15, block=0.005):
    b = int(block * SR)
    nb = int(np.ceil(len(x) / b))
    pad = np.zeros((nb * b, 2))
    pad[: len(x)] = x
    lvl = np.sqrt((pad.reshape(nb, b, 2) ** 2).mean((1, 2)) + 1e-12)
    ldb = 20 * np.log10(lvl)
    gr = np.minimum(0, (thr_db - ldb) * (1 - 1 / ratio))
    sm = np.zeros(nb)
    a_a, a_r = np.exp(-block / att), np.exp(-block / rel)
    g = 0.0
    for i in range(nb):
        a = a_a if gr[i] < g else a_r
        g = a * g + (1 - a) * gr[i]
        sm[i] = g
    gain = 10 ** (np.interp(np.arange(len(x)), np.arange(nb) * b + b / 2, sm) / 20)
    return x * gain[:, None]


def limit(x, ceiling_db, look=0.003, rel=0.08):
    c = 10 ** (ceiling_db / 20)
    peak = np.abs(x).max(1)
    w = int(look * SR)
    nb = int(np.ceil(len(x) / w))
    pp = np.zeros(nb * w)
    pp[: len(x)] = peak
    bm = pp.reshape(nb, w).max(1)
    bm = np.maximum(bm, np.concatenate([bm[1:], [0]]))
    target = np.minimum(1, c / np.maximum(bm, 1e-9))
    g = np.ones(nb)
    cur = 1.0
    ar = np.exp(-look / rel)
    for i in range(nb):
        cur = target[i] if target[i] < cur else ar * cur + (1 - ar) * target[i]
        g[i] = cur
    gain = np.interp(np.arange(len(x)), np.arange(nb) * w, g)
    return np.clip(x * gain[:, None], -c, c)


def measure(x):
    tmp = os.path.join(HERE, ".measure.wav")
    write(tmp, x)
    r = subprocess.run(["ffmpeg", "-nostats", "-i", tmp, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    os.remove(tmp)
    s = r[r.rfind("Summary:"):]
    i = float(s.split("I:")[1].split("LUFS")[0])
    tp = float(s.split("Peak:")[1].split("dBFS")[0])
    return i, tp


def write(path, x):
    pcm = np.clip(np.round(x * 8388607), -8388608, 8388607).astype(np.int32)
    b = (pcm.astype("<i4").view(np.uint8).reshape(-1, 4)[:, :3]).tobytes()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s24le", "-ar", str(SR), "-ac", "2", "-i", "-",
                    "-c:a", "pcm_s24le", path], input=b, check=True)


def main():
    args = sys.argv[1:]
    stem_dir = None
    if "--stems" in args:
        stem_dir = args[args.index("--stems") + 1]
        del args[args.index("--stems"):args.index("--stems") + 2]
    out_path = args[0] if args else os.path.join(HERE, "mix.wav")

    drum_stems, kicks = render_drums()
    stems = {"ep": render_ep(), "organ": render_organ(), "bass": render_bass(kicks)}
    stems.update(drum_stems)
    gains = {"ep": 3.7, "organ": 4.0, "bass": 0.5, "kick": 0.48, "snare": 0.61,
             "xstick": 3.5, "tap": 1.4, "hat": 0.6, "shaker": 2.6}
    sends = {"ep": .26, "organ": .18, "snare": .14, "xstick": .16, "tap": .12, "hat": .05, "shaker": .08}
    dry = sum(stems[k] * gains[k] for k in stems)
    send = sum(stems[k] * gains[k] * s for k, s in sends.items())
    wet = spectral(convolve(send, reverb_ir()), chain(hp(220, 2), lp(6000, 2)))
    mix = dry + wet * 0.55
    mix = compress(mix, db(np.sqrt((mix ** 2).mean())) + 6, 1.8, att=0.012, rel=0.18)
    mix = np.tanh(mix * 1.15) / 1.15 if np.abs(mix).max() > 0 else mix

    t = np.arange(N) / SR
    fade = np.ones(N)
    k = t > 43.35
    fade[k] = np.cos((t[k] - 43.35) / (DUR - 43.35) * np.pi / 2) ** 2
    fade[: int(0.004 * SR)] = np.linspace(0, 1, int(0.004 * SR))
    mix *= fade[:, None]

    target = -16.0
    lufs, _ = measure(mix / np.abs(mix).max() * 0.5)
    mix = mix / np.abs(mix).max() * 0.5 * 10 ** ((target - lufs) / 20)
    mix = limit(mix, -1.6)
    lufs, tp = measure(mix)
    write(out_path, mix)
    print(json.dumps({"out": out_path, "frames": len(mix), "lufs": lufs, "true_peak_dbtp": tp}))

    if stem_dir:
        os.makedirs(stem_dir, exist_ok=True)
        norm = mix.std() / max(dry.std(), 1e-9)
        for k2, x in stems.items():
            write(os.path.join(stem_dir, f"{k2}.wav"), np.clip(x * gains[k2] * norm, -1, 1))


if __name__ == "__main__":
    main()
