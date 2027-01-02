"""Cloudflare copy of the dashboard: Worker behaviour and the sync script (made-up data, no network)."""
import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import cloud_sync as cs  # noqa: E402
import ft_entries as fe  # noqa: E402
import update  # noqa: E402


class TestWorker(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_worker(self):
        r = subprocess.run(["node", "--test", str(ROOT / "tests" / "worker.test.mjs")], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_same_content_policy_as_nginx(self):
        policy = re.search(r'Content-Security-Policy "([^"]+)"', (ROOT / "deploy/nginx.conf").read_text(encoding="utf-8")).group(1)
        self.assertIn(policy, (ROOT / "deploy/cloudflare/worker.js").read_text(encoding="utf-8"))

    def test_no_address_outside_the_login(self):
        example = ROOT / "deploy/cloudflare/wrangler.example.jsonc"   # the template ships only the example
        with patch.object(cs, "CONFIG", cs.CONFIG if cs.CONFIG.exists() else example):
            c = cs.config()
        self.assertFalse(c["workers_dev"] or c["preview_urls"])
        self.assertIs(c["assets"]["run_worker_first"], True)


class TestPull(unittest.TestCase):
    def go(self, remote, t, fail_get=()):
        def kv(action, *a):
            if action == "list":
                return json.dumps([{"name": n} for n in sorted(remote)]).encode()
            if action == "get":
                if a[0] in fail_get:
                    raise cs.CloudError("offline")
                return remote[a[0]]
            del remote[a[0]]
        with patch.multiple(cs, RAW=t / "raw", SUGG=t / "sugg", TICKS=t / "rd" / "receipts.json", kv=kv), \
                patch.multiple(fe, INBOX=t / "entries", LOG=t / "log.jsonl"), contextlib.redirect_stdout(io.StringIO()):
            return cs.pull()

    def test_collects_then_clears_without_overwriting(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "raw").mkdir()
            (t / "raw" / "a.pdf").write_bytes(b"old")
            sg = "suggest/sg-20270101-120000-abcd.json"
            remote = {"upload/a.pdf": b"\x00\xffnew\r\n", sg: b"{}", "receipts.json": b'{"k":1}', "budgets.json": b'{"Food":[300,1]}', "upload/../../evil.pdf": b"x"}
            self.assertEqual(len(self.go(remote, t)), 2)
            self.assertEqual((t / "raw" / "a.pdf").read_bytes(), b"old")
            self.assertEqual((t / "raw" / "a_2.pdf").read_bytes(), b"\x00\xffnew\r\n")
            self.assertEqual(json.loads((t / "rd" / "receipts.json").read_text()), {"k": 1})
            self.assertEqual(json.loads((t / "rd" / "budgets.json").read_text()), {"Food": [300, 1]})
            self.assertEqual(set(remote), {"receipts.json", "budgets.json", "upload/../../evil.pdf"})   # ticks stay online; bad name untouched

    def test_failed_download_keeps_the_online_copy(self):
        with tempfile.TemporaryDirectory() as t:
            remote = {"upload/a.pdf": b"x"}
            with self.assertRaises(cs.CloudError):
                self.go(remote, Path(t), fail_get={"upload/a.pdf"})
            self.assertIn("upload/a.pdf", remote)


class TestTypedSpending(unittest.TestCase):
    CATS = {"Food": {}, "Lain-lain": {}}

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.t = Path(d.name)
        p = patch.multiple(fe, INBOX=self.t / "entries", LOG=self.t / "log.jsonl")
        p.start()
        self.addCleanup(p.stop)
        self.master, self.remote = {}, {}

    def online(self, n, rev, **o):
        o = o or {"date": "2027-01-01", "amount": 10.5, "desc": "Rice", "cat": "Food", "pay": "bank"}
        self.remote[f"entry/en-2027010112000{n}-abcdef.{1798700000000 + rev}"] = o  # ok-acct

    def pull(self):
        with contextlib.redirect_stdout(io.StringIO()):
            cs.pull_entries([{"name": k, "metadata": v} for k, v in self.remote.items()])

    def ingest(self):
        new, files, msgs = fe.apply(self.master, self.CATS)
        fe.remember(new)
        for f in files:
            f.unlink()
        return msgs

    def clear(self):
        def wrangler(*a):
            for k in json.loads(Path(a[3]).read_text()):
                del self.remote[k]
        with patch.object(cs, "kv", lambda *a: json.dumps([{"name": k} for k in self.remote]).encode()), patch.object(cs, "wrangler", wrangler):
            cs.clear_entries()

    def test_add_edit_delete(self):
        self.online(1, 1)
        self.online(2, 1)
        self.pull(); self.ingest(); self.pull(); self.ingest()   # a second run changes nothing
        self.assertEqual([r["money_out"] for r in self.master.values()], [10.5, 10.5])
        self.assertEqual(len(fe.logged()), 2)
        self.online(1, 2, date="2027-01-02", amount=4, desc="Rice", cat="Nope", pay="cash")
        self.online(2, 2, deleted=True)
        self.pull()
        self.assertIn("Nope", "".join(self.ingest()))
        (row,) = self.master.values()
        self.assertEqual((row["date"], row["money_out"], row["category"], row["bank_source"]), ("2027-01-02", 4, "Lain-lain", fe.CASH))

    def test_online_copy_goes_only_after_it_is_published(self):
        self.online(1, 1)
        self.pull()
        self.clear()
        self.assertEqual(len(self.remote), 1)
        fe.remember([o for _, o in fe.pending()])   # ledger saved, but the pages were not built yet
        self.clear()
        self.assertEqual(len(self.remote), 1)
        self.ingest()
        self.online(1, 9, deleted=True)   # changed on the phone meanwhile
        self.clear()
        self.assertEqual([k[-13:] for k in self.remote], ["1798700000009"])  # ok-acct

    def test_bank_statement_replaces_the_typed_row_but_not_cash(self):
        from ft_ledger import absorb_matching_receipt
        for pay in ("bank", "cash"):
            self.online(1 if pay == "bank" else 2, 1, date="2027-01-01", amount=10.5, desc="Rice", cat="Food", pay=pay)
        self.pull()
        self.ingest()
        bank = {"txn_id": "b", "date": "2027-01-02", "bank_source": "Savings", "description_raw": "MYDIN", "description_clean": "MYDIN",
                "category": "Lain-lain", "money_in": 0, "money_out": 10.5}
        gone = absorb_matching_receipt(self.master, bank)
        self.assertEqual((gone["bank_source"], bank["category"]), (fe.BANK, "Food"))
        self.assertIsNone(absorb_matching_receipt(self.master, dict(bank)))
        self.online(1, 2, date="2027-01-01", amount=10.5, desc="Rice 2", cat="Food", pay="bank")
        self.pull()
        self.assertIn("penyata bank", "".join(self.ingest()))   # a late edit must not bring the row back
        self.assertEqual(len(self.master), 1)


class TestPush(unittest.TestCase):
    def dash(self, t):
        (t / "dash" / "fonts").mkdir(parents=True)
        (t / "out").mkdir()
        for n in cs.FILES + ("mockup.html", "ledger.csv"):
            (t / "dash" / n).write_text("x")

    def test_only_listed_files_are_sent(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            self.dash(t)
            with patch.object(cs, "DASH", t / "dash"):
                cs.build(t / "out")
            self.assertEqual({p.name for p in (t / "out").iterdir()}, set(cs.FILES) | {"fonts"})

    def test_stops_on_an_ic_number(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            self.dash(t)
            (t / "dash" / "tax.html").write_text("no. " + "-".join(("000000", "00", "0000")))
            with patch.object(cs, "DASH", t / "dash"), self.assertRaises(cs.CloudError):
                cs.build(t / "out")

    def test_stops_when_a_page_needs_a_missing_shared_file(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            self.dash(t)
            (t / "dash" / "tax.html").write_text('<script src="assets/app.0.js"></script>')
            with patch.object(cs, "DASH", t / "dash"):
                with self.assertRaises(cs.CloudError):
                    cs.build(t / "out")
                (t / "dash" / "assets").mkdir()
                (t / "dash" / "assets" / "app.0.js").write_text("x")
                cs.build(t / "out")
            self.assertTrue((t / "out" / "assets" / "app.0.js").is_file())

    def test_nothing_is_sent_before_the_login_exists(self):
        with patch.object(cs, "configured", return_value=False), patch.object(cs, "wrangler") as w, self.assertRaises(cs.CloudError):
            cs.push()
        w.assert_not_called()


class TestUpdateOnline(unittest.TestCase):
    def go(self, audit=0, pull=None, push=None):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "raw").mkdir()
            (t / "m.csv").write_text("x")
            out = io.StringIO()

            def step(script, log):
                return types.SimpleNamespace(returncode=audit if script == "audit_data.py" else 0, stdout="RALAT x" if audit else "", stderr="")
            with patch.multiple(update, LANG="en", RAW=t / "raw", INDEX=t / "i.json", LEDGER=t / "m.csv", step=step), \
                    patch.object(cs, "configured", return_value=True), patch.object(cs, "pull", side_effect=pull, return_value=[]), \
                    patch.object(cs, "push", side_effect=push) as pushed, contextlib.redirect_stdout(out):
                rc = update.run([])
        return rc, pushed.called, out.getvalue()

    def test_sends_after_a_clean_audit_only(self):
        self.assertEqual(self.go()[:2], (0, True))
        self.assertEqual(self.go(audit=1)[:2], (1, False))

    def test_offline(self):
        self.assertEqual(self.go(pull=cs.CloudError("x"))[:2], (0, True))
        rc, _, out = self.go(push=cs.CloudError("x"))
        self.assertEqual(rc, 1)
        self.assertIn("still the old one", out)


if __name__ == "__main__":
    unittest.main()
