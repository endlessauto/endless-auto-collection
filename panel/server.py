import errno
import json
import os
import re
import shutil
import sys
import threading
import uuid
from datetime import date, datetime
from email import message_from_bytes
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))

from runner import REPO_ROOT, JobBusy, get_run, latest_run, load_jobs, start_run

PANEL_DIR = Path(__file__).resolve().parent
JOBS_PATH = PANEL_DIR / "jobs.json"
RUNS_DIR = PANEL_DIR / "runs"
PORT = 8765

ALLOWED_ROOTS = [
    "docs/marketing/publish",
    "docs/marketing/trend-briefs",
    "docs/marketing/audits",
    "docs/marketing/shorts",
]

WRITE_ROOTS = [".claude/skills/eac-marketer", "docs/marketing"]
INBOX = "panel/inbox"
UPLOAD_HEADER = "X-Panel-Upload"
MAX_FILE = 10 * 1024 * 1024
MAX_REQUEST = 60 * 1024 * 1024
PROPOSAL_ID = re.compile(r"^[a-z0-9-]{3,60}$")
NAMESPACED_ID = re.compile(r"^[a-z0-9-]{1,40}_[a-z0-9-]{3,60}$")
FILE_PREFIX = re.compile(r"^[a-z0-9-]{1,40}$")
REQUIRED_KEYS = ("id", "file", "summary", "evidence", "new_text")
IMAGE_TYPES = {"image/png": "png", "image/jpeg": "jpeg", "image/webp": "webp"}
_proposals_lock = threading.Lock()


def resolve_within(repo_root, rel, roots):
    if not isinstance(rel, str) or not rel or "\0" in rel or rel.startswith("/") or ".." in Path(rel).parts:
        return None
    root = Path(repo_root).resolve()
    target = (root / rel).resolve()
    for allowed in roots:
        if target.is_relative_to((root / allowed).resolve()):
            return target
    return None


def resolve_allowed(repo_root, rel):
    return resolve_within(repo_root, rel, ALLOWED_ROOTS)


def sniff_image(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


CSV_TYPES = {"text/csv", "application/csv", "application/vnd.ms-excel"}


def is_csv(name, ctype, data):
    if ctype not in CSV_TYPES or not (name or "").lower().endswith(".csv") or b"\x00" in data:
        return False
    try:
        data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return False
    return True


def safe_name(name):
    base = re.sub(r"[^A-Za-z0-9._-]", "", os.path.basename((name or "").replace("\\", "/"))).lstrip(".")
    return base or "image"


def unique_path(directory, name):
    stem, dot, ext = name.rpartition(".")
    if not dot:
        stem, ext = name, ""
    candidate = directory / name
    n = 1
    while True:
        try:
            fd = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
            os.close(fd)
            return candidate
        except FileExistsError:
            n += 1
            candidate = directory / (f"{stem}-{n}.{ext}" if ext else f"{stem}-{n}")


def parse_multipart(ctype_header, body):
    msg = message_from_bytes(b"Content-Type: " + ctype_header.encode("latin-1", "replace") + b"\r\n\r\n" + body)
    if not msg.is_multipart():
        return None
    out = []
    for part in msg.get_payload():
        if part.get_param("name", header="content-disposition") == "files":
            out.append((part.get_filename(), part.get_content_type(), part.get_payload(decode=True) or b""))
    return out


def atomic_write(path, text):
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def proposal_files(repo_root):
    return sorted((Path(repo_root) / "docs/marketing/audits").glob("*-proposals.json"))


def load_proposals(repo_root):
    entries, errors = [], []
    for f in proposal_files(repo_root):
        prefix = f.name[:-len("-proposals.json")]
        if not FILE_PREFIX.match(prefix):
            errors.append({"file": f.name, "error": "unsupported file name"})
            continue
        try:
            items = json.loads(f.read_text())
        except ValueError as e:
            errors.append({"file": f.name, "error": f"unreadable JSON: {e}"})
            continue
        if not isinstance(items, list):
            errors.append({"file": f.name, "error": "proposals must be a JSON list"})
            continue
        counts, reported = {}, set()
        for item in items:
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                counts[item["id"]] = counts.get(item["id"], 0) + 1
        for n, item in enumerate(items):
            if not isinstance(item, dict):
                errors.append({"file": f.name, "error": f"entry {n} is not an object"})
                continue
            missing = [k for k in REQUIRED_KEYS if not isinstance(item.get(k), str) or not item.get(k)]
            if missing:
                errors.append({"file": f.name, "error": f"entry {n} missing: " + ", ".join(missing)})
                continue
            if not PROPOSAL_ID.match(item["id"]):
                errors.append({"file": f.name, "error": f"entry {n} has invalid id"})
                continue
            if counts[item["id"]] > 1:
                if item["id"] not in reported:
                    reported.add(item["id"])
                    errors.append({"file": f.name, "error": f"duplicate id: {item['id']}"})
                continue
            entries.append((f, items, item, f"{prefix}_{item['id']}"))
    return entries, errors


def find_proposal(repo_root, nsid):
    for f, items, item, key in load_proposals(repo_root)[0]:
        if key == nsid:
            return f, items, item
    return None


def validate_audit_dir(repo_root, rel):
    inbox = (Path(repo_root).resolve() / INBOX).resolve()
    target = resolve_within(repo_root, rel, [INBOX])
    if target is None or target == inbox or not target.is_dir():
        return None
    return target.relative_to(Path(repo_root).resolve()).as_posix()


def make_server(port=PORT, jobs_path=JOBS_PATH, runs_dir=RUNS_DIR, repo_root=REPO_ROOT, claude_bin="claude"):
    runs_dir = Path(runs_dir)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, body, ctype="application/json"):
            if not isinstance(body, bytes):
                body = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def guard(self, is_post=False, upload=False):
            port = self.server.server_address[1]
            ok = {f"127.0.0.1:{port}", f"localhost:{port}"}
            if self.headers.get("Host") not in ok:
                self.send(403, {"error": "bad host"})
                return False
            origin = self.headers.get("Origin")
            if origin is not None and urlparse(origin).netloc not in ok:
                self.send(403, {"error": "bad origin"})
                return False
            if is_post:
                ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
                if upload and ctype == "multipart/form-data":
                    if self.headers.get(UPLOAD_HEADER) != "1":
                        self.send(403, {"error": "missing upload header"})
                        return False
                elif ctype != "application/json":
                    self.send(415, {"error": "Content-Type must be application/json"})
                    return False
            return True

        def do_GET(self):
            if not self.guard():
                return
            url = urlparse(self.path)
            path = url.path
            if path == "/":
                index = PANEL_DIR / "index.html"
                if index.exists():
                    return self.send(200, index.read_bytes(), "text/html; charset=utf-8")
                return self.send(404, b"index.html not built yet", "text/plain")
            if path == "/api/jobs":
                return self.send(200, json.loads(Path(jobs_path).read_text())["jobs"])
            parts = path.strip("/").split("/")
            if len(parts) == 4 and parts[:2] == ["api", "jobs"] and parts[3] == "latest":
                job_id = unquote(parts[2])
                if job_id not in load_jobs(jobs_path):
                    return self.send(404, {"error": "unknown job"})
                return self.send(200, {"run": latest_run(job_id, runs_dir)})
            if path.startswith("/api/runs/"):
                run_id = unquote(path[len("/api/runs/"):])
                if not run_id or "/" in run_id or ".." in run_id:
                    return self.send(404, {"error": "unknown run"})
                try:
                    return self.send(200, get_run(run_id, runs_dir))
                except FileNotFoundError:
                    return self.send(404, {"error": "unknown run"})
            if path == "/api/proposals":
                entries, errors = load_proposals(repo_root)
                return self.send(200, {
                    "proposals": [{**i, "id": key, "status": i.get("status", "pending"), "source": f.name}
                                  for f, _, i, key in entries],
                    "errors": errors,
                })
            if path == "/api/last-audit":
                best = None
                for f in (Path(repo_root) / "docs/marketing/audits").glob("*-audit.md"):
                    try:
                        d = datetime.strptime(f.name[:10], "%Y-%m-%d").date()
                    except ValueError:
                        continue
                    best = max(best, d) if best else d
                if best is None:
                    return self.send(200, {"date": None, "days_ago": None})
                return self.send(200, {"date": best.isoformat(), "days_ago": (date.today() - best).days})
            if path == "/api/file":
                rel = parse_qs(url.query).get("path", [""])[0]
                target = resolve_allowed(repo_root, rel)
                if target is None:
                    return self.send(403, {"error": "path not allowed"})
                if not target.is_file():
                    return self.send(404, {"error": "not found"})
                return self.send(200, target.read_bytes(), "text/markdown; charset=utf-8")
            self.send(404, {"error": "not found"})

        def handle_upload(self, query):
            tag = parse_qs(query).get("tag", ["adhoc"])[0]
            if tag not in ("weekly", "adhoc"):
                return self.send(400, {"error": "tag must be weekly or adhoc"})
            raw = self.headers.get("Content-Length")
            if raw is None or not raw.isdigit():
                self.close_connection = True
                return self.send(400, {"error": "Content-Length required"})
            length = int(raw)
            if length > MAX_REQUEST:
                self.close_connection = True
                return self.send(413, {"error": "request too large"})
            body = self.rfile.read(length)
            files = parse_multipart(self.headers.get("Content-Type"), body)
            if not files:
                return self.send(400, {"error": "no files"})
            checked = []
            for name, ctype, data in files:
                if not data:
                    return self.send(400, {"error": "empty file"})
                if len(data) > MAX_FILE:
                    return self.send(413, {"error": "file larger than 10 MB"})
                kind = IMAGE_TYPES.get(ctype)
                if not is_csv(name, ctype, data) and (kind is None or sniff_image(data) != kind):
                    return self.send(400, {"error": "only PNG, JPEG, WebP images and UTF-8 CSV files are accepted"})
                checked.append((safe_name(name), data))
            now = datetime.now()
            base = f"{INBOX}/{now.date().isoformat()}/{now.strftime('%H%M%S')}-{tag}"
            rel, n = base, 1
            while True:
                directory = Path(repo_root) / rel
                try:
                    directory.mkdir(parents=True)
                    break
                except FileExistsError:
                    n += 1
                    rel = f"{base}-{n}"
            saved = []
            for name, data in checked:
                dest = unique_path(directory, name)
                dest.write_bytes(data)
                saved.append(dest.name)
            self.send(200, {"dir": rel, "files": saved, "tag": tag})

        def handle_proposal(self, pid, action):
            if not NAMESPACED_ID.match(pid):
                return self.send(404, {"error": "unknown proposal"})
            with _proposals_lock:
                found = find_proposal(repo_root, pid)
                if found is None:
                    return self.send(404, {"error": "unknown proposal"})
                f, items, item = found
                if item.get("status", "pending") != "pending":
                    return self.send(409, {"error": "proposal already " + str(item.get("status"))})
                if action == "apply":
                    target = resolve_within(repo_root, item.get("file"), WRITE_ROOTS)
                    new_text = item.get("new_text")
                    if target is None or target.is_dir() or not isinstance(new_text, str):
                        return self.send(403, {"error": "path not allowed"})
                    target.parent.mkdir(parents=True, exist_ok=True)
                    atomic_write(target, new_text)
                    item["status"] = "applied"
                else:
                    item["status"] = "skipped"
                atomic_write(f, json.dumps(items, indent=2))
            self.send(200, {"id": pid, "status": item["status"]})

        def do_POST(self):
            path = urlparse(self.path).path
            parts = path.strip("/").split("/")
            if not self.guard(is_post=True, upload=path == "/api/upload"):
                return
            if path == "/api/upload":
                return self.handle_upload(urlparse(self.path).query)
            if len(parts) == 4 and parts[:2] == ["api", "proposals"] and parts[3] in ("apply", "skip"):
                return self.handle_proposal(unquote(parts[2]), parts[3])
            if len(parts) == 4 and parts[:2] == ["api", "jobs"] and parts[3] == "run":
                job = load_jobs(jobs_path).get(unquote(parts[2]))
                if job is None:
                    return self.send(404, {"error": "unknown job"})
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                    body = json.loads(self.rfile.read(length) or b"{}")
                    if not isinstance(body, dict):
                        raise ValueError
                except ValueError:
                    return self.send(400, {"error": "invalid JSON body"})
                inputs = {f["name"]: str(body.get(f["name"]) or "").strip() for f in job.fields}
                missing = [f["name"] for f in job.fields if f.get("required") and not inputs[f["name"]]]
                if missing:
                    return self.send(400, {"error": "missing: " + ", ".join(missing)})
                if "dir" in inputs and job.id == "studio-audit":
                    inputs["dir"] = validate_audit_dir(repo_root, inputs["dir"])
                    if inputs["dir"] is None:
                        return self.send(400, {"error": "dir must be a folder under panel/inbox/"})
                try:
                    run_id = start_run(job, inputs, runs_dir, claude_bin)
                except JobBusy:
                    return self.send(409, {"error": "This job is already running. Wait for it to finish."})
                return self.send(200, {"run_id": run_id})
            self.send(404, {"error": "not found"})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def resolve_claude(home=None):
    found = shutil.which("claude")
    if found:
        return found
    root = Path(home or Path.home()) / ".nvm/versions/node"

    def version(p):
        nums = re.findall(r"\d+", p.parents[1].name)
        return tuple(int(x) for x in nums)

    matches = sorted(root.glob("*/bin/claude"), key=version)
    return str(matches[-1]) if matches else None


def main():
    claude_bin = resolve_claude()
    if claude_bin is None:
        print("Warning: could not find the claude command. Runs will fail until it is installed or on PATH.")
    url = f"http://127.0.0.1:{PORT}/"
    try:
        httpd = make_server(port=PORT, claude_bin=claude_bin or "claude")
    except OSError as e:
        if e.errno != errno.EADDRINUSE:
            raise
        print(f"Panel already running at http://127.0.0.1:{PORT}")
        webbrowser.open(url)
        sys.exit(0)
    print(f"EAC media panel at {url}")
    threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
