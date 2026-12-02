import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import runner

FAKE = str(HERE / "fake_claude.sh")


def make_jobs(tmp):
    p = Path(tmp) / "jobs.json"
    p.write_text(json.dumps({"jobs": [{
        "id": "j1", "label": "J1", "prompt": "Review {video} now",
        "fields": ["video"], "model": "sonnet", "tools": "Read,Glob", "allowed_tools": "Read",
    }]}))
    return runner.load_jobs(p)["j1"]


def wait(run_id, runs, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        r = runner.get_run(run_id, runs)
        if r["status"] != "running":
            return r
        time.sleep(0.05)
    raise AssertionError("still running")


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.runs = Path(self.tmp.name) / "runs"
        self.job = make_jobs(self.tmp.name)
        for k in ("FAKE_EXIT", "FAKE_STDERR", "FAKE_SLEEP"):
            os.environ.pop(k, None)

    def test_prompt_renders_inputs(self):
        rid = runner.start_run(self.job, {"video": "a.mov"}, self.runs, claude_bin=FAKE)
        r = wait(rid, self.runs)
        self.assertIn("Review a.mov now", r["log"])
        self.assertIn("--model sonnet", r["log"])
        self.assertIn("--allowedTools Read", r["log"])
        self.assertIn("--tools Read,Glob", r["log"])
        self.assertIn("--setting-sources project,local", r["log"])
        self.assertIn("--strict-mcp-config", r["log"])
        self.assertNotIn("--bare", r["log"])

    def test_tools_required_in_job_schema(self):
        p = Path(self.tmp.name) / "bad.json"
        base = {"id": "j", "label": "J", "prompt": "x", "fields": [], "model": "sonnet", "allowed_tools": "Read"}
        p.write_text(json.dumps({"jobs": [base]}))
        with self.assertRaises(ValueError) as c:
            runner.load_jobs(p)
        self.assertIn("tools", str(c.exception))
        p.write_text(json.dumps({"jobs": [dict(base, tools="  ")]}))
        with self.assertRaises(ValueError):
            runner.load_jobs(p)

    def test_missing_field_raises(self):
        with self.assertRaises(KeyError) as c:
            runner.start_run(self.job, {}, self.runs, claude_bin=FAKE)
        self.assertIn("video", str(c.exception))

    def test_run_done_captures_log(self):
        rid = runner.start_run(self.job, {"video": "a.mov"}, self.runs, claude_bin=FAKE)
        r = wait(rid, self.runs)
        self.assertEqual(r["status"], "done")
        self.assertEqual(r["job_id"], "j1")
        self.assertTrue(r["started_at"])

    def test_nonzero_exit_is_failed_with_stderr_tail(self):
        os.environ["FAKE_EXIT"] = "3"
        os.environ["FAKE_STDERR"] = "boom happened"
        rid = runner.start_run(self.job, {"video": "a.mov"}, self.runs, claude_bin=FAKE)
        r = wait(rid, self.runs)
        self.assertEqual(r["status"], "failed")
        self.assertIn("boom happened", r["log"])

    def test_missing_binary_is_failed(self):
        rid = runner.start_run(self.job, {"video": "a.mov"}, self.runs, claude_bin="/nonexistent/claude")
        r = wait(rid, self.runs)
        self.assertEqual(r["status"], "failed")
        self.assertIn("nonexistent", r["log"])

    def test_stale_running_run_becomes_failed_on_load(self):
        self.runs.mkdir(parents=True)
        (self.runs / "stale.json").write_text(json.dumps({
            "status": "running", "pid": 2 ** 22 + 12345, "job_id": "j1",
            "started_at": "2026-01-01T00:00:00"}))
        r = runner.get_run("stale", self.runs)
        self.assertEqual(r["status"], "failed")
        self.assertIn("server restarted; run state lost", r["log"])

    def test_get_run_never_overwrites_done(self):
        os.environ["FAKE_SLEEP"] = "0.2"
        rid = runner.start_run(self.job, {"video": "a.mov"}, self.runs, claude_bin=FAKE)
        seen_done = False
        end = time.time() + 5
        while time.time() < end:
            status = runner.get_run(rid, self.runs)["status"]
            if seen_done:
                self.assertEqual(status, "done")
            if status == "done":
                seen_done = True
            if status == "failed":
                self.fail("run flipped to failed")
        self.assertTrue(seen_done)

    def test_live_run_not_marked_stale(self):
        os.environ["FAKE_SLEEP"] = "1"
        rid = runner.start_run(self.job, {"video": "a.mov"}, self.runs, claude_bin=FAKE)
        for _ in range(20):
            self.assertEqual(runner.get_run(rid, self.runs)["status"], "running")
        self.assertEqual(wait(rid, self.runs)["status"], "done")

    def test_two_runs_have_distinct_logs(self):
        a = runner.start_run(self.job, {"video": "one.mov"}, self.runs, claude_bin=FAKE)
        wait(a, self.runs)
        b = runner.start_run(self.job, {"video": "two.mov"}, self.runs, claude_bin=FAKE)
        self.assertNotEqual(a, b)
        ra, rb = runner.get_run(a, self.runs), wait(b, self.runs)
        self.assertIn("one.mov", ra["log"])
        self.assertNotIn("two.mov", ra["log"])
        self.assertIn("two.mov", rb["log"])

    def test_same_job_concurrent_run_raises_busy(self):
        os.environ["FAKE_SLEEP"] = "1"
        a = runner.start_run(self.job, {"video": "a"}, self.runs, claude_bin=FAKE)
        self.assertTrue(runner.is_job_live("j1"))
        with self.assertRaises(runner.JobBusy):
            runner.start_run(self.job, {"video": "b"}, self.runs, claude_bin=FAKE)
        wait(a, self.runs)
        end = time.time() + 5
        while runner.is_job_live("j1") and time.time() < end:
            time.sleep(0.05)
        self.assertFalse(runner.is_job_live("j1"))

    def test_latest_run_newest_per_job_or_none(self):
        self.assertIsNone(runner.latest_run("j1", self.runs))
        self.runs.mkdir(parents=True)
        for rid, job, t in (("r1", "j1", "2026-01-01T00:00:01"), ("r2", "j1", "2026-01-01T00:00:09"), ("r3", "other", "2026-01-01T00:00:20")):
            (self.runs / f"{rid}.json").write_text(json.dumps({"status": "done", "pid": 1, "job_id": job, "started_at": t}))
            (self.runs / f"{rid}.log").write_text(f"log {rid}")
        r = runner.latest_run("j1", self.runs)
        self.assertEqual((r["run_id"], r["status"], r["log"]), ("r2", "done", "log r2"))
        self.assertEqual(r["started_at"], "2026-01-01T00:00:09")


if __name__ == "__main__":
    unittest.main()
