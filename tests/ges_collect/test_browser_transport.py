"""Optional real Chromium test; no Google login or cloud requests.

Set CROSSGEO_TEST_CHROMIUM to a Chromium executable and install Playwright.
"""
import os
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from urllib.request import Request, urlopen

from uav.ges_collect.browser import connect, inspect, tabs


@unittest.skipUnless(os.environ.get("CROSSGEO_TEST_CHROMIUM"), "Set CROSSGEO_TEST_CHROMIUM for browser smoke test")
class BrowserTransportTest(unittest.TestCase):
    def test_exact_target_inspection_and_disconnect_preserve_browser(self):
        with tempfile.TemporaryDirectory() as temp:
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            proc = subprocess.Popen([os.environ["CROSSGEO_TEST_CHROMIUM"], "--headless", "--no-sandbox",
                                     "--disable-dev-shm-usage", "--no-first-run",
                                     f"--remote-debugging-port={port}", f"--user-data-dir={temp}/profile",
                                     "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            endpoint = f"http://127.0.0.1:{port}"
            try:
                for _ in range(100):
                    try:
                        listed = tabs(endpoint)
                        if listed:
                            break
                    except OSError:
                        pass
                    time.sleep(0.1)
                else:
                    self.fail("Chromium CDP did not start")
                target = listed[0]["id"]
                with urlopen(Request(endpoint + "/json/new?about:blank", method="PUT"), timeout=5):
                    pass
                with connect(endpoint, target) as page:
                    page.set_content('<button id="save" onclick="this.textContent=\'Saved\'">Save</button>')
                    page.locator("#save").click()
                    inspect(page, Path(temp) / "evidence")
                self.assertIn("Saved", (Path(temp) / "evidence/page.txt").read_text())
                self.assertTrue((Path(temp) / "evidence/page.png").is_file())
                self.assertEqual(len(tabs(endpoint)), 2)
                with connect(endpoint, target) as page:
                    self.assertEqual(page.locator("#save").inner_text(), "Saved")
                with self.assertRaisesRegex(ValueError, "missing"):
                    with connect(endpoint, "not-a-target"):
                        self.fail("Should not select another tab")
                self.assertIsNone(proc.poll())
            finally:
                proc.terminate()
                proc.wait(timeout=15)
