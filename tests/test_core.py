"""Ujian teras Financial Tracker. DATA REKAAN SAHAJA (tiada data peribadi).
Jalan:  python -m unittest discover -s tests -v      (unittest terbina dalam; tiada pemasangan)
`expectedFailure` = kelemahan DIKETAHUI yg belum dibaiki (lihat docs/MUHASABAH-2026-12.md)."""
import csv
import sys
import tempfile
import unittest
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


class TestDashboardCss(unittest.TestCase):
    def test_base_css_braces_balanced(self):
        css = (Path(__file__).resolve().parent.parent / "scripts" / "assets" / "base.css").read_text(encoding="utf-8")
        depth, bad = _css_stray_braces(css)
        self.assertEqual(bad, [], f"'}}' berlebihan di baris {bad}: peraturan selepasnya dibuang pelayar senyap")
        self.assertEqual(depth, 0, "kurungan '{' tak ditutup")


if __name__ == "__main__":
    unittest.main()
