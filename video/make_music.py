"""Muzik asal (sintesis, tiada sampel/lagu orang -> bebas hak cipta) utk video 33.4s.
120 bpm, 1 bar = 2s; grid bermula t=1.0s supaya t=7,11,15,19,23,27 jatuh tepat pada permulaan bar = potongan adegan.
Guna:  python video/make_music.py   -> video/out/music.wav ; kemudian mux dgn ffmpeg (lihat bawah / mux_music.py)"""
import wave
from pathlib import Path
import numpy as np

SR = 44100
DUR = 33.4
OUT = Path(__file__).resolve().parent / "out" / "music.wav"
rng = np.random.default_rng(7)
N = int(SR * DUR)
L = np.zeros(N); R = np.zeros(N)


def hz(m): return 440.0 * 2 ** ((m - 69) / 12)


def add(buf, sig, start, pan=0.0):
    i = int(start * SR)
    if i >= N: return
    sig = sig[: N - i]
    gl, gr = np.sqrt((1 - pan) / 2), np.sqrt((1 + pan) / 2)
    L[i:i + len(sig)] += sig * gl
    R[i:i + len(sig)] += sig * gr


def env(n, a, r):
    e = np.ones(n); na, nr = int(a * SR), int(r * SR)
    if na: e[:na] = np.linspace(0, 1, na) ** 1.5
    if nr: e[-nr:] *= np.linspace(1, 0, nr) ** 1.5
    return e


def pad(notes, dur, amp=0.05):
    t = np.arange(int(dur * SR)) / SR
    s = np.zeros_like(t)
    for m in notes:
        for det in (-0.07, 0.0, 0.07):
            f = hz(m) * 2 ** (det / 12)
            s += np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t)
    return s / (len(notes) * 3) * amp * env(len(t), 0.5, 0.6)


def pluck(m, dur=1.2, amp=0.07):
    t = np.arange(int(dur * SR)) / SR
    f = hz(m)
    s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 6) + 0.12 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t * 9)
    return s * np.exp(-t * 4.2) * amp * env(len(t), 0.004, 0.05)


def kick(amp=0.30):
    t = np.arange(int(0.35 * SR)) / SR
    f = 120 * np.exp(-t * 22) + 42
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11) * amp


def hat(amp=0.035):
    t = np.arange(int(0.06 * SR)) / SR
    n = rng.standard_normal(len(t)); n = np.diff(n, prepend=0)
    return n * np.exp(-t * 70) * amp


def clap(amp=0.06):
    t = np.arange(int(0.18 * SR)) / SR
    n = rng.standard_normal(len(t)); n = n - np.convolve(n, np.ones(8) / 8, "same")
    return n * np.exp(-t * 28) * amp


# progresi: Cmaj7 - Am7 - Fmaj7 - G6 (1 bar setiap kord = 2s), midi
CH = [([48, 55, 59, 64], [60, 64, 67, 71]), ([45, 52, 55, 60], [57, 60, 64, 67]),
      ([41, 48, 52, 57], [60, 64, 65, 69]), ([43, 50, 55, 59], [62, 67, 71, 74])]
BAR, T0 = 2.0, 1.0
nb = int((DUR - T0) / BAR) + 1
for b in range(nb):
    t0 = T0 + b * BAR
    bass, tones = CH[b % 4]
    add(L, pad(tones, BAR + 0.8), t0, 0.0)
    add(L, pluck(bass[0] - 0, BAR, 0.12), t0, 0.0)                       # akar bass
    arp = [tones[0], tones[1], tones[2], tones[3], tones[2], tones[1], tones[2], tones[3]]
    for k, m in enumerate(arp):                                          # 8th note arpeggio
        if b >= 1 or k >= 4:
            add(L, pluck(m + 12 if k % 2 else m, 1.1, 0.06), t0 + k * 0.25, [-0.35, 0.35][k % 2])
    if b >= 1:
        for beat in range(4):
            add(L, kick(), t0 + beat * 0.5)
        for beat in (1, 3):
            add(L, clap(), t0 + beat * 0.5)
        for k in range(8):
            add(L, hat(0.03 if k % 2 else 0.018), t0 + k * 0.25 + 0.125 * 0, 0.2 if k % 2 else -0.2)

# reverb ringkas (impuls hingar menyusut) pada campuran basah
imp = rng.standard_normal(int(SR * 1.4)) * np.exp(-np.arange(int(SR * 1.4)) / SR * 3.2)
def fftconv(x, h):
    n = len(x) + len(h)
    nn = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, nn) * np.fft.rfft(h, nn), nn)[: len(x)]
wetL = fftconv(L + R, imp) * 0.022
wetR = fftconv(L - R * 0.6, imp[::-1].copy()) * 0.022
Lo, Ro = L + wetL, R + wetR
# fade in/out
fade = np.ones(N)
fade[: int(0.6 * SR)] = np.linspace(0, 1, int(0.6 * SR))
fade[-int(2.2 * SR):] = np.linspace(1, 0, int(2.2 * SR)) ** 1.3
Lo *= fade; Ro *= fade
pk = max(np.abs(Lo).max(), np.abs(Ro).max())
st = (np.stack([Lo, Ro], 1) / pk * 0.89 * 32767).astype("<i2")
OUT.parent.mkdir(exist_ok=True)
with wave.open(str(OUT), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())
print("music.wav", DUR, "s")
