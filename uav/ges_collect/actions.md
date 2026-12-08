# Writing and recovering browser actions

Actions are trusted local Python modules. They expose
`run(page, task, context)` using Playwright's synchronous API. `page` is already
bound to the explicitly selected target, with a 15-second default timeout.

`task` contains `id`, `scene`, the relative `esp` path, `esp_sha256`, and `render`
(`width`, `height`, `fps`, `start`, `end`, `frames`, `format`, `tracking`). `context`
contains the absolute `esp` path, `evidence_dir`, operation, account alias, prior
`project_id` / `queue_id`, and whether this is a reconciliation. It contains no
credentials. Do not print cookies, browser storage or account tokens.

## Implement stages against the live UI

1. `inspect` captures text, HTML and a screenshot. Check the File menu/account
   indicator and verify that the intended account is signed in. The `--account`
   argument is only a local label; the tool cannot establish Google identity from it.
2. **save**: search the fully loaded project directory for the exact task name.
   If a unique existing project is proven to use the same original ESP and settings,
   open/reuse it. Otherwise import `context["esp"]` via the actual file chooser,
   verify the loaded camera path/settings, and save under `task["id"]`. Reject
   unknown existing projects or automatic `(2)` suffixes. Do not submit in this stage.
3. **submit**: open the saved unique project ID, verify the exact name and all render
   settings, MP4 output, Global tracking, and visible attribution. Fully inspect the
   cloud queue for an existing same-name task **before clicking**. Ambiguity, quota,
   or unknown duplicates stop the stage. Submit once, then confirm a unique task ID
   with Queued/Running/Delivered status. Preserve evidence before and after the click.
4. **delivered**: inspect the recorded queue ID; return only when Delivered. Export
   Global tracking from the verified project and download its MP4. When still
   Queued/Running, leave the stage pending and later use a read-only reconciliation.

Use locator uniqueness checks, read back edited settings, and trigger the real
blur/Enter events required by the UI. Never use generic JavaScript to bypass saving
or call undocumented Google APIs. Importing a file uses Playwright
`expect_file_chooser()` / `set_files(context["esp"])` or a verified file input.
Keep screenshots and relevant queue/project observations in `context["evidence_dir"]`.

Return a dictionary with **observed** values (not configured or invented IDs):

| Field | Required |
| --- | --- |
| `name` | Exact task ID for every stage |
| `project_id` | Unique ID read from the saved project |
| `evidence` | Description of what was checked, with relevant local evidence files |
| `queue_id` | Unique cloud queue task ID for submit/delivered |
| `queue_status` | `Queued`, `Running`, or `Delivered`; delivery requires `Delivered` |

The wrapper validates the result schema and ID continuity, not the truth of arbitrary
action code. If the UI does not expose a unique ID or project provenance cannot be
established, stop and report the missing evidence instead of synthesizing an ID.

## Reconcile ambiguous results

After a timeout, inspect the page and `tasks/TASK.json`. Write a **read-only** action
that checks whether the pending operation actually succeeded. Invoke the same stage:

```sh
python -m uav.ges_collect reconcile --work outputs/ges-demo --task 0005_45_60 --operation submit --target TARGET_ID --account primary --script outputs/ges-demo/verify_submission.py
```

If it succeeded, return the normal evidence dictionary. If the fully loaded UI
proves the save/submission never happened, return
`{"absent": True, "name": task["id"], "evidence": "...actual absence checks..."}`.
This clears only the pending intent; the previous state remains. An unloaded queue
or failed request is not absence. A delivery check cannot clear an earlier submission.
For unknown duplicates or unresolved status, raise an exception and preserve the intent.

The module executes only one selected task/stage per invocation. An agent can loop
over the explicit plan with these commands, stopping at the first unresolved task.
State is shared across browser sessions; reconnection never resets a submitted task.
An already-started task is bound to its original account alias. New planned tasks
may use another user-authorized account after its identity is verified.
