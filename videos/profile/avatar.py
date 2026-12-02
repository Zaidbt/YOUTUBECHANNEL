"""@8BITLOOP profile picture (YouTube + Instagram), in the neon-rings look of the satisfying videos (046/047).
Writes avatar_A/B/C.png (1080x1080, content kept inside the circular crop) + preview.png (big + real-size circles).
A = an '8' made of two rainbow neon loops with a glowing ball · B = a chunky pixel '8' in rainbow neon ·
C = rainbow rings with gaps + a pixel 8 in the middle."""
import colorsys, math
from pathlib import Path
import skia
HERE = Path(__file__).resolve().parent
S = 1080; C = S / 2
SAMP = skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear)
def hsv(h, s=0.85, v=1.0, a=1.0):
    r, g, b = colorsys.hsv_to_rgb(h % 1, s, v); return skia.Color4f(r, g, b, a).toColor()
def background(c):
    p = skia.Paint(); p.setShader(skia.GradientShader.MakeRadial(skia.Point(C, C * 0.9), S * 0.75, [skia.ColorSetRGB(30, 22, 72), skia.ColorSetRGB(10, 8, 28), skia.ColorSetRGB(3, 3, 12)], [0.0, 0.55, 1.0]))
    c.drawRect(skia.Rect(0, 0, S, S), p)
def bloom(c, layer):
    img = layer.makeImageSnapshot(); sm = skia.Surface(S // 4, S // 4); sc = sm.getCanvas(); sc.clear(skia.ColorTRANSPARENT)
    sc.drawImageRect(img, skia.Rect(0, 0, S // 4, S // 4), SAMP); simg = sm.makeImageSnapshot()
    for sigma, amt in ((3.0, 0.9), (11.0, 0.75)):
        p = skia.Paint(); p.setImageFilter(skia.ImageFilters.Blur(sigma, sigma)); p.setBlendMode(skia.BlendMode.kPlus); p.setAlphaf(amt)
        c.saveLayer(None, None); c.scale(4, 4); c.drawImage(simg, 0, 0, SAMP, p); c.restore()
    c.drawImage(img, 0, 0)
def rainbow_sweep(cx, cy, h0=0.0, rot=0.0):
    cols = [hsv(h0 + k / 12, 0.8, 1.0) for k in range(13)]
    m = skia.Matrix(); m.setRotate(rot, cx, cy)
    return skia.GradientShader.MakeSweep(cx, cy, cols, None, skia.TileMode.kClamp, 0, 360, 0, m)
def orb(c, x, y, r, h=0.55):
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(x, y), r, [hsv(h, 0.0, 1.0), hsv(h, 0.1, 1.0), hsv(h, 0.9, 1.0, 0.85), hsv(h, 1.0, 0.8, 0.0)], [0.0, 0.3, 0.55, 1.0]))
    c.drawCircle(x, y, r, p)
EIGHT = ["01110", "10001", "10001", "10001", "01110", "10001", "10001", "10001", "01110"]   # 5x9 pixel '8'
def pixel8(c, cx, cy, cell, rainbow=True, gap=0.12):
    rows = len(EIGHT); cols = len(EIGHT[0]); x0 = cx - cols * cell / 2; y0 = cy - rows * cell / 2
    for r, row in enumerate(EIGHT):
        for q, ch in enumerate(row):
            if ch != "1": continue
            col = hsv(0.92 + 0.075 * r, 0.75, 1.0) if rainbow else skia.ColorWHITE
            g = cell * gap
            c.drawRoundRect(skia.Rect(x0 + q * cell + g, y0 + r * cell + g, x0 + (q + 1) * cell - g, y0 + (r + 1) * cell - g), cell * 0.14, cell * 0.14, skia.Paint(AntiAlias=True, Color=col))

def make(kind):
    srf = skia.Surface(S, S); c = srf.getCanvas(); background(c)
    lay = skia.Surface(S, S); lc = lay.getCanvas(); lc.clear(skia.ColorTRANSPARENT)
    if kind == "A":
        r1, r2 = 172, 200; y1, y2 = C - 186, C + 186
        for (cy, r, h0, rot) in ((y1, r1, 0.0, -90), (y2, r2, 0.5, 90)):
            p = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=66, StrokeCap=skia.Paint.kRound_Cap)
            p.setShader(rainbow_sweep(C, cy, h0, rot)); lc.drawCircle(C, cy, r, p)
            hl = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=12, Color=skia.Color4f(1, 1, 1, 0.55).toColor())
            lc.drawCircle(C, cy, r, hl)
        a = math.radians(-35); orb(lc, C + r2 * math.cos(a), y2 + r2 * math.sin(a), 72, 0.53)
    elif kind == "B":
        pixel8(lc, C, C, 82)
        a = math.radians(-50); orb(lc, C + 290, C - 300, 0, 0.5)
    else:
        R = [190, 245, 300, 355]; gaps = [200, 20, 130, 300]
        for k, (r, g) in enumerate(zip(R, gaps)):
            p = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=30, StrokeCap=skia.Paint.kRound_Cap, Color=hsv(0.0 + 0.2 * k, 0.8, 1.0))
            lc.drawArc(skia.Rect(C - r, C - r, C + r, C + r), g + 22, 316, False, p)
        pixel8(lc, C, C, 34, rainbow=False)
    bloom(c, lay)
    return srf.makeImageSnapshot()

def circle_crop(img, size):
    s = skia.Surface(size, size); c = s.getCanvas(); c.clear(skia.ColorTRANSPARENT)
    path = skia.Path(); path.addCircle(size / 2, size / 2, size / 2); c.clipPath(path, doAntiAlias=True)
    c.drawImageRect(img, skia.Rect(0, 0, size, size), SAMP); return s.makeImageSnapshot()

imgs = {}
for k in "ABC":
    imgs[k] = make(k); imgs[k].save(str(HERE / f"avatar_{k}.png"))
PW, PH = 3 * 420 + 80, 640
pv = skia.Surface(PW, PH); c = pv.getCanvas(); c.clear(skia.ColorSetRGB(245, 245, 248))
font = skia.Font(skia.Typeface("Arial"), 40)
for i, k in enumerate("ABC"):
    x = 40 + i * 420
    c.drawImage(circle_crop(imgs[k], 380), x, 40)
    c.drawImage(circle_crop(imgs[k], 110), x + 40, 460)
    c.drawImage(circle_crop(imgs[k], 40), x + 200, 495)
    c.drawString(k, x + 300, 520, font, skia.Paint(AntiAlias=True, Color=skia.ColorSetRGB(40, 40, 50)))
pv.makeImageSnapshot().save(str(HERE / "preview.png")); print("ok")
