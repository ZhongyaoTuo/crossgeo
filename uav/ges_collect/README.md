# Agent-assisted Google Earth Studio collection

Collect the **existing CrossGeo ESP trajectories**, keeping their camera paths and
render settings. This optional tool covers planning, browser connections, durable
save/submit records, recovery, and download archiving. It has no LSE dependency.

An agent reads the live Earth Studio UI and writes short Playwright actions for it.
There is **no bundled unattended renderer or fixed-selector GES adapter**. The tools
make those actions resumable and auditable; they do not make cloud rendering faster.
Google login and any native permission prompts are handled by the user.

## Install

Use Python 3.10+ and an installed Chrome, Edge, Brave, or Chromium browser. From the
repository root:

```sh
python -m pip install -r uav/ges_collect/requirements.txt
python -m uav.ges_collect --help
```

Install FFmpeg (including `ffprobe`) on PATH for archive checks. Preprocessing also
needs the repository's existing image/geometry dependencies:

```sh
python -m pip install numpy scipy opencv-python pymap3d
python -m pip install git+https://github.com/cvg/Hierarchical-Localization.git
```

The latter provides the COLMAP model reader/writer used by CrossGeo. Playwright's bundled
browser download is unnecessary when using your installed browser.

For a skill-capable agent, install/copy `skills/crossgeo-ges-collect` into its skill
directory, or ask it to read that `SKILL.md` in this checkout. Run commands from the
repository root. Example request:

> Use crossgeo-ges-collect to collect scene 0005, trajectory 0005_45_60. Keep the
> original ESP settings and resume any existing work in outputs/ges-demo.

## Plan and connect

```sh
python -m uav.ges_collect plan --scene 0005 --trajectory 0005_45_60 --work outputs/ges-demo
python -m uav.ges_collect status --work outputs/ges-demo
python -m uav.ges_collect launch --profile .local/ges-browser --port 9222
```

Omit `--trajectory` to include all existing routes in the selected scenes. There is
no implicit all-scenes collection. Planning never opens a browser or submits a job.
ESP files are hashed, not rewritten. Frame range is `0..duration`, inclusive: the
provided 600-frame-duration trajectories therefore request 601 output frames.

On Windows, the same commands work in PowerShell. If the browser is not detected,
pass `--executable` with its full path. Use `--blank` to open only a blank window.
Sign in to your own Earth Studio account in this dedicated browser profile.
An existing browser port is never taken over automatically or killed.

```sh
python -m uav.ges_collect tabs --endpoint http://127.0.0.1:9222
python -m uav.ges_collect inspect --target TARGET_ID --out outputs/ges-demo/inspect-01
```

Choose the exact GES target ID from `tabs`; do not select a tab by position. Each
inspection destination must be new. Screenshots/HTML can contain account information
and stay in ignored `outputs/`. Browser profiles stay in ignored `.local/`.
The default CDP endpoint is loopback; if running the client remotely, use an SSH
tunnel. The `context["esp"]` file path is on the **client** computer: Playwright
uploads its bytes through the browser connection.

## Browser actions

Read [actions.md](actions.md) for the executable action contract and recovery rules.
The agent inspects the page, verifies account identity, imports the original ESP,
and implements `run(page, task, context)` in a local Python file under `outputs/`.
Selectors must come from the current page, not guesses. Run each bounded stage:

```sh
python -m uav.ges_collect act --work outputs/ges-demo --task 0005_45_60 --operation save --target TARGET_ID --account primary --script outputs/ges-demo/save.py
python -m uav.ges_collect act --work outputs/ges-demo --task 0005_45_60 --operation submit --target TARGET_ID --account primary --script outputs/ges-demo/submit.py
python -m uav.ges_collect act --work outputs/ges-demo --task 0005_45_60 --operation delivered --target TARGET_ID --account primary --script outputs/ges-demo/check_delivery.py
```

These commands execute local Python, not a sandbox. Use code you/your agent have
reviewed. They never create Google accounts, copy credentials, or automatically
switch accounts when a quota is reached. Stop at a quota and retain the checkpoint.

State progression is `planned → saved → submitted → delivered → archived`.
Every browser stage records an intent before executing. An exception keeps it
pending. `reconcile` inspects the actual UI before confirming the result or clearing
a verified absent save/submit; never retry a whole batch after a timeout. A crashed
process may leave `.collection.lock`; confirm its owner process is no longer running
before manually removing that lock. Pending intents remain after lock removal.

## Download and hand off to preprocessing

Download the Delivered MP4 and **Global** camera tracking JSON through the browser.
Keep Google's attribution visible. The agent can use `page.expect_download()` /
`download.save_as()` inside a delivery action, or the user can download manually.
Select both paths explicitly so another trajectory's downloads are not picked up:

```sh
python -m uav.ges_collect archive --work outputs/ges-demo --task 0005_45_60 --video /path/to/render.mp4 --tracking /path/to/camera.json
python -m uav.ges_collect preprocess --work outputs/ges-demo --task 0005_45_60
```

Archive checks dimensions, FPS, container frame count and tracking schema/frame
count. These are **not** full video decoding or geometric alignment checks. A
matching shape cannot prove that two files belong to the same trajectory: the agent
must verify their project/task identity in the UI. Keep all rendering parameters,
including exported frame range, consistent with `plan.json`.

Files go to `outputs/ges-demo/archive/0005_45_60/downloaded_data/` with matching MP4
and JSON stems. The original JSON is retained as `tracking.original.json`; only the
working JSON's `name` is normalized to keep frame names compatible with CrossGeo.
Preprocessing uses the existing frame extractor and camera converter, processes
**all** exported camera frames, and writes `data/0005_45_60/footage` and `sfm_empty`
inside that archive. Continue with the existing [UAV MVS workflow](../README.md).
Different trajectories have separate directories so they cannot overwrite each other.

## Verification scope

Run the offline regression suite from the repository root:

```sh
python -m unittest discover -s tests/ges_collect -v
```

The suite covers plan generation, source changes, locks, ambiguous submissions,
archive validation and preprocessing handoff naming. Geometry integration is skipped
when its dependencies are missing. For the optional real-browser test, set
`CROSSGEO_TEST_CHROMIUM` to a Chromium executable and run the suite with Playwright
installed. That test uses local fixture pages. It does not demonstrate a real Google account's
successful import, cloud render, or download. A live GES smoke test is required
before describing a deployment as end-to-end verified.
