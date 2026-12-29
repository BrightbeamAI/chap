"""
What the programs of the course share: a workspace to work in, and a way to read its log.

    from workspace import Workspace, refused, step

    shop = Workspace("wsp_lamp_shop", profiles=["core/1.0", "review/1.0"])
    maya = shop.join("human:maya", role="owner")          # the first one in opens it
    drafter = shop.join("agent:drafter", role="drafter")

    task = maya.call("task.create", assignee="agent:drafter", kind="reply", input={"order": 2184})

maya and drafter are Participants from the client library. Whatever they do goes
through call(method, **params). It returns the coordinator's answer, or raises a
ChapError that says why the coordinator turned the call down.

Put --wire behind a program that makes its Workspace here, and it prints every
message on its way to the coordinator, and every answer on its way back.
"""
import json
import sys

from chap_coordinator import Coordinator
from chap_coordinator.client import ChapError, Participant


class Workspace:
    """A workspace, on a coordinator that runs inside this program."""

    def __init__(self, name, profiles=("core/1.0",), coordinator=None, **settings):
        self.name = name
        self.settings = {"profiles": list(profiles), **settings}
        self.coordinator = coordinator or Coordinator()
        self.owner = None
        if "--wire" in sys.argv:
            print_the_wire(self.coordinator)

    def join(self, uri, role, signer=None):
        """Let somebody in. The first word of a name says what they are: human, agent, service."""
        who = Participant(self.coordinator, self.name, uri, signer)
        if self.owner is None:
            who.call("workspace.create", **self.settings)
            self.owner = who
        who.join(uri.split(":")[0], role)       # participant.join, with a key if there is a signer
        return who

    def outsider(self, uri):
        """Somebody who hasn't joined, or not yet."""
        return Participant(self.coordinator, self.name, uri)

    # -- looking at what has happened -------------------------------------------------

    def task(self, task_id):
        """The task as the coordinator has it now: its state, its assignee, its output."""
        return self.coordinator.get_workspace(self.name).tasks[task_id]

    def entries(self, **wanted):
        """The log, or only the entries you want: method=, task_id=, outcome=, **{"from": ...}."""
        return self.owner.call("audit.read", filter=wanted)["entries"]

    def print_log(self, first=0):
        """One line for each entry: its number, who called, which call it was, and what it said."""
        print("\nThe log")
        for entry in self.entries()[first:]:
            call = call_in(entry)
            words = "refused" if "outcome" in entry else in_short(call["params"])
            who = call["params"].get("from", "")
            print(f"  {entry['seq']:3}  {who:19} {call['method']:24} {words}".rstrip())


def call_in(entry):
    """The call that a log entry keeps. A refused call is kept as well, under another name."""
    return entry.get("envelope") or entry["request"]


def in_short(said):
    """A few words for what a call said, taken from its parameters."""
    if "assignee" in said:
        return f"{said.get('kind', 'task')}, for {said['assignee']}"
    if "profiles" in said:
        return " ".join(name.split("/")[0] for name in said["profiles"])
    for field in ("rationale", "reason", "comment", "question", "answer", "answer_option", "vote",
                  "summary", "output", "uri", "role", "label", "to"):
        if said.get(field):
            words = ", ".join(said[field]) if isinstance(said[field], list) else str(said[field])
            return words if len(words) < 60 else words[:57] + "..."
    return ""


def refused(who, method, **params):
    """Make a call that the coordinator should turn down, and print its reason."""
    try:
        who.call(method, **params)
    except ChapError as why:
        print("  refused:", why)
        return why
    raise SystemExit(f"{method} was accepted, and this program expected a refusal.")


_steps = 0


def step(text):
    """A heading for what comes next, in the code and in what it prints."""
    global _steps
    _steps += 1
    print(f"\n{_steps}. {text}")


def print_the_wire(coordinator):
    """From now on, print each message and its answer as JSON."""
    dispatch = coordinator.dispatch

    def printing(message):
        answer = dispatch(message)
        print("\n  -> to the coordinator\n" + json.dumps(message, indent=2, ensure_ascii=False))
        print("  <- its answer\n" + json.dumps(answer, indent=2, ensure_ascii=False))
        return answer

    coordinator.dispatch = printing
