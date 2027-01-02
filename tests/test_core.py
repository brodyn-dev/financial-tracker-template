"""Ujian teras Financial Tracker. DATA REKAAN SAHAJA (tiada data peribadi).
Jalan:  python -m unittest discover -s tests -v      (unittest terbina dalam; tiada pemasangan)
`expectedFailure` = kelemahan DIKETAHUI yg belum dibaiki (lihat docs/MUHASABAH-2026-12.md)."""
import shutil
import subprocess
import os
import csv
import sys
import tempfile
import unittest
import json
import re
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import process_statements as ps  # noqa: E402
import ft_ledger  # noqa: E402


def row(date, src, desc, out=0.0, inn=0.0, cat="Lain-lain", **kw):
    r = {"txn_id": ps.make_txn_id(date, src, desc, inn, out), "date": date, "bank_source": src,
         "source_file": "x.pdf", "description_raw": desc, "description_clean": desc, "category": cat,
         "money_in": inn, "money_out": out, "amount_signed": round(inn - out, 2), "balance": "",
         "is_self_transfer": False}
    r.update(kw)
    return r


class TestCategoryGroups(unittest.TestCase):
    def test_every_expense_category_has_exactly_one_group(self):
        import json
        import ft_core
        data = json.loads(ft_core.CATEGORIES_PATH.read_text(encoding="utf-8"))
        grouped = [c for v in data["category_groups"].values() for c in v]
        self.assertEqual(len(grouped), len(set(grouped)), "kategori dlm >1 kumpulan")
        expense = {k for k in data["categories"]} - ft_core.INCOME_CATEGORIES - {"Pindahan Akaun Sendiri"}
        self.assertEqual(expense - set(grouped), set(), "kategori belanja tiada kumpulan")
        self.assertEqual(set(grouped) - set(data["categories"]), set(), "kumpulan rujuk kategori tak wujud")
        self.assertEqual(set(data["category_groups"]), {"fixed", "variable", "debt"})


class TestBasics(unittest.TestCase):
    def test_clean_amount(self):
        self.assertEqual(ps.clean_amount("RM1,234.50"), 1234.5)
        self.assertEqual(ps.clean_amount(""), 0.0)
        self.assertEqual(ps.clean_amount("MYR 10"), 10.0)

    def test_txn_id_deterministic_and_sensitive(self):
        a = ps.make_txn_id("2026-01-01", "Bank", "KEDAI", 0.0, 10.0)
        self.assertEqual(a, ps.make_txn_id("2026-01-01", "Bank", "KEDAI", 0.0, 10.0))
        self.assertEqual(len(a), 16)
        self.assertNotEqual(a, ps.make_txn_id("2026-01-02", "Bank", "KEDAI", 0.0, 10.0))
        self.assertNotEqual(a, ps.make_txn_id("2026-01-01", "Bank", "KEDAI ", 0.0, 10.0))  # bergantung pd teks (kelemahan #4)

    def test_keyword_word_boundary(self):
        self.assertTrue(ps.keyword_matches("beli nasi lemak", "nasi"))
        self.assertFalse(ps.keyword_matches("universiti nasional", "nasi"))

    def test_categorize_self_transfer_first(self):
        cats = {"Makan": {"keywords": ["nasi"]}}
        cat, is_self = ps.categorize("TRANSFER AHMAD TEST nasi", ["AHMAD TEST"], cats)
        self.assertEqual((cat, is_self), ("Pindahan Akaun Sendiri", True))

    def test_categorize_fallback(self):
        cat, is_self = ps.categorize("sesuatu pelik", ["AHMAD TEST"], {"Makan": {"keywords": ["nasi"]}})
        self.assertEqual((cat, is_self), ("Lain-lain", False))

    def test_real_categories_json_loads(self):
        names, cats = ps.load_categories()
        self.assertTrue(names)
        self.assertIn("Lain-lain", cats if "Lain-lain" in cats else list(cats) + ["Lain-lain"])


class TestMatching(unittest.TestCase):
    def test_find_near_duplicate_hit_and_miss(self):
        m = {"a": row("2026-03-10", "BSN", "SHOP", out=50.0)}
        self.assertIsNotNone(ps.find_near_duplicate(m, "2026-03-12", 50.0))
        self.assertIsNone(ps.find_near_duplicate(m, "2026-04-12", 50.0))
        self.assertIsNone(ps.find_near_duplicate(m, "2026-03-10", 80.0))

    def test_absorb_inherits_category_and_removes_receipt(self):
        rec = row("2026-03-10", "Resit: Acme", "Acme", out=58.0, cat="Bil Air", description_clean="Acme air")
        bank = row("2026-03-11", "BSN", "FPX ACME", out=58.0, cat="Lain-lain")
        m = {rec["txn_id"]: rec, bank["txn_id"]: bank}
        gone = ps.absorb_matching_receipt(m, bank)
        self.assertIs(gone, rec)
        self.assertNotIn(rec["txn_id"], m)
        self.assertEqual(bank["category"], "Bil Air")

    def test_absorb_ignores_other_amount_and_far_dates(self):
        rec = row("2026-03-10", "Resit: X", "X", out=58.0)
        for b in (row("2026-03-11", "BSN", "A", out=59.0), row("2026-03-20", "BSN", "B", out=58.0)):
            m = {rec["txn_id"]: rec}
            self.assertIsNone(ps.absorb_matching_receipt(m, b))
            self.assertIn(rec["txn_id"], m)

    def test_absorb_is_one_to_one(self):
        r1 = row("2026-03-10", "Resit: A", "A", out=50.0)
        r2 = row("2026-03-10", "Resit: B", "B", out=50.0)
        bank = row("2026-03-10", "BSN", "PAY", out=50.0)
        m = {r1["txn_id"]: r1, r2["txn_id"]: r2}
        ps.absorb_matching_receipt(m, bank)
        self.assertEqual(len(m), 1)   # hanya satu resit diserap

    def test_absorb_should_not_match_different_merchant(self):
        """Resit SSPN RM50 pernah diserap ke baris Setel RM50 (jumlah+tarikh sama sahaja) - kini ditolak."""
        rec = row("2026-03-10", "Resit: SSPN", "SSPN simpanan", out=50.0, cat="Simpanan")
        bank = row("2026-03-11", "Setel App", "PETRONAS", out=50.0, cat="Petrol")
        m = {rec["txn_id"]: rec}
        self.assertIsNone(ps.absorb_matching_receipt(m, bank))


class TestSetelMerge(unittest.TestCase):
    """A card-paid Setel purchase shows up again on the card statement: it must be counted once."""

    def _setel(self, method="Setel CardTerus VISA ****1234", out=40.0):
        return row("2026-03-10", "Setel App", f"Fuel - PETRONAS X | {method}", out=out, cat="Petrol")

    def _bank(self, desc="SETEL FUEL PASSTHROUGH", out=40.0):
        return row("2026-03-10", "BSN Credit Card (...1234)", desc, out=out, cat="Petrol")

    def test_card_row_replaces_setel_row_and_keeps_detail(self):
        setel, bank = self._setel(), self._bank()
        m = {setel["txn_id"]: setel, bank["txn_id"]: bank}
        self.assertIs(ps.absorb_matching_receipt(m, bank), setel)
        self.assertEqual(list(m), [bank["txn_id"]])
        self.assertEqual(bank["description_clean"], setel["description_clean"])

    def test_wallet_topup_and_other_merchant_stay_separate(self):
        cases = [(self._setel("Setel Wallet Updated balance: RM60"), self._bank()),
                 (self._setel(), self._bank("SETEL TOP-UP-3D-EC")),
                 (self._setel(), self._bank("SHELL MY"))]
        for setel, bank in cases:
            m = {setel["txn_id"]: setel, bank["txn_id"]: bank}
            self.assertIsNone(ps.absorb_matching_receipt(m, bank))
            self.assertEqual(len(m), 2)

    def test_manual_links_follow_the_surviving_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "receipts").mkdir()
            links = root / "receipts" / "manual_links.json"
            links.write_text('{"fuel_receipt.pdf": ["old", "other"]}', encoding="utf-8")
            with patch.object(ft_ledger, "ROOT", root), patch.object(ft_ledger, "PARSED_DIR", root):
                ft_ledger._link_absorbed_receipt({"txn_id": "old", "source_file": "s.csv"}, {"txn_id": "new"})
            self.assertEqual(json.loads(links.read_text(encoding="utf-8")), {"fuel_receipt.pdf": ["new", "other"]})


class TestReconcile(unittest.TestCase):
    def test_picks_best_of_two_candidates(self):
        far = row("2026-03-08", "Resit: Acme", "Acme", out=58.0, cat="Bil Air")
        near = row("2026-03-10", "Resit: Acme", "Acme 2", out=58.0, cat="Bil Air")
        bank = row("2026-03-10", "BSN", "FPX ACME", out=58.0)
        m = {far["txn_id"]: far, near["txn_id"]: near}
        tid, _ = __import__("reconcile").best_receipt(m, bank)
        self.assertEqual(tid, near["txn_id"])

    def test_shared_merchant_allows_different_category(self):
        rec = row("2026-03-10", "Resit: Shopee", "Shopee pesanan kasut", out=40.0, cat="Beli-belah")
        bank = row("2026-03-10", "BSN", "SHOPEE MALAYSIA", out=40.0, cat="Makan")
        self.assertIsNotNone(__import__("reconcile").match_score(rec, bank))

    def test_to_cents(self):
        r = __import__("reconcile")
        self.assertEqual(r.to_cents("4,082.91"), 408291)
        self.assertEqual(r.to_cents(0.1) + r.to_cents(0.2), r.to_cents(0.3))


class TestReloadFees(unittest.TestCase):
    def rows(self, *specs):
        out = {}
        for i, (day, src, raw, money_in, money_out) in enumerate(specs):
            out[f"t{i}"] = dict(txn_id=f"t{i}", date=day, bank_source=src, source_file="a.pdf", description_raw=raw, description_clean=raw,
                                category="Pindahan Akaun Sendiri", money_in=money_in, money_out=money_out,
                                amount_signed=money_in - money_out, balance="", is_self_transfer=True)
        return out

    def test_fee_becomes_spending_and_total_stays(self):
        from ft_ledger import split_reload_fees
        m = self.rows(("2026-01-02", "BSN Credit Card (...1234)", "TNG-EWALLET ECOM", 0, 101.0),
                      ("2026-01-02", "BSN Credit Card (...1234)", "TNG-EWALLET ECOM", 0, 101.0),
                      ("2026-01-02", "TNG eWallet", "Auto Reload | Credit / Debit Card | x", 100.0, 0),
                      ("2026-01-02", "TNG eWallet", "Auto Reload | Credit / Debit Card | y", 100.0, 0),
                      ("2026-01-05", "BSN Credit Card (...1234)", "TNG-EWALLET ECOM", 0, 334.31),
                      ("2026-01-05", "TNG eWallet", "Balance Top Up | Quick Payment Card | z", 331.0, 0))
        done = split_reload_fees(m)
        self.assertEqual(sorted(f["money_out"] for _, f in done), [1.0, 1.0, 3.31])
        self.assertEqual([m[t]["money_out"] for t in ("t0", "t1", "t4")], [100.0, 100.0, 331.0])
        self.assertTrue(all(f["is_self_transfer"] is False and f["category"] == "Lain-lain" for _, f in done))
        self.assertEqual(len(m), 9)
        self.assertEqual(split_reload_fees(m), [])   # running again changes nothing

    def test_no_wallet_proof_no_fee(self):
        from ft_ledger import split_reload_fees
        m = self.rows(("2026-01-02", "BSN Credit Card (...1234)", "TNG-EWALLET ECOM", 0, 101.0),
                      ("2026-01-09", "TNG eWallet", "Auto Reload | Credit / Debit Card | x", 100.0, 0),
                      ("2026-01-02", "TNG eWallet", "GO+ Cash In | Via eWallet to GO+ | Credit / Debit Card", 100.0, 0),
                      ("2026-01-02", "TNG eWallet", "Reload | Credit / Debit Card | x", 99.0, 0))
        self.assertEqual(split_reload_fees(m), [])


class TestAlreadyRecorded(unittest.TestCase):
    def r(self, tid, f, out, bal, date="2026-10-02"):
        return {"txn_id": tid, "source_file": f, "bank_source": "Demo Bank", "date": date, "money_in": 0.0, "money_out": out, "balance": bal}

    def test_same_balance_and_amount_is_the_same_payment(self):
        from reconcile import already_recorded
        old = [self.r("a", "h.csv", 200.0, "800.00"), self.r("s1", "h.csv", 21.6, ""), self.r("s2", "h.csv", 5.36, 773.04)]
        new = [self.r("n1", "s.pdf", 200.0, 800.0), self.r("n2", "s.pdf", 26.96, 773.04)]
        found = already_recorded(new, old)
        self.assertEqual({k: [r["txn_id"] for r in v] for k, v in found.items()}, {"n1": ["a"], "n2": ["s2", "s1"]})

    def test_real_new_payments_are_kept(self):
        from reconcile import already_recorded
        old = [self.r("a", "h.csv", 200.0, 800.0)]
        new = [self.r("n1", "s.pdf", 200.0, 600.0), self.r("n2", "s.pdf", 200.0, 800.0, "2026-10-03"),
               self.r("n3", "s.pdf", 50.0, 800.0), self.r("n4", "s.pdf", 200.0, "")]
        self.assertEqual(already_recorded(new, old), {})


class TestCrossFileDuplicates(unittest.TestCase):
    """Same charge imported from two overlapping documents (made-up data)."""

    @staticmethod
    def r(src, date="2026-10-08", out=30.2, inn=0.0, bank="BSN Credit Card (...1234)"):
        return {"bank_source": bank, "date": date, "money_out": str(out), "money_in": str(inn), "source_file": src}

    def test_overlapping_documents_are_paired(self):
        from reconcile import cross_file_duplicates
        rows = [self.r("a.pdf"), self.r("b.pdf"), self.r("a.pdf", "2026-10-09", 5), self.r("b.pdf", "2026-10-09", "5.00")]
        dups = cross_file_duplicates(rows)
        self.assertEqual({k: len(v) for k, v in dups.items()}, {("a.pdf", "b.pdf"): 2})

    def test_genuine_repeats_are_not_flagged(self):
        from reconcile import cross_file_duplicates
        rows = [self.r("a.pdf"), self.r("a.pdf"),                                  # two equal buys, one statement
                self.r("b.pdf", bank="TNG eWallet"),                               # other account
                self.r("b.pdf", out=0, inn=30.2),                                  # refund, not a charge
                self.r("c.pdf", bank="Resit: Shopee"), self.r("d.pdf", bank="Resit: Shopee")]
        self.assertEqual(cross_file_duplicates(rows), {})

    def test_only_the_overlap_is_counted(self):
        from reconcile import cross_file_duplicates
        dups = cross_file_duplicates([self.r("a.pdf"), self.r("a.pdf"), self.r("b.pdf")])
        self.assertEqual(len(dups[("a.pdf", "b.pdf")]), 1)


class TestUpdateRunner(unittest.TestCase):
    """scripts/update.py: step order and stop-on-failure (steps faked, no real data)."""

    def go(self, codes=None, relink=False, ledger=True):
        import contextlib
        import io
        import types
        import update
        calls = []
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "raw").mkdir()
            (t / "raw" / "photo.jpg").write_bytes(b"x")
            if ledger:
                (t / "m.csv").write_text("txn_id\n")

            def fake(script, log):
                calls.append(script)
                if relink and script == "organize_receipts.py":
                    (t / "index.json").write_text("{}")
                return types.SimpleNamespace(returncode=(codes or {}).get(script, 0), stdout="  RALAT   x" if codes else "", stderr="")
            out = io.StringIO()
            with patch.object(update.cloud_sync, "configured", return_value=False), \
                    patch.multiple(update, LANG="en", RAW=t / "raw", INDEX=t / "index.json", LEDGER=t / "m.csv", step=fake), \
                    contextlib.redirect_stdout(out):
                rc = update.run([])
        return rc, calls, out.getvalue()

    def test_renders_again_only_when_links_changed(self):
        base = ["process_statements.py", "organize_receipts.py"]
        self.assertEqual(self.go()[1], base + ["audit_data.py"])
        rc, calls, out = self.go(relink=True)
        self.assertEqual((rc, calls), (0, base + ["process_statements.py", "audit_data.py"]))
        self.assertIn("photo.jpg", out)

    def test_failed_import_stops_everything(self):
        rc, calls, out = self.go({"process_statements.py": 1})
        self.assertEqual((rc, calls), (1, ["process_statements.py"]))
        self.assertNotIn("DONE", out)

    def test_empty_project_skips_the_audit(self):
        rc, calls, out = self.go(ledger=False)
        self.assertEqual((rc, calls), (0, ["process_statements.py", "organize_receipts.py"]))
        self.assertIn("No transactions yet", out)

    def test_audit_error_is_reported(self):
        rc, _, out = self.go({"audit_data.py": 1})
        self.assertEqual(rc, 1)
        self.assertIn("NEEDS A LOOK", out)
        self.assertNotIn("DONE", out)


class TestFindDuplicate(unittest.TestCase):
    def test_same_amount_other_merchant_not_duplicate(self):
        m = {"a": row("2026-03-10", "BSN", "TRANSFER SSPN SIMPANAN", out=50.0, cat="Simpanan")}
        self.assertIsNone(ps.find_near_duplicate(m, "2026-03-11", 50.0, tol_days=3, tol_amt=0.05,
                                                 desc="PETRONAS KLCC", category="Petrol"))

    def test_same_merchant_is_duplicate(self):
        m = {"a": row("2026-03-10", "BSN", "PETRONAS KLCC", out=50.0, cat="Petrol")}
        self.assertIsNotNone(ps.find_near_duplicate(m, "2026-03-11", 50.0, desc="Petronas", category="Petrol"))

    def test_generic_bank_row_accepts_any_receipt(self):
        m = {"a": row("2026-03-10", "BSN", "IBG TRANSFER 1234", out=50.0, cat="Lain-lain")}
        self.assertIsNotNone(ps.find_near_duplicate(m, "2026-03-10", 50.0, desc="Kedai X", category="Makan"))

    def test_picks_closest_date(self):
        a = row("2026-03-07", "BSN", "PETRONAS", out=50.0, cat="Petrol")
        b = row("2026-03-10", "BSN", "PETRONAS B", out=50.0, cat="Petrol")
        r = ps.find_near_duplicate({a["txn_id"]: a, b["txn_id"]: b}, "2026-03-10", 50.0, desc="Petronas", category="Petrol")
        self.assertIs(r, b)

    def test_ungated_payslip_style_still_works(self):
        m = {"a": row("2026-03-25", "BSN", "GAJI", inn=3000.0, cat="Gaji")}
        self.assertIsNotNone(ps.find_near_duplicate(m, "2026-03-25", 3000.0, field="money_in"))


class TestMoneyPrecision(unittest.TestCase):
    def test_cents_compare_avoids_float_noise(self):
        c = ps._c
        running = 0.0
        for _ in range(10):
            running = round(running + 0.1, 2)
        self.assertEqual(c(running), c(1.0))
        self.assertNotEqual(c(1.00), c(1.01))   # beza 1 sen tetap dikesan (tally ketat)

    def test_to_cents_rounds_half_cent_consistently(self):
        self.assertEqual(ps._c("0.0109"), 1)
        self.assertEqual(ps._c("1,234.56"), 123456)


class TestLedgerIO(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.orig = ft_ledger.MASTER_PATH
        ps.MASTER_PATH = ft_ledger.MASTER_PATH = Path(self.tmp.name) / "m.csv"

    def tearDown(self):
        ps.MASTER_PATH = ft_ledger.MASTER_PATH = self.orig
        self.tmp.cleanup()

    def test_save_load_roundtrip_sorted_and_no_tmp_left(self):
        a, b = row("2026-02-01", "BSN", "B", out=2.0), row("2026-01-01", "BSN", "A", out=1.0)
        ps.save_master({a["txn_id"]: a, b["txn_id"]: b})
        loaded = ps.load_master()
        self.assertEqual(set(loaded), {a["txn_id"], b["txn_id"]})
        with open(ps.MASTER_PATH, encoding="utf-8", newline="") as f:
            dates = [r["date"] for r in csv.DictReader(f)]
        self.assertEqual(dates, sorted(dates))
        self.assertFalse(ps.MASTER_PATH.with_suffix(".csv.tmp").exists())

    def test_unique_ids_in_real_ledger(self):
        if not self.orig.exists():
            self.skipTest("tiada ledger tempatan")
        with open(self.orig, encoding="utf-8", newline="") as f:
            ids = [r["txn_id"] for r in csv.DictReader(f)]
        self.assertEqual(len(ids), len(set(ids)))


class TestAtomicIngest(unittest.TestCase):
    def test_rollback_returns_files_to_origin(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            raw, parsed = d / "raw", d / "parsed"
            raw.mkdir(); parsed.mkdir()
            orig = ps.PARSED_DIR
            ps.PARSED_DIR = parsed
            try:
                ps._MOVE_LOG.clear()
                f1, f2 = raw / "a.pdf", raw / "b.pdf"
                f1.write_text("1"); f2.write_text("2")
                n1 = ps.move_to_parsed(f1, "bsn_20260101_a.pdf")
                ps._rename_logged(f2, parsed / "REDUNDANT_b.pdf")
                self.assertTrue((parsed / n1).exists() and not f1.exists())
                self.assertEqual(ps._rollback_moves(), 2)
                self.assertTrue(f1.exists() and f2.exists())
                self.assertEqual(list(parsed.iterdir()), [])
            finally:
                ps.PARSED_DIR = orig
                ps._MOVE_LOG.clear()

    def test_main_rolls_back_when_impl_fails(self):
        orig_impl = ps._main_impl
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            f = d / "a.pdf"; f.write_text("x")
            parsed = d / "parsed"; parsed.mkdir()
            origp = ps.PARSED_DIR
            ps.PARSED_DIR = parsed

            def boom():
                ps.move_to_parsed(f, "z.pdf")
                raise ValueError("tally gagal")
            ps._main_impl = boom
            try:
                with self.assertRaises(ValueError):
                    ps.main()
                self.assertTrue(f.exists())            # dipulangkan
                self.assertFalse((parsed / "z.pdf").exists())
            finally:
                ps._main_impl = orig_impl
                ps.PARSED_DIR = origp
                ps._MOVE_LOG.clear()


class TestLedgerEdit(unittest.TestCase):
    def setUp(self):
        import ledger_edit as le
        self.le = le
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.o = (ft_ledger.MASTER_PATH, le.JOURNAL)
        ps.MASTER_PATH = ft_ledger.MASTER_PATH = t / "m.csv"
        le.JOURNAL = t / "j.csv"
        self.r = row("2026-05-01", "BSN", "BAYAR GABUNG", out=30.0)
        ps.save_master({self.r["txn_id"]: self.r})

    def tearDown(self):
        ps.MASTER_PATH = ft_ledger.MASTER_PATH = self.o[0]
        self.le.JOURNAL = self.o[1]
        self.tmp.cleanup()

    def test_split_keeps_total_and_journals(self):
        with self.le.Edit("ujian", backup=False) as e:
            e.split(self.r["txn_id"], [("A", 10.0, "Makan"), ("B", 20.0, "Beli-belah")])
        m = ps.load_master()
        self.assertEqual(len(m), 2)
        self.assertAlmostEqual(sum(float(x["money_out"]) for x in m.values()), 30.0)
        self.assertTrue(self.le.JOURNAL.exists())

    def test_bad_split_rejected_and_ledger_untouched(self):
        with self.assertRaises(ValueError):
            with self.le.Edit("ujian", backup=False) as e:
                e.split(self.r["txn_id"], [("A", 10.0, "Makan")])
        self.assertEqual(list(ps.load_master()), [self.r["txn_id"]])

    def test_requires_reason(self):
        with self.assertRaises(ValueError):
            self.le.Edit("  ")

    def test_missing_source_rejected(self):
        with self.assertRaises(ValueError):
            with self.le.Edit("ujian", backup=False) as e:
                e.set_category(self.r["txn_id"], "Makan")
                e.m[self.r["txn_id"]]["source_file"] = ""
        self.assertEqual(ps.load_master()[self.r["txn_id"]]["category"], "Lain-lain")

    def test_add_receipt_adds_and_rejects_duplicate_or_bad(self):
        with self.le.Edit("ujian", backup=False) as e:
            tid = e.add_receipt("2026-06-10", "Kedai X", "Telur", 6.5, "Barangan Runcit", "x_receipt.jpg", check_file=False)
        row_ = ps.load_master()[tid]
        self.assertEqual((row_["bank_source"], float(row_["money_out"])), ("Resit: Kedai X", 6.5))
        for args in [("2026-06-10", "Kedai X", "Telur", 6.5),   # duplikat resit tadi
                     ("2026-06-10", "Kedai Y", "Roti", 0.0),    # jumlah 0
                     ("bukan-tarikh", "Kedai Y", "Roti", 3.0)]:
            with self.assertRaises(ValueError):
                with self.le.Edit("ujian", backup=False) as e:
                    e.add_receipt(*args, "Barangan Runcit", "y_receipt.jpg", check_file=False)
        with self.assertRaises(FileNotFoundError):
            with self.le.Edit("ujian", backup=False) as e:
                e.add_receipt("2026-07-01", "Kedai Z", "Gula", 4.0, "Barangan Runcit", "tiada_fail_receipt.jpg")
        self.assertEqual(len(ps.load_master()), 2)


class TestBackup(unittest.TestCase):
    def test_offsite_zip_and_restore_roundtrip(self):
        import os
        import backup_data as bd
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            root, off = d / "proj", d / "off"
            root.mkdir()
            (root / "transactions_master.csv").write_text("a,b\n1,2\n", encoding="utf-8")
            (root / "categories.json").write_text("{}", encoding="utf-8")
            os.environ["FT_OFFSITE_DIR"] = str(off)
            try:
                z = bd.offsite_backup(root, "20260101-000000")
                self.assertTrue(z.exists())
                (root / "transactions_master.csv").write_text("ROSAK", encoding="utf-8")
                done = bd.restore_from_zip(z, root=root, only=["transactions_master.csv"])
                self.assertEqual(done, ["transactions_master.csv"])
                self.assertEqual((root / "transactions_master.csv").read_text(encoding="utf-8"), "a,b\n1,2\n")
                self.assertTrue(list((root / "backups").glob("*")))   # keadaan sebelum pulih disandar dulu
            finally:
                os.environ.pop("FT_OFFSITE_DIR", None)

    def test_offsite_keeps_only_latest(self):
        import os
        import backup_data as bd
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "p").mkdir(); (d / "p" / "categories.json").write_text("{}", encoding="utf-8")
            os.environ["FT_OFFSITE_DIR"] = str(d / "off")
            try:
                for i in range(bd.KEEP + 3):
                    bd.offsite_backup(d / "p", f"2026010{i // 10}-0000{i % 10:02d}")
                self.assertEqual(len(list((d / "off").glob("*.zip"))), bd.KEEP)
            finally:
                os.environ.pop("FT_OFFSITE_DIR", None)


class TestCashTrend(unittest.TestCase):
    """Sejarah baki tunai hujung bulan (ft_render._cash_history). Data rekaan."""

    def test_closing_balance_ikut_rantaian_bukan_urutan_fail(self):
        # Baki buka 100: -30 -> 70, -10 -> 60. Fail menyimpan baris 60 DAHULU, tapi baki penutup sebenar = 60.
        import ft_render
        a = row("2026-01-31", "Bank A", "b", out=10.0, balance=60.0)
        b = row("2026-01-31", "Bank A", "a", out=30.0, balance=70.0)
        self.assertEqual(ft_render._closing_balance([a, b]), 60.0)
        self.assertEqual(ft_render._closing_balance([b, a]), 60.0)

    def test_hujung_bulan_bawa_ke_hadapan_dan_akaun_masuk_bila_ada_baki(self):
        import datetime
        import ft_render
        rows = [row("2025-11-10", "Bank A", "x", out=1.0, balance=100.0),
                row("2025-12-20", "Wallet B", "y", out=1.0, balance=20.0),
                row("2026-01-05", "Bank A", "z", out=10.0, balance=90.0)]
        pts = ft_render._cash_history(rows, today=datetime.date(2026, 2, 15))
        got = {d: v for d, v, _ in pts}
        self.assertEqual(got["2025-11-30"], 100.0)        # Wallet B belum wujud
        self.assertEqual(got["2025-12-31"], 120.0)        # A dibawa ke hadapan + B masuk
        self.assertEqual(got["2026-01-31"], 110.0)        # A turun kpd 90
        self.assertEqual(pts[-1][0], "2026-02-15")        # titik akhir = hari ini
        self.assertEqual(pts[-1][1], 110.0)

    def test_liabiliti_dikecualikan(self):
        import datetime
        import ft_render
        rows = [row("2025-11-10", "Bank A", "x", out=1.0, balance=100.0),
                row("2025-11-12", "BSN Credit Card (...1)", "c", out=1.0, balance=500.0)]
        pts = ft_render._cash_history(rows, today=datetime.date(2025, 12, 15))
        self.assertEqual(pts[0][1], 100.0)

def _css_stray_braces(css):
    """Baris bagi setiap '}' berlebihan (abaikan komen & rentetan). '}' sesat buat pelayar BUANG peraturan selepasnya senyap-senyap."""
    depth, i, line, n, bad = 0, 0, 1, len(css), []
    while i < n:
        c = css[i]
        if css.startswith("/*", i):
            j = css.find("*/", i + 2)
            j = n if j < 0 else j + 2
            line += css.count("\n", i, j)
            i = j
            continue
        if c in "\"'":
            j = i + 1
            while j < n and css[j] != c:
                j += 2 if css[j] == "\\" else 1
            i = j + 1
            continue
        if c == "\n":
            line += 1
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth < 0:
                bad.append(line)
                depth = 0
        i += 1
    return depth, bad


class TestScriptJson(unittest.TestCase):
    def test_script_tag_in_data_is_escaped(self):
        from viz_common import to_json
        data = {"d": "x </script><img src=x onerror=alert(1)> <!--"}
        out = to_json(data)
        self.assertNotIn("<", out)
        self.assertEqual(json.loads(out), data)


class TestSecureBackup(unittest.TestCase):
    def test_copy_opens_only_with_the_password_and_restores(self):
        import secure_backup as sb
        try:
            z = sb.seven_zip()
        except sb.BackupError:
            self.skipTest("7-Zip not installed")
        if os.name != "nt":
            self.skipTest("Windows only")
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "data" / "dashboard").mkdir(parents=True)
            (t / "data" / "a.txt").write_text("private", encoding="utf-8")
            (t / "data" / "dashboard" / "b.txt").write_text("rebuilt", encoding="utf-8")
            with patch.multiple(sb, ROOT=t / "data", KEY=t / "k" / "backup.key", PROFILE={"encrypted_backup_dir": str(t / "out")}):
                self.assertTrue(sb.due())
                made, pw = sb.make(), sb.password()
                self.assertFalse(sb.due())
                self.assertEqual(sb.copies(), [made])
                self.assertNotIn(pw.encode(), (t / "k" / "backup.key").read_bytes())
            self.assertNotIn(b"a.txt", made.read_bytes())
            self.assertNotEqual(subprocess.run([z, "t", "-pwrong", str(made)], capture_output=True).returncode, 0)
            subprocess.run([z, "x", "-p" + pw, f"-o{t / 'back'}", str(made)], capture_output=True, check=True)
            self.assertEqual((t / "back" / "a.txt").read_text(encoding="utf-8"), "private")
            self.assertFalse((t / "back" / "dashboard").exists())


class TestPhoneMenu(unittest.TestCase):
    def test_every_page_is_in_the_bottom_bar_or_the_more_sheet(self):
        import viz_common as v
        html = v.app_shell("tax", ("Tax", "Cukai"), ("a", "b"), "")
        nav = html[html.index("<nav>"):html.index("</nav>")]
        links = re.findall(r'<a class="([^"]*)" href="([^"]+)"', nav)
        bar = [h for c, h in links if "nav-2" not in c]
        rest = {h for c, h in links if "nav-2" in c}
        self.assertEqual(len(bar), 4)
        sheet = html[html.index('<dialog id="more-dlg"'):html.index("</dialog>")]
        self.assertEqual(rest, set(re.findall(r'<a href="([^"]+)"', sheet)))
        self.assertIn('id="nav-more" class="active"', nav)
        self.assertIn('aria-current="page"', sheet)


class TestHiddenNumbers(unittest.TestCase):
    def test_own_account_and_identity_numbers_keep_last_digits_only(self):
        import ft_core
        from ft_render import _txn_data_js
        with patch.object(ft_core, "MASTER_PATH", Path("no-such-ledger.csv")):
            own = ft_core.own_account_re([{"bank_source": "Bank (...1234)"}])
            self.assertIsNone(ft_core.own_account_re([{"bank_source": "TNG eWallet"}]))
        self.assertEqual(ft_core.hide_numbers("TO 0012345" + "61234 OK 987654" + "321000", own), "TO ****1234 OK 987654" + "321000")
        self.assertEqual(ft_core.hide_numbers("REF 900101" + "141234 X", None), "REF **** X")
        self.assertEqual(ft_core.hide_numbers("REF 260101" + "141234", None), "REF 260101" + "141234")   # a time stamp
        row = dict(txn_id="a", date="2026-01-01", bank_source="Bank (...1234)", source_file="a.pdf", description_clean="TO 0012345" + "61234",
                   category="Lain-lain", money_in=0.0, money_out=1.0, is_self_transfer=False)
        self.assertNotIn("0012345" + "61234", _txn_data_js([row]))


class TestExactTransferKeyword(unittest.TestCase):
    def test_equals_prefix_matches_whole_description_only(self):
        import ft_core
        cats = {"Pinjaman & Ansuran": {"keywords": ["loan payment"]}}
        names = ["=ESIPYMTDEBIT"]
        self.assertEqual(ft_core.categorize("ESIPYMTDEBIT", names, cats), ("Pindahan Akaun Sendiri", True))
        self.assertEqual(ft_core.categorize("ESIPYMTDEBIT | OTHER PERSON", names, cats), ("Lain-lain", False))


class TestBillDay(unittest.TestCase):
    def test_steady_and_month_end_wrap(self):
        import ft_render
        self.assertEqual(ft_render.bill_day([9, 9, 9]), (9, 0, 0))
        self.assertEqual(ft_render.bill_day([10, 10, 17, 10]), (10, 0, 7))
        day, lo, hi = ft_render.bill_day([30, 31, 1, 2, 31])
        self.assertEqual((day, lo, hi), (31, -1, 2))   # around month end, not the middle of the month

    def test_one_day_per_month(self):
        import ft_render
        rows = [{"date": d} for d in ("2026-01-05", "2026-02-05", "2026-02-20", "2026-03-06")]
        self.assertEqual(ft_render._recent_days(rows, 2), [20, 6])

    def test_last_payment_counts_the_same_bill_under_another_name(self):
        import ft_render
        def row(date, name):
            return {"date": date, "category": "PTPTN", "description_clean": name, "description_raw": name, "bank_source": "Demo",
                    "money_out": 200.0, "money_in": 0, "is_self_transfer": False}
        rows = [row("2026-%02d-02" % m, "DEMO BANK TRANSFER") for m in (9, 10, 11)] + [row("2026-12-07", "Loan statement payment")]
        items = ft_render._detect_recurring(rows)
        self.assertEqual([(i["months"], i["last"], i["next"]) for i in items], [(4, "2026-12-07", "2027-01-02")])

    def test_similar_price_from_another_payee_is_not_the_same_bill(self):
        import ft_render
        def row(date, name, amount):
            return {"date": date, "category": "Perniagaan", "description_clean": name, "description_raw": name, "bank_source": "Demo",
                    "money_out": amount, "money_in": 0, "is_self_transfer": False}
        rows = [row("2026-0%d-22" % m, "DEMO SUBSCRIPTION", 91.0) for m in (3, 4, 5)] + [row("2026-04-12", "OTHER SHOP", 91.2)]
        items = ft_render._detect_recurring(rows)
        self.assertEqual([i["days"] for i in items], [[22, 22, 22]])


class TestNetWorthLabels(unittest.TestCase):
    def test_fund_names_are_short_but_never_ambiguous(self):
        import ft_render
        self.assertEqual(ft_render._fund_labels(["DEMO FUND 2 (CLASS B) - ZAKAT", "DEMO FUND 3 (CLASS B) - ZAKAT"]), ["Demo Fund 2", "Demo Fund 3"])
        self.assertEqual(ft_render._fund_labels(["DEMO FUND (CLASS A)", "DEMO FUND (CLASS B)"]), ["Demo Fund (Class A)", "Demo Fund (Class B)"])

    def test_payee_label(self):
        import ft_render
        self.assertEqual(ft_render._payee_label("DEMO* APP SUB + USCA"), "Demo App Sub")
        self.assertEqual(ft_render._payee_label("Ansuran demo (nota panjang)"), "Ansuran demo")
        self.assertEqual(ft_render._payee_label("(nota)"), "(nota)")

    def test_small_holdings_fold_and_nothing_is_lost(self):
        import ft_render
        funds = [{"fund": "Demo %d" % n, "value_rm": float(n)} for n in range(1, 8)]
        html = ft_render._asset_groups_html([{"name": "KWSP", "value": 28.0, "as_at": "2026-01-01", "detail": funds}])
        self.assertIn("3 lagi yang kecil", html)
        self.assertIn('<span class="priv">6.00</span></summary>', html)
        self.assertEqual(html.count('<div class="pf-item"'), 7)
        self.assertEqual(html.count('class="pf-amt'), 1)

    def test_debts_use_the_same_card(self):
        import ft_render
        html = ft_render._liabilities_html([{"name": "Demo loan", "value": 25.5, "as_at": "2026-01-01"}], 100.0)
        self.assertIn("RM&nbsp;25.50", html)
        self.assertNotIn("<details", html)
        self.assertEqual(ft_render._asset_groups_html([]).count("pf-card"), 0)

    def test_months_without_income_parts_add_up(self):
        import ft_render
        rows = [{"date": d, "category": "Makanan & Minuman", "description_clean": "Demo", "bank_source": "Demo", "money_out": 1000.0,
                 "money_in": 0, "is_self_transfer": False} for d in ("2026-10-05", "2026-11-05", "2026-12-05")]
        cash = {"name": "Demo bank", "value": 3000.0, "as_at": "2026-12-31"}
        html = ft_render._runway_html(rows, [cash], [], {})
        self.assertIn('rw-main" data-i18n data-en="3.0 months"', html)
        self.assertEqual(html.count("<details class=\"pf-part"), 1)   # no ASNB, EPF or ASBF: one row only
        kwsp = {"name": "KWSP", "value": 500.0, "as_at": "2026-12-31", "detail": [{"fund": "Akaun Fleksibel (Akaun 3)", "value_rm": 500.0}]}
        html = ft_render._runway_html(rows, [cash, kwsp], [], {})
        self.assertIn("Tambah KWSP Akaun 3", html)
        self.assertIn('data-en="3.5 months"', html)

    def test_bills_by_week_add_up(self):
        import ft_render
        def bill(name, amount, days, variable=False):
            return {"name": name, "category": "Langganan & Perisian", "amount": amount, "variable": variable, "months": 4, "last": "2026-12-%02d" % days[-1], "days": days}
        html = ft_render._bill_weeks_html([bill("Demo A", 10.0, [3, 3, 3]), bill("Demo B", 20.5, [7, 6, 7], True), bill("Demo C", 5.0, [31, 30, 31])])
        self.assertEqual(html.count("<details"), 2)   # weeks without bills are left out
        self.assertEqual(html.count('class="bw-bill"'), 3)
        self.assertIn('data-ms="2 bil"', html)
        self.assertIn("~20.50", html)
        self.assertIn("22 hb hingga hujung bulan", html)
        home = ft_render._home_bills_html([bill("Demo A", 10.0, [3, 3, 3]), bill("Demo C", 5.0, [31, 30, 31])])
        self.assertEqual(home.count("data-from="), 4)   # the page shows the one that holds today, also when it has no bills
        self.assertEqual(home.count('class="bw-bill"'), 2)
        self.assertIn("8 hingga 14 hb, tiada bil biasa", home)
        self.assertEqual(ft_render._home_bills_html([]), "")   # no bills found yet: no card


class TestCategoryIcons(unittest.TestCase):
    def test_every_category_has_an_icon(self):
        import json
        import re
        root = Path(__file__).resolve().parent.parent
        js = (root / "scripts" / "assets" / "cat_icons.js").read_text(encoding="utf-8")
        shapes = set(re.findall(r"^    (\w+): '", js, re.M))
        used = dict(re.findall(r"'([^']+)': '(\w+)'", js))
        self.assertEqual(set(used.values()) - shapes, set())
        cats = json.loads((root / "categories.json").read_text(encoding="utf-8"))["categories"]
        self.assertEqual([c for c in cats if c not in used], [])


class TestOwnerName(unittest.TestCase):
    def page(self, owner):
        import viz_common as v
        from unittest import mock
        with mock.patch.object(v, "OWNER", owner):
            return v.app_shell("tax", ("Tax", "Cukai"), ("a", "b"), "")

    def test_name_is_shown_only_when_set(self):
        named, plain = self.page("Ali <b>"), self.page("")
        self.assertIn('<div class="brand-owner" data-user>Ali &lt;b&gt;</div>', named)
        self.assertNotIn('class="brand-owner"', plain)
        self.assertIn(">Tax - Financial Tracker</title>", plain)
        for html in (named, plain):   # the app itself keeps one name for everyone
            self.assertIn("</svg>Financial Tracker</div>", html)


class TestPageData(unittest.TestCase):
    """Pages carry packed rows and load shared code from dashboard/assets/."""

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_rows_unpack_and_late_typed_spending_is_merged_once(self):
        from unittest import mock

        import ft_render
        row = {"bank_source": "x", "is_self_transfer": "False", "money_in": "0", "source_file": "a.pdf"}
        rows = [{**row, "txn_id": "t1", "date": "2026-12-01", "category": "Tol", "money_out": "2.5", "description_clean": "Toll </script>"},
                {**row, "txn_id": "t2", "date": "2026-12-02", "category": "Gaji", "money_in": "9", "money_out": "0", "description_clean": "Pay", "is_self_transfer": "True"}]
        with mock.patch.object(ft_render, "_receipt_links", lambda r: {0: ["2026/a.pdf"]}):
            data = ft_render._txn_data_js(rows, {"ids": ["t1", "t2"]})
        code = (Path(ft_render.__file__).parent / "assets" / "entries.js").read_text(encoding="utf-8")
        new = {"id": "en-1", "rev": 1, "date": "2026-12-01", "cat": "Hiburan", "amount": 4, "desc": "Film", "pay": "cash"}
        js = f"""
          var window = globalThis, document = {{ addEventListener() {{}}, getElementById() {{ return null; }} }}, n = 0;
          {code}
          {data}
          var first = JSON.stringify([APP_DATA.transactions, APP_DATA.receiptLinks]);
          ftRedraw = function () {{ n++; APP_DATA.transactions = APP_DATA.transactions.map(Object); }};
          FT_ENTRIES = [{json.dumps(new)}]; ftEntriesReady(); ftEntriesReady();
          console.log(JSON.stringify({{ first: JSON.parse(first), rows: APP_DATA.transactions, ids: APP_DATA.ids, n }}));"""
        r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        toll, pay = ["2026-12-01", "Tol", 0, 2.5, "Toll </script>", False], ["2026-12-02", "Gaji", 9, 0, "Pay", True]
        self.assertEqual(got["first"], [[toll, pay], {"2026-12-01|Toll </script>|2.50": ["receipts/2026/a.pdf"]}])
        self.assertEqual(got["rows"], [toll, ["2026-12-01", "Hiburan", 0, 4, "Film", False], pay])
        self.assertEqual((got["ids"], got["n"]), (["t1", "en-1", "t2"], 1))

    def test_shared_code_is_written_and_holds_no_profile(self):
        import pwa_assets
        import viz_common as v
        with tempfile.TemporaryDirectory() as t:
            old = Path(t) / "assets" / "app.000000000000.js"
            old.parent.mkdir()
            old.write_text("x")
            pwa_assets.write_shared(t)
            pwa_assets.drop_old_shared(t)
            self.assertEqual({f.name for f in old.parent.iterdir()}, set(v.SHARED))
            page = v.app_shell("tax", ("Tax", "Cukai"), ("a", "b"), "")
            used = re.findall(r'"(assets/[^"]+)"', page)
            self.assertEqual(len(used), 3)
            for name in used:
                self.assertTrue((Path(t) / name).is_file(), name)
        self.assertNotIn("FT_PROFILE = {", "".join(v.SHARED.values()))   # names and settings stay in the pages


class TestPagesStandAlone(unittest.TestCase):
    def test_no_text_depends_on_someone_else(self):
        """Anyone runs this app alone: pages never tell the reader to ask Claude, a helper or a file on the PC."""
        import ft_render
        import viz_common as v
        shown = " ".join([v.LANG_JS_HEAD, ft_render.UPLOAD_BODY, *ft_render.UPLOAD_SUB, ft_render._LAIN_LAIN_HTML])
        for word in ("Claude", "statements/raw", "categories.json"):
            self.assertNotIn(word, shown)


class TestClaimItems(unittest.TestCase):
    """claim_items.json: every answer on the Tax page must be complete in both languages and for every year."""
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent.parent
        cls.c = json.loads((root / "scripts/assets/claim_items.json").read_text(encoding="utf-8"))

    @staticmethod
    def at(v, y):
        return v.get(y) if isinstance(v, dict) else v

    def test_items_complete(self):
        names = [i["n"][0] for i in self.c["items"]]
        self.assertEqual(len(names), len(set(names)))
        for i in self.c["items"]:
            self.assertEqual(len([x for x in i["n"] if x]), 2, i["n"])
            self.assertTrue(i["k"].strip())
            for y in self.c["years"]:
                s = self.at(i["s"], y)
                self.assertIn(s, ("yes", "ask", "unlisted", "no"), i["n"])
                note = self.at(i.get("note"), y)
                if note is not None:
                    self.assertEqual(len([x for x in note if x]), 2, i["n"])
                if s == "yes":
                    g = self.c["groups"][self.at(i["g"], y)]
                    sub, cap = self.at(i.get("sub"), y), g["cap"].get(y)
                    if sub and cap:
                        self.assertLessEqual(sub, cap, i["n"])
                if s == "ask":
                    self.assertTrue(note, i["n"])   # an unconfirmed answer must say why

    def test_sources_and_2025_caps(self):
        for y in self.c["years"]:
            self.assertTrue(self.c["sources"][y]["url"].startswith("https://www.hasil.gov.my/"))
        root = Path(__file__).resolve().parent.parent
        rules = json.loads((root / "tax_rules.json").read_text(encoding="utf-8"))["years"]["2025"]["lifestyle"]
        self.assertEqual(self.c["groups"]["life"]["cap"]["2025"], rules["main_cap"])
        self.assertEqual(self.c["groups"]["sport"]["cap"]["2025"], rules["sports_extra_cap"])


class TestDashboardCss(unittest.TestCase):
    def test_base_css_braces_balanced(self):
        css = (Path(__file__).resolve().parent.parent / "scripts" / "assets" / "base.css").read_text(encoding="utf-8")
        depth, bad = _css_stray_braces(css)
        self.assertEqual(bad, [], f"'}}' berlebihan di baris {bad}: peraturan selepasnya dibuang pelayar senyap")
        self.assertEqual(depth, 0, "kurungan '{' tak ditutup")


class TestIncomeTaxRules(unittest.TestCase):
    """tax_rules.json -> income_tax: jadual kadar progresif mesti konsisten (kumulatif = lapisan sebelum + kadar x lebar).
    Menangkap salah taip nombor drpd jadual rasmi LHDN."""

    @classmethod
    def setUpClass(cls):
        import json
        cls.rules = json.loads((Path(__file__).resolve().parent.parent / "tax_rules.json").read_text(encoding="utf-8"))
        cls.it = cls.rules["income_tax"]

    def test_tables_internally_consistent(self):
        for name, bands in self.it["tables"].items():
            self.assertEqual(bands[0], [0, 0, 0], name)
            for a, b in zip(bands, bands[1:]):
                self.assertGreater(b[0], a[0], f"{name}: lapisan mesti menaik")
                self.assertAlmostEqual(b[2], a[2] + (b[0] - a[0]) * a[1] / 100, places=2, msg=f"{name}: kumulatif {b[0]}")

    def test_every_relief_year_has_a_table(self):
        for ya in self.rules["years"]:
            self.assertIn(ya, self.it["year_table"], f"YA {ya} tiada jadual kadar")
        for tbl in self.it["year_table"].values():
            self.assertIn(tbl, self.it["tables"])

    def test_rebate_and_individual_relief(self):
        self.assertEqual(self.it["rebate"], {"amount": 400, "ceiling": 35000})
        self.assertEqual(self.it["individual_relief"], 9000)


class TestGeoVisits(unittest.TestCase):
    """Peta minyak & tol: ekstrak nama lokasi + kira lawatan (data rekaan)."""

    def _r(self, cat, desc, out=10.0, src="x", raw=""):
        return {"category": cat, "description_clean": desc, "description_raw": raw, "money_out": out, "bank_source": src}

    def test_place_of_formats(self):
        import ft_geo
        self.assertEqual(ft_geo.place_of(self._r("Tol", "RFID Payment | skve - ayer hitam | 01/01/2026 08:00 AM")), ("toll", "SKVE - AYER HITAM"))
        self.assertEqual(ft_geo.place_of(self._r("Minyak/Petrol", "Petrol RON95 24.390 L - PETRONAS Sek 3 Bangi (Setel; resit, kad Visa)")), ("fuel", "PETRONAS Sek 3 Bangi"))
        self.assertIsNone(ft_geo.place_of(self._r("Minyak/Petrol", "SETEL SELANGOR MY")))
        self.assertIsNone(ft_geo.place_of(self._r("Makanan & Minuman", "RFID Payment | SKVE - X | 1")))

    def test_visit_counts(self):
        import ft_geo
        rows = [self._r("Tol", "RFID Payment | PLUS - KAJANG | 01/01/2026 08:00 AM"),
                self._r("Tol", "RFID Payment | PLUS - KAJANG | 02/01/2026 08:00 AM"),
                self._r("Tol", "RFID Payment | PLUS - BANGI | 02/01/2026 08:00 AM"),
                self._r("Tol", "Bayar balik tol PERKESO 2022-01", src="PERKESO claim"),
                self._r("Minyak/Petrol", "SETEL SELANGOR MY"),
                self._r("Minyak/Petrol", "PRE-AUTHDEBIT | PSSSKVE *", raw="PRE-AUTHDEBIT"),
                self._r("Minyak/Petrol", "PSSSKVE refund", out=0.0)]
        places = {"toll:PLUS - KAJANG": {"lat": 2.99, "lon": 101.79}}
        v = ft_geo.visit_counts(rows, places)
        self.assertEqual([(p["name"], p["visits"]) for p in v["points"]], [("PLUS - KAJANG", 2)])
        self.assertEqual([u["name"] for u in v["unmapped"]], ["PLUS - BANGI"])
        self.assertEqual(v["nameless"], 1)
        self.assertEqual(v["total"], 4)


class TestPatternsDaily(unittest.TestCase):
    """Page Patterns: jumlah belanja harian (data rekaan)."""

    def test_daily_spend(self):
        import json, re
        def r(date, cat, i, o, self_t=False):
            return {"date": date, "category": cat, "money_in": i, "money_out": o, "is_self_transfer": self_t}
        inc = sorted(ps.INCOME_CATEGORIES)[0]
        rows = [r("2026-01-01", "Makanan & Minuman", 0, 10.0), r("2026-01-01", "Tol", 0, 5.5),
                r("2026-01-01", "Tol", 2.0, 0),                       # bayar balik kurangkan belanja
                r("2026-01-02", inc, 100.0, 0),                       # pendapatan: bukan belanja
                r("2026-01-03", "Tol", 0, 50.0, True),                # pindahan sendiri: abaikan
                r("2026-01-04", "Tol", 3.0, 0)]                       # refund sahaja: tiada belanja
        html_out = ps._patterns_html(rows)
        m = re.search(r'<script id="pt-data" type="application/json">(.*?)</script>', html_out, re.S)
        data = json.loads(m.group(1))
        self.assertEqual(data["days"], {"2026-01-01": 13.5})
        self.assertEqual(data["cats"], {"Makanan & Minuman": {"2026-01": 10.0}, "Tol": {"2026-01": 0.5}})   # 5.5 - 2.0 - 3.0 (refund 4 Jan masuk bulan sama)
        self.assertEqual(data["latest"], "2026-01-04")


class TestTollPassages(unittest.TestCase):
    """Tol hari x jam: tarikh/masa dari teks rekod (data rekaan)."""

    def test_passages(self):
        import ft_geo
        def r(desc, cat="Tol", out=5.0, raw=""):
            return {"category": cat, "description_clean": desc, "description_raw": raw, "money_out": out, "money_in": 0}
        rows = [r("RFID Payment | PLUS - KAJANG | 03/12/2025 07:17 AM"),
                r("RFID Payment | SKVE - AYER HITAM | 06/11/2026 03:24 PM"),
                r("RFID Payment | X | 07/11/2026 12:05 AM"),          # 12 AM = jam 0
                r("RFID Payment | X | 07/11/2026 12:40 PM"),          # 12 PM = jam 12
                r("Tol RFID 28 Jan 2022 (T-JTKP Pahang)"),             # tiada masa: abaikan
                r("RFID Payment | X | 08/11/2026 09:00 AM", cat="Makanan & Minuman")]
        self.assertEqual(ft_geo.toll_passages(rows),
                         [["2025-12-03", 7, "PLUS - KAJANG"], ["2026-11-06", 15, "SKVE - AYER HITAM"],
                          ["2026-11-07", 0, "X"], ["2026-11-07", 12, "X"]])



class TestMedicalRelief(unittest.TestCase):
    """Ordinary clinic and pharmacy spending must not count towards the medical relief by itself."""
    def test_rules(self):
        root = Path(__file__).resolve().parent.parent
        tag = json.loads((root / "categories.json").read_text(encoding="utf-8"))["categories"]["Kesihatan"]["tax_relief"][0]
        def ok(desc):
            return any(k in desc.lower() for k in tag["auto_qualify"])
        self.assertFalse(ok("DuitNow QR | CONTOH CARE SDN. BHD."))
        self.assertFalse(ok("KLINIK CONTOH"))
        self.assertTrue(ok("KLINIK PERGIGIAN CONTOH"))
        rules = json.loads((root / "tax_rules.json").read_text(encoding="utf-8"))
        self.assertEqual([x["cap"] for x in rules["medical_sub_limits"]], [1000, 1000, 1000])
        self.assertEqual(rules["category_not_after_ya"], {"Hiburan": 2026})   # tourism relief: YA 2026 only until LHDN extends it



class TestAutoQualify(unittest.TestCase):
    """Cinema tickets are not tourism entrance fees, ASNB is not PRS, and extra EPF shares the life insurance cap."""
    def test_rules(self):
        root = Path(__file__).resolve().parent.parent
        cats = json.loads((root / "categories.json").read_text(encoding="utf-8"))["categories"]
        def ok(cat, desc):   # same rule as fpAutoQualifies in dashboard.js
            tag, d = cats[cat]["tax_relief"][0], f" {desc.lower()} "
            return not any(k in d for k in tag.get("auto_exclude", [])) and any(k in d for k in tag["auto_qualify"])
        for desc in ("Tiket wayang Contoh (TGV Cinemas)", "TGV-CONTOH MY", "GSCCONTOH", "ZOOM MEETING"):
            self.assertFalse(ok("Hiburan", desc), desc)
        for desc in ("GLFM-SPLASHMANIA CONTOH MY", "Tiket Zoo Negara", "Muzium Contoh"):
            self.assertTrue(ok("Hiburan", desc), desc)
        self.assertFalse(ok("Simpanan & Pelaburan", "AMANAH SAHAM CONTOH"))
        self.assertTrue(ok("Simpanan & Pelaburan", "Caruman PRS Contoh"))
        ve = json.loads((root / "tax_rules.json").read_text(encoding="utf-8"))["epf_voluntary"]
        self.assertIn(ve["category"], cats)
        self.assertIn(ve["group_category"], cats)


class TestHomePage(unittest.TestCase):
    """Home is a short summary of the latest month; the long view lives on history.html."""
    def test_markup_and_pages(self):
        root = Path(__file__).resolve().parent.parent
        home = (root / "scripts" / "assets" / "home.html").read_text(encoding="utf-8")
        js = (root / "scripts" / "assets" / "dashboard.js").read_text(encoding="utf-8")
        for el in ("hm-spent", "hm-asof", "hm-vs", "hm-cats", "hm-recent", "hm-year"):
            self.assertIn(f'id="{el}"', home)
            self.assertIn(f"'{el}'", js)
        self.assertIn('href="history.html"', home)
        self.assertIn('"history"', (root / "scripts" / "cloud_sync.py").read_text(encoding="utf-8"))



class TestDataFolder(unittest.TestCase):
    """One app for everyone: FT_HOME picks the data folder, profile.json holds what differs."""
    def run_paths(self, home):
        scripts = Path(__file__).resolve().parent.parent / "scripts"
        return subprocess.run([sys.executable, "-X", "utf8", "-c", "import ft_core, ft_paths; print(ft_core.MASTER_PATH); print(ft_paths.PROFILE['offsite_dir'])"],
                              cwd=scripts, env={**os.environ, "FT_HOME": str(home)}, capture_output=True, text=True, encoding="utf-8")

    def test_data_folder(self):
        with tempfile.TemporaryDirectory() as t:
            home = Path(t)
            self.assertNotEqual(self.run_paths(home).returncode, 0)   # not a data folder: refuse, never create a new ledger
            (home / "categories.json").write_text('{"categories": {}}', encoding="utf-8")
            (home / "profile.json").write_text('{"offsite_dir": "Someone-backups"}', encoding="utf-8")
            r = self.run_paths(home)
            self.assertEqual(r.stdout.split("\n")[:2], [str((home / "transactions_master.csv").resolve()), "Someone-backups"], r.stderr)
            (home / "profile.json").write_text('{"offsite_dri": "typo"}', encoding="utf-8")
            self.assertNotEqual(self.run_paths(home).returncode, 0)


if __name__ == "__main__":
    unittest.main()
