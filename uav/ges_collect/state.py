"""Portable plans and crash-safe task journals (standard library only)."""
import hashlib
import json
import os
import re
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def now():
    return datetime.now(timezone.utc).isoformat()


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".pending-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@contextmanager
def lock(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    path = root / ".collection.lock"
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        raise RuntimeError(f"Collection locked: {path}. Check the owner process before removing a stale lock.")
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump({"pid": os.getpid(), "created": now()}, stream)
        yield
    finally:
        path.unlink()


def make_plan(repo, scenes, trajectories=None):
    repo = Path(repo).resolve()
    selected = set(trajectories or [])
    found = set()
    tasks = []
    for scene in sorted(set(scenes), key=int):
        if not re.fullmatch(r"\d{4}", scene):
            raise ValueError("Scene IDs must be four digits, preserving dataset directory names.")
        files = sorted((repo / "dataset" / "scenes" / scene / "uav" / "esp").glob("*.esp"),
                       key=lambda p: tuple(int(v) for v in p.stem.split("_")))
        if not files:
            raise ValueError(f"No ESP trajectories for scene {scene}")
        for path in files:
            if selected and path.stem not in selected:
                continue
            settings = read(path)["settings"]
            dims = settings["dimensions"]
            fps, duration = settings["frameRate"], settings["duration"]
            if settings.get("timeFormat") != "frames" or not isinstance(duration, int) or duration <= 0:
                raise ValueError(f"Unsupported ESP duration/timeFormat: {path}")
            if fps <= 0 or dims["width"] <= 0 or dims["height"] <= 0:
                raise ValueError(f"Invalid ESP render settings: {path}")
            tasks.append({"id": path.stem, "scene": scene,
                          "esp": path.relative_to(repo).as_posix(), "esp_sha256": digest(path),
                          "render": {"width": dims["width"], "height": dims["height"],
                                     "fps": fps, "start": 0, "end": duration,
                                     "frames": duration + 1, "format": "mp4", "tracking": "global"}})
            found.add(path.stem)
    if selected - found:
        raise ValueError(f"Requested trajectories not found: {sorted(selected - found)}")
    if not tasks:
        raise ValueError("Empty collection plan")
    return {"version": 1, "tasks": tasks}


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.plan = read(self.root / "plan.json")
        if self.plan.get("version") != 1:
            raise ValueError("Unsupported plan version")

    def task(self, task_id):
        matches = [t for t in self.plan["tasks"] if t["id"] == task_id]
        if len(matches) != 1 or not re.fullmatch(r"\d{4}_\d+_\d+", task_id):
            raise ValueError(f"Unknown or ambiguous trajectory: {task_id}")
        return matches[0]

    def journal(self, task_id):
        self.task(task_id)
        path = self.root / "tasks" / f"{task_id}.json"
        return read(path) if path.exists() else {"state": "planned", "pending": None, "events": []}

    def save(self, task_id, journal):
        self.task(task_id)
        write(self.root / "tasks" / f"{task_id}.json", journal)

    def verify_source(self, repo, task_id):
        task = self.task(task_id)
        repo = Path(repo).resolve()
        path = (repo / task["esp"]).resolve()
        if not path.is_relative_to(repo) or digest(path) != task["esp_sha256"]:
            raise ValueError("ESP path or contents changed; create a new collection plan.")
        return path

    def status(self):
        result = []
        for task in self.plan["tasks"]:
            journal = self.journal(task["id"])
            result.append({"id": task["id"], "state": journal["state"],
                           "pending": (journal.get("pending") or {}).get("operation")})
        return result
