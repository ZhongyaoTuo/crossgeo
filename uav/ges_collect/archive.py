"""Validate and archive explicitly selected downloads without overwriting files."""
import json
import math
import shutil
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

from .state import Store, lock, now, read, write


def check_tracking(path, task):
    tracking = read(path)
    render = task["render"]
    if (tracking.get("width"), tracking.get("height")) != (render["width"], render["height"]):
        raise ValueError("Camera tracking dimensions differ from the plan.")
    frames = tracking.get("cameraFrames")
    if not isinstance(frames, list) or len(frames) != render["frames"]:
        raise ValueError(f"Expected {render['frames']} cameraFrames.")
    for frame in frames:
        coordinate, rotation = frame["coordinate"], frame["rotation"]
        values = [coordinate[k] for k in ("latitude", "longitude", "altitude")]
        values += [rotation[k] for k in ("x", "y", "z")]
        values.append(frame["fovVertical"])
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in values):
            raise ValueError("Camera tracking contains invalid numeric values.")
        if not (-90 <= coordinate["latitude"] <= 90 and -180 <= coordinate["longitude"] <= 180
                and 0 < frame["fovVertical"] < 180):
            raise ValueError("Expected Global camera coordinates and a valid vertical FOV.")
    return tracking


def probe_video(path, task):
    data = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=width,height,avg_frame_rate,nb_frames", "-of", "json", str(path)], timeout=60))
    streams = data.get("streams", [])
    if len(streams) != 1:
        raise ValueError("Expected one video stream.")
    video, render = streams[0], task["render"]
    if (video["width"], video["height"]) != (render["width"], render["height"]):
        raise ValueError("Video dimensions differ from the plan.")
    if abs(float(Fraction(video["avg_frame_rate"])) - render["fps"]) > 0.001:
        raise ValueError("Video frame rate differs from the plan.")
    if int(video.get("nb_frames", -1)) != render["frames"]:
        raise ValueError("Video frame count is missing or differs from the plan. Verify the render range.")
    return video


def archive(root, task_id, video, tracking_path):
    video, tracking_path = Path(video).resolve(), Path(tracking_path).resolve()
    if video.suffix.lower() != ".mp4" or not video.is_file() or video.stat().st_size == 0:
        raise ValueError("Select a completed, nonempty MP4 download.")
    source_stat = video.stat()
    with lock(root):
        store = Store(root)
        task, journal = store.task(task_id), store.journal(task_id)
        if journal["state"] != "delivered" or journal.get("pending"):
            raise ValueError("Confirm Delivered and resolve pending actions before archiving.")
        tracking = check_tracking(tracking_path, task)
        metadata = probe_video(video, task)
        destination = store.root / "archive" / task_id
        receipt = {"task": task_id, "project_id": journal["project_id"], "queue_id": journal["queue_id"],
                   "video_bytes": video.stat().st_size, "video_metadata": metadata,
                   "original_tracking_name": tracking.get("name"),
                   "validation": "container metadata and tracking schema; no full video decode or pose verification"}
        if destination.exists():
            # Recover an interrupted directory rename -> journal update without overwriting assets.
            if read(destination / "receipt.json") != receipt:
                raise ValueError("Archive already exists with different metadata; inspect it before proceeding.")
            check_tracking(destination / "downloaded_data" / f"{task_id}.json", task)
            probe_video(destination / "downloaded_data" / f"{task_id}.mp4", task)
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            temp = Path(tempfile.mkdtemp(prefix=".archive-", dir=destination.parent))
            try:
                downloads = temp / "downloaded_data"
                downloads.mkdir()
                shutil.copyfile(video, downloads / f"{task_id}.mp4")
                shutil.copyfile(tracking_path, temp / "tracking.original.json")
                # The existing converter uses JSON name for frame names; normalize only this field.
                tracking["name"] = task_id
                write(downloads / f"{task_id}.json", tracking)
                write(temp / "receipt.json", receipt)
                current_stat = video.stat()
                if (current_stat.st_size, current_stat.st_mtime_ns) != (source_stat.st_size, source_stat.st_mtime_ns):
                    raise ValueError("Download changed during copy; wait for completion.")
                probe_video(downloads / f"{task_id}.mp4", task)
                temp.rename(destination)
            finally:
                if temp.exists():
                    shutil.rmtree(temp)
        journal["state"] = "archived"
        journal["events"].append({"time": now(), "operation": "archive", "receipt": receipt})
        store.save(task_id, journal)
        return {"archive": str(destination), "state": "archived", "validation": receipt["validation"]}
