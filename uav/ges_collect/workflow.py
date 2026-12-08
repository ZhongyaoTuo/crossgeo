"""Journalled browser actions. Action scripts supply current-UI selectors and evidence."""
import types
import uuid
from pathlib import Path

from .browser import connect, require_ges
from .state import Store, digest, lock, now, write


TRANSITIONS = {"save": ("planned", "saved"), "submit": ("saved", "submitted"),
               "delivered": ("submitted", "delivered")}


def load_action(path):
    path = Path(path).resolve()
    module = types.ModuleType("crossgeo_local_action")
    module.__file__ = str(path)
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), module.__dict__)
    if not callable(getattr(module, "run", None)):
        raise ValueError("Action must define run(page, task, context) and return evidence.")
    return module.run


def validate_result(operation, result, task, journal):
    if not isinstance(result, dict) or result.get("name") != task["id"]:
        raise ValueError("Action must confirm the exact planned project/render name.")
    if not isinstance(result.get("evidence"), str) or not result["evidence"].strip():
        raise ValueError("Action must describe the observed UI evidence.")
    if not isinstance(result.get("project_id"), str) or not result["project_id"].strip():
        raise ValueError("Missing observed unique project ID.")
    if operation != "save" and result["project_id"] != journal["project_id"]:
        raise ValueError("Project ID differs from the saved project.")
    if operation in {"submit", "delivered"}:
        if not isinstance(result.get("queue_id"), str) or not result["queue_id"].strip():
            raise ValueError("Missing observed queue task ID.")
        allowed = {"Delivered"} if operation == "delivered" else {"Queued", "Running", "Delivered"}
        if result.get("queue_status") not in allowed:
            raise ValueError("Queue status is not a confirmed success state.")
        if operation == "delivered" and result["queue_id"] != journal["queue_id"]:
            raise ValueError("Queue ID differs from the submitted task.")


def complete(store, task_id, journal, operation, result):
    validate_result(operation, result, store.task(task_id), journal)
    journal["state"] = TRANSITIONS[operation][1]
    journal["project_id"] = result["project_id"]
    if "queue_id" in result:
        journal["queue_id"] = result["queue_id"]
    journal["pending"] = None
    journal["events"].append({"time": now(), "operation": operation, "result": result})
    store.save(task_id, journal)


def perform(root, repo, task_id, operation, endpoint, target, account, action, reconcile=False):
    """One action per invocation; never retry a save/submit after ambiguous failure.

    `account` is a local alias verified by the agent against the current UI, not a login.
    Reconcile actions only inspect the UI and return confirmation or `absent: true`.
    """
    with lock(root):
        store = Store(root)
        task = store.task(task_id)
        esp = store.verify_source(repo, task_id)
        journal = store.journal(task_id)
        before, _ = TRANSITIONS[operation]
        if journal["state"] != before:
            raise ValueError(f"{operation} requires {before}; current state is {journal['state']}")
        pending = journal.get("pending")
        if reconcile:
            if not pending or pending["operation"] != operation:
                raise ValueError("No matching pending action to reconcile.")
        elif pending:
            raise ValueError("Unresolved action: inspect the UI and use reconcile before continuing.")
        owner = journal.get("account")
        if owner and owner != account:
            raise ValueError("This task belongs to a different account alias; finish it with its original account.")
        # Load trusted local code before writing an intent; syntax/import errors have no UI effects.
        run = load_action(action)
        evidence = store.root / "evidence" / task_id / uuid.uuid4().hex
        evidence.mkdir(parents=True)
        (evidence / "action.py").write_bytes(Path(action).read_bytes())
        context = {"esp": str(esp), "evidence_dir": str(evidence), "operation": operation,
                   "account": account, "project_id": journal.get("project_id"),
                   "queue_id": journal.get("queue_id"), "reconcile": reconcile}
        with connect(endpoint, target) as page:
            require_ges(page)
            page.screenshot(path=str(evidence / "before.png"))
            if not reconcile:
                journal["account"] = account
                journal["pending"] = {"operation": operation, "time": now(), "account": account,
                                      "target": target, "evidence_dir": str(evidence),
                                      "action_sha256": digest(action)}
                store.save(task_id, journal)
            try:
                result = run(page, task, context)
                page.screenshot(path=str(evidence / "after.png"))
                if reconcile and isinstance(result, dict) and result.get("absent") is True:
                    if operation == "delivered":
                        raise ValueError("A submitted task cannot be reset by declaring delivery absent.")
                    if result.get("name") != task_id or not result.get("evidence"):
                        raise ValueError("Absence must be explicitly verified in the fully loaded UI.")
                    journal["events"].append({"time": now(), "operation": "reconciled_absent",
                                              "result": result, "evidence_dir": str(evidence)})
                    journal["pending"] = None
                    store.save(task_id, journal)
                else:
                    validate_result(operation, result, task, journal)
                    result["evidence_dir"] = str(evidence)
                    complete(store, task_id, journal, operation, result)
                write(evidence / "result.json", result)
            except Exception as exc:
                # Intent remains unresolved, including when the cloud accepted a click before timeout.
                write(evidence / "error.json", {"type": type(exc).__name__, "message": str(exc)})
                raise
        return {"id": task_id, "state": journal["state"], "pending": journal.get("pending")}
