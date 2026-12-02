"""Render video 047 (10 rings, 30 seconds) with skia: rainbow neon rings whose DOORS snap open on every beat, glowing
balls with trails, sparks on every bounce, rings shattering into arc fragments, a 30 s countdown clock with a shrinking
bar, +1 ball per escape, hype stamps, MADE IT with the time left, then the rings pop back in (seamless loop).
usage: python3 render.py out.mp4 [f0 f1] | --still f ..."""
import bisect, colorsys, json, math, pickle, subprocess, sys
from pathlib import Path
import numpy as np
import skia
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from sim import W, H, FPS, D, GO, CX, CY, NR, R, BR, gap_center, gap_w, BEAT, BAR, END, OPEN

S = pickle.load(open(HERE / "sim.pkl", "rb")); NF = len(S)
EV = json.loads((HERE / "events.json").read_text())
BRK = [b[0] for b in EV["broke"]]; DONE = EV["done"]
BOUNCES = [e for e in EV["events"] if e[1] == "bounce"]; BT = [e[0] for e in BOUNCES]
BEBAS = skia.Typeface.MakeFromFile(str(ROOT / "public/fonts/BebasNeue-Regular.ttf"))
MONO = skia.Typeface.MakeFromFile(str(ROOT / "public/fonts/SpaceMono-Bold.ttf"))
REB0 = 18 * BAR                       # rebuild starts (rings pop back in, inner first)
BALL_BACK = D - 1.05                     # the ball pops back in at the centre
HOOK_IN = D - 0.85                       # the hook is settled from here to the end (= frame 0)
COUNT = [GO - 1.5, GO - 1.0, GO - 0.5]   # 3-2-1 (GO! at GO)

def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def backout(x):
    k = min(1, max(0, x)); c = 1.9; return 1 + (c + 1) * (k - 1) ** 3 + c * (k - 1) ** 2
def hsv(h, s=0.85, v=1.0, a=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1, s, v); return skia.Color4f(r, g, b, a).toColor()
def RH(k): return (0.0 + 0.085 * k) % 1          # ring hue: red → orange → … → violet
def BH(i): return (0.53 + 0.137 * i) % 1         # ball hue
SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)
def orb(h):
    Z = 64; srf = skia.Surface(Z, Z); c = srf.getCanvas(); c.clear(skia.ColorTRANSPARENT); p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(Z / 2, Z / 2), Z / 2, [hsv(h, 0.0, 1.0), hsv(h, 0.15, 1.0), hsv(h, 0.9, 1.0, 0.9), hsv(h, 1.0, 0.8, 0.0)], [0.0, 0.28, 0.5, 1.0]))
    c.drawCircle(Z / 2, Z / 2, Z / 2, p); return srf.makeImageSnapshot()
ORBS = [orb(BH(i)) for i in range(12)]
RNG = np.random.default_rng(46)
STARS = [(RNG.uniform(0, W), RNG.uniform(0, H), RNG.uniform(0.6, 2.0), RNG.uniform(0, 6.28), int(RNG.integers(1, 4))) for _ in range(140)]
FRAGS = {k: [(RNG.uniform(260, 620), RNG.uniform(-6, 6), RNG.uniform(-260, 120)) for _ in range(22)] for k in range(NR)}
SPARK = [(RNG.uniform(-1.1, 1.1), RNG.uniform(140, 420)) for _ in range(7)]
CONF = [(RNG.uniform(-900, 900), RNG.uniform(-1500, -500), RNG.random(), RNG.uniform(5, 11), RNG.uniform(200, 700)) for _ in range(120)]

def text(c, s, x, y, size, color, font, glow=None, alpha=1.0, align="center"):
    f = skia.Font(font, size); w = f.measureText(s); xx = x - w / 2 if align == "center" else (x - w if align == "right" else x)
    if glow is not None:
        g = skia.Paint(AntiAlias=True, Color=glow); g.setAlphaf(0.8 * alpha); g.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, size * 0.12)); c.drawString(s, xx, y, f, g)
    p = skia.Paint(AntiAlias=True, Color=color); p.setAlphaf(alpha); c.drawString(s, xx, y, f, p)
def rainbow_text(c, s, x, y, size, h0, alpha=1.0, dh=0.085):
    f = skia.Font(BEBAS, size); w = f.measureText(s); xx = x - w / 2; j = 0
    for ch in s:
        cw = f.measureText(ch)
        if ch != " ":
            text(c, ch, xx, y, size, hsv(h0 + dh * j, 0.75, 1.0), BEBAS, glow=hsv(h0 + dh * j, 1.0, 1.0), alpha=alpha, align="left"); j += 1
        xx += cw

def ring_alive(k, t):
    if t < BRK[k]: return 1.0
    if t >= REB0: return ease((t - REB0 - 0.13 * k) / 0.22)
    return 0.0

def draw_ring(c, k, t, cur):
    a = ring_alive(k, t)
    if a <= 0: return
    pop = backout((t - REB0 - 0.13 * k) / 0.3) if t >= REB0 else 1.0
    rr = (R[k] + 4) * (0.55 + 0.45 * pop)
    gc = gap_center(k, t); gw = gap_w(k)
    hot = k == cur
    # bounce flash on this ring (recent hits)
    j = bisect.bisect_right(BT, t); flash = 0.0
    for e in BOUNCES[max(0, j - 12):j]:
        if e[2] == k and t - e[0] < 0.22: flash = max(flash, 1 - (t - e[0]) / 0.22)
    h = RH(k)
    p = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeCap=skia.Paint.kRound_Cap,
                   StrokeWidth=(11 if hot else 7) + 4 * flash, Color=hsv(h, 0.8 - 0.4 * flash, 1.0, a * (1.0 if hot else 0.62)))
    oval = skia.Rect(CX - rr, CY - rr, CX + rr, CY + rr)
    c.drawArc(oval, math.degrees(gc + gw / 2), 360 - math.degrees(gw), False, p)
    # the door: shut, it snaps open on every beat (only while the clock runs)
    op = 0.0
    if GO <= t < DONE:
        u = t % BEAT; op = ease(u / 0.04) * (1 - ease((u - OPEN + 0.04) / 0.04)) if u < OPEN else 0.0
    if op < 1:
        dp = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=6 if hot else 4, Color=hsv(h, 0.1, 1.0, a * (1 - op) * (1.0 if hot else 0.5)))
        dp.setPathEffect(skia.DashPathEffect.Make([10, 8], 0))
        c.drawArc(oval, math.degrees(gc - gw / 2), math.degrees(gw) * 0.5 * (1 - op), False, dp)
        c.drawArc(oval, math.degrees(gc + gw / 2), -math.degrees(gw) * 0.5 * (1 - op), False, dp)
    # bright gap caps (they pulse when the door opens)
    for sgn in (-1, 1):
        ang = gc + sgn * gw / 2
        c.drawCircle(CX + rr * math.cos(ang), CY + rr * math.sin(ang), ((8 if hot else 5) + 6 * op) * a, skia.Paint(AntiAlias=True, Color=hsv(h, 0.25 * (1 - op), 1.0, a)))
    # contact glints
    for e in BOUNCES[max(0, j - 12):j]:
        u = t - e[0]
        if e[2] != k or u >= 0.3: continue
        g = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeCap=skia.Paint.kRound_Cap, StrokeWidth=16 * (1 - u / 0.3) + 4, Color=hsv(h, 0.1, 1.0, 1 - u / 0.3))
        c.drawArc(oval, math.degrees(e[3]) - 14, 28, False, g)

def draw_world(c, fi, t):
    balls, cur = S[min(fi, NF - 1)]
    if t >= REB0: cur = 0
    # faint guide halo behind the target ring
    live = t < DONE or t >= REB0
    if live and cur < NR:
        ha = 1.0 if t < DONE else ease((t - REB0) / 0.4)
        hp = skia.Paint(AntiAlias=True); hp.setAlphaf(ha)
        hp.setShader(skia.GradientShader.MakeRadial(skia.Point(CX, CY), R[cur] + 60, [hsv(RH(cur), 0.9, 0.5, 0.0), hsv(RH(cur), 0.9, 0.5, 0.0), hsv(RH(cur), 0.9, 0.6, 0.22), hsv(RH(cur), 0.9, 0.5, 0.0)], [0.0, 0.7, 0.93, 1.0]))
        c.drawCircle(CX, CY, R[cur] + 60, hp)
    for k in range(NR - 1, -1, -1): draw_ring(c, k, t, cur if live else -1)
    # shattering rings + shockwaves
    for k in range(NR):
        u = t - BRK[k]
        if not (0 <= u < 1.4) or t >= REB0: continue
        gc = gap_center(k, BRK[k]); gw = gap_w(k); n = len(FRAGS[k]); seg = (2 * math.pi - gw) / n
        for q, (sp, rot, up) in enumerate(FRAGS[k]):
            a0 = gc + gw / 2 + q * seg; am = a0 + seg / 2
            px = CX + (R[k] + sp * u) * math.cos(am) - CX * 0; py = CY + (R[k] + sp * u) * math.sin(am) + up * u + 900 * u * u
            px = CX + (R[k] + sp * u) * math.cos(am)
            al = 1 - u / 1.4
            c.save(); c.translate(px, py); c.rotate(math.degrees(am) + rot * u * 60)
            seg_len = R[k] * seg * 0.42
            c.drawLine(0, -seg_len, 0, seg_len, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeCap=skia.Paint.kRound_Cap, StrokeWidth=9, Color=hsv(RH(k), 0.55, 1.0, al)))
            c.restore()
        if u < 0.6:
            c.drawCircle(CX, CY, R[k] + 420 * u, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=14 * (1 - u / 0.6) + 1, Color=hsv(RH(k), 0.5, 1.0, 0.8 * (1 - u / 0.6))))
    # bounce sparks
    j = bisect.bisect_right(BT, t)
    for e in BOUNCES[max(0, j - 30):j]:
        u = t - e[0]
        if u >= 0.4: continue
        h = RH(e[2]); bx, by = CX + (R[e[2]] - 2) * math.cos(e[3]), CY + (R[e[2]] - 2) * math.sin(e[3])
        for (da, sp) in SPARK:
            ang = e[3] + math.pi + da; px = bx + sp * u * math.cos(ang); py = by + sp * u * math.sin(ang) + 300 * u * u
            c.drawCircle(px, py, 4.5 * (1 - u / 0.4) + 0.5, skia.Paint(AntiAlias=True, Color=hsv(h, 0.35, 1.0, 1 - u / 0.4)))
    # balls + trails
    show = t < REB0 + 0.2
    if show:
        for i in range(len(balls)):
            if balls[i][2] > t: continue
            hcol = BH(i); prev = None
            for jj in range(9, -1, -1):
                ff = fi - jj
                if ff < 0 or i >= len(S[ff][0]): continue
                x, y, _ = S[ff][0][i]
                if prev is not None and jj > 0:
                    al = (1 - jj / 10) * 0.85
                    c.drawLine(prev[0], prev[1], x, y, skia.Paint(AntiAlias=True, StrokeCap=skia.Paint.kRound_Cap, StrokeWidth=BR * 1.6 * (1 - jj / 11), Color=hsv(hcol, 0.8, 1.0, al)))
                elif prev is not None:
                    c.drawLine(prev[0], prev[1], x, y, skia.Paint(AntiAlias=True, StrokeCap=skia.Paint.kRound_Cap, StrokeWidth=BR * 1.6, Color=hsv(hcol, 0.8, 1.0, 0.9)))
                prev = (x, y)
            x, y, born = balls[i]
            sc = backout((t - born) / 0.25) if born > 0 else 1.0
            if t < GO: sc *= 1 + 0.12 * math.sin(2 * math.pi * t / 0.5)     # idle pulse on the beat (period 0.5 s divides D)
            r = BR * 2.3 * sc
            c.drawImageRect(ORBS[i % len(ORBS)], skia.Rect(x - r, y - r, x + r, y + r), SAMP, skia.Paint(AntiAlias=True))
    if t >= BALL_BACK:                                                       # the ball returns for the loop
        sc = backout((t - BALL_BACK) / 0.3) * (1 + 0.12 * math.sin(2 * math.pi * t / 0.5)); r = BR * 2.3 * sc
        c.drawImageRect(ORBS[0], skia.Rect(CX - r, CY - r, CX + r, CY + r), SAMP, skia.Paint(AntiAlias=True))
    # escape: rainbow burst
    if DONE <= t < REB0 + 0.6:
        u = t - DONE
        for k in range(NR):
            uu = u - 0.05 * k
            if 0 <= uu < 1.0:
                c.drawCircle(CX, CY, 40 + 900 * uu, skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=18 * (1 - uu), Color=hsv(RH(k), 0.7, 1.0, 1 - uu)))
        for (vx, vy, hq, sz, spin) in CONF:
            px = CX + vx * u * 0.8; py = CY + vy * u * 0.8 + 1100 * u * u * 0.8
            if py < H + 20 and u < 2.8:
                c.save(); c.translate(px, py); c.rotate(spin * u); c.drawRect(skia.Rect(-sz, -sz / 2, sz, sz / 2), skia.Paint(AntiAlias=True, Color=hsv(hq, 0.7, 1.0, max(0.0, 1 - u / 2.8)))); c.restore()

SW, SH = W // 4, H // 4
def draw(main, layer, small, fi):
    t = fi / FPS; c = main.getCanvas()
    shk = 0.0
    for b in BRK[:-1]:
        if 0 <= t - b < 0.15: shk = max(shk, 9 * (1 - (t - b) / 0.15))
    if 0 <= t - DONE < 0.6: shk = max(shk, 26 * (1 - (t - DONE) / 0.6))
    c.save(); c.translate(shk * math.sin(t * 97), shk * math.cos(t * 83))
    bg = skia.Paint(); bg.setShader(skia.GradientShader.MakeLinear([skia.Point(0, 0), skia.Point(0, H)], [skia.ColorSetRGB(10, 8, 28), skia.ColorSetRGB(3, 3, 12)])); c.drawRect(skia.Rect(-40, -40, W + 40, H + 40), bg)
    for (x, y, s, ph, m) in STARS:
        c.drawCircle(x, y, s, skia.Paint(AntiAlias=True, Color=skia.Color4f(0.8, 0.85, 1, 0.25 + 0.25 * math.sin(2 * math.pi * m * t / D * 11 + ph)).toColor()))
    lc = layer.getCanvas(); lc.clear(skia.ColorTRANSPARENT)
    draw_world(lc, fi, t)
    img = layer.makeImageSnapshot()
    sc = small.getCanvas(); sc.clear(skia.ColorTRANSPARENT); sc.drawImageRect(img, skia.Rect(0, 0, SW, SH), SAMP); simg = small.makeImageSnapshot()
    for sigma, amt in ((2.5, 0.85), (9.0, 0.6)):
        p = skia.Paint(); p.setImageFilter(skia.ImageFilters.Blur(sigma, sigma)); p.setBlendMode(skia.BlendMode.kPlus); p.setAlphaf(amt)
        c.saveLayer(None, None); c.scale(4, 4); c.drawImage(simg, 0, 0, SAMP, p); c.restore()
    c.drawImage(img, 0, 0)
    balls, cur = S[min(fi, NF - 1)]
    # ---- header: hook (intro + loop end) / rings-left counter ----
    hook_a = 1.0 if t < GO - 0.15 else (ease((t - HOOK_IN + 0.35) / 0.35) if t >= HOOK_IN - 0.35 else 0.0)
    if t < GO: hook_a = 1.0 if t < GO - 0.2 else 1 - ease((t - GO + 0.2) / 0.2)
    if hook_a > 0:
        text(c, "ESCAPE 10 RINGS", 540, 250, 136, skia.ColorWHITE, BEBAS, glow=skia.ColorSetRGB(150, 160, 255), alpha=hook_a)
        rainbow_text(c, "IN 30 SECONDS", 540, 420, 172, 0.0, alpha=hook_a)
    cnt_a = 0.0
    if GO - 0.1 <= t < REB0 - 0.2: cnt_a = ease((t - GO + 0.1) / 0.25)
    elif REB0 - 0.2 <= t < REB0 + 0.1: cnt_a = 1 - ease((t - REB0 + 0.2) / 0.3)
    if cnt_a > 0:
        rem = max(0.0, END - min(t, DONE)); frac = rem / (END - GO)
        if rem > 10: tc, tg = skia.ColorWHITE, skia.ColorSetRGB(150, 160, 255)
        elif rem > 5: tc, tg = skia.ColorSetRGB(255, 220, 90), skia.ColorSetRGB(255, 150, 40)
        else: tc, tg = skia.ColorSetRGB(255, 90, 90), skia.ColorSetRGB(255, 30, 60)
        pk = 1.0
        if rem <= 5 and t < DONE: pk = 1 + 0.08 * max(0.0, 1 - (t % BEAT) / 0.18)          # heartbeat on every beat
        if t >= DONE: pk = 1 + 0.06 * math.sin((t - DONE) * 2 * math.pi * 2)
        c.save(); c.translate(540, 300); c.scale(pk, pk)
        text(c, f"{rem:05.2f}", 0, 0, 170, tc, MONO, glow=tg, alpha=cnt_a); c.restore()
        bw = 720; c.drawRoundRect(skia.Rect(540 - bw / 2, 336, 540 + bw / 2, 352), 8, 8, skia.Paint(AntiAlias=True, Color=skia.Color4f(1, 1, 1, 0.12 * cnt_a).toColor()))
        bp = skia.Paint(AntiAlias=True, Color=tc); bp.setAlphaf(cnt_a)
        c.drawRoundRect(skia.Rect(540 - bw / 2, 336, 540 - bw / 2 + bw * frac, 352), 8, 8, bp)
        if t < DONE:
            left = NR - cur; lastb = max([b for b in BRK if b <= t] or [-9]); pk2 = 1 + 0.35 * max(0.0, 1 - (t - lastb) / 0.2)
            c.save(); c.translate(540, 432); c.scale(pk2, pk2)
            text(c, f"{left} RINGS LEFT" if left > 1 else "1 RING LEFT", 0, 0, 74, hsv(RH(min(cur, NR - 1)), 0.55, 1.0), BEBAS, glow=hsv(RH(min(cur, NR - 1)), 1.0, 1.0), alpha=cnt_a); c.restore()
    # ---- ball row (+1 per escape) ----
    if GO <= t < REB0:
        n = sum(1 for b in balls if b[2] <= t); n = min(n, 10)
        for i in range(n):
            x = 540 + (i - (n - 1) / 2) * 58; born = balls[i][2]; sc2 = backout((t - born) / 0.25) if born > 0 else 1.0; r = 17 * sc2
            c.drawImageRect(ORBS[i], skia.Rect(x - r, 1650 - r, x + r, 1650 + r), SAMP, skia.Paint(AntiAlias=True))
    # +1 popups at the centre where the new ball spawns
    for k, b in enumerate(BRK[:-1]):
        u = t - b
        if 0 <= u < 0.7:
            k3 = backout(u / 0.15); a = 1 - max(0.0, (u - 0.45) / 0.25)
            c.save(); c.translate(CX, CY - 40 - 90 * u); c.scale(k3, k3)
            text(c, "+1", 0, 0, 96, skia.ColorWHITE, BEBAS, glow=hsv(BH(k + 1), 1.0, 1.0), alpha=a); c.restore()
    # ---- 3-2-1-GO ----
    for j, lab in enumerate(("3", "2", "1", "GO!")):
        tc = COUNT[j] if j < 3 else GO; u = t - tc
        if 0 <= u < 0.5:
            k4 = backout(u / 0.12); a = 1 - max(0.0, (u - 0.38) / 0.12)
            c.save(); c.translate(540, 1790); c.scale(k4, k4)
            text(c, lab, 0, 0, 150 if j < 3 else 160, skia.ColorWHITE if j < 3 else skia.ColorSetRGB(255, 215, 90), BEBAS,
                 glow=skia.ColorSetRGB(160, 170, 255) if j < 3 else skia.ColorSetRGB(255, 120, 40), alpha=a); c.restore()
    # ---- hype stamps (bottom) ----
    def stamp(msg, u, dur, h):
        if not (0 <= u < dur): return
        k3 = backout(u / 0.18) * (1 + 0.04 * math.sin(u * 2 * math.pi * 4)); a = 1 - max(0.0, (u - dur + 0.25) / 0.25)
        c.save(); c.translate(540, 1790); c.scale(k3, k3); c.rotate(-4)
        text(c, msg, 0, 0, 124, skia.ColorWHITE, BEBAS, glow=hsv(h, 1.0, 1.0), alpha=a); c.restore()
    stamp("TOO EASY?", t - (BRK[3] + 0.1), 1.6, RH(3))
    stamp("STUCK...", t - 20.0, 2.0, 0.0)
    stamp("10 SECONDS!", t - (END - 10), 1.0, 0.13)
    stamp("HURRY!!", t - 28.0, 2.0, 0.0)
    stamp("LAST RING!!", t - (BRK[8] + 0.05), 1.8, RH(9))
    # ---- ESCAPED! ----
    if DONE <= t < REB0 + 0.25:
        u = t - DONE; k2 = backout(u / 0.25) * (1 + 0.05 * math.sin(u * 2 * math.pi * 2)); a = 1 - ease((t - REB0 + 0.05) / 0.3)
        c.save(); c.translate(540, 1100); c.scale(k2, k2); c.rotate(-6)
        rainbow_text(c, "MADE IT!", 0, 60, 260, (u * 0.6) % 1, alpha=a, dh=0.11); c.restore()
        if u > 0.35: text(c, f"WITH {END - DONE:.2f} S LEFT", 540, 1300, 84, skia.ColorWHITE, BEBAS, glow=skia.ColorSetRGB(255, 60, 90), alpha=a * ease((u - 0.35) / 0.25))
    text(c, "@8BITLOOP", 540, 1895, 26, skia.ColorSetRGB(120, 128, 170), MONO)
    c.restore()

def surfaces(): return skia.Surface(W, H), skia.Surface(W, H), skia.Surface(SW, SH)
def main():
    out = sys.argv[1]; f0 = int(sys.argv[2]) if len(sys.argv) > 2 else 0; f1 = int(sys.argv[3]) if len(sys.argv) > 3 else NF - 1
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium", out], stdin=subprocess.PIPE)
    m, l, s = surfaces()
    for fi in range(f0, f1 + 1):
        draw(m, l, s, fi); proc.stdin.write(m.makeImageSnapshot().toarray(colorType=skia.ColorType.kRGBA_8888_ColorType).tobytes())
        if fi % 300 == 0: print("frame", fi, flush=True)
    proc.stdin.close(); proc.wait()
if __name__ == "__main__":
    if sys.argv[1] == "--still":
        m, l, s = surfaces()
        for fi in map(int, sys.argv[2:]): draw(m, l, s, fi); m.makeImageSnapshot().save(str(HERE / f"still_{fi}.png"))
    else: main()
