import json
import os
import subprocess
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Job:
    id: str
    label: str
    prompt: str
    fields: list
    model: str
    tools: str
    allowed_tools: str


def load_jobs(path):
    data = json.loads(Path(path).read_text())
    jobs = {}
    for j in data["jobs"]:
        tools = j.get("tools")
        if not isinstance(tools, str) or not tools.strip():
            raise ValueError(f"job {j.get('id')!r} in {path} needs a non-empty \"tools\" field")
        job = Job(j["id"], j["label"], j["prompt"], list(j["fields"]), j["model"], tools, j["allowed_tools"])
        jobs[job.id] = job
    return jobs


_lock = threading.RLock()
_live = {}


class JobBusy(Exception):
    pass


def is_job_live(job_id):
    with _lock:
        return job_id in _live.values()


def _write(path, record):
    with _lock:
        tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex}.tmp")
        tmp.write_text(json.dumps(record))
        os.replace(tmp, path)


def _pid_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def start_run(job, inputs, runs_dir, claude_bin="claude"):
    prompt = job.prompt.format_map(inputs)
    runs_dir = Path(runs_dir)
    runs_dir.mkdir(parents=True, exist_ok=True)
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    record_path = runs_dir / f"{run_id}.json"
    log_path = runs_dir / f"{run_id}.log"
    record = {
        "status": "running",
        "pid": None,
        "job_id": job.id,
        "started_at": datetime.now().isoformat(timespec="seconds"),
    }
    cmd = [
        claude_bin, "-p", prompt, "--model", job.model,
        "--setting-sources", "project,local", "--strict-mcp-config",
        "--tools", job.tools, "--allowedTools", job.allowed_tools,
    ]
    with _lock:
        if job.id in _live.values():
            raise JobBusy(job.id)
        _live[run_id] = job.id
    log = open(log_path, "wb")
    try:
        proc = subprocess.Popen(cmd, cwd=REPO_ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
    except OSError as e:
        log.write(f"Could not start {claude_bin}: {e}\n".encode())
        log.close()
        record["status"] = "failed"
        with _lock:
            _live.pop(run_id, None)
            _write(record_path, record)
        return run_id
    record["pid"] = proc.pid
    with _lock:
        _write(record_path, record)

    def wait():
        code = proc.wait()
        log.close()
        record["status"] = "done" if code == 0 else "failed"
        record["exit_code"] = code
        with _lock:
            _write(record_path, record)
            _live.pop(run_id, None)

    threading.Thread(target=wait, daemon=True).start()
    return run_id


def get_run(run_id, runs_dir):
    runs_dir = Path(runs_dir)
    record_path = runs_dir / f"{run_id}.json"
    log_path = runs_dir / f"{run_id}.log"
    with _lock:
        record = json.loads(record_path.read_text())
        if (
            record["status"] == "running"
            and run_id not in _live
            and not (record.get("pid") and _pid_alive(record["pid"]))
        ):
            record["status"] = "failed"
            with open(log_path, "a") as f:
                f.write("server restarted; run state lost\n")
            _write(record_path, record)
        log = log_path.read_text(errors="replace") if log_path.exists() else ""
    return {
        "status": record["status"],
        "log": log,
        "started_at": record["started_at"],
        "job_id": record["job_id"],
    }


def latest_run(job_id, runs_dir):
    best = None
    for f in Path(runs_dir).glob("*.json"):
        try:
            record = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if record.get("job_id") != job_id:
            continue
        key = (record.get("started_at", ""), f.stem)
        if best is None or key > best[0]:
            best = (key, f.stem)
    if best is None:
        return None
    return {"run_id": best[1], **get_run(best[1], runs_dir)}
