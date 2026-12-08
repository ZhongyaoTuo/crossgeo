<div align="center">

# CrossGeo Dataset

**Seeing Across Skies and Streets: Feedforward 3D Reconstruction from Satellite, Drone, and Ground Images**

<a href="https://scholar.google.com/citations?user=V61LSk0AAAAJ&hl=en">Qiwei Wang</a><sup>1,†</sup>,
<a href="https://scholar.google.com/citations?user=hJQA_NQAAAAJ&hl=en">Zhongyao Tuo</a><sup>1,†</sup>,
<a href="https://scholar.google.com/citations?user=N0hjZrAAAAAJ&hl=en">Xianghui Ze</a><sup>2</sup>,
<a href="https://scholar.google.com/citations?user=rVsRpZEAAAAJ&hl=en">Yujiao Shi</a><sup>1,‡</sup>

<sup>1</sup>ShanghaiTech University &nbsp;&nbsp; <sup>2</sup>Nanjing University of Science and Technology

<sup>†</sup>Equal contribution &nbsp;&nbsp; <sup>‡</sup>Corresponding author

[[`arXiv`](https://arxiv.org/abs/2605.07978)]
[[`Bibtex`](#citation)]

<a href="https://arxiv.org/abs/2605.07978"><img src="https://img.shields.io/badge/arXiv-2605.07978-b31b1b.svg" alt="arXiv"></a>
<a href="https://github.com/ZhongyaoTuo/crossgeo/actions/workflows/ci.yml"><img src="https://github.com/ZhongyaoTuo/crossgeo/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License"></a>
<img src="https://img.shields.io/badge/python-3.8+-blue.svg" alt="Python">
<img src="https://img.shields.io/badge/scenes-85-green.svg" alt="Scenes">
<img src="https://img.shields.io/badge/images-277K-green.svg" alt="Images">

</div>

This repository provides everything you need to **reproduce and extend** the CrossGeo dataset — a large-scale tri-view (satellite / UAV / ground) dataset for cross-view 3D reconstruction and camera localization, spanning **85 scenes** across every continent except Antarctica with **277,812 images**.

It contains two parts:

1. **[`dataset/`](dataset/)** — Metadata for all 85 paper scenes: UAV flight trajectories (`.esp`), SfM reconstructions (`.xml`), and ground pano IDs. Use these parameters to collect raw imagery from Google Earth/Maps/Street View.
2. **Pipeline code** (`satellite/`, `uav/`, `ground/`, `utils/`) — Scripts that take the collected raw data and produce posed RGB + dense metric depth, then form tri-view pairs.

> Extend CrossGeo to additional scenes with scene configurations and flight trajectories. Collect UAV renders in Google Earth Studio, then use the processing scripts to recover poses, compute depth, and form tri-view pairs. The [collection agent workflow](#collect-uav-trajectories-with-an-agent) helps manage the browser collection step.

## Overview

**Agent-assisted UAV collection:** [start here](#collect-uav-trajectories-with-an-agent)
to collect existing ESP trajectories, track submissions, resume interrupted work,
and archive videos with camera metadata.

CrossGeo contains **277,812 images** (46,302 samples × 6 views) with full 6-DoF poses and dense metric depth across three modalities:

| Modality | Source | Collection |
|----------|--------|------------|
| Satellite | Google Maps | 300m × 300m tiles (FOV 5°, altitude 5726m) |
| UAV | Google Earth Studio | Rendered at altitude 30–120m, pitch 0°–90° (same as [AerialMegaDepth](https://github.com/kvuong2711/aerial-megadepth)) |
| Ground | Google Street View | **Pano IDs only** — images NOT redistributed (Google TOS) |

### Pipeline at a Glance

<div align="center">
  <img src="dataset_pipeline.jpeg" alt="CrossGeo data sources" width="800">
</div>

*(a) Ground views and coarse depth from Google Street View. (b) UAV captures rendered in Google Earth together with co-located satellite tiles from Google Maps. (c) Tri-view pairing across the three modalities. (d) AnyVisLoc test-set augmentation.*



## Data Structure

Each scene is organized as `{scene_id}_pair/{scene_id}_{altitude}_{pitch}/pair_{N}/`. Every pair contains **6 views** (2 ground + 2 UAV + 2 satellite):

```
pair_3/
├── quad_info.json                     # Pair metadata
├── ground_1_rgb.jpg                   # Ground RGB
├── ground_1_rgb.npy                   # Ground pose {intrinsics, c2w, raw_data}
├── ground_1_depth.tiff                # Ground depth (float32 TIFF)
├── ground_1_satellite.jpg             # Satellite tile (co-located)
├── ground_1_satellite_depth.tiff      # Satellite depth (Z-Buffer from UAV point cloud)
├── uav_1_rgb.jpg                      # UAV RGB
├── uav_1_depth.tiff                   # UAV depth (COLMAP MVS)
└── ...
```

### Pose Format (`*_rgb.npy`)

Python dict with: `intrinsics` (3×3), `c2w` (4×4 in EDS frame), `raw_data` `[pitch, roll, heading, lat, lon, alt]`.

### World Coordinate System (EDS)

**X** → South, **Y** → Down, **Z** → East
## Demo

A sample pair (pair 10) from scene `0005` (altitude 45m, pitch 60°) is included in [`demo/`](demo/) for quick inspection. Each modality has 2 views, shown as RGB + Depth:

<div align="center">

<table>
  <tr>
    <th>Modality</th>
    <th>View 1 — RGB</th>
    <th>View 1 — Depth</th>
    <th>View 2 — RGB</th>
    <th>View 2 — Depth</th>
  </tr>
  <tr>
    <td><b>Ground</b><br>(Street View pinhole)</td>
    <td><img src="demo/ground_1_rgb.jpg" width="180"></td>
    <td><img src="demo/ground_1_depth.png" width="180"></td>
    <td><img src="demo/ground_2_rgb.jpg" width="180"></td>
    <td><img src="demo/ground_2_depth.png" width="180"></td>
  </tr>
  <tr>
    <td><b>UAV</b><br>(Google Earth render)</td>
    <td><img src="demo/uav_1_rgb.jpg" width="180"></td>
    <td><img src="demo/uav_1_depth.png" width="180"></td>
    <td><img src="demo/uav_2_rgb.jpg" width="180"></td>
    <td><img src="demo/uav_2_depth.png" width="180"></td>
  </tr>
  <tr>
    <td><b>Satellite</b><br>(Google Maps tile)</td>
    <td><img src="demo/ground_1_satellite.jpg" width="180"></td>
    <td><img src="demo/ground_1_satellite_depth.png" width="180"></td>
    <td><img src="demo/ground_2_satellite.jpg" width="180"></td>
    <td><img src="demo/ground_2_satellite_depth.png" width="180"></td>
  </tr>
</table>

</div>

See [`demo/quad_info.json`](demo/quad_info.json) for the pair metadata format. Full depth arrays (`.tiff`, `.npy`) are excluded from the repo — see the data structure below.

## Dataset Metadata (`dataset/`)

The [`dataset/`](dataset/) directory contains the **complete redistributable metadata** for all **85 scenes** in the paper — UAV flight trajectories, SfM reconstructions, and ground pano IDs. These are the **input parameters** you feed into the pipeline to collect and process raw data:

| Item | Count | Format | Used by |
|------|-------|--------|---------|
| UAV ESP trajectories | 425 | Google Earth Studio `.esp` | `uav/` — render drone imagery |
| Reconstruction XML | 425 | Agisoft Metashape `.xml` | `uav/` — skip SfM, go straight to MVS |
| Ground pano IDs | 22,110 | JSON (`panoids.json`) | `ground/` — download Street View |

Each scene has **5 UAV routes** (`{altitude}_{pitch}`): `45_30`, `45_60`, `45_90`, `70_30`, `100_30`.

```bash
# Step 1: Use dataset metadata to collect raw data
#   Ground: download Street View panoramas using pano IDs
python ground/download.py \
    --pano_list dataset/scenes/0005/ground/panoids.json \
    --output_dir data/ground/0005

#   UAV: import dataset/scenes/0005/uav/esp/0005_45_60.esp into Google Earth Studio
#        to render drone imagery (see uav/README.md for details)

# Step 2: Process raw data into posed RGB + depth + tri-view pairs
#   (satellite download, depth recovery, pairing — see Quick Start below)
```

See [`dataset/README.md`](dataset/README.md) for the full tutorial.

## Open-Source Status

| Component | Status | Notes |
|-----------|--------|-------|
| Satellite pipeline | ✅ Open source | `satellite/` (ref: [andolg/satellite-imagery-downloader](https://github.com/andolg/satellite-imagery-downloader)) |
| UAV pipeline | ✅ Open source | `uav/` (ref: [AerialMegaDepth](https://github.com/kvuong2711/aerial-megadepth)) |
| Ground pipeline | ✅ Open source | `ground/` (pano IDs only, no image redistribution) |
| Tri-view pairing | ✅ Open source | `utils/pairing/tri_view_pairing.py` |
| UAV flight trajectories (`.esp`) | ✅ Open source | `dataset/` — 425 ESP files (85 scenes × 5 routes) |
| Ground pano IDs | ✅ Open source | `dataset/` — 22,110 unique pano IDs |
| Pre-trained model (Cross3R) | 🔜 TODO | Will be released separately |

### Open-Source Scope & AnyVisLoc OOD Test Set

**This repository open-sources the CrossGeo training data construction pipeline only.** The real-world out-of-distribution (OOD) test set in the paper repurposes [**AnyVisLoc**](https://github.com/UAV-AVL/Benchmark) — a benchmark of UAV photographs captured by physical drones (CVPR 2026 Findings).

> **Why is AnyVisLoc not included here?** AnyVisLoc's coordinates are intentionally sanitized to protect geographic privacy: original UAV longitude/latitude are converted to UTM and then shifted to a local metric coordinate system, with heights shifted by the mean DSM elevation. **The original GPS coordinates are not publicly releasable.** Therefore, we only open-source the CrossGeo training set construction pipeline. Users who wish to evaluate on the OOD test set should obtain AnyVisLoc directly from its [official repository](https://github.com/UAV-AVL/Benchmark).
>
> **Important:** Per the AnyVisLoc ground-truth protocol, AnyVisLoc is designed for **horizontal visual localization only**. Do not use it for UAV height estimation or absolute-altitude estimation, as the released coordinates do not share a consistent elevation reference.

## Quick Start

### Installation

```bash
git clone --recursive https://github.com/ZhongyaoTuo/crossgeo.git
cd crossgeo
pip install -r requirements.txt
pip install git+https://github.com/cvg/Hierarchical-Localization.git  # hloc
```

### Collect UAV trajectories with an agent

The [collection skill](skills/crossgeo-ges-collect/SKILL.md) guides a coding agent
through the existing CrossGeo ESP trajectories. The included toolkit provides task
plans, browser connections, submission journals, recovery, and download archiving.
The agent inspects the live Earth Studio page and writes the browser actions for
each stage; you sign in to Google and handle any browser permission prompts.

**Requirements:** Python **3.10+** for this optional toolkit, an installed Chrome,
Edge, Brave, or Chromium browser, a Google account with Earth Studio access, and
an agent that can read repository files and execute Python commands. Install
FFmpeg with `ffprobe` on PATH for download validation. Run the following commands
from the repository root on the computer with the browser.

**1. Install the browser dependency and plan one trajectory.**

```sh
python -m pip install -r uav/ges_collect/requirements.txt
python -m uav.ges_collect plan --scene 0005 --trajectory 0005_45_60 --work outputs/ges-demo
python -m uav.ges_collect status --work outputs/ges-demo
```

This reads `dataset/scenes/0005/uav/esp/0005_45_60.esp` and preserves its camera path
and render settings. Omit `--trajectory` to include all five routes in that scene.
Use the same work directory to resume; create a plan only once.

**2. Open a dedicated browser and sign in.**

```sh
python -m uav.ges_collect launch --profile .local/ges-browser --port 9222
python -m uav.ges_collect tabs --endpoint http://127.0.0.1:9222
```

Sign in to Earth Studio in the opened window. The `tabs` command lists the target
IDs the agent uses to select the exact page. If the browser is not found, pass
`--executable` with its full path. These commands also work in Windows PowerShell.

**3. Give your agent this request.**

```text
Read skills/crossgeo-ges-collect/SKILL.md in this CrossGeo checkout and use
uav.ges_collect to collect trajectory 0005_45_60 from scene 0005.
Use the existing plan in outputs/ges-demo and the browser at http://127.0.0.1:9222.
Verify the signed-in account and the selected Earth Studio tab.
Preserve the original ESP settings. Record save/submission evidence, resume from
the journal, and archive the completed MP4 with its Global camera tracking JSON.
Stop and report the checkpoint if a quota or unresolved submission blocks progress.
```

Reading the skill directly works without installing it into the agent's global
configuration. The agent follows the [action contract](uav/ges_collect/actions.md)
to import/save, submit, verify delivery, and download. To resume later, give it the
same work directory and ask it to inspect the journal before continuing.

**4. Check progress and process the downloads.**

```sh
python -m uav.ges_collect status --work outputs/ges-demo
```

Progress is recorded separately as `planned`, `saved`, `submitted`, `delivered`,
and `archived`. If you downloaded the files yourself, have the agent verify their
project identity and record delivery, then replace the example paths below:

```sh
python -m uav.ges_collect archive --work outputs/ges-demo --task 0005_45_60 --video /path/to/render.mp4 --tracking /path/to/camera.json
python -m uav.ges_collect preprocess --work outputs/ges-demo --task 0005_45_60
```

Preprocessing needs the image/geometry dependencies and `hloc` from
[Installation](#installation). It writes extracted frames and a COLMAP camera
model under `outputs/ges-demo/archive/0005_45_60/data/0005_45_60/`; continue with
the [UAV depth pipeline](uav/README.md#step-4-recover-dense-depth-via-colmap-mvs).
The original downloads and tracking JSON remain in the trajectory's archive.

See the [full toolkit guide](uav/ges_collect/README.md) for connection options,
recovery commands and validation details. Automated tests cover local browser
transport, journals, media archiving and preprocessing; live Google Earth Studio
cloud rendering still requires an end-to-end smoke test.

### Reproduce a paper scene

Use the released metadata in `dataset/` to collect raw data, then process it:

```bash
# 1. Ground: download Street View RGB + depth using released pano IDs
python ground/download.py \
    --pano_list dataset/scenes/0005/ground/panoids.json \
    --output_dir data/ground/0005

# 2. UAV: import dataset/scenes/0005/uav/esp/0005_45_60.esp into Google Earth Studio
#    → render MP4 → extract frames → COLMAP MVS depth (see uav/README.md)

# 3. Satellite: download co-located tiles
python satellite/download.py --scene_config data/scenes/0005.json

# 4. Tri-view pairing
python utils/pairing/tri_view_pairing.py \
    --ground_dir data/ground/0005 \
    --uav_dir data/uav/0005 \
    --satellite_dir data/satellite/0005 \
    --output_dir data/pairs/0005
```

### Collect a new scene from scratch

```bash
python pipeline.py --scene_config data/scenes/example.json
python pipeline.py --scene_config data/scenes/example.json --steps satellite ground
```

### Scale to more scenes

Add more scene config JSONs to `data/scenes/` and run:

```bash
python pipeline.py --split --scenes_dir data/scenes
```

### Step-by-step tutorials

- **[satellite/README.md](satellite/README.md)** — Download satellite tiles & recover poses
- **[uav/README.md](uav/README.md)** — Render UAV imagery in Google Earth Studio & recover depth
- **[uav/ges_collect/README.md](uav/ges_collect/README.md)** — Agent-assisted ESP collection, browser setup, recovery & archiving
- **[ground/README.md](ground/README.md)** — Download Street View panoramas & refine depth
- **[utils/README.md](utils/README.md)** — Tri-view pairing, coordinate conversion, visualization
- **[dataset/README.md](dataset/README.md)** — All 85 scenes' metadata (ESP trajectories, pano IDs, SfM XML) and how to use them

## External Dependencies

| Folder (submodule) | Source Repository | Description |
|---------------------|-------------------|-------------|
| `satellite/satellite-imagery-downloader/` | [andolg/satellite-imagery-downloader](https://github.com/andolg/satellite-imagery-downloader) | Satellite RGB tile download |
| `uav/aerial-megadepth/` | [kvuong2711/aerial-megadepth](https://github.com/kvuong2711/aerial-megadepth) | UAV data collection (GE → COLMAP → MVS) |

## Acknowledgement

This codebase builds upon the following excellent open-source projects. We thank the respective authors for making their work publicly available:

- **[satellite-imagery-downloader](https://github.com/andolg/satellite-imagery-downloader)** — Satellite RGB tile download
- **[AerialMegaDepth](https://github.com/kvuong2711/aerial-megadepth)** — UAV data collection pipeline
- **[AnyVisLoc](https://github.com/UAV-AVL/Benchmark)** — Real-world OOD test set (UAV visual localization benchmark)
- **[Depth-Anything-3](https://github.com/Depth-Anything/Depth-Anything-3)** — Relative depth estimation
- **[Prior-Depth-Anything](https://github.com/sichengplus/Prior-Depth-Anything)** — Depth fusion
- **[hloc](https://github.com/cvg/Hierarchical-Localization)** — Feature extraction and matching

## Citation

If you find our work to be useful in your research, please consider citing our paper:

```bibtex
@article{wang2026crossgeo,
  title   = {Seeing Across Skies and Streets: Feedforward 3D Reconstruction from Satellite, Drone, and Ground Images},
  author  = {Wang, Qiwei and Tuo, Zhongyao and Ze, Xianghui and Shi, Yujiao},
  journal = {arXiv preprint arXiv:2605.07978},
  year    = {2026}
}
```

## License

- **Code**: MIT License (see [LICENSE](LICENSE))
- **Google Earth/Maps/Street View data**: Owned by Google, non-commercial research use only.
- **Street View images**: NOT redistributed. Only pano IDs are released.
