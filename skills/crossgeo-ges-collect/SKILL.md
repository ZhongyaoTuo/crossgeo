---
name: crossgeo-ges-collect
description: Collect CrossGeo's existing ESP trajectories through Google Earth Studio with a browser agent, recording save/render evidence, recovering interrupted submissions, and archiving MP4 plus Global camera tracking JSON for the UAV pipeline.
---

# CrossGeo Earth Studio collection

Locate the CrossGeo checkout supplied by the user. Run commands there. This skill
uses the included `uav.ges_collect` module; no separate LSE project is needed.
Read `uav/ges_collect/README.md` for setup and commands, and
`uav/ges_collect/actions.md` before creating browser actions. If this skill was
installed separately, those paths are relative to the **CrossGeo checkout**.

## Plan and operate

- Select only the requested scenes/trajectories from `dataset/scenes/*/uav/esp/`.
  Preserve their existing IDs, camera path and settings. Do not regenerate ESPs.
- Reuse the existing work directory and read `status` plus task journals before
  acting. Planning is offline; a request to plan/open a browser does not submit renders.
- Launch a dedicated Chromium profile and bind the exact endpoint and target ID.
  The user signs in. Verify the account in the UI; a command-line alias is not proof
  of identity. Do not copy credentials or automatically change accounts at a quota.
- Inspect the real page and write bounded Playwright action files under `outputs/`.
  Use the journalled `act` stages for save, submit and delivery. The package provides
  browser/state tools, not a fixed-selector unattended renderer. Never invent a
  successful operation or an ID to advance its state.
- Confirm a loaded source trajectory and matching render settings before saving;
  unique saved project and queue IDs before marking success. Keep Google attribution
  visible, MP4 output, Global tracking, and the planned inclusive frame range.
- On a timeout/quota/duplicate, keep the pending intent and evidence. Inspect first,
  then use read-only `reconcile`. Never retry the whole batch to recover one click.

## Archive and report

Verify download provenance against the exact project/queue entry, then `archive`
the completed MP4 and matching tracking JSON. Different trajectories stay separate.
The archive normalizes only the working JSON name and retains the original. Use
`preprocess` to feed the existing frame extractor and camera converter with all frames.

Report planned, saved, submitted, Delivered and archived counts separately, the exact
next task, unresolved intents, and validation actually performed. Container/schema
checks are not full decoding or geometric verification. Keep account details,
screenshots, browser profiles and current progress out of version control.
