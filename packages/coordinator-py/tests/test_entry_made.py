"""
An accepted call can make something that the coordinator gives an id. The call
cannot hold that id, so its entry on the log names it under ``made``
(SPECIFICATION 10.1). The chain link covers the call alone, so a verifier from
before 0.3.7 still verifies the chain. Mirror of
``packages/coordinator/tests/entry_made.test.ts``.
"""
from __future__ import annotations

import json
import sqlite3

import pytest

from chap_coordinator import Coordinator, CoordinatorOptions
from chap_coordinator.audit import link_hash
from chap_coordinator.storage.sqlite import SqliteStore

PROFILES = ["core/1.0", "review/1.0", "whisper/1.0", "deliberation/1.0", "handoff/1.0",
            "control/1.0", "routing/1.0", "modes/1.0", "audit-scitt/1.0"]
ANA, BEN, BOT, OTHER = "human:ana", "human:ben", "agent:bot", "agent:other"


class Desk:
    """A coordinator with one workspace, and the calls these tests send it."""

    def __init__(self, **options):
        self.coord, self.n = Coordinator(CoordinatorOptions(enable_chain=True, **options)), 0

    def send(self, method, sender, **params):
        self.n += 1
        answer = self.coord.dispatch({"jsonrpc": "2.0", "id": str(self.n), "method": method,
                                      "params": {"workspace": "wsp_made", "from": sender, **params}})
        assert "result" in answer, f"{method}: {answer.get('error')}"
        return answer["result"]

    def entries(self):
        return self.send("audit.read", ANA)["entries"]


def make_everything(desk):
    """Makes one of everything the coordinator gives an id, and says which id each call was answered with."""
    send, made = desk.send, []
    send("workspace.create", ANA, profiles=PROFILES)
    for uri in (ANA, BEN, BOT, OTHER):
        send("participant.join", uri, type=uri.split(":")[0])

    def task(mode="production"):
        tid = send("task.create", ANA, assignee=BOT, kind="draft", input={}, mode=mode,
                   routing_hints={"criticality": "low"})["task_id"]
        made.append(("task.create", {"task_id": tid}))
        return tid

    reviewed = task("trial")
    send("task.complete", BOT, task_id=reviewed, output={"body": "one"})
    made.append(("decide.override", {"artefact_id": send(
        "decide.override", BEN, task_id=reviewed, rationale="It says two.",
        diff=[{"op": "replace", "path": "/body", "value": "two"}])["override_artefact_id"]}))
    live = task()
    made.append(("whisper.ask", {"whisper_id": send(
        "whisper.ask", BOT, to=[ANA], task_id=live, question="Which one?", options=[{"id": "a", "label": "A"}],
        deadline_ms=60_000, default_if_lapsed="a")["whisper_id"]}))
    made.append(("handoff.propose", {"handoff_id": send(
        "handoff.propose", BOT, to=OTHER, tasks=[{"task_id": live}])["handoff_id"]}))
    made.append(("deliberate.open", {"deliberation_id": send(
        "deliberate.open", ANA, to=[ANA, BEN], question="Ship it?", rule="all_approve")["deliberation_id"]}))
    made.append(("control.snapshot", {"artefact_id": send("control.snapshot", ANA)["snapshot_artefact_id"]}))
    made.append(("task.route", {"artefact_id": send(
        "task.route", ANA, task_id=live, candidates=[BOT, OTHER])["decision_artefact"]}))
    made.append(("review.depth", {"artefact_id": send("review.depth", ANA, task_id=live)["decision_artefact"]}))
    made.append(("escalate.auto", {"artefact_id": send("escalate.auto", ANA, task_id=live)["decision_artefact"]}))
    made.append(("control.supersede", {"task_id": send(
        "control.supersede", ANA, task_id=live, reason="Asked again.",
        successor_task={"kind": "draft", "assignee": BOT, "input": {}})["new_task_id"]}))
    stuck = task()
    made.append(("escalate.raise", {"task_id": send(
        "escalate.raise", BOT, original_task_id=stuck, reason="Needs a person.",
        new_task={"kind": "draft", "assignee": BEN, "input": {}})["new_task_id"]}))
    return made


def test_an_entry_names_what_its_call_made_and_no_other_entry_has_the_field():
    desk = Desk()
    made = make_everything(desk)
    log = desk.entries()
    assert [(e["envelope"]["method"], e["made"]) for e in log if "made" in e] == made
    methods = {method for method, _ in made}
    assert len(methods) == 11, "every method that makes something is here"
    assert not [e for e in log if "made" not in e and e["envelope"]["method"] in methods]


def test_tasks_finished_in_another_order_are_still_told_apart():
    desk = Desk()
    desk.send("workspace.create", ANA, profiles=["core/1.0"])
    for uri in (ANA, BOT):
        desk.send("participant.join", uri, type=uri.split(":")[0])
    ids = [desk.send("task.create", ANA, assignee=BOT, kind="draft", input={"title": t})["task_id"]
           for t in ("first", "second", "third")]
    for tid in reversed(ids):
        desk.send("task.complete", BOT, task_id=tid, output={})
    titles = {e["made"]["task_id"]: e["envelope"]["params"]["input"]["title"] for e in desk.entries() if "made" in e}
    assert [titles[t] for t in ids] == ["first", "second", "third"]


def test_the_chain_link_covers_the_call_alone():
    desk = Desk()
    make_everything(desk)
    head = "sha256:" + "0" * 64
    for e in desk.entries():
        assert e["prev_hash"] == head
        head = link_hash(e["envelope"], head)
    assert desk.send("audit.verify_chain", ANA)["status"] == "verified"
    assert desk.send("workspace.describe", ANA)["evidence_head"] == head


def test_a_repeated_task_create_made_nothing_and_adds_no_entry():
    desk = Desk()
    desk.send("workspace.create", ANA, profiles=["core/1.0"])
    for uri in (ANA, BOT):
        desk.send("participant.join", uri, type=uri.split(":")[0])
    call = {"assignee": BOT, "kind": "draft", "input": {}, "idempotency_key": "once"}
    tid = desk.send("task.create", ANA, **call)["task_id"]
    assert desk.send("task.create", ANA, **call)["task_id"] == tid
    assert [e["made"] for e in desk.entries() if "made" in e] == [{"task_id": tid}]


@pytest.mark.parametrize("before", [False, True], ids=["as written", "from before the field"])
def test_a_store_keeps_the_field_and_a_log_from_before_it_still_loads(tmp_path, before):
    path = str(tmp_path / "chap.db")
    first = Desk(store=SqliteStore(path))
    make_everything(first)
    log = first.entries()
    if before:
        db = sqlite3.connect(path)
        for seq, text in db.execute("SELECT seq, data FROM chap_entries").fetchall():
            entry = {k: v for k, v in json.loads(text).items() if k != "made"}
            db.execute("UPDATE chap_entries SET data = ? WHERE seq = ?", (json.dumps(entry), seq))
        db.commit()
        db.close()
        log = [{k: v for k, v in e.items() if k != "made"} for e in log]
    second = Desk(store=SqliteStore(path))
    assert second.entries() == log
    assert second.send("audit.verify_chain", ANA)["status"] == "verified"

