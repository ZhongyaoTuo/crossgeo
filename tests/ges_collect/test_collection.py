import json
import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from uav.ges_collect.archive import archive, check_tracking, probe_video
from uav.ges_collect.browser import endpoint_url
from uav.ges_collect.state import Store, lock, make_plan, read, write
from uav.ges_collect.workflow import perform
from uav.ges_collect.__main__ import main


TASK = "0005_45_60"
REPO = Path(__file__).resolve().parents[2]
SOURCE = REPO / "dataset/scenes/0005/uav/esp/0005_45_60.esp"


class Page:
    url = "https://earth.google.com/studio/"

    def screenshot(self, path):
        Path(path).write_bytes(b"test-evidence")


@contextmanager
def fake_connect(*args):
    yield Page()


class CollectionTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        self.source = self.repo / SOURCE.relative_to(REPO)
        self.source.parent.mkdir(parents=True)
        shutil.copyfile(SOURCE, self.source)
        self.work = self.repo / "outputs/run"
        write(self.work / "plan.json", make_plan(self.repo, ["0005"], [TASK]))
        self.store = Store(self.work)
        self.action = self.repo / "action.py"

    def run_action(self, operation, result=None, error=False, reconcile=False, account="primary"):
        code = "raise TimeoutError('simulated post-click timeout')" if error else f"return {result!r}"
        self.action.write_text(f"def run(page, task, context):\n    {code}\n", encoding="utf-8")
        # Avoid stale importlib bytecode when rewriting same-sized fixtures within one second.
        shutil.rmtree(self.repo / "__pycache__", ignore_errors=True)
        with patch("uav.ges_collect.workflow.connect", fake_connect):
            return perform(self.work, self.repo, TASK, operation, "http://127.0.0.1:9222",
                           "target", account, self.action, reconcile)

    def result(self, **kwargs):
        return {"name": TASK, "project_id": "project-1", "queue_id": "queue-1",
                "queue_status": "Delivered", "evidence": "fixture observation", **kwargs}

    def delivered(self):
        for op in ("save", "submit", "delivered"):
            self.run_action(op, self.result())

    def test_real_plan_preserves_source_and_inclusive_frame_range(self):
        task = self.store.task(TASK)
        self.assertEqual(task["render"]["frames"], 601)
        self.assertEqual(task["render"]["fps"], 30)
        self.assertEqual(self.source.read_bytes(), SOURCE.read_bytes())
        self.assertEqual(self.store.status(), [{"id": TASK, "state": "planned", "pending": None}])

    def test_unknown_route_and_changed_source_block(self):
        with self.assertRaises(ValueError):
            make_plan(self.repo, ["0005"], ["0005_70_30"])
        self.source.write_text("{}")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.run_action("save", self.result())
        self.assertIsNone(self.store.journal(TASK)["pending"])

    def test_timeout_blocks_retry_then_reconciles_without_resubmission(self):
        self.run_action("save", self.result())
        with self.assertRaises(TimeoutError):
            self.run_action("submit", error=True)
        self.assertEqual(self.store.journal(TASK)["state"], "saved")
        with self.assertRaisesRegex(ValueError, "Unresolved"):
            self.run_action("submit", self.result())
        self.run_action("submit", self.result(), reconcile=True)
        self.assertEqual(self.store.journal(TASK)["state"], "submitted")
        with self.assertRaisesRegex(ValueError, "requires saved"):
            self.run_action("submit", self.result())

    def test_reconcile_absent_preserves_prior_state(self):
        with self.assertRaises(TimeoutError):
            self.run_action("save", error=True)
        self.run_action("save", {"absent": True, "name": TASK, "evidence": "fully loaded empty folder"},
                        reconcile=True)
        self.assertEqual(self.store.journal(TASK)["state"], "planned")
        self.assertIsNone(self.store.journal(TASK)["pending"])

    def test_wrong_project_queue_account_and_name_do_not_advance(self):
        self.run_action("save", self.result())
        with self.assertRaisesRegex(ValueError, "different account"):
            self.run_action("submit", self.result(), account="another")
        with self.assertRaisesRegex(ValueError, "Project ID"):
            self.run_action("submit", self.result(project_id="other"))
        self.run_action("submit", self.result(), reconcile=True)
        with self.assertRaisesRegex(ValueError, "Queue ID"):
            self.run_action("delivered", self.result(queue_id="other"))
        with self.assertRaisesRegex(ValueError, "exact planned"):
            self.run_action("delivered", self.result(name="wrong"), reconcile=True)
        self.assertEqual(self.store.journal(TASK)["state"], "submitted")

    def test_lock_stops_concurrent_actions(self):
        with lock(self.work):
            with self.assertRaisesRegex(RuntimeError, "locked"):
                self.run_action("save", self.result())
        self.assertFalse((self.work / ".collection.lock").exists())

    def test_endpoint_rejects_nonlocal_and_credential_urls(self):
        for endpoint in ("http://example.com:9222", "http://user:pass@localhost:9222", "file:///tmp/x"):
            with self.assertRaises(ValueError):
                endpoint_url(endpoint)
        self.assertEqual(endpoint_url("http://127.0.0.1:9222/"), "http://127.0.0.1:9222")

    def media(self):
        # Tiny actual MP4, not a mocked ffprobe response.
        plan = read(self.work / "plan.json")
        plan["tasks"][0]["render"].update(width=32, height=32, fps=2, end=3, frames=4)
        write(self.work / "plan.json", plan)
        self.store = Store(self.work)
        video = self.repo / "render.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=32x32:r=2",
                        "-frames:v", "4", "-c:v", "mpeg4", str(video)], check=True)
        tracking = self.repo / "camera.json"
        frame = {"coordinate": {"latitude": 31.2, "longitude": 121.5, "altitude": 45},
                 "rotation": {"x": 0, "y": 0, "z": 0}, "fovVertical": 45}
        write(tracking, {"name": "original_project", "width": 32, "height": 32,
                         "cameraFrames": [frame] * 4})
        return video, tracking

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg is required")
    def test_archive_real_media_preserves_original_and_matches_frame_stem(self):
        video, tracking = self.media()
        with self.assertRaisesRegex(ValueError, "Delivered"):
            archive(self.work, TASK, video, tracking)
        self.delivered()
        archive(self.work, TASK, video, tracking)
        dest = self.work / "archive" / TASK
        self.assertEqual((dest / "tracking.original.json").read_bytes(), tracking.read_bytes())
        self.assertEqual(read(dest / "downloaded_data" / f"{TASK}.json")["name"], TASK)
        self.assertEqual((dest / "downloaded_data" / f"{TASK}.mp4").read_bytes(), video.read_bytes())
        self.assertEqual(self.store.journal(TASK)["state"], "archived")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg is required")
    def test_archive_recovers_rename_before_journal_save(self):
        video, tracking = self.media()
        self.delivered()
        before = self.store.journal(TASK)
        archive(self.work, TASK, video, tracking)
        self.store.save(TASK, before)  # simulate process loss before journal commit
        archive(self.work, TASK, video, tracking)
        self.assertEqual(self.store.journal(TASK)["state"], "archived")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg is required")
    def test_wrong_media_rejected(self):
        video, tracking = self.media()
        task = self.store.task(TASK)
        task["render"]["frames"] = 5
        with self.assertRaisesRegex(ValueError, "frame count"):
            probe_video(video, task)
        with self.assertRaisesRegex(ValueError, "cameraFrames"):
            check_tracking(tracking, task)

    @unittest.skipUnless(all(importlib.util.find_spec(n) for n in ("cv2", "numpy", "scipy", "pymap3d", "hloc"))
                         and shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "Install repository geometry/image dependencies for preprocessing integration")
    def test_preprocessing_extracts_all_frames_with_matching_camera_names(self):
        video, tracking = self.media()
        self.delivered()
        archive(self.work, TASK, video, tracking)
        main(["preprocess", "--work", str(self.work), "--task", TASK])
        out = self.work / "archive" / TASK / "data" / TASK
        frames = list((out / "footage").glob("*.jpeg"))
        self.assertEqual(len(frames), 4)
        from hloc.utils.read_write_model import read_model
        cameras, images, _ = read_model(out / "sfm_empty", ext=".bin")
        self.assertEqual(len(cameras), 4)
        names = {image.name for image in images.values()}
        for frame in frames:
            self.assertIn(frame.name, names)


if __name__ == "__main__":
    unittest.main()
