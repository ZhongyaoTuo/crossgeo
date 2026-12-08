"""Connect to one explicit Chromium tab without copying login credentials."""
import json
import os
import shutil
import socket
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen


def endpoint_url(endpoint):
    value = urlparse(endpoint)
    if value.scheme != "http" or value.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Use a loopback HTTP CDP endpoint; use an SSH tunnel for remote browsers.")
    if value.username or value.password or value.path not in {"", "/"} or value.query or value.fragment:
        raise ValueError("Expected http://127.0.0.1:PORT")
    return endpoint.rstrip("/")


def tabs(endpoint):
    with urlopen(endpoint_url(endpoint) + "/json/list", timeout=5) as response:
        return [{k: item.get(k) for k in ("id", "title", "url")}
                for item in json.load(response) if item.get("type") == "page"]


def launch(profile, port=9222, executable=None, blank=False):
    if not 1024 <= port <= 65535:
        raise ValueError("Choose a port between 1024 and 65535")
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError("Port already in use. Run tabs and inspect the existing browser.")
    profile = Path(profile).resolve()
    # Only profiles created by this tool can be reused; ordinary browser profiles stay untouched.
    marker = profile / ".crossgeo-profile"
    if profile.exists() and any(profile.iterdir()) and not marker.exists():
        raise ValueError("Choose an empty dedicated profile directory.")
    profile.mkdir(parents=True, exist_ok=True)
    marker.touch()
    candidates = [executable] if executable else [shutil.which(x) for x in
                 ("google-chrome", "chromium", "chromium-browser", "msedge", "brave-browser")]
    if os.name == "nt" and not executable:
        for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"),
                     os.environ.get("LOCALAPPDATA")):
            if base:
                candidates += [str(Path(base) / p) for p in (
                    "Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe",
                    "BraveSoftware/Brave-Browser/Application/brave.exe")]
    executable = next((p for p in candidates if p and Path(p).is_file()), None)
    if not executable:
        raise ValueError("Chromium browser not found. Supply --executable with its full path.")
    proc = subprocess.Popen([executable, f"--remote-debugging-port={port}",
                             "--remote-debugging-address=127.0.0.1", f"--user-data-dir={profile}",
                             "--no-first-run", "--no-default-browser-check",
                             "about:blank" if blank else "https://earth.google.com/studio/"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    endpoint = f"http://127.0.0.1:{port}"
    for _ in range(40):
        try:
            return {"pid": proc.pid, "endpoint": endpoint, "tabs": tabs(endpoint)}
        except (OSError, ValueError):
            time.sleep(0.25)
    raise RuntimeError("Browser started but CDP did not become available. Inspect its window; no process was killed.")


@contextmanager
def connect(endpoint, target):
    from playwright.sync_api import sync_playwright
    endpoint_url(endpoint)
    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(endpoint, timeout=15000)
        found = []
        for context in browser.contexts:
            for page in context.pages:
                session = context.new_cdp_session(page)
                try:
                    info = session.send("Target.getTargetInfo")["targetInfo"]
                finally:
                    session.detach()
                if info["targetId"] == target:
                    found.append(page)
        if len(found) != 1:
            raise ValueError("Target missing or ambiguous; enumerate tabs again.")
        page = found[0]
        page.set_default_timeout(15000)
        # Exiting Playwright disconnects its transport. Never close the user's browser/context.
        yield page


def require_ges(page):
    url = urlparse(page.url)
    if url.scheme != "https" or url.hostname != "earth.google.com" or not url.path.startswith("/studio/"):
        raise ValueError("The selected tab is not Google Earth Studio. Complete login and select its target.")


def inspect(page, destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    page.screenshot(path=str(destination / "page.png"))
    (destination / "page.txt").write_text(page.locator("body").inner_text(), encoding="utf-8")
    (destination / "page.html").write_text(page.content(), encoding="utf-8")
    return {"evidence": str(destination)}
