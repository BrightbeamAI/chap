"""
Film 20. The last kitchen on the list: five questions for a design

A design is a small file. It says what the job is and who answers for it, who
takes part, which profiles are on, how far the agent may go, and who does the
checking. This program runs one, step by step, and prints the log it leaves,
before anybody's bread depends on it.

Open food_bank.json beside this file and read the two together.

    python 20_food_bank.py                      the food bank
    python 20_food_bank.py my_design.json       one of your own
"""
import json
import sys
from pathlib import Path

from chap_coordinator import Coordinator
from chap_coordinator.client import ChapError, Participant

file = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("food_bank.json")
design = json.loads(file.read_text("utf-8"))
name = design["workspace"]["workspace"]
coordinator = Coordinator(enable_chain=True)
answers = {}            # what the steps have given back, by the name after "as"


def fill_in(value):
    """In the file, "$share.task_id" stands for the task_id that the step "share" gave back."""
    if isinstance(value, dict):
        return {key: fill_in(inner) for key, inner in value.items()}
    if isinstance(value, list):
        return [fill_in(inner) for inner in value]
    if isinstance(value, str) and value.startswith("$"):
        step, field = value[1:].split(".", 1)
        return answers[step][field]
    return value


def call(who, method, params):
    return Participant(coordinator, name, who).call(method, **fill_in(params))


# Who takes part, and in what kind of workspace.
opens_it = design["participants"][0]["uri"]
call(opens_it, "workspace.create", design["workspace"])
for person in design["participants"]:
    call(person["uri"], "participant.join", {"type": person["type"], "role": person["role"]})

# The charter goes on the log before any of the work, so that whoever comes later
# can read what was agreed.
charter = design["charter"]
# In trial every task waits for a review, this one too. So where the ceiling is lower
# than production, the owner writes the charter in shadow.
mode = {} if design["workspace"].get("mode_ceiling") == "production" else {"mode": "shadow"}
answers["charter"] = call(charter["owner"], "task.create", {
    "kind": "charter", "assignee": charter["owner"],
    "input": {"workspace_kind": design["kind"]}, **mode})
call(charter["owner"], "task.complete", {"task_id": "$charter.task_id", "output": charter})

# One morning of the work.
for step in design["steps"]:
    expected = step.get("refused")                  # a design can expect a refusal
    try:
        answers[step.get("as")] = call(step["who"], step["method"], step["params"])
    except ChapError as why:
        if why.code != expected:
            raise
    else:
        if expected:
            raise SystemExit(f"{step['method']} was accepted, and the design expected a refusal.")
    print(f"{step['who'].split(':')[1]:8} {step['does']}")

print("\nThe log")
for entry in coordinator.get_workspace(name).audit:
    said = entry.envelope or entry.request
    print(f"  {entry.seq:3}  {said['params']['from']:14} {said['method']}")

# Try this
#
# - Add a second kitchen to the participants, and a delivery to it to the steps.
# - Answer the five questions for a job of your own, and write them into a copy of
#   food_bank.json. There are designs for eight kinds of workspace to start from,
#   and this program runs those as well:
#   https://github.com/BrightbeamAI/chap/tree/main/workspaces
