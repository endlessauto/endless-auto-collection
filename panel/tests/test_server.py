import http.client
import json
import datetime
import os
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import runner
import server

FAKE = str(HERE / "fake_claude.sh")
JOBS = {"jobs": [{
    "id": "j1", "label": "J1", "prompt": "Review {video} {links}",
    "fields": [{"name": "video", "label": "Video", "required": True},
               {"name": "links", "label": "Links", "required": False}],
    "model": "sonnet", "tools": "Read", "allowed_tools": "Read",
}]}


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.repo = t / "repo"
        (self.repo / "docs/marketing/publish").mkdir(parents=True)
        (self.repo / "docs/marketing/publish/a.md").write_text("# hello")
        (self.repo / "docs/marketing/shorts").mkdir(parents=True)
        (self.repo / "docs/marketing/shorts/s.md").write_text("# short")
        (self.repo / "secret.txt").write_text("nope")
        self.jobs_path = t / "jobs.json"
        self.jobs_path.write_text(json.dumps(JOBS))
        self.httpd = server.make_server(
            port=0, jobs_path=self.jobs_path, runs_dir=t / "runs",
            repo_root=self.repo, claude_bin=FAKE,
        )
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self):
        self.drain()
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def req(self, method, path, body=None, headers=None, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Content-Type": "application/json"}
        h.update(headers or {})
        if raw is not None:
            data = raw
        else:
            data = json.dumps(body) if body is not None else None
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data

    def drain(self):
        end = time.time() + 10
        while runner.is_job_live("j1") and time.time() < end:
            time.sleep(0.05)

    def test_jobs_endpoint_lists_configured_jobs(self):
        status, data = self.req("GET", "/api/jobs")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(data), JOBS["jobs"])

    def test_run_returns_run_id_and_completes(self):
        status, data = self.req("POST", "/api/jobs/j1/run", {"video": "abc"})
        self.assertEqual(status, 200)
        run_id = json.loads(data)["run_id"]
        end = time.time() + 10
        while time.time() < end:
            status, data = self.req("GET", f"/api/runs/{run_id}")
            r = json.loads(data)
            if r["status"] != "running":
                break
            time.sleep(0.05)
        self.assertEqual(r["status"], "done")
        self.assertIn("Review abc", r["log"])

    def test_unknown_job_404(self):
        status, _ = self.req("POST", "/api/jobs/nope/run", {})
        self.assertEqual(status, 404)

    def test_unknown_run_404(self):
        status, _ = self.req("GET", "/api/runs/nope")
        self.assertEqual(status, 404)

    def test_file_rejects_dotdot(self):
        status, _ = self.req("GET", "/api/file?path=docs/marketing/publish/../../../secret.txt")
        self.assertEqual(status, 403)

    def test_file_rejects_absolute_path(self):
        status, _ = self.req("GET", f"/api/file?path={self.repo / 'secret.txt'}")
        self.assertEqual(status, 403)

    def test_file_rejects_symlink_escape(self):
        os.symlink(self.repo / "secret.txt", self.repo / "docs/marketing/publish/link.md")
        status, _ = self.req("GET", "/api/file?path=docs/marketing/publish/link.md")
        self.assertEqual(status, 403)

    def test_file_serves_publish_markdown(self):
        status, data = self.req("GET", "/api/file?path=docs/marketing/publish/a.md")
        self.assertEqual(status, 200)
        self.assertEqual(data, b"# hello")

    def test_file_serves_shorts_markdown(self):
        status, data = self.req("GET", "/api/file?path=docs/marketing/shorts/s.md")
        self.assertEqual(status, 200)
        self.assertEqual(data, b"# short")

    def test_file_missing_404(self):
        status, _ = self.req("GET", "/api/file?path=docs/marketing/publish/zzz.md")
        self.assertEqual(status, 404)

    def test_index_served_with_html_content_type(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", "/")
        r = c.getresponse()
        body = r.read()
        c.close()
        self.assertEqual(r.status, 200)
        self.assertEqual(r.getheader("Content-Type"), "text/html; charset=utf-8")
        for card in (b"card-prepare-youtube", b"card-shorts-scriptor", b"card-audit"):
            self.assertIn(card, body)

    def test_prepare_youtube_takes_a_free_form_brief(self):
        job = next(j for j in json.loads((Path(server.__file__).parent / "jobs.json").read_text())["jobs"] if j["id"] == "prepare-youtube")
        about = next(f for f in job["fields"] if f["name"] == "about")
        self.assertEqual((about["type"], about["required"]), ("textarea", True))
        self.assertIn("{about}", job["prompt"])
        self.assertNotIn("{video}", job["prompt"])

    def test_real_job_prompts_name_output_line(self):
        jobs = json.loads((HERE.parent / "jobs.json").read_text())["jobs"]
        self.assertEqual(len(jobs), 3)
        for job in jobs:
            self.assertIn("OUTPUT:", job["prompt"])
            job["prompt"].format_map({f["name"]: "x" for f in job["fields"]})

    def test_index_404_when_absent(self):
        with unittest.mock.patch.object(server, "PANEL_DIR", Path(self.tmp.name)):
            status, _ = self.req("GET", "/")
        self.assertEqual(status, 404)

    def test_foreign_host_header_rejected(self):
        h = {"Host": "evil.example:%d" % self.port}
        self.assertEqual(self.req("GET", "/api/jobs", headers=h)[0], 403)
        self.assertEqual(self.req("POST", "/api/jobs/j1/run", {"video": "x"}, headers=h)[0], 403)
        self.assertEqual(self.req("GET", "/api/jobs", headers={"Host": "127.0.0.1:1"})[0], 403)

    def test_post_without_json_content_type_rejected(self):
        status, _ = self.req("POST", "/api/jobs/j1/run", raw='{"video": "x"}',
                             headers={"Content-Type": "text/plain"})
        self.assertEqual(status, 415)

    def test_foreign_origin_rejected(self):
        for origin in ("http://evil.example", "http://127.0.0.1:1", "null"):
            status, _ = self.req("POST", "/api/jobs/j1/run", {"video": "x"}, headers={"Origin": origin})
            self.assertEqual(status, 403, origin)
        status, _ = self.req("GET", "/api/jobs", headers={"Origin": "http://evil.example"})
        self.assertEqual(status, 403)

    def test_localhost_host_header_accepted(self):
        h = {"Host": "localhost:%d" % self.port}
        self.assertEqual(self.req("GET", "/api/jobs", headers=h)[0], 200)
        h["Origin"] = "http://localhost:%d" % self.port
        self.assertEqual(self.req("POST", "/api/jobs/j1/run", {"video": "x"}, headers=h)[0], 200)

    def test_server_binds_loopback_only(self):
        self.assertEqual(self.httpd.server_address[0], "127.0.0.1")

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
JPG = b"\xff\xd8\xff\xe0" + b"0" * 32
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"0" * 32


def multipart(parts):
    b = "XBOUNDARYX"
    body = b""
    for name, ctype, data in parts:
        body += (f'--{b}\r\nContent-Disposition: form-data; name="files"; filename="{name}"\r\n'
                 f"Content-Type: {ctype}\r\n\r\n").encode() + data + b"\r\n"
    body += f"--{b}--\r\n".encode()
    return body, {"Content-Type": f"multipart/form-data; boundary={b}", "X-Panel-Upload": "1"}


class AuditTest(ServerTest):
    def upload(self, parts, headers=None, path="/api/upload"):
        body, h = multipart(parts)
        h.update(headers or {})
        return self.req("POST", path, raw=body, headers=h)

    def write_proposals(self, items, name="2026-11-01-proposals.json"):
        d = self.repo / "docs/marketing/audits"
        d.mkdir(parents=True, exist_ok=True)
        (d / name).write_text(json.dumps(items))
        return d / name

    def prop(self, **kw):
        p = {"id": "fix-one", "file": "docs/marketing/note.md", "summary": "s", "evidence": "e", "new_text": "NEW"}
        p.update(kw)
        return p

    def test_upload_saves_files(self):
        status, data = self.upload([("a.png", "image/png", PNG), ("b.jpg", "image/jpeg", JPG), ("c.webp", "image/webp", WEBP)])
        self.assertEqual(status, 200)
        r = json.loads(data)
        self.assertRegex(r["dir"], r"^panel/inbox/" + datetime.date.today().isoformat() + r"/\d{6}-adhoc(-\d+)?$")
        self.assertEqual(r["files"], ["a.png", "b.jpg", "c.webp"])
        self.assertEqual((self.repo / r["dir"] / "a.png").read_bytes(), PNG)

    def test_two_same_day_uploads_land_in_different_dirs(self):
        a = json.loads(self.upload([("a.png", "image/png", PNG)])[1])
        b = json.loads(self.upload([("a.png", "image/png", PNG)])[1])
        self.assertNotEqual(a["dir"], b["dir"])
        self.assertEqual(a["files"], ["a.png"])
        self.assertEqual(b["files"], ["a.png"])
        self.assertEqual([p.name for p in (self.repo / a["dir"]).iterdir()], ["a.png"])
        self.assertEqual(server.validate_audit_dir(self.repo, a["dir"]), a["dir"])
        self.assertEqual(server.validate_audit_dir(self.repo, a["dir"].rsplit("/", 1)[0]), a["dir"].rsplit("/", 1)[0])

    def test_upload_rejects_non_image(self):
        self.assertEqual(self.upload([("a.txt", "text/plain", b"hello")])[0], 400)
        self.assertEqual(self.upload([("a.png", "image/png", b"not really a png")])[0], 400)
        self.assertEqual(self.upload([("a.png", "image/jpeg", PNG)])[0], 400)

    def test_upload_accepts_csv(self):
        csv = b"Date,Views\n2026-11-01,120\n"
        status, data = self.upload([("Table data.csv", "text/csv", csv), ("chart.csv", "application/vnd.ms-excel", b"\xef\xbb\xbfa,b\n1,2\n")])
        self.assertEqual(status, 200)
        r = json.loads(data)
        self.assertEqual(r["files"], ["Tabledata.csv", "chart.csv"])
        self.assertEqual((self.repo / r["dir"] / "Tabledata.csv").read_bytes(), csv)

    def test_upload_rejects_bad_csv(self):
        self.assertEqual(self.upload([("a.csv", "text/csv", b"a,b\x00\n1,2\n")])[0], 400)
        self.assertEqual(self.upload([("a.csv", "text/csv", b"\xff\xfe\x00bad")])[0], 400)
        self.assertEqual(self.upload([("a.csv", "text/csv", b"")])[0], 400)
        self.assertEqual(self.upload([("a.txt", "text/csv", b"a,b\n")])[0], 400)
        self.assertEqual(self.upload([("a.csv", "image/png", b"a,b\n")])[0], 400)
        self.assertEqual(self.upload([("a.png", "text/csv", PNG)])[0], 400)

    def test_upload_rejects_empty_file(self):
        self.assertEqual(self.upload([("a.png", "image/png", b"")])[0], 400)

    def test_upload_dedupes_filename(self):
        status, data = self.upload([("a.png", "image/png", PNG), ("a.png", "image/png", PNG + b"1"), ("../../x/a.png", "image/png", PNG)])
        self.assertEqual(json.loads(data)["files"], ["a.png", "a-2.png", "a-3.png"])
        d = self.repo / json.loads(data)["dir"]
        self.assertEqual((d / "a.png").read_bytes(), PNG)
        self.assertFalse((self.repo / "x").exists())

    def test_upload_rejects_oversize(self):
        status, _ = self.upload([("a.png", "image/png", PNG + b"0" * (10 * 1024 * 1024))])
        self.assertEqual(status, 413)

    def test_upload_rejects_bad_content_length(self):
        status, _ = self.upload([("a.png", "image/png", PNG)], headers={"Content-Length": "-5"})
        self.assertEqual(status, 400)
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.putrequest("POST", "/api/upload")
        c.putheader("Content-Type", "multipart/form-data; boundary=x")
        c.putheader("X-Panel-Upload", "1")
        c.putheader("Content-Length", str(61 * 1024 * 1024))
        c.endheaders()
        self.assertEqual(c.getresponse().status, 413)
        c.close()

    def test_upload_without_custom_header_rejected(self):
        body, h = multipart([("a.png", "image/png", PNG)])
        del h["X-Panel-Upload"]
        self.assertEqual(self.req("POST", "/api/upload", raw=body, headers=h)[0], 403)

    def test_multipart_rejected_on_other_routes(self):
        body, h = multipart([("a.png", "image/png", PNG)])
        self.assertEqual(self.req("POST", "/api/jobs/j1/run", raw=body, headers=h)[0], 415)
        self.assertEqual(self.req("POST", "/api/proposals/2026-11-01_fix-one/apply", raw=body, headers=h)[0], 415)

    def test_upload_foreign_origin_rejected(self):
        self.assertEqual(self.upload([("a.png", "image/png", PNG)], headers={"Origin": "http://evil.example"})[0], 403)

    def test_apply_writes_file_and_marks_applied(self):
        pf = self.write_proposals([self.prop()])
        status, _ = self.req("POST", "/api/proposals/2026-11-01_fix-one/apply", {})
        self.assertEqual(status, 200)
        self.assertEqual((self.repo / "docs/marketing/note.md").read_text(), "NEW")
        self.assertEqual(json.loads(pf.read_text())[0]["status"], "applied")
        self.assertEqual(self.req("POST", "/api/proposals/2026-11-01_fix-one/apply", {})[0], 409)
        self.assertEqual(self.req("POST", "/api/proposals/2026-11-01_fix-one/skip", {})[0], 409)
        listed = json.loads(self.req("GET", "/api/proposals")[1])
        self.assertEqual(listed["proposals"][0]["status"], "applied")
        self.assertEqual(listed["proposals"][0]["id"], "2026-11-01_fix-one")
        self.assertEqual(listed["errors"], [])

    def test_apply_rejects_path_outside_allowed_roots(self):
        bad = ["secret.txt", "../outside.md", "/etc/passwd", "docs/marketing/../../x.md",
               "docs/other/x.md", "docs/marketing/n\u0000.md", ".claude/settings.json"]
        for i, f in enumerate(bad):
            self.write_proposals([self.prop(id=f"bad-{i}", file=f)])
            self.assertEqual(self.req("POST", f"/api/proposals/2026-11-01_bad-{i}/apply", {})[0], 403, f)
        self.assertEqual((self.repo / "secret.txt").read_text(), "nope")
        self.assertFalse((self.repo.parent / "outside.md").exists())

    def test_apply_rejects_symlink_escape(self):
        (self.repo / "docs/marketing/link.md").symlink_to(self.repo / "secret.txt")
        self.write_proposals([self.prop(file="docs/marketing/link.md")])
        self.assertEqual(self.req("POST", "/api/proposals/2026-11-01_fix-one/apply", {})[0], 403)
        self.assertEqual((self.repo / "secret.txt").read_text(), "nope")

    def test_apply_rejects_unsafe_ids(self):
        self.assertEqual(self.req("POST", "/api/proposals/..%2Fx/apply", {})[0], 404)
        self.assertEqual(self.req("POST", "/api/proposals/AB/apply", {})[0], 404)
        self.assertEqual(self.req("POST", "/api/proposals/2026-11-01_nope-id/apply", {})[0], 404)

    def test_same_id_in_two_audit_files_both_applicable(self):
        self.write_proposals([self.prop(new_text="OLD")], "2026-11-01-proposals.json")
        self.write_proposals([self.prop(file="docs/marketing/n2.md", new_text="NEWER")], "2026-11-08-proposals.json")
        ids = [p["id"] for p in json.loads(self.req("GET", "/api/proposals")[1])["proposals"]]
        self.assertEqual(ids, ["2026-11-01_fix-one", "2026-11-08_fix-one"])
        self.assertEqual(self.req("POST", "/api/proposals/2026-11-01_fix-one/apply", {})[0], 200)
        self.assertEqual(self.req("POST", "/api/proposals/2026-11-08_fix-one/apply", {})[0], 200)
        self.assertEqual((self.repo / "docs/marketing/note.md").read_text(), "OLD")
        self.assertEqual((self.repo / "docs/marketing/n2.md").read_text(), "NEWER")

    def test_duplicate_id_within_file_reported_as_error(self):
        self.write_proposals([self.prop(), self.prop(new_text="X"), self.prop(id="other-one")])
        r = json.loads(self.req("GET", "/api/proposals")[1])
        self.assertEqual([p["id"] for p in r["proposals"]], ["2026-11-01_other-one"])
        self.assertEqual(len(r["errors"]), 1)
        self.assertIn("duplicate id: fix-one", r["errors"][0]["error"])
        self.assertEqual(self.req("POST", "/api/proposals/2026-11-01_fix-one/apply", {})[0], 404)

    def test_malformed_proposals_json_reported_in_errors(self):
        d = self.repo / "docs/marketing/audits"
        d.mkdir(parents=True)
        (d / "2026-11-01-proposals.json").write_text("{not json")
        (d / "2026-11-02-proposals.json").write_text('{"a": 1}')
        r = json.loads(self.req("GET", "/api/proposals")[1])
        self.assertEqual(r["proposals"], [])
        self.assertEqual(sorted(e["file"] for e in r["errors"]),
                         ["2026-11-01-proposals.json", "2026-11-02-proposals.json"])

    def test_entry_missing_keys_reported_in_errors(self):
        bad = self.prop(id="no-text")
        del bad["new_text"]
        self.write_proposals([bad, self.prop(), "junk"])
        r = json.loads(self.req("GET", "/api/proposals")[1])
        self.assertEqual([p["id"] for p in r["proposals"]], ["2026-11-01_fix-one"])
        self.assertEqual(len(r["errors"]), 2)
        self.assertIn("missing: new_text", r["errors"][0]["error"])

    def test_skip_does_not_touch_file(self):
        pf = self.write_proposals([self.prop()])
        self.assertEqual(self.req("POST", "/api/proposals/2026-11-01_fix-one/skip", {})[0], 200)
        self.assertFalse((self.repo / "docs/marketing/note.md").exists())
        self.assertEqual(json.loads(pf.read_text())[0]["status"], "skipped")
        self.assertEqual(self.req("POST", "/api/proposals/2026-11-01_fix-one/apply", {})[0], 409)

    def test_last_audit_days_ago(self):
        self.assertEqual(json.loads(self.req("GET", "/api/last-audit")[1]), {"date": None, "days_ago": None})
        d = self.repo / "docs/marketing/audits"
        d.mkdir(parents=True)
        old = datetime.date.today() - datetime.timedelta(days=9)
        newer = datetime.date.today() - datetime.timedelta(days=3)
        (d / f"{old}-audit.md").write_text("x")
        (d / f"{newer}-audit.md").write_text("x")
        r = json.loads(self.req("GET", "/api/last-audit")[1])
        self.assertEqual(r, {"date": newer.isoformat(), "days_ago": 3})

    def test_audit_run_dir_must_be_under_inbox(self):
        jobs = json.loads(self.jobs_path.read_text())
        jobs["jobs"].append(server.load_jobs(server.JOBS_PATH)["studio-audit"].__dict__ | {"allowed_tools": "Read"})
        self.jobs_path.write_text(json.dumps(jobs))
        for d in ("docs", "../..", "/etc", "panel/inbox", "panel/inbox/missing", "panel/inbox/../../docs"):
            self.assertEqual(self.req("POST", "/api/jobs/studio-audit/run", {"dir": d})[0], 400, d)
        (self.repo / "panel/inbox/2026-11-16").mkdir(parents=True)
        self.assertEqual(self.req("POST", "/api/jobs/studio-audit/run", {"dir": "panel/inbox/2026-11-16"})[0], 200)

    def test_timed_audit_names_parsed_by_last_audit_and_proposals(self):
        d = self.repo / "docs/marketing/audits"
        d.mkdir(parents=True)
        today = datetime.date.today().isoformat()
        (d / f"{today}-143012-audit.md").write_text("x")
        self.assertEqual(json.loads(self.req("GET", "/api/last-audit")[1]), {"date": today, "days_ago": 0})
        self.write_proposals([self.prop()], name=f"{today}-143012-proposals.json")
        d2 = json.loads(self.req("GET", "/api/proposals")[1])
        self.assertEqual(d2["errors"], [])
        self.assertEqual([p["id"] for p in d2["proposals"]], [f"{today}-143012_fix-one"])
        status, _ = self.req("POST", f"/api/proposals/{today}-143012_fix-one/apply", {})
        self.assertEqual(status, 200)
        self.assertEqual((self.repo / "docs/marketing/note.md").read_text(), "NEW")

    def test_latest_run_endpoint(self):
        self.assertEqual(json.loads(self.req("GET", "/api/jobs/j1/latest")[1]), {"run": None})
        self.assertEqual(self.req("GET", "/api/jobs/nope/latest")[0], 404)
        rid = json.loads(self.req("POST", "/api/jobs/j1/run", {"video": "abc"})[1])["run_id"]
        end = time.time() + 10
        while time.time() < end:
            r = json.loads(self.req("GET", "/api/jobs/j1/latest")[1])["run"]
            if r["status"] != "running":
                break
            time.sleep(0.05)
        self.assertEqual((r["run_id"], r["status"]), (rid, "done"))
        self.assertIn("abc", r["log"])
        self.assertTrue(r["started_at"])

    def test_concurrent_same_job_run_is_409(self):
        os.environ["FAKE_SLEEP"] = "1"
        self.addCleanup(os.environ.pop, "FAKE_SLEEP", None)
        self.assertEqual(self.req("POST", "/api/jobs/j1/run", {"video": "a"})[0], 200)
        status, data = self.req("POST", "/api/jobs/j1/run", {"video": "b"})
        self.assertEqual(status, 409)
        self.assertIn("already running", json.loads(data)["error"])

    def test_resolve_allowed_null_byte(self):
        self.assertIsNone(server.resolve_allowed(self.repo, "docs/marketing/publish/a\x00.md"))


class StudioAuditJobTest(unittest.TestCase):
    def test_job_configured(self):
        job = server.load_jobs(server.JOBS_PATH)["studio-audit"]
        self.assertEqual(job.model, "opus")
        self.assertNotIn("Bash", job.allowed_tools)
        self.assertNotIn("Bash", job.tools)
        self.assertEqual(job.allowed_tools, "Read,Glob,Edit(docs/marketing/audits/**)")
        self.assertIn("<date>-<HHMMSS>-proposals.json", job.prompt)
        self.assertIn("Suggested inbox additions", job.prompt)
        self.assertIn("Do not edit any file outside docs/marketing/audits/", job.prompt)
        self.assertIn("{dir}", job.prompt)
        self.assertIn("performance.md", job.prompt)
        self.assertIn("TBD", job.prompt)


class PrepareYoutubeJobTest(unittest.TestCase):
    def test_job_configured(self):
        job = server.load_jobs(server.JOBS_PATH)["prepare-youtube"]
        self.assertEqual(job.model, "opus")
        self.assertIn(".claude/skills/eac-marketer/publish.md", job.prompt)
        self.assertIn("docs/marketing/publish/", job.prompt)
        self.assertIn("TBD", job.prompt)
        for f in job.fields:
            self.assertIn("{%s}" % f["name"], job.prompt)


class ResolverTest(unittest.TestCase):
    def test_which_wins(self):
        with unittest.mock.patch("shutil.which", return_value="/x/claude"):
            self.assertEqual(server.resolve_claude(Path("/nonexistent")), "/x/claude")

    def test_falls_back_to_newest_nvm(self):
        with tempfile.TemporaryDirectory() as home:
            for v in ("v18.0.0", "v20.1.0", "v9.9.9"):
                b = Path(home) / ".nvm/versions/node" / v / "bin"
                b.mkdir(parents=True)
                (b / "claude").write_text("")
            with unittest.mock.patch("shutil.which", return_value=None):
                self.assertTrue(server.resolve_claude(Path(home)).endswith("v20.1.0/bin/claude"))

    def test_none_when_missing(self):
        with tempfile.TemporaryDirectory() as home, unittest.mock.patch("shutil.which", return_value=None):
            self.assertIsNone(server.resolve_claude(Path(home)))


class MainTest(unittest.TestCase):
    def test_busy_port_opens_browser_and_exits_zero(self):
        import socket
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        port = sock.getsockname()[1]
        self.addCleanup(sock.close)
        with unittest.mock.patch.object(server, "PORT", port), \
                unittest.mock.patch("webbrowser.open") as opened, \
                unittest.mock.patch("builtins.print") as printed:
            with self.assertRaises(SystemExit) as c:
                server.main()
        self.assertEqual(c.exception.code, 0)
        opened.assert_called_once_with(f"http://127.0.0.1:{port}/")
        printed.assert_any_call(f"Panel already running at http://127.0.0.1:{port}")


if __name__ == "__main__":
    unittest.main()
