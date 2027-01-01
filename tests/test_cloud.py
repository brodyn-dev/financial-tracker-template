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
                contextlib.redirect_stdout(io.StringIO()):
            return cs.pull()

    def test_collects_then_clears_without_overwriting(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "raw").mkdir()
            (t / "raw" / "a.pdf").write_bytes(b"old")
            sg = "suggest/sg-20270101-120000-abcd.json"
            remote = {"upload/a.pdf": b"\x00\xffnew\r\n", sg: b"{}", "receipts.json": b'{"k":1}', "upload/../../evil.pdf": b"x"}
            self.assertEqual(len(self.go(remote, t)), 2)
            self.assertEqual((t / "raw" / "a.pdf").read_bytes(), b"old")
            self.assertEqual((t / "raw" / "a_2.pdf").read_bytes(), b"\x00\xffnew\r\n")
            self.assertEqual(json.loads((t / "rd" / "receipts.json").read_text()), {"k": 1})
            self.assertEqual(set(remote), {"receipts.json", "upload/../../evil.pdf"})   # ticks stay online; bad name untouched

    def test_failed_download_keeps_the_online_copy(self):
        with tempfile.TemporaryDirectory() as t:
            remote = {"upload/a.pdf": b"x"}
            with self.assertRaises(cs.CloudError):
                self.go(remote, Path(t), fail_get={"upload/a.pdf"})
            self.assertIn("upload/a.pdf", remote)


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
