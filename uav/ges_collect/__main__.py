"""Run from the repository root: python -m uav.ges_collect --help."""
import argparse
import json
from pathlib import Path

from .state import Store, lock, make_plan, write


def main(argv=None):
    parser = argparse.ArgumentParser(description="CrossGeo agent-assisted Earth Studio collection")
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan", help="Read existing ESP files; no browser/cloud changes")
    plan.add_argument("--repo", type=Path, default=Path.cwd())
    plan.add_argument("--scene", nargs="+", required=True)
    plan.add_argument("--trajectory", nargs="+")
    plan.add_argument("--work", type=Path, required=True)
    status = commands.add_parser("status")
    status.add_argument("--work", type=Path, required=True)
    launch = commands.add_parser("launch", help="Start a dedicated Chromium browser; login is manual")
    launch.add_argument("--profile", type=Path, required=True)
    launch.add_argument("--port", type=int, default=9222)
    launch.add_argument("--executable")
    launch.add_argument("--blank", action="store_true")
    tabs = commands.add_parser("tabs", help="List pages on one local CDP endpoint")
    tabs.add_argument("--endpoint", default="http://127.0.0.1:9222")
    inspect = commands.add_parser("inspect", help="Capture one explicit tab; evidence may contain account data")
    inspect.add_argument("--endpoint", default="http://127.0.0.1:9222")
    inspect.add_argument("--target", required=True)
    inspect.add_argument("--out", type=Path, required=True)
    for name in ("act", "reconcile"):
        action = commands.add_parser(name, help="Run a trusted local action with a durable journal")
        action.add_argument("--work", type=Path, required=True)
        action.add_argument("--repo", type=Path, default=Path.cwd())
        action.add_argument("--task", required=True)
        action.add_argument("--operation", choices=("save", "submit", "delivered"), required=True)
        action.add_argument("--endpoint", default="http://127.0.0.1:9222")
        action.add_argument("--target", required=True)
        action.add_argument("--account", required=True, help="Local alias for the verified signed-in account")
        action.add_argument("--script", type=Path, required=True)
    archive = commands.add_parser("archive", help="Validate and copy selected completed downloads")
    archive.add_argument("--work", type=Path, required=True)
    archive.add_argument("--task", required=True)
    archive.add_argument("--video", type=Path, required=True)
    archive.add_argument("--tracking", type=Path, required=True)
    preprocess = commands.add_parser("preprocess", help="Extract every archived frame and build the COLMAP camera model")
    preprocess.add_argument("--work", type=Path, required=True)
    preprocess.add_argument("--task", required=True)
    args = parser.parse_args(argv)
    if args.command == "plan":
        result = make_plan(args.repo, args.scene, args.trajectory)
        with lock(args.work):
            if (args.work / "plan.json").exists():
                raise ValueError("Plan already exists; use status or choose a new work directory.")
            write(args.work / "plan.json", result)
        result = {"work": str(args.work), "tasks": [t["id"] for t in result["tasks"]]}
    elif args.command == "status":
        result = Store(args.work).status()
    elif args.command == "launch":
        from .browser import launch
        result = launch(args.profile, args.port, args.executable, args.blank)
    elif args.command == "tabs":
        from .browser import tabs
        result = tabs(args.endpoint)
    elif args.command == "inspect":
        from .browser import connect, inspect
        with connect(args.endpoint, args.target) as page:
            result = inspect(page, args.out)
    elif args.command in {"act", "reconcile"}:
        from .workflow import perform
        result = perform(args.work, args.repo, args.task, args.operation, args.endpoint, args.target,
                         args.account, args.script, reconcile=args.command == "reconcile")
    elif args.command == "archive":
        from .archive import archive
        result = archive(args.work, args.task, args.video, args.tracking)
    else:
        from uav.preprocess_ge import extract_frames_and_metadata
        from uav.ges_utils import json_to_empty_colmap_model
        from utils.colmap_io import Camera
        if Camera is None:
            raise ImportError("Preprocessing requires hloc; see uav/ges_collect/README.md. No frames were extracted.")
        with lock(args.work):
            store = Store(args.work)
            if store.journal(args.task)["state"] != "archived":
                raise ValueError("Archive and validate this task before preprocessing.")
            root = store.root / "archive" / args.task
            output = root / "data" / args.task
            if output.exists():
                raise ValueError("Preprocessing output already exists. Inspect it before removing/retrying.")
            frames = extract_frames_and_metadata(str(root), args.task)
            if frames["num_frames"] != store.task(args.task)["render"]["frames"]:
                raise ValueError("Decoded frame count differs from the plan; inspect the video/output.")
            cameras = json_to_empty_colmap_model(frames["json_path"], str(output / "sfm_empty"),
                                                max_num_images=None)
            result = {"frames": frames, "cameras": cameras}
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
