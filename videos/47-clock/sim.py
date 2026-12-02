"""Video 047 · 10 rings, 30 seconds — balls inside 10 rotating neon rings. Each ring has a DOOR that only opens on
the beat (120 BPM, open for a short window after every beat), so escapes land on the music. Slipping through shatters
the ring and spawns +1 ball. A 30 s clock runs from GO: does it get out in time? (tuned: last ring with ~0.4 s left).
Writes sim.pkl (per-frame balls + current ring) and events.json."""
import json, math, os, pickle
from pathlib import Path
import numpy as np

OUT = Path(__file__).resolve().parent
W, H, FPS = 1080, 1920, 60
BPM = 120; BEAT = 60 / BPM; BAR = 4 * BEAT
D = 19 * BAR                                       # 38 s
GO = 2 * BAR                                       # 4 s: hook bar, then 3-2-1-GO bar
LIMIT = 30.0; END = GO + LIMIT                     # the clock hits 0 at 34 s
OPEN = float(os.environ.get("OPEN", "0.25"))        # door open window after each beat
CX, CY = 540.0, 1080.0
NR = 10
R = [110 + 40 * k for k in range(NR)]
GAP0 = float(os.environ.get("GAP0", "60")); GAP1 = float(os.environ.get("GAP1", "24"))
def gap_w(k): return math.radians(GAP0 + (GAP1 - GAP0) * k / (NR - 1))
BR = 13.0
G = 900.0
CAP = 1700.0
V0 = 560.0
def omega(k): return (2 * math.pi / D) * (3 + (k % 3)) * (1 if k % 2 == 0 else -1)   # whole turns per loop
def gap_center(k, t): return (k * 2.4) + omega(k) * t
def door_open(t): return t >= GO and (t % BEAT) < OPEN

def run(seed=int(os.environ.get("SEED", "34")), boost=float(os.environ.get("BOOST", "1.0"))):
    rng = np.random.default_rng(seed)
    a0 = rng.uniform(0, 2 * math.pi)
    balls = [[CX, CY, V0 * math.cos(a0), V0 * math.sin(a0), 0.0]]
    ring = 0; events = []; states = []; broke = []
    SUB = 10; dt = 1 / (FPS * SUB); nf = int(round(D * FPS)); done_t = None
    for f in range(nf):
        t = f / FPS
        for s in range(SUB):
            ts = t + s * dt
            if ts < GO: continue
            spawn = 0; op = door_open(ts)
            for i, b in enumerate(balls):
                b[3] += G * dt; b[0] += b[2] * dt; b[1] += b[3] * dt
                if ring >= NR: continue
                dx, dy = b[0] - CX, b[1] - CY; d = math.hypot(dx, dy)
                if d <= R[ring] - BR: continue
                ang = math.atan2(dy, dx); gc = gap_center(ring, ts)
                diff = (ang - gc + math.pi) % (2 * math.pi) - math.pi
                ingap = abs(diff) < gap_w(ring) / 2 - math.atan2(BR, R[ring])
                if ingap and (op or d > R[ring]):          # through the open door (or already past the wall line)
                    if d > R[ring] + BR:
                        broke.append((round(ts, 4), ring, i)); events.append((round(ts, 4), "break", ring, ang, i))
                        ring += 1; spawn += 1
                        if ring == NR: done_t = ts
                        if ring >= NR: break
                else:
                    nx, ny = dx / d, dy / d; vn = b[2] * nx + b[3] * ny
                    if vn > 0:
                        b[2] -= 2 * vn * nx; b[3] -= 2 * vn * ny
                        sp = math.hypot(b[2], b[3]); tgt = min(CAP, max(sp * boost, 480.0)); b[2] *= tgt / sp; b[3] *= tgt / sp
                        b[2] += -ny * rng.uniform(-30, 30); b[3] += nx * rng.uniform(-30, 30)
                        events.append((round(ts, 4), "bounce", ring, math.atan2(dy, dx), i))
                    b[0], b[1] = CX + nx * (R[ring] - BR), CY + ny * (R[ring] - BR)
            for _ in range(spawn if ring < NR else 0):
                a = rng.uniform(-math.pi * 0.9, -math.pi * 0.1); sp = V0 * 1.2
                balls.append([CX, CY, sp * math.cos(a), sp * math.sin(a), ts])
        states.append(([tuple(b[:2]) + (b[4],) for b in balls], ring))
    return states, events, broke, done_t

if __name__ == "__main__":
    states, events, broke, done_t = run()
    with open(OUT / "sim.pkl", "wb") as fh: pickle.dump(states, fh)
    (OUT / "events.json").write_text(json.dumps({"events": events, "broke": broke, "done": done_t}))
    print("done", done_t, "breaks", [b[0] for b in broke], "bounces", sum(1 for e in events if e[1] == "bounce"))
