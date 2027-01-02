"""Decide which linked receipts may be published behind the login. Used by cloud_sync.py when profile.json has
"online_receipts": true.

  python scripts/receipts_online.py   # list what stays on this PC and why (sends nothing)

A receipt stays on the PC when it shows an identity card (IC) number or one of the owner's full account numbers, when it
is really another document (payslip, statement, tax paper) linked as proof, or when it could not be read. Every page and
image is read with the OCR built into Windows, on this PC; on other systems images are therefore always held back.
OCR can misread, so this lowers the risk but is not a guarantee. Results are remembered by file content."""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from ft_core import RECEIPT_NAME_RE, own_account_re
from ft_paths import CODE, ROOT

RECEIPTS = ROOT / "receipts"
CACHE = ROOT / "receipt_data" / "online_check.json"
RULES = 1                            # raise when the checks below change, so every file is read again
MAX_BYTES = 25 * 1024 * 1024         # Cloudflare's limit for one file
LINK_RE = re.compile(r"(?:\d{4})/[A-Za-z0-9][A-Za-z0-9._-]*\.(?:pdf|jpe?g|png|webp)", re.I)
BATCH = 25
WORKERS = max(1, min(4, (os.cpu_count() or 2) // 2))   # leave half the PC free
TILE, OVERLAP = 2000, 200            # long screenshots are read in pieces

REASONS = {"ic": "shows an IC number", "account": "shows a full account number", "document": "payslip, statement or tax document",
           "unread": "could not be read", "size": "larger than 25 MB", "name": "file type or name not supported"}

_DAY = r"(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])"
_SEP = r"[\s.\-\u2010-\u2015\u2212_]{1,3}"
_IC_SPLIT = re.compile(rf"(?<!\d)\d\d{_DAY}{_SEP}\d\d{_SEP}\d{{4}}(?!\d)")
# Without dashes it looks like an order number. Those often start with the purchase date, so birth years 10-39 need a label.
_IC_PLAIN = re.compile(rf"(?<!\d)[04-9]\d{_DAY}(?:0[1-9]|1[0-6]|[2-5]\d|[6-9]\d)\d{{4}}(?!\d)")
_IC_LABEL = re.compile(r"(?:\bI\.?C\b|NRIC|MyKad|pengenalan|identity|identification)[^\d]{0,40}(?<!\d)\d{6}\D{0,3}\d{2}\D{0,3}\d{4}(?!\d)", re.I)
_LOOKALIKE = str.maketrans("OoQlI|SB", "00011158")


def find_problem(text, accounts=None):
    """"ic", "account" or None. Also looks at the text with letters OCR confuses with digits put right."""
    for t in (text, text.translate(_LOOKALIKE)):
        if _IC_SPLIT.search(t) or _IC_PLAIN.search(t):
            return "ic"
        if accounts and (accounts.search(t) or accounts.search(re.sub(r"(?<=\d)[ -](?=\d)", "", t))):
            return "account"
    return "ic" if _IC_LABEL.search(text) else None


def render(path, folder, prefix):
    """Write every page (or the image) as PNG pieces for OCR. Returns (text layer, [png, ...])."""
    from PIL import Image, ImageOps
    text, pages, out = "", [], []
    if path.suffix.lower() == ".pdf":
        import pypdfium2
        pdf = pypdfium2.PdfDocument(path)
        try:
            for page in pdf:
                text += page.get_textpage().get_text_bounded() + "\n"
                pages.append(page.render(scale=2).to_pil())
        finally:
            pdf.close()
    else:
        with Image.open(path) as im:
            pages.append(ImageOps.exif_transpose(im).convert("RGB"))
    for n, im in enumerate(pages):
        for k, top in enumerate(range(0, max(1, im.height - OVERLAP), TILE - OVERLAP)):
            png = folder / f"{prefix}-{n}-{k}.png"
            im.crop((0, top, im.width, min(im.height, top + TILE))).save(png)
            out.append(png)
    return text, out


def ocr(folder):
    """{png name: text}. An image that could not be read is missing or empty."""
    if os.name != "nt":
        return {}
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(CODE / "scripts" / "ocr_images.ps1"),
                    str(folder), str(folder)], stdin=subprocess.DEVNULL, capture_output=True, timeout=1800)
    return {p.name[:-4]: p.read_text(encoding="utf-8-sig") for p in folder.glob("*.png.txt")}


def read_batch(paths, accounts):
    """{path: verdict}: "ok" or a key of REASONS."""
    done, waiting = {}, {}
    with tempfile.TemporaryDirectory(prefix="ft-ocr-") as t:
        for i, p in enumerate(paths):
            try:
                text, pngs = render(p, Path(t), str(i))
            except Exception:   # damaged or password-protected: whatever the cause, it was not checked
                done[p] = "unread"
                continue
            waiting[p] = (text, pngs)
        seen = ocr(Path(t))
    for p, (text, pngs) in waiting.items():
        parts = [seen.get(x.name) for x in pngs]
        read = [x for x in parts if x and x.strip()]
        problem = next(filter(None, (find_problem(x, accounts) for x in (text, *read))), None)
        # OCR must have run on every piece (blank pieces are normal) and something must have been readable.
        done[p] = problem or ("ok" if pngs and None not in parts and read else "unread")
    return done


def read_all(paths, accounts):
    """Yield (batch, verdicts). Several batches run side by side, each in its own process (the PDF library needs that)."""
    parts = [paths[i:i + BATCH] for i in range(0, len(paths), BATCH)]
    if len(parts) < 2:
        yield from ((part, read_batch(part, accounts)) for part in parts)
        return
    with ProcessPoolExecutor(WORKERS) as pool:
        yield from zip(parts, pool.map(read_batch, parts, [accounts] * len(parts)))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def other_documents():
    """Hashes of papers that are not receipts but may be linked as proof."""
    tax, parsed = ROOT / "statements" / "tax", ROOT / "statements" / "parsed"
    files = [p for p in tax.iterdir() if p.is_file()] if tax.is_dir() else []
    files += [p for p in parsed.iterdir() if p.is_file() and (p.name.startswith("INFO_") or not RECEIPT_NAME_RE.search(p.name))] if parsed.is_dir() else []
    return {digest(p) for p in files}


def select(say=lambda s: None):
    """Returns ([file to publish, ...], {file held back: reason}); names are relative to receipts/."""
    index = RECEIPTS / "index.json"
    links = sorted({f for v in json.loads(index.read_text(encoding="utf-8")).values() for f in v}) if index.is_file() else []
    accounts = own_account_re()
    rules = f"{RULES}:{hashlib.sha256((accounts.pattern if accounts else '').encode()).hexdigest()[:12]}"
    try:
        known = json.loads(CACHE.read_text(encoding="utf-8"))
        known = known["files"] if known["rules"] == rules else {}
    except (OSError, ValueError, KeyError, TypeError):
        known = {}
    documents, sums, held, todo = other_documents(), {}, {}, {}
    for f in links:
        p = RECEIPTS / f
        if not LINK_RE.fullmatch(f) or not p.is_file():
            held[f] = "name"
        elif p.stat().st_size > MAX_BYTES:
            held[f] = "size"
        else:
            sums[f] = digest(p)
            if sums[f] in documents:
                held[f] = "document"
            elif sums[f] not in known:
                todo[sums[f]] = p
    hashes, count = {p: h for h, p in todo.items()}, 0
    for part, got in read_all(list(hashes), accounts):
        count += len(part)
        say(f"   {count}/{len(hashes)} ...")
        # "unread" is not remembered: it may work next time.
        known.update({hashes[p]: got[p] for p in part if got[p] != "unread"})
    if hashes:
        try:
            CACHE.parent.mkdir(exist_ok=True)
            tmp = CACHE.with_suffix(".tmp")
            tmp.write_text(json.dumps({"rules": rules, "files": known}), encoding="utf-8")
            os.replace(tmp, CACHE)
        except OSError as e:   # a sync program may hold the file for a moment; the answers are still right
            say(f"   (results not remembered, the next run reads everything again: {e})")
    for f, h in sums.items():
        if f not in held and known.get(h) != "ok":
            held[f] = known.get(h, "unread")
    return [f for f in links if f not in held], held


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ok, no = select(lambda s: print(s, flush=True))
    print(f"{len(ok)} receipts may go online, {len(no)} stay on this PC")
    for f, why in sorted(no.items(), key=lambda x: (x[1], x[0])):
        print(f"  {REASONS[why]}: {f}")
