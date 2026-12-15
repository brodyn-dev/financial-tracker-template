"""Adegan 1-2 video 'Where did my money go?' (9:16, 1080x1920, 30fps, tanpa suara).
Render PIL (supersample 2x) -> ffmpeg (stdin raw). Fon ujian: Segoe UI (tukar ke DM Sans bila ttf ada).
Guna:  python video/scenes_1_2.py [--frames-dir DIR --at 0.5,2.5,4.0]   (simpan PNG utk semak)"""
import argparse, math, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS, S = 1080, 1920, 30, 2
FONT_R, FONT_B = "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf"
ACCENT_L, ACCENT_D = (31, 111, 235), (111, 168, 255)     # aksen atas putih / atas gelap
INK, MUTED = (16, 16, 16), (120, 126, 138)
_f = {}


def font(sz, bold=False):
    k = (sz, bold)
    if k not in _f:
        _f[k] = ImageFont.truetype(FONT_B if bold else FONT_R, int(sz * S))
    return _f[k]


def clamp(x): return max(0.0, min(1.0, x))
def ease_out(x): x = clamp(x); return 1 - (1 - x) ** 3
def ease_back(x):
    x = clamp(x); c1, c3 = 1.4, 2.4
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
def ease_io(x): x = clamp(x); return 3 * x * x - 2 * x ** 3
def lerp(a, b, t): return a + (b - a) * t
def mix(c1, c2, t): return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


def canvas(bg):
    return Image.new("RGB", (W * S, H * S), bg)


def text_runs(img, cx, y, runs, size, bold=True, alpha=1.0, bg=None, line_gap=1.15):
    """runs = [[(txt,color),...], ...] satu senarai per baris; ditengahkan di cx; alpha lewat campuran dgn bg."""
    d = ImageDraw.Draw(img)
    fnt = font(size, bold)
    for li, line in enumerate(runs):
        widths = [d.textlength(t, font=fnt) for t, _ in line]
        x = cx * S - sum(widths) / 2
        yy = (y + li * size * line_gap) * S
        for (t, col), wd in zip(line, widths):
            c = mix(bg, col, alpha) if bg is not None else col
            d.text((x, yy), t, font=fnt, fill=c)
            x += wd


_shadow = {}


def card(img, x, y, w, h, r, fill, shadow=(0, 0, 0), sh_alpha=60, blur=28, dy=18, outline=None):
    key = (w, h, r, blur, sh_alpha)
    if key not in _shadow:
        pad = blur * 3
        m = Image.new("L", (int((w + pad * 2) * S), int((h + pad * 2) * S)), 0)
        ImageDraw.Draw(m).rounded_rectangle([pad * S, pad * S, (pad + w) * S, (pad + h) * S], r * S, fill=sh_alpha)
        _shadow[key] = (m.filter(ImageFilter.GaussianBlur(blur * S / 2)), pad)
    m, pad = _shadow[key]
    img.paste(Image.new("RGB", m.size, shadow), (int((x - pad) * S), int((y - pad + dy) * S)), m)
    ImageDraw.Draw(img).rounded_rectangle([x * S, y * S, (x + w) * S, (y + h) * S], r * S, fill=fill, outline=outline,
                                          width=S * 2 if outline else 0)


# ---------------- Adegan 1: putih, kapsul kosong + kursor ----------------
BG1 = (244, 244, 241)


def scene1(t):
    img = canvas(BG1)
    # tajuk, perkataan demi perkataan
    words = [("Where", INK), ("did", INK), ("my", INK), ("money", ACCENT_L), ("go?", INK)]
    lines = [[words[0], words[1], words[2]], [words[3], words[4]]]
    idx = 0
    d = ImageDraw.Draw(img)
    fnt = font(124, True)
    for li, line in enumerate(lines):
        # lebar baris penuh utk kedudukan tetap
        tw = [d.textlength(w + " ", font=fnt) for w, _ in line]
        total = sum(tw) - d.textlength(" ", font=fnt)
        x = W * S / 2 - total / 2
        for (w, c), wd in zip(line, tw):
            a = ease_out((t - 0.25 - idx * 0.13) / 0.35)
            off = (1 - a) * 40 * S
            col = mix(BG1, c, a)
            d.text((x, 640 * S + li * 150 * S + off), w, font=fnt, fill=col)
            x += wd
            idx += 1
    # kapsul input
    a = ease_back((t - 0.9) / 0.55)
    cw, ch = 760 * max(a, 0.001), 150 * max(a, 0.001)
    if a > 0.01:
        card(img, W / 2 - cw / 2, 1130 - ch / 2, cw, ch, ch / 2, (255, 255, 255), sh_alpha=34, blur=26)
        if a > 0.9:
            txt = "RM ???"
            tt = clamp((t - 1.5) / 0.6)
            shown = txt[: int(len(txt) * tt + 0.001)]
            f2 = font(52, False)
            d = ImageDraw.Draw(img)
            tx = W * S / 2 - d.textlength(txt, font=f2) / 2
            d.text((tx, 1130 * S - 38 * S), shown, font=f2, fill=MUTED)
            # kursor berkelip
            if int(t * 2.2) % 2 == 0 or tt < 1:
                cxp = tx + d.textlength(shown, font=f2) + 8 * S
                d.rounded_rectangle([cxp, 1130 * S - 36 * S, cxp + 4 * S, 1130 * S + 36 * S], 2 * S, fill=ACCENT_L)
    return img


# ---------------- Adegan 2: gelap, kad fail 'Analyzing...' ----------------
def bg2():
    img = Image.new("RGB", (W * S, H * S), (11, 16, 32))
    g = Image.new("L", (W * S // 8, H * S // 8), 0)
    gd = ImageDraw.Draw(g)
    cx, cy, R = g.width * 0.5, g.height * 0.42, g.width * 0.75
    for i in range(40, 0, -1):
        gd.ellipse([cx - R * i / 40, cy - R * i / 40, cx + R * i / 40, cy + R * i / 40], fill=int(95 * (1 - i / 40) ** 1.6 + 0))
    g = g.resize(img.size, Image.BICUBIC).filter(ImageFilter.GaussianBlur(10 * S))
    glow = Image.new("RGB", img.size, (40, 90, 220))
    img.paste(glow, (0, 0), g)
    return img


_BG2 = None
FILES = [("bank_statement.pdf", (232, 72, 85), "PDF"), ("ewallet_history.pdf", (36, 160, 112), "PDF"),
         ("receipt_photo.jpg", (60, 130, 240), "JPG")]


def scene2(t):
    global _BG2
    if _BG2 is None:
        _BG2 = bg2()
    img = _BG2.copy()
    BG = (20, 30, 62)
    # tajuk
    a = ease_out((t - 0.05) / 0.45)
    text_runs(img, W / 2, 330 + (1 - a) * 30, [[("Drop in your", (255, 255, 255))], [("statements", ACCENT_D)]],
              112, True, alpha=a, bg=BG, line_gap=1.2)
    cw, ch, gap, y0 = 860, 190, 46, 760
    for i, (name, col, ext) in enumerate(FILES):
        ti = (t - 0.45 - i * 0.28) / 0.7
        a = ease_back(ti)
        if ti <= 0:
            continue
        y = y0 + i * (ch + gap) + (1 - clamp(a)) * 260 + (a - 1) * 0
        x = (W - cw) / 2
        op = clamp(ti * 2.2)
        base = mix(BG, (255, 255, 255), op)
        card(img, x, y, cw, ch, 36, base, sh_alpha=int(90 * op), blur=30, dy=22)
        # ikon
        ix, iy = x + 36, y + 36
        ImageDraw.Draw(img).rounded_rectangle([ix * S, iy * S, (ix + 118) * S, (iy + 118) * S], 26 * S, fill=mix(base, col, op))
        f = font(34, True)
        dd = ImageDraw.Draw(img)
        dd.text(((ix + 59) * S - dd.textlength(ext, font=f) / 2, (iy + 59) * S - 24 * S), ext, font=f, fill=mix(col, (255, 255, 255), op))
        dd.text(((x + 190) * S, (y + 38) * S), name, font=font(46, True), fill=mix(base, INK, op))
        # status: Analyzing... -> Done
        done_at = 2.55 + i * 0.35
        if t < done_at:
            dots = "." * (1 + int((t * 3 + i) % 3))
            dd.text(((x + 190) * S, (y + 100) * S), "Analyzing" + dots, font=font(38, False), fill=mix(base, MUTED, op))
        else:
            k = ease_out((t - done_at) / 0.3)
            green = (24, 150, 95)
            dd.text(((x + 190 + 44) * S, (y + 100) * S), "Done", font=font(38, True), fill=mix(base, green, k))
            cx0, cy0 = (x + 190 + 12) * S, (y + 100 + 26) * S
            pts = [(cx0, cy0), (cx0 + 11 * S, cy0 + 12 * S), (cx0 + 30 * S, cy0 - 12 * S)]
            dd.line(pts, fill=mix(base, green, k), width=int(6 * S), joint="curve")
    return img


TOTAL = 7.0
T1 = 3.2          # adegan 1 tamat
XF = 0.4          # crossfade


def frame(t):
    if t < T1 - XF:
        im = scene1(t)
    elif t < T1:
        k = ease_io((t - (T1 - XF)) / XF)
        im = Image.blend(scene1(t), scene2(0.0 + (t - (T1 - XF)) * 0.0), k)
    else:
        im = scene2(t - T1 + 0.0)
    return im.resize((W, H), Image.LANCZOS)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames-dir")
    ap.add_argument("--at", default="")
    ap.add_argument("--out", default=str(Path(__file__).parent / "out" / "scenes_1_2.mp4"))
    a = ap.parse_args()
    if a.at:
        Path(a.frames_dir).mkdir(parents=True, exist_ok=True)
        for s in a.at.split(","):
            frame(float(s)).save(Path(a.frames_dir) / f"t{float(s):05.2f}.png")
        sys.exit(0)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                           "-pix_fmt", "yuv420p", "-movflags", "+faststart", a.out], stdin=subprocess.PIPE)
    n = int(TOTAL * FPS)
    for i in range(n):
        ff.stdin.write(frame(i / FPS).tobytes())
    ff.stdin.close()
    ff.wait()
    print("Siap:", a.out, f"{n} frame")
