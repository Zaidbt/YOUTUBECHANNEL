"""Sound for video 047: 120 BPM French-touch filter house, locked to the sim (events.json).
- The doors open on the beat, so every escape lands on the groove.
- The chord loop (Bm9 E9 Amaj9 F#m9, chopped disco stabs) runs through ONE low-pass filter: muffled at the start,
  every ring that breaks opens the filter a step, the drop is fully open; after it the filter sweeps closed again so the
  end flows back into the start.
- Every ring that breaks also UNLOCKS a new layer of the song (from the next beat): open hats, disco octave bass,
  claps, the vocal-chop hook, shaker, arp, hook harmony, 16th hats, then a snare roll into the last ring.
- The clock ticks tick-tock on the 8ths (16ths in the last seconds); bounces = soft chord-tone plucks (quiet sparkle),
  breaks = glass + a two-note coin in key. 38 s = 19 bars."""
import json, math, sys
from pathlib import Path
import numpy as np
from numba import njit
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(HERE))
from chiptune import hz, noise  # noqa: E402
from stereo import StereoSong, SR  # noqa: E402
from sim import D, GO, NR, BEAT, BAR, END  # noqa: E402
rng = np.random.default_rng(47)
src = (ROOT / "videos/30-vibration/build.py").read_text()
exec(src[src.index("def lp("):src.index("S = StereoSong")])

EV = json.loads((HERE / "events.json").read_text())
BRK = [b[0] for b in EV["broke"]]; DONE = EV["done"]
NB = int(round(D / BAR)); N = int(round(D * SR)); S16 = BEAT / 4
REB0 = 18 * BAR; DROP = 17 * BAR
CH = {"Bm": ([62, 66, 69, 73], 47), "E": ([56, 62, 66, 71], 40), "A": ([61, 64, 68, 71], 45), "F#m": ([57, 61, 64, 68], 42)}
SEQ = (["Bm", "E", "A", "F#m"] * 4)[:16] + ["E", "A", "F#m"]
def chord_at(t): return CH[SEQ[min(NB - 1, int(t // BAR))]]
def layer_on(k, t):
    """layer k (1..9) plays from the first beat after ring k breaks until the rebuild; everything in the drop"""
    if DROP <= t < REB0: return True
    if k > len(BRK) or t >= REB0: return False
    return t >= math.ceil(BRK[k - 1] / BEAT - 1e-6) * BEAT

@njit(cache=True)
def svf_lp(x, cut, q):
    y = np.empty_like(x); ic1 = 0.0; ic2 = 0.0; k = 1.0 / q
    for i in range(len(x)):
        g = math.tan(math.pi * min(cut[i], 18000.0) / 44100.0)
        a1 = 1.0 / (1.0 + g * (g + k)); a2 = g * a1; a3 = g * a2
        v3 = x[i] - ic2; v1 = a1 * ic1 + a2 * v3; v2 = ic2 + a2 * ic1 + a3 * v3
        ic1 = 2 * v1 - ic1; ic2 = 2 * v2 - ic2; y[i] = v2
    return y

def put(buf, sig, at):
    i = int(round(at * SR)); idx = (i + np.arange(len(sig))) % N; np.add.at(buf, idx, sig)
def saw_stab(notes, dur, vol):
    n = int(dur * SR); t = np.arange(n) / SR; x = np.zeros(n)
    for m in notes:
        for d in (-0.006, 0.0, 0.006): ph = hz(m) * (1 + d) * t + rng.random(); x += 2 * (ph % 1) - 1
    env = np.clip(t / 0.003, 0, 1) * (0.55 + 0.45 * np.exp(-t / 0.06)) * np.clip((dur - t) / 0.02, 0, 1)
    return x / (3 * len(notes)) * env * vol
def bassn(m, dur, vol):
    n = int(dur * SR); t = np.arange(n) / SR; ph = hz(m) * t
    x = np.sin(2 * np.pi * ph) + 0.35 * (2 * (ph % 1) - 1)
    return lp(x, 1400) * vol * np.clip(t / 0.004, 0, 1) * np.exp(-t / 0.16) * np.clip((dur - t) / 0.01, 0, 1)
def bellp(m, vol, dur=0.35):
    n = int(dur * SR); t = np.arange(n) / SR; f = hz(m)
    return (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * f * 3 * t) * np.exp(-t / 0.03)) * vol * np.exp(-t / 0.12) * np.clip(t / 0.002, 0, 1)
def glass(vol, seed):
    n = int(0.6 * SR); t = np.arange(n) / SR; nz = noise(0.6, 1.0, 0.6, rate=44100, seed=seed)[:n]
    x = hp(nz, 4000) * np.exp(-t / 0.07) * 0.5
    for f in rng.uniform(3000, 7500, 6): x += np.sin(2 * np.pi * f * t + rng.random() * 6) * np.exp(-t / rng.uniform(0.05, 0.2)) * 0.1
    return x * vol
def clocktick(vol, hi):
    n = int(0.04 * SR); t = np.arange(n) / SR; f = 2200 if hi else 1600
    return (np.sin(2 * np.pi * f * t) * np.exp(-t / 0.006) + hp(noise(0.04, 1.0, 0.01, rate=44100, seed=5)[:n], 5000) * np.exp(-t / 0.004) * 0.6) * vol
def crash(vol):
    n = int(2.0 * SR); t = np.arange(n) / SR
    return hp(noise(2.0, 1.0, 2.0, rate=44100, seed=12)[:n], 5000) * np.exp(-t / 0.7) * vol

S = StereoSong(120, NB)
kicks = []
# ---- the filtered chord loop (mono, built over the whole loop, filtered over 2 laps so the seam is settled) ----
dry = np.zeros(N)
STAB = [0, 3, 6, 8, 11, 14]
for b in range(NB):
    notes, root = CH[SEQ[b]]
    for q in STAB:
        put(dry, saw_stab(notes, S16 * 1.6, 0.5), b * BAR + q * S16)
tt = np.arange(N) / SR
def ring_count(t): return sum(1 for x in BRK if x <= t)
cut = np.full(N, 700.0)
for i0 in range(0, N, 441):                                   # 10 ms control rate
    t = i0 / SR
    if t < GO: c = 700.0
    elif t < DONE: c = 700.0 * (7000.0 / 700.0) ** (ring_count(t) / 9)
    elif t < DROP: c = 7000.0 * (16000.0 / 7000.0) ** ((t - DONE) / (DROP - DONE))
    elif t < REB0: c = 16000.0
    elif t < REB0 + 1.5: c = 16000.0 * (700.0 / 16000.0) ** ((t - REB0) / 1.5)
    else: c = 700.0
    cut[i0:i0 + 441] = c
sm = np.exp(-1 / (0.12 * SR / 441)); cs = cut[::441].copy()       # smooth the steps (glide)
for i in range(1, len(cs)): cs[i] = sm * cs[i - 1] + (1 - sm) * cs[i]
cut = np.repeat(cs, 441)[:N]
wet = svf_lp(np.concatenate([dry, dry]), np.concatenate([cut, cut]), 1.6)[N:]
S.add(wet * 1.0, 0.0, -0.15, "chords"); S.add(np.roll(wet, int(0.012 * SR)) * 0.8, 0.0, 0.5, "chords")

# ---- drums, bass, hook: bar by bar ----
RIFF = [(0, 76), (2, 78), (3, 76), (6, 73), (8, 71), (10, 73), (11, 76), (14, 73)]
for b in range(NB):
    notes, root = CH[SEQ[b]]
    for q in range(16):
        t = b * BAR + q * S16
        running = GO <= t < REB0
        tail = REB0 <= t < REB0 + 1.0                        # first half of the last bar: kick + hats wind down
        if (running or tail) and q % 4 == 0: S.add(kick(0.85), t, 0, "drums"); kicks.append(t)
        elif q % 4 == 0: S.add(lp(kick(1.0), 220), t, 0, "drums"); kicks.append(t)        # muffled 'next room' kick (intro/outro)
        if layer_on(1, t) and q % 4 == 2: S.add(hat(0.05, seed=b * 16 + q, long=True), t, 0.25, "drums")
        if layer_on(2, t) and q % 2 == 0: S.add(bassn(root + (12 if q % 4 == 2 else 0), S16 * 1.8, 0.32), t, 0, "bass")
        if layer_on(3, t) and q in (4, 12): S.add(clap(0.26, seed=b + q), t, 0, "drums")
        if layer_on(5, t): S.add(hat(0.012 + 0.008 * (q % 2), seed=500 + b * 16 + q), t, -0.35, "drums")
        if layer_on(6, t): S.add(pluck(notes[q % 4] + 12 + (12 if q % 8 >= 4 else 0), 0.045, 0.2), t, 0.45 if q % 2 else -0.45, "arp")
        if layer_on(8, t) and q % 2 == 1: S.add(hat(0.022, seed=900 + b * 16 + q), t, 0.4, "drums")
    for q, m in RIFF:
        t = b * BAR + q * S16
        if layer_on(4, t): S.add(chop(m, S16 * 1.7, "ao"[q % 2], 0.2), t, 0.1, "lead")
        if layer_on(7, t): S.add(chop(m + (4 if m in (73, 76) else 3), S16 * 1.7, "e", 0.1), t, -0.3, "lead")
        if DROP <= t < REB0: S.add(chop(m + 12, S16 * 1.7, "a", 0.08), t, 0.35, "lead")
# ---- the clock ----
for i in range(int(D / (BEAT / 2))):
    t = i * BEAT / 2
    if GO <= t < DONE:
        S.add(clocktick(0.05 + 0.05 * (t - GO) / (END - GO), i % 2 == 0), t, 0.2 if i % 2 else -0.2, "clock")
        if END - t < 4.5: S.add(clocktick(0.06, True), t + BEAT / 4, 0, "clock")
    elif (t < GO - 2.0 or t >= REB0 + 1.0) and i % 2 == 0:
        S.add(clocktick(0.035, (i // 2) % 2 == 0), t, 0, "clock")
# ---- countdown / GO ----
for j, tc in enumerate((GO - 1.5, GO - 1.0, GO - 0.5)): S.add(blip(81, 0.13, 0.3), tc, 0, "fx")
S.add(blip(93, 0.15, 0.5), GO, 0, "fx"); S.add(crash(0.06), GO, 0, "fx")
# ---- rings breaking ----
for k, tb in enumerate(BRK):
    S.add(glass(0.07 + 0.006 * k, 100 + k), tb, float(rng.uniform(-0.4, 0.4)), "fx")
    if tb < DONE: S.add(blip(88, 0.09, 0.22), tb, 0.2, "fx"); S.add(blip(93, 0.09, 0.3), tb + S16 * 0.6, -0.2, "fx")
# last ring: snare roll + riser into the escape / drop
t0 = BRK[8]
for i in range(int((DROP - t0) / (S16 / 2))):
    t = math.ceil(t0 / S16) * S16 + i * S16 / 2
    if t >= DROP: break
    k = (t - t0) / (DROP - t0)
    step = S16 * 2 if k < 0.4 else (S16 if k < 0.8 else S16 / 2)
    if abs((t / step) - round(t / step)) < 1e-6: S.add(snare(0.05 + 0.15 * k, seed=i), t, 0, "drums")
S.add(riser(DROP - t0, 0.06, seed=4), t0)
S.add(impact(0.45), DONE, 0, "fx")
for q, m in enumerate((81, 85, 88, 93)): S.add(blip(m, 0.1, 0.3), DONE + 0.06 * q, 0.4 if q % 2 else -0.4, "fx")
S.add(crash(0.16), DROP, 0, "fx"); S.add(impact(0.3), DROP, 0, "fx")
# rebuild: one bell per ring popping back in
ARP = [69, 73, 76, 80, 81, 85, 88, 92, 93, 97]
for k in range(NR): S.add(bellp(ARP[k], 0.05, 0.5), REB0 + 0.13 * k, -0.5 + k / 9, "arp")
# ---- bounces: quiet sparkle on the current chord ----
bt = np.array([e[0] for e in EV["events"] if e[1] == "bounce"])
for (t, kind, ring, ang, i) in [e for e in EV["events"] if e[1] == "bounce"]:
    if t >= DONE: continue
    dens = np.sum(np.abs(bt - t) < 0.06); notes, _ = chord_at(t)
    S.add(bellp(notes[int(rng.integers(0, 4))] + 12, 0.03 / np.sqrt(dens)), t, float(np.clip(np.cos(ang) * 0.7, -0.7, 0.7)), "sparkle")

S.sidechain("chords", kicks, 0.55, 0.16); S.sidechain("bass", kicks, 0.35); S.sidechain("arp", kicks, 0.3)
S.reverb("chords", 0.18, 1.4, 21); S.reverb("lead", 0.25, 1.6, 71); S.delay("lead", BEAT * 0.75, fb=0.3, mix=0.18)
S.reverb("arp", 0.25, 1.4, 22); S.reverb("fx", 0.25, 1.6, 31); S.reverb("drums", 0.06, 0.8, 51); S.reverb("sparkle", 0.3, 1.4, 61)
# static loudness gain (keeps the loop seam identical)
import subprocess, wave as _wave
X = S.mix(gains={"chords": 1.0, "bass": 0.9, "drums": 1.0, "lead": 0.85, "arp": 0.8, "fx": 0.9, "clock": 0.9, "sparkle": 0.8})
X = np.tanh(X / np.max(np.abs(X)) * 1.1) * 0.85
def _write(path, y):
    with _wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y, -1, 1).T * 32767).astype(np.int16).tobytes())
_write(HERE / "music.wav", X)
r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(HERE / "music.wav"), "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True)
I = float(json.loads(r.stderr[r.stderr.rindex("{"):])["input_i"]); Y = X * 10 ** ((-14 - I) / 20)
pk = np.max(np.abs(Y))
if pk > 0.9: Y = np.where(np.abs(Y) > 0.7, np.sign(Y) * (0.7 + 0.2 * np.tanh((np.abs(Y) - 0.7) / 0.2)), Y)
_write(HERE / "music.wav", Y); print("loudness", I, "-> -14, peak", pk, "layers from", [round(math.ceil(b / BEAT - 1e-6) * BEAT, 2) for b in BRK])
