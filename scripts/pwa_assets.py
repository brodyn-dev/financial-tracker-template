"""Aset PWA untuk dashboard: manifest, service worker, ikon.

Tujuan: bila dibuka di fon (Brave/Chrome Android), tawar "Install app" dan buka mod standalone
(tiada address bar / toolbar). Service worker SENGAJA tak cache apa-apa (data kewangan peribadi,
nginx pun hantar no-store) - hanya fetch pass-through supaya layak dipasang.
Ikon dilukis dgn zlib/struct sahaja (tiada dependency tambahan).
"""
import json
import os
import struct
import zlib
from pathlib import Path

BG = (249, 244, 239)       # --page-plane (light)
BAR_1 = (2, 8, 38)         # --text-primary
BAR_2 = (168, 107, 0)      # --warn (aksen)

MANIFEST = {
    "name": "Financial Tracker",
    "short_name": "FinTracker",
    "description": "Dashboard kewangan peribadi",
    "start_url": "./index.html",
    "scope": "./",
    "display": "standalone",
    "orientation": "portrait",
    "background_color": "#ffffff",
    "theme_color": "#ffffff",
    "icons": [
        {"src": "icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
        {"src": "icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
}

SW_JS = """// Only makes the app installable. Stores nothing and stays out of the way of every request.
self.addEventListener('install', function () { self.skipWaiting(); });
self.addEventListener('activate', function (e) { e.waitUntil(self.clients.claim()); });
"""


def _png(size, margin_frac):
    """Ikon: latar krim + 3 bar menaik. margin_frac = ruang selamat (maskable guna lebih besar)."""
    rows = []
    m = int(size * margin_frac)
    inner = size - 2 * m
    bar_w = inner * 2 // 9
    gap = (inner - 3 * bar_w) // 2
    heights = (0.45, 0.70, 1.0)
    colors = (BAR_1, BAR_1, BAR_2)
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            px = BG
            rx = x - m
            if 0 <= rx < inner:
                i = rx // (bar_w + gap)
                if i < 3 and rx - i * (bar_w + gap) < bar_w:
                    h = int(inner * heights[i])
                    if y >= m + inner - h and y < m + inner:
                        px = colors[i]
            row += bytes(px)
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def _write(path, data):
    """Tulis selamat: .tmp -> os.replace."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def write_shared(dash_dir):
    """Write the code all pages share (viz_common.SHARED). Call before writing pages, so a page never names a missing file."""
    from viz_common import SHARED
    folder = Path(dash_dir) / "assets"
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in SHARED.items():
        if not (folder / name).is_file():
            _write(folder / name, text.encode("utf-8"))


def drop_old_shared(dash_dir):
    """Remove earlier versions of the shared files. Call once every page is rewritten."""
    from viz_common import SHARED
    for f in (Path(dash_dir) / "assets").glob("*.*.*"):
        if f.name not in SHARED:
            f.unlink()


def write_pwa_assets(dash_dir):
    dash_dir = Path(dash_dir)
    dash_dir.mkdir(exist_ok=True)
    write_shared(dash_dir)
    _write(dash_dir / "manifest.webmanifest",
           json.dumps(MANIFEST, indent=2).encode("utf-8"))
    _write(dash_dir / "sw.js", SW_JS.encode("utf-8"))
    _write(dash_dir / "icon-192.png", _png(192, 0.18))
    _write(dash_dir / "icon-512.png", _png(512, 0.18))
    _write(dash_dir / "icon-maskable-512.png", _png(512, 0.30))  # kawasan selamat 80% tengah
    # Fon DM Sans (tema Light) dihidang sendiri dari dashboard/fonts/ - tiada permintaan ke luar.
    fonts_src = Path(__file__).parent / "assets" / "fonts"
    (dash_dir / "fonts").mkdir(exist_ok=True)
    for f in fonts_src.glob("*.woff2"):
        _write(dash_dir / "fonts" / f.name, f.read_bytes())
    # Leaflet + leaflet-heat (peta page Profile) dihidang sendiri dari dashboard/vendor/leaflet/; hanya tile latar dari luar.
    vend_src = Path(__file__).parent / "assets" / "vendor" / "leaflet"
    for f in vend_src.rglob("*"):
        if f.is_file():
            dst = dash_dir / "vendor" / "leaflet" / f.relative_to(vend_src)
            dst.parent.mkdir(parents=True, exist_ok=True)
            _write(dst, f.read_bytes())
