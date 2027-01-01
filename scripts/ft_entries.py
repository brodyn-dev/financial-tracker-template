"""Spending typed in the app (the "Add spending" form).

Online, every save, edit or delete is its own record `entry/<id>.<rev>`: nothing is overwritten, the highest rev wins.
cloud_sync.pull copies new records to entries/; process_statements applies them to the ledger (txn_id = the entry id)
and appends them to LOG, which is the source document of those rows. cloud_sync.push removes a record online only
after the published pages contain it. Applying the same record twice changes nothing."""
import json
import os

from ft_core import PARSED_DIR, ROOT

INBOX = ROOT / "entries"
LOG = PARSED_DIR / "manual-entries.jsonl"
CASH, BANK = "Tunai (dicatat)", "Resit: Dicatat sendiri"   # "Resit:" rows are absorbed by the matching bank row later


def key(op):
    return f"{op['id']}.{op['rev']}"


def logged():
    """Records already in the ledger, oldest first."""
    return [json.loads(ln) for ln in LOG.read_text(encoding="utf-8").splitlines() if ln.strip()] if LOG.exists() else []


def pending():
    """[(file, record)] waiting in entries/, oldest first."""
    found = [(p, json.loads(p.read_text(encoding="utf-8"))) for p in INBOX.glob("en-*.json")] if INBOX.is_dir() else []
    return sorted(found, key=lambda x: x[1]["rev"])


def apply(master, categories):
    """Apply waiting records to master. Returns (new records for LOG, files to clear, messages)."""
    log = logged()
    done, last, msgs, new = {key(o) for o in log}, {}, [], []
    for o in log:
        if o["rev"] >= last.get(o["id"], o)["rev"]:
            last[o["id"]] = o
    files = pending()
    for _, op in files:
        if key(op) in done:
            continue
        done.add(key(op))
        new.append(op)
        before = last.get(op["id"])
        if before and before["rev"] > op["rev"]:
            continue   # an older save that arrived late
        last[op["id"]] = op
        tid = op["id"]
        if op.get("deleted"):
            if master.pop(tid, None):
                msgs.append(f"Belanja ditaip {tid}: dipadam oleh pengguna.")
            continue
        if before and not before.get("deleted") and tid not in master:
            msgs.append(f"AMARAN: belanja ditaip {tid} sudah digantikan oleh baris penyata bank; perubahan terakhir tidak dipakai.")
            continue
        cat = op["cat"]
        if cat not in categories:
            msgs.append(f"AMARAN: kategori {cat!r} tiada dalam categories.json; {tid} direkod sebagai Lain-lain.")
            cat = "Lain-lain"
        amount = round(float(op["amount"]), 2)
        master[tid] = {
            "txn_id": tid, "date": op["date"], "bank_source": CASH if op["pay"] == "cash" else BANK, "source_file": LOG.name,
            "description_raw": op["desc"], "description_clean": op["desc"], "category": cat, "money_in": 0.0,
            "money_out": amount, "amount_signed": -amount, "balance": "", "is_self_transfer": False}
    return new, [p for p, _ in files], msgs


def remember(new):
    """Append records to LOG (built whole, then swapped in)."""
    if new:
        old = LOG.read_bytes() if LOG.exists() else b""
        tmp = LOG.with_suffix(".tmp")
        tmp.write_bytes(old + "".join(json.dumps(o, ensure_ascii=False) + "\n" for o in new).encode("utf-8"))
        os.replace(tmp, LOG)


def posted(rows):
    """{id: [date, category, amount, description, pay]} of ledger rows the form can edit."""
    return {r["txn_id"]: [r["date"], r["category"], round(float(r["money_out"]), 4), r["description_clean"],
                          "cash" if r["bank_source"] == CASH else "bank"]
            for r in rows if r.get("txn_id", "").startswith("en-")}
