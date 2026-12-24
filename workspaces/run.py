"""
Run a workspace design and print what goes on the record.

    python workspaces/run.py                 the designs there are
    python workspaces/run.py council         one design, step by step
    python workspaces/run.py council --log   the audit log it leaves, as JSON

Works from a clone with Python alone, or with chap-coordinator installed. A
design is a JSON file in this directory. README.md says what each part is for.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

if sys.version_info < (3, 10):
    raise SystemExit(f"CHAP needs Python 3.10 or newer. This is {sys.version_info.major}.{sys.version_info.minor}.")

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "packages" / "coordinator-py"))

from chap_coordinator import Coordinator, CoordinatorOptions  # noqa: E402


def calls(design: dict):
    """Every call of a design in order: the workspace, its members, the charter, the steps."""
    settings, members = design["workspace"], design["participants"]
    workspace, owner = settings["workspace"], design["charter"]["owner"]
    yield {"does": "The workspace opens with its profiles.", "method": "workspace.create",
           "params": {"from": members[0]["uri"], **settings}}
    for m in members:
        rest = {k: v for k, v in m.items() if k != "uri"}
        yield {"does": f"{m['uri']} joins as {m['role']}.", "method": "participant.join",
               "params": {"workspace": workspace, "from": m["uri"], **rest}}
    # A review opens on any task in trial mode, so where the ceiling is below
    # production the owner records the charter in shadow mode.
    mode = {} if settings["mode_ceiling"] == "production" else {"mode": "shadow"}
    yield {"does": "The owner opens a task for the charter.", "method": "task.create", "as": "charter",
           "params": {"workspace": workspace, "from": owner, "kind": "charter", "assignee": owner,
                      "input": {"workspace_kind": design["kind"]}, **mode}}
    yield {"does": "The owner puts the charter on the record.", "method": "task.complete",
           "params": {"workspace": workspace, "from": owner, "task_id": "$charter.task_id",
                      "output": design["charter"]}}
    for step in design["steps"]:
        yield {**step, "params": {"workspace": workspace, "from": step["who"], **step["params"]}}


def fill(value, results: dict):
    """A value with each "$name.field" replaced by that field of the named call's result."""
    if isinstance(value, str) and value.startswith("$"):
        name, field = value[1:].split(".", 1)
        return results[name][field]
    if isinstance(value, list):
        return [fill(v, results) for v in value]
    if isinstance(value, dict):
        return {k: fill(v, results) for k, v in value.items()}
    return value


def run(design: dict, say=lambda line: None) -> Coordinator:
    """Run a design on a new coordinator, whose ids and clock are fixed so each run leaves the same log."""
    coord = Coordinator(CoordinatorOptions(deterministic_ids=True, deterministic_clock=True, enable_chain=True))
    results: dict = {}
    for n, call in enumerate(calls(design), start=1):
        answer = coord.dispatch({"jsonrpc": "2.0", "id": str(n), "method": call["method"],
                                 "params": fill(copy.deepcopy(call["params"]), results)})
        code = answer.get("error", {}).get("code")
        if code != call.get("refused"):
            raise SystemExit(f"step {n}, {call['method']}: {json.dumps(answer.get('error', answer))}")
        if "as" in call:
            results[call["as"]] = answer["result"]
        say(f"{n:3}  {call['method']:22} {call['does']}" + (f"  [{code}]" if code else ""))
    return coord


def main(args: list[str]) -> None:
    names = [a for a in args if not a.startswith("-")]
    if not names:
        for path in sorted(HERE.glob("*.json")):
            design = json.loads(path.read_text(encoding="utf-8"))
            print(f"{design['kind']:15} {design['job']}")
        return
    path = HERE / f"{names[0]}.json"
    if not path.exists():
        raise SystemExit(f"no design called {names[0]}. Run without a name to list them.")
    design = json.loads(path.read_text(encoding="utf-8"))
    log = "--log" in args
    coord = run(design, say=(lambda line: None) if log else print)
    workspace = design["workspace"]["workspace"]
    if log:
        entries = coord.dispatch({"jsonrpc": "2.0", "id": "log", "method": "audit.read",
                                  "params": {"workspace": workspace,
                                             "from": design["participants"][0]["uri"]}})["result"]["entries"]
        print(json.dumps(entries, indent=2, ensure_ascii=False))
        return
    held = coord.get_workspace(workspace)
    print(f"\n{len(held.audit)} entries on the record. Chain head {held.chain_head}")


if __name__ == "__main__":
    main(sys.argv[1:])
