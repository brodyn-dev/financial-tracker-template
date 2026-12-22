"""Video penuh 'Where did my money go?' (9:16, 1080x1920, 30fps, tanpa suara, ~33s).
Adegan 1-2 dari scenes_1_2.py; adegan 3-9 di sini (tangkapan skrin dashboard DEMO dalam bingkai telefon).
Guna:  python video/render_all.py                       -> video/out/where_did_my_money_go.mp4
       python video/render_all.py --at 8,12,16 --frames-dir video/frames   -> PNG semakan
Semua angka pada callout diambil daripada skrin dashboard demo (bukan data sebenar)."""
import argparse, math, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenes_1_2 as A
from scenes_1_2 import (W, H, FPS, S, INK, MUTED, ACCENT_L, ACCENT_D, canvas, card, font, text_runs, mix, lerp,
                        clamp, ease_out, ease_back, ease_io)

SH = Path(__file__).resolve().parent / "shots"
LIGHT_BG, DARK_BG = (244, 244, 241), (11, 16, 32)
PW, PH, BEZ = 640, 1280, 20            # skrin telefon (px video) + bezel
_img = {}


def shot(name):
    k = ("shot", name)
    if k not in _img:
        _img[k] = Image.open(SH / f"{name}.png").convert("RGB").resize((PW * S, PH * S), Image.LANCZOS)
    return _img[k]


def screen_mask():
    if "mask" not in _img:
        m = Image.new("L", (PW * S, PH * S), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, PW * S - 1, PH * S - 1], 54 * S, fill=255)
        _img["mask"] = m
    return _img["mask"]


def gradient_dark():
    if "gd" not in _img:
        _img["gd"] = A.bg2()
    return _img["gd"].copy()


def gradient_end():
    if "ge" not in _img:
        im = Image.new("RGB", (W * S, H * S))
        px = []
        top, bot = (62, 88, 214), (232, 120, 96)
        col = Image.linear_gradient("L").resize((W * S, H * S))
        im = Image.composite(Image.new("RGB", im.size, bot), Image.new("RGB", im.size, top), col)
        _img["ge"] = im
    return _img["ge"].copy()


def phone(img, cx, top, shots, rise=1.0, drift=0.0, tilt_alpha=None):
    """shots = [(name, alpha)...] ditindih (crossfade). rise 0..1 = kedudukan menaik dari bawah."""
    x = cx - PW / 2
    y = top + (1 - ease_out(rise)) * 520
    card(img, x - BEZ, y - BEZ, PW + 2 * BEZ, PH + 2 * BEZ, 78, (22, 24, 30), sh_alpha=110, blur=40, dy=30)
    scr = shot(shots[0][0]).copy()
    for name, a in shots[1:]:
        scr = Image.blend(scr, shot(name), clamp(a))
    if drift:
        z = 1 + drift
        w2, h2 = int(PW * S * z), int(PH * S * z)
        big = scr.resize((w2, h2), Image.BILINEAR)
        scr = big.crop(((w2 - PW * S) // 2, 0, (w2 - PW * S) // 2 + PW * S, PH * S))
    img.paste(scr, (int(x * S), int(y * S)), screen_mask())


def headline(img, lines, t, bg, base_col, hl_col, y=170, size=104, delay=0.05):
    """lines = [[(txt, is_highlight), ...], ...]; kemunculan perkataan demi perkataan."""
    d = ImageDraw.Draw(img)
    fnt = font(size, True)
    idx = 0
    for li, line in enumerate(lines):
        tw = [d.textlength(w + " ", font=fnt) for w, _ in line]
        total = sum(tw) - d.textlength(" ", font=fnt)
        x = W * S / 2 - total / 2
        for (w, hl), wd in zip(line, tw):
            a = ease_out((t - delay - idx * 0.11) / 0.35)
            d.text((x, (y + li * size * 1.18 + (1 - a) * 36) * S), w, font=fnt, fill=mix(bg, hl_col if hl else base_col, a))
            x += wd
            idx += 1


def float_card(img, x, y, w, title, value, t, t0, bob=0.0, dark=False, accent=None):
    a = ease_back((t - t0) / 0.5)
    if a <= 0.02:
        return
    s = max(a, 0.001)
    h = 150
    yy = y + math.sin(t * 2.0 + bob) * 8
    cw, ch = w * s, h * s
    fill = (255, 255, 255)
    card(img, x + (w - cw) / 2, yy + (h - ch) / 2, cw, ch, 34 * s, fill, sh_alpha=70, blur=26, dy=16)
    if a > 0.9:
        d = ImageDraw.Draw(img)
        d.text(((x + 32) * S, (yy + 22) * S), title, font=font(30, False), fill=(110, 116, 128))
        d.text(((x + 32) * S, (yy + 62) * S), value, font=font(52, True), fill=accent or INK)


def pill(img, cx, y, text, t, t0, fill=(255, 255, 255), fg=INK, size=40, tick=False):
    a = ease_back((t - t0) / 0.45)
    if a <= 0.02:
        return
    d = ImageDraw.Draw(img)
    f = font(size, True)
    tw = d.textlength(text, font=f) / S + (60 if tick else 0)
    w, h = tw + 64, 92
    s = max(a, 0.001)
    card(img, cx - w * s / 2, y + h * (1 - s) / 2, w * s, h * s, h * s / 2, fill, sh_alpha=60, blur=22, dy=12)
    if a > 0.9:
        x0 = (cx - w / 2 + 32) * S
        if tick:
            c0 = (x0 + 4 * S, (y + 48) * S)
            d.line([c0, (c0[0] + 10 * S, c0[1] + 11 * S), (c0[0] + 28 * S, c0[1] - 12 * S)], fill=(24, 150, 95), width=int(6 * S))
            x0 += 52 * S
        d.text((x0, (y + 18) * S), text, font=f, fill=fg)


def tap(img, x, y, t, t0):
    k = (t - t0) / 0.7
    if not 0 < k < 1:
        return
    r = lerp(20, 90, ease_out(k))
    d = ImageDraw.Draw(img)
    d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], outline=mix((255, 255, 255), ACCENT_D, 0.2 + 0.0), width=int(6 * S))
    d.ellipse([(x - 14) * S, (y - 14) * S, (x + 14) * S, (y + 14) * S], fill=(255, 255, 255))


PX, PTOP = W / 2, 520            # pusat telefon, atas skrin


def s3(t):   # Every account. One screen.
    img = canvas(LIGHT_BG)
    headline(img, [[("Every", 0), ("account.", 0)], [("One", 1), ("screen.", 0)]], t, LIGHT_BG, INK, ACCENT_L)
    phone(img, PX, PTOP, [("overview", 1)], rise=(t - 0.3) / 0.9, drift=0.015 * t / 4)
    pill(img, 190, 690, "Demo Bank", t, 1.4)
    pill(img, 890, 940, "Demo eWallet", t, 1.7)
    pill(img, 200, 1190, "Credit card", t, 2.0)
    return img


def s4(t):   # Tap any category
    img = gradient_dark()
    headline(img, [[("Tap", 0), ("any", 0)], [("category", 1)]], t, (18, 26, 54), (255, 255, 255), ACCENT_D)
    k = clamp((t - 2.0) / 0.5)
    phone(img, PX, PTOP, [("overview_list", 1), ("overview_cat", k)], rise=(t - 0.2) / 0.8)
    # titik tekan pada baris Groceries (y skrin ~27.7%)
    tap(img, PX + 40, PTOP + PH * 0.33, t, 1.7)
    float_card(img, 28, 1330, 480, "Groceries", "RM 6,390.32", t, 2.3, 0.0, accent=ACCENT_L)
    return img


def s5(t):   # Search that just works
    img = canvas(LIGHT_BG)
    headline(img, [[("Search", 0), ("that", 0)], [("just", 0), ("works", 1)]], t, LIGHT_BG, INK, ACCENT_L)
    k = clamp((t - 1.4) / 0.35)
    phone(img, PX, PTOP, [("txn_empty", 1), ("txn_q", k)], rise=(t - 0.2) / 0.8)
    # kotak taip "7-e" di atas medan carian (lapisan kecil)
    if t > 0.9:
        d = ImageDraw.Draw(img)
        typed = "7-e"[: int(clamp((t - 0.9) / 0.5) * 3 + 0.001)]
        if t < 1.4:
            bx, by = (PX - PW / 2 + 21), PTOP + PH * 0.188
            d.rounded_rectangle([bx * S, by * S, (bx + 332) * S, (by + 44) * S], 10 * S, fill=(14, 22, 44), outline=(60, 96, 170), width=2 * S)
            d.text(((bx + 16) * S, (by + 4) * S), typed + ("|" if int(t * 3) % 2 == 0 else ""), font=font(30, False), fill=(235, 240, 250))
    pill(img, 205, 1160, "7-ELEVEN", t, 2.0, tick=True)
    pill(img, 235, 1275, "7 ELEVEN", t, 2.3, tick=True)
    float_card(img, 600, 1420, 430, "7-e matches", "52 results", t, 2.7, 1.0, accent=ACCENT_L)
    return img


def s6(t):   # Know what you're worth
    img = gradient_dark()
    headline(img, [[("Know", 0), ("what", 0), ("you're", 0)], [("really", 0), ("worth", 1)]], t, (18, 26, 54), (255, 255, 255), ACCENT_D, size=100)
    phone(img, PX, PTOP, [("profile", 1)], rise=(t - 0.2) / 0.8, drift=0.02 * t / 4)
    float_card(img, 40, 1290, 470, "Net worth (demo)", "RM 41,629.36", t, 1.4, 0.5, accent=ACCENT_L)
    return img


def s_pat(t):   # See your spending patterns
    img = canvas(LIGHT_BG)
    headline(img, [[("See", 0), ("your", 0)], [("patterns", 1)]], t, LIGHT_BG, INK, ACCENT_L)
    phone(img, PX, PTOP, [("patterns", 1)], rise=(t - 0.2) / 0.8, drift=0.015 * t / 4)
    float_card(img, 560, 1560, 470, "Biggest day (demo)", "RM 2,419.59", t, 1.5, 0.3, accent=ACCENT_L)
    return img


def s7(t):   # Tax season? Know your reliefs
    img = canvas(LIGHT_BG)
    headline(img, [[("Tax", 0), ("season?", 0)], [("Know", 0), ("your", 0), ("reliefs", 1)]], t, LIGHT_BG, INK, ACCENT_L, size=100)
    phone(img, PX, PTOP, [("tax", 1)], rise=(t - 0.2) / 0.8, drift=0.015 * t / 4)
    float_card(img, 560, 1330, 470, "Potential reliefs", "RM 7,644.00", t, 1.5, 0.2, accent=ACCENT_L)
    return img


def s8(t):   # 100% local
    img = gradient_dark()
    headline(img, [[("100%", 1), ("local.", 0)], [("Zero", 0), ("uploads.", 0)]], t, (18, 26, 54), (255, 255, 255), ACCENT_D)
    k = ease_io((t - 1.1) / 0.5)
    phone(img, PX, PTOP, [("overview", 1), ("privacy", k)], rise=(t - 0.2) / 0.8)
    pill(img, 195, 1180, "Hide amounts", t, 0.9, size=36)
    return img


def s9(t):   # Take control
    img = gradient_end()
    d = ImageDraw.Draw(img)
    headline(img, [[("Take", 0)], [("control", 1)]], t, (150, 100, 160), (255, 255, 255), (255, 236, 150), y=620, size=150, delay=0.1)
    a = ease_back((t - 1.0) / 0.5)
    if a > 0.02:
        f = font(56, True)
        txt = "Free template"
        tw = d.textlength(txt, font=f) / S
        w, h = tw + 150, 140
        s = max(a, 0.001)
        card(img, W / 2 - w * s / 2, 1150 + h * (1 - s) / 2, w * s, h * s, h * s / 2, (255, 255, 255), sh_alpha=80, blur=30, dy=16)
        if a > 0.9:
            x0 = (W / 2 - w / 2 + 60) * S
            d.text((x0, (1150 + 34) * S), txt, font=f, fill=INK)
            ax, ay = x0 + d.textlength(txt, font=f) + 24 * S, (1150 + 78) * S      # anak panah ke kanan-atas
            d.line([(ax, ay + 18 * S), (ax + 36 * S, ay - 18 * S)], fill=INK, width=int(7 * S))
            d.line([(ax + 8 * S, ay - 18 * S), (ax + 36 * S, ay - 18 * S), (ax + 36 * S, ay + 10 * S)], fill=INK, width=int(7 * S), joint="curve")
    return img


# garis masa: (mula, tempoh, fungsi)
SEGS = [(0.0, 3.2, A.scene1), (3.2, 3.8, A.scene2), (7.0, 4.0, s3), (11.0, 4.0, s4), (15.0, 4.0, s5),
        (19.0, 4.0, s6), (23.0, 4.0, s_pat), (27.0, 4.0, s7), (31.0, 3.0, s8), (34.0, 3.4, s9)]
TOTAL = 37.4
XF = 0.35


def frame(t):
    for i, (st, du, fn) in enumerate(SEGS):
        if st <= t < st + du or i == len(SEGS) - 1:
            im = fn(t - st)
            if i + 1 < len(SEGS) and t >= SEGS[i + 1][0] - XF:
                k = ease_io((t - (SEGS[i + 1][0] - XF)) / XF)
                im = Image.blend(im, SEGS[i + 1][2](0.0), k)
            return im.resize((W, H), Image.LANCZOS)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames-dir")
    ap.add_argument("--at", default="")
    ap.add_argument("--out", default=str(Path(__file__).parent / "out" / "where_did_my_money_go.mp4"))
    a = ap.parse_args()
    if a.at:
        Path(a.frames_dir).mkdir(parents=True, exist_ok=True)
        for s in a.at.split(","):
            frame(float(s)).save(Path(a.frames_dir) / f"v{float(s):05.2f}.png")
        sys.exit(0)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                           "-pix_fmt", "yuv420p", "-movflags", "+faststart", a.out], stdin=subprocess.PIPE)
    n = int(TOTAL * FPS)
    for i in range(n):
        ff.stdin.write(frame(i / FPS).tobytes())
    ff.stdin.close()
    ff.wait()
    print("Siap:", a.out, f"{n} frame")
