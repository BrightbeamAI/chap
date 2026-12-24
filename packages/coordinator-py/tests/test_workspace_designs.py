"""
The workspace designs in workspaces/, run on this reference.

Each design's expected entries and chain head are compared with what the run
leaves. The TypeScript suite reads the same files, so the same calls leave the
same log on both coordinators.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
DESIGNS = sorted((ROOT / "workspaces").glob("*.json"))
_spec = importlib.util.spec_from_file_location("chap_workspace_run", ROOT / "workspaces" / "run.py")
runner = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runner)


def _load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_there_is_a_design_for_each_kind():
    assert {p.stem for p in DESIGNS} == {
        "studio", "control-room", "council", "exchange", "arena", "commons", "guild", "rehearsal-hall"}


@pytest.mark.parametrize("path", DESIGNS, ids=lambda p: p.stem)
def test_a_design_leaves_the_log_it_says(path):
    design = _load(path)
    assert design["kind"] == path.stem
    coord = runner.run(design)
    workspace = design["workspace"]["workspace"]
    ws = coord.get_workspace(workspace)
    assert {"entries": len(ws.audit),
            "refusals": sum(e.outcome is not None for e in ws.audit),
            "evidence_head": ws.chain_head} == design["expected"]
    check = coord.dispatch({"jsonrpc": "2.0", "id": "v", "method": "audit.verify_chain",
                            "params": {"workspace": workspace, "from": design["participants"][0]["uri"]}})
    assert check["result"]["ok"] is True, check


@pytest.mark.parametrize("path", DESIGNS, ids=lambda p: p.stem)
def test_every_step_names_a_member_and_a_method_the_workspace_serves(path):
    design = _load(path)
    members = {m["uri"] for m in design["participants"]}
    catalogue = _load(ROOT / "schemas/profiles/chap-methods.schema.json")["examples"][0]["methods"]
    served = set(design["workspace"]["profiles"]) | {"audit-scitt/1.0"}
    for step in design["steps"]:
        assert step["who"] in members
        assert catalogue[step["method"]]["since"] in served, step["method"]
    assert design["charter"]["owner"] in members
    assert {a["uri"] for a in design["charter"]["agents"]} == {m for m in members if m.startswith("agent:")}


def test_the_rehearsal_names_the_record_it_replays():
    replays = _load(ROOT / "workspaces/rehearsal-hall.json")["charter"]["replays"]
    control_room = _load(ROOT / "workspaces/control-room.json")
    assert replays == {"workspace": control_room["workspace"]["workspace"],
                       "evidence_head": control_room["expected"]["evidence_head"]}


def test_the_guide_lists_the_profiles_each_design_switches_on():
    guide = (ROOT / "workspaces/README.md").read_text(encoding="utf-8")
    for path in DESIGNS:
        design = _load(path)
        rows = [line for line in guide.splitlines() if line.startswith("| [") and f"({path.name})" in line]
        assert len(rows) == 1, f"{path.name}: {len(rows)} rows in the guide"
        listed = {c.strip("`") for c in rows[0].split("|")[3].replace(",", " ").split() if c.startswith("`")}
        assert listed == {p.split("/")[0] for p in design["workspace"]["profiles"]} - {"core"}, path.name


@pytest.mark.parametrize("path", DESIGNS, ids=lambda p: p.stem)
def test_a_design_follows_its_schema(path):
    jsonschema = pytest.importorskip("jsonschema")
    if not hasattr(jsonschema, "Draft202012Validator"):
        pytest.skip("this jsonschema is older than 4.0 and has no Draft 2020-12 validator")
    schema = _load(ROOT / "schemas/workspaces/chap-workspace-design.schema.json")
    jsonschema.Draft202012Validator(schema).validate(_load(path))
