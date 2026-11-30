"""Sound for video 046, frame-accurate from the sim (events.json):
- every wall bounce = the NEXT note of 'In the Hall of the Mountain King' (Grieg, 1875, public domain), played as a
  pizzicato pluck panned to where it hit, with its bass note underneath. More balls = more bounces = the tune speeds
  up by itself, like the original's accelerando. Register climbs with the rings (low pizz → +octave → + bells);
- near-simultaneous hits (< 45 ms) don't skip notes: they add a soft glint instead;
- every ring that shatters = glass crash + timpani boom + a coin blip for the +1 ball;
- bed: B minor drone (constant, so the loop seam is smooth) + tremolo strings that swell with the ring count,
  a riser into the last ring, the ESCAPE = impact + two big B-minor stabs (Grieg's ending), the rebuild = an
  ascending arpeggio, one note per ring popping back in.
Length = D = 44 s = 22 bars at 120 BPM."""
import json, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(HERE))
from chiptune import hz, noise  # noqa: E402
from stereo import StereoSong, SR  # noqa: E402
from sim import D, GO, NR  # noqa: E402
from render import BRK, DONE, REB0, BALL_BACK, COUNT  # noqa: E402
rng = np.random.default_rng(46)
src = (ROOT / "videos/30-vibration/build.py").read_text()
exec(src[src.index("def lp("):src.index("S = StereoSong")])

EV = json.loads((HERE / "events.json").read_text())
THEME = [59, 61, 62, 64, 66, 62, 66, 65, 61, 65, 64, 60, 64, 59, 61, 62, 64, 66, 62, 66, 71, 69, 66, 62, 66, 69]
BASS = [47] * 7 + [49] * 3 + [48] * 3 + [47] * 8 + [50] * 5
LONG = {6, 9, 12, 20, 25}                        # held notes in the original phrase

def pizz(midi, vol, dur=0.5):
    n = int(dur * SR); t = np.arange(n) / SR; f = hz(midi); x = np.zeros(n)
    for h, a in ((1, 1.0), (2, 0.5), (3, 0.28), (4, 0.15), (5, 0.08)):
        x += a * np.sin(2 * np.pi * f * h * t) * np.exp(-t * (6 + 9 * h))
    return x * vol * np.clip(t / 0.002, 0, 1)
def bell(midi, vol, dur=1.0):
    n = int(dur * SR); t = np.arange(n) / SR; f = hz(midi)
    return (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t / 0.2) + 0.2 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t / 0.06)) * vol * np.exp(-t / 0.4) * np.clip(t / 0.002, 0, 1)
def glint(vol):
    n = int(0.05 * SR); t = np.arange(n) / SR
    return np.sin(2 * np.pi * (3000 + 1500 * rng.random()) * t) * np.exp(-t / 0.008) * vol
def glass(vol, seed):
    n = int(0.9 * SR); t = np.arange(n) / SR; nz = noise(0.9, 1.0, 0.9, rate=44100, seed=seed)[:n]
    x = hp(nz, 3000) * np.exp(-t / 0.12) * 0.5
    for f in rng.uniform(2500, 7000, 7): x += np.sin(2 * np.pi * f * t + rng.random() * 6) * np.exp(-t / rng.uniform(0.08, 0.3)) * 0.12
    return x * vol
def timp(midi, vol):
    n = int(1.4 * SR); t = np.arange(n) / SR; f = hz(midi)
    x = np.sin(2 * np.pi * np.cumsum(f * (1 + 0.25 * np.exp(-t / 0.03))) / SR) + 0.3 * np.sin(2 * np.pi * f * 1.5 * t)
    return (x * np.exp(-t / 0.45) + lp(noise(1.4, 1.0, 1.4, rate=44100, seed=3)[:n], 400) * np.exp(-t / 0.05) * 0.6) * vol
def stab(notes, dur, vol):
    n = int(dur * SR); t = np.arange(n) / SR; x = np.zeros(n)
    for m in notes:
        for d in (-0.004, 0.0, 0.004): ph = hz(m) * (1 + d) * t; x += 2 * (ph % 1) - 1
    return lp(x, 3200) / (3 * len(notes)) * vol * np.clip(t / 0.006, 0, 1) * np.exp(-t / 0.5)
def tremolo(notes, dur, vol, rate=13.0):
    n = int(dur * SR); t = np.arange(n) / SR; x = np.zeros(n)
    for m in notes:
        for d in (-0.003, 0.003): ph = hz(m) * (1 + d) * t; x += 2 * (ph % 1) - 1
    am = 0.6 + 0.4 * np.sin(2 * np.pi * rate * t) ** 2
    return lp(x, 2200) / (2 * len(notes)) * am * vol

S = StereoSong(120, int(round(D / 2.0)))
# drone: constant all along (seamless)
nD = int(D * SR); td = np.arange(2 * nD) / SR                   # built over 2 loops, keep the 2nd (filter settled)
def fper(m): return round(hz(m) * D) / D                       # exactly periodic with the loop (no click at the seam)
drone = sum(np.sin(2 * np.pi * (fper(m) + d / D) * td + 1.3 * q) for q, m in enumerate((35, 42, 47)) for d in (-3, 3)) * 0.5
drone = lp(drone + 0.2 * np.sin(2 * np.pi * 2 * fper(47) * td), 600) * 0.05 * (1 + 0.15 * np.sin(2 * np.pi * td / 4.0))
S.add(drone[nD:], 0.0, 0, "pads")
# tremolo strings that swell with the ring count (zero at both ends)
def ring_at(t): return sum(1 for b in BRK if b <= t)
for k in range(NR):
    t0 = GO if k == 0 else BRK[k - 1]; t1 = BRK[k]
    S.add(tremolo([59, 66] if k < 5 else [59, 62, 66, 71], t1 - t0 + 0.4, 0.012 + 0.006 * k, rate=8 + 1.2 * k) * np.clip(np.arange(int((t1 - t0 + 0.4) * SR)) / SR / 0.3, 0, 1)
          * np.clip((t1 - t0 + 0.4 - np.arange(int((t1 - t0 + 0.4) * SR)) / SR) / 0.4, 0, 1), t0, 0, "pads")
# the melody: one note per bounce
b = [e for e in EV["events"] if e[1] == "bounce"]
idx = 0; last = -9.0
for (t, kind, ring, ang, i) in b:
    pan = float(np.clip(np.cos(ang) * 0.7, -0.7, 0.7))
    if t - last < 0.045:
        S.add(glint(0.05), t, pan, "notes"); continue
    j = idx % len(THEME); m = THEME[j]; bm = BASS[j]
    reg = 0 if ring < 3 else 12
    gap = 0.6 if j in LONG else 0.35
    S.add(pizz(m + reg, 0.2, gap + 0.3), t, pan, "notes")
    S.add(pizz(bm - (0 if ring < 3 else 0), 0.16 if ring >= 2 else 0.1, 0.5), t, -pan * 0.5, "bass")
    if ring >= 6: S.add(bell(m + 24, 0.045 + 0.006 * (ring - 6), 0.8), t, pan * 0.6, "bells")
    S.add(glint(0.018), t, pan, "notes")
    idx += 1; last = t
# ring breaks
for k, tb in enumerate(BRK):
    S.add(glass(0.12 + 0.01 * k, 100 + k), tb, float(rng.uniform(-0.4, 0.4)), "fx")
    S.add(timp(35 if k % 2 == 0 else 42, 0.3), tb, 0, "fx")
    if tb < DONE: S.add(blip(83, 0.1, 0.25), tb + 0.06, 0, "fx"); S.add(blip(90, 0.09, 0.3), tb + 0.13, 0, "fx")
# countdown + GO
for tc in COUNT: S.add(blip(71, 0.12, 0.3), tc, 0, "fx"); S.add(timp(35, 0.12), tc, 0, "fx")
S.add(blip(83, 0.15, 0.5), GO, 0, "fx"); S.add(impact(0.3), GO, 0, "fx")
# into the last ring + escape
S.add(riser(DONE - BRK[8], 0.06, seed=4), BRK[8])
S.add(impact(0.6), DONE, 0, "fx")
S.add(stab([47, 54, 59, 62, 66], 1.0, 0.3), DONE, 0, "fx"); S.add(stab([47, 54, 59, 62, 66, 71], 1.6, 0.34), DONE + 0.5, 0, "fx")
S.add(timp(35, 0.4), DONE, 0, "fx"); S.add(timp(35, 0.45), DONE + 0.5, 0, "fx")
for q, m in enumerate((71, 74, 78, 83, 86)): S.add(bell(m, 0.06, 1.2), DONE + 0.5 + 0.07 * q, 0.5 if q % 2 else -0.5, "bells")
# rebuild: one ascending note per ring popping back in, then the ball
ARP = [59, 62, 66, 71, 74, 78, 83, 86, 90, 95]
for k in range(NR): S.add(bell(ARP[k], 0.05, 0.6), REB0 + 0.13 * k, -0.5 + k / 9, "bells")
S.add(blip(71, 0.1, 0.3), BALL_BACK, 0, "fx")
S.reverb("notes", 0.22, 1.5, 21); S.reverb("bass", 0.1, 1.0, 22); S.reverb("bells", 0.35, 2.2, 23)
S.reverb("pads", 0.3, 2.4, 41); S.reverb("fx", 0.25, 1.8, 31)
# static loudness gain (ffmpeg's dynamic loudnorm would ramp at the start and break the loop seam)
import subprocess, wave as _wave
X = S.mix(gains={"notes": 1.0, "bass": 0.8, "bells": 0.9, "fx": 0.9, "pads": 0.9}); X = np.tanh(X / np.max(np.abs(X)) * 1.1) * 0.85
def _write(path, y):
    with _wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y, -1, 1).T * 32767).astype(np.int16).tobytes())
_write(HERE / "music.wav", X)
r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(HERE / "music.wav"), "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True)
I = float(json.loads(r.stderr[r.stderr.rindex("{"):])["input_i"]); Y = X * 10 ** ((-14 - I) / 20)
pk = np.max(np.abs(Y))
if pk > 0.9: Y = np.where(np.abs(Y) > 0.7, np.sign(Y) * (0.7 + 0.2 * np.tanh((np.abs(Y) - 0.7) / 0.2)), Y)
_write(HERE / "music.wav", Y); print("loudness", I, "-> -14, peak", pk)
print("sound", D, "melody notes", idx)
