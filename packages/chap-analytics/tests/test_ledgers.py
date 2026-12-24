"""
The ledgers: one row per signal, each linked back to its entry in the chain.

The workspace here is small and deliberate. A contributor submits work with
the help of an assistant and joins with a consent basis; a reviewer sends it
back with a reason and is asked why; the second version is approved on new
evidence. An agent's draft is edited with a proposed scope, another agent's
draft is edited with none, one piece of work is declined and one review is
recused. Ratings, advice, votes, outcomes and failures follow. Each row the
ledgers hold is checked against what was recorded, and every row is checked
against the chain.
"""
from __future__ import annotations

import copy
import hashlib
import json

import pandas as pd
import pytest

pytest.importorskip("chap_coordinator", reason="the fixtures drive a real coordinator")

from chap_coordinator import Coordinator, CoordinatorOptions  # noqa: E402
from chap_coordinator.audit import entry_record as coord_entry_record  # noqa: E402
from chap_coordinator.audit import link_hash as coord_link_hash  # noqa: E402
from chap_coordinator.canonical import content_hash as coord_content_hash  # noqa: E402

from chap_analytics import from_coordinator, frames, ledgers, sample, schema  # noqa: E402
from chap_analytics._canonical import content_hash, entry_record, link_hash  # noqa: E402
from chap_analytics.load import Chain  # noqa: E402
from older_logs import before_made  # noqa: E402

PROFILES = ["core/1.0", "review/1.0", "whisper/1.0", "deliberation/1.0",
            "control/1.0", "audit-scitt/1.0"]


class Driver:
    """Calls a chained coordinator and raises on refusal, so a broken fixture fails loudly."""

    def __init__(self, workspace: str):
        self.workspace = workspace
        self.coord = Coordinator(CoordinatorOptions(default_profiles=PROFILES, enable_chain=True,
                                                    deterministic_clock=True))

    def __call__(self, method, params=None, actor="service:desk"):
        res = self.coord.dispatch({"jsonrpc": "2.0", "id": method, "method": method,
                                   "params": {"workspace": self.workspace, "from": actor,
                                              **(params or {})}})
        if "error" in res:
            raise AssertionError(f"{method} refused: {res['error']}")
        return res.get("result", {})

    def attempt(self, method, params=None, actor="service:desk"):
        """A call expected to be refused: returns the error."""
        res = self.coord.dispatch({"jsonrpc": "2.0", "id": method, "method": method,
                                   "params": {"workspace": self.workspace, "from": actor,
                                              **(params or {})}})
        assert "error" in res, f"{method} was accepted"
        return res["error"]

FLAGS = ["attributable", "timed", "linked", "reasoned", "grounded",
         "consented", "scoped", "comparable"]

V1 = {"entry": "IR-028", "label": "Trial", "sources": ["https://vendor.example/bench"],
      "assisted_by": {"app": "desk-assistant", "model": "model-a", "harness": "radar-mcp 1.4.0"}}
V2 = {"entry": "IR-028", "label": "Trial",
      "sources": ["https://vendor.example/bench", "https://eval.example/repeat"],
      "assisted_by": {"app": "desk-assistant", "model": "model-a", "harness": "radar-mcp 1.4.0"}}
AGENT_DRAFT = {"entry": "IR-041", "label": "Use", "sources": ["https://press.example/release"],
               "assisted_by": {"model": "model-b", "harness": "triage 0.2.0"}}


@pytest.fixture(scope="module")
def built():
    d = Driver("wsp_ledgers")
    d("workspace.create", {"profiles": PROFILES}, actor="service:desk")
    d("participant.join", {"type": "service", "role": "desk"}, actor="service:desk")
    d("participant.join", {"type": "human", "role": "contributor",
                           "consent": {"basis": "Charter 4.2", "at": "2026-06-01"}},
      actor="human:c1")
    d("participant.join", {"type": "human", "role": "reviewer",
                           "consent": "Charter 4.2"}, actor="human:r1")
    d("participant.join", {"type": "human", "role": "editor"}, actor="human:r2")
    d("participant.join", {"type": "agent", "role": "assistant"}, actor="agent:a1")
    d("participant.join", {"type": "service", "role": "publisher"}, actor="service:publisher")
    ids = {}

    def task(kind, assignee):
        return d("task.create", {"kind": kind, "assignee": assignee, "review_required": True,
                                 "input": {"entry": "IR-028"}}, actor="service:desk")["task_id"]

    # A contribution sent back with a reason, the reason asked for, then approved.
    t = ids["contribution"] = task("label_change", "human:c1")
    d("task.complete", {"task_id": t, "output": V1}, actor="human:c1")
    d("review.request", {"task_id": t, "artefact": V1, "to": ["human:r1"]}, actor="service:desk")
    d("decide.reject", {"task_id": t, "request_revision": True,
                        "comment": "Only the vendor's own benchmark supports the move.",
                        "tags": ["source-not-independent"]}, actor="human:r1")
    w = d("whisper.ask", {"task_id": t, "to": ["human:r1"],
                          "question": "What in the evidence decided it?",
                          "deadline_ms": 86_400_000, "default_if_lapsed": "no_answer"},
          actor="service:desk")["whisper_id"]
    d("whisper.answer", {"whisper_id": w, "answer": "The benchmark is published by the vendor it ranks."},
      actor="human:r1")
    d("task.complete", {"task_id": t, "output": V2}, actor="human:c1")
    d("review.request", {"task_id": t, "artefact": V2, "to": ["human:r1"]}, actor="service:desk")
    d("decide.approve", {"task_id": t, "comment": "A public evaluation repeats the result.",
                         "tags": ["evidence-added"], "evidence": ["https://eval.example/repeat"]},
      actor="human:r1")

    # An agent's draft edited, with a proposed scope and what the edit rests on.
    t = ids["scoped_edit"] = task("label_change", "agent:a1")
    d("task.complete", {"task_id": t, "output": AGENT_DRAFT}, actor="agent:a1")
    d("review.request", {"task_id": t, "artefact": AGENT_DRAFT, "to": ["human:r2"]},
      actor="service:desk")
    d("decide.override", {"task_id": t, "diff": [{"op": "replace", "path": "/label", "value": "Evaluate"}],
                          "rationale": "Conditions narrowed to what the evidence shows.",
                          "tags": ["scope-narrowed"], "intent_preserved": True,
                          "scope": {"who": "this entry", "when": "next edition", "what": "IR-041"},
                          "evidence": ["https://eval.example/independent"]}, actor="human:r2")

    # An agent's draft edited, with no assistant recorded and no scope.
    t = ids["bare_edit"] = task("new_entry", "agent:a1")
    bare = {"entry": "IR-099", "label": "Watch"}
    d("task.complete", {"task_id": t, "output": bare}, actor="agent:a1")
    d("review.request", {"task_id": t, "artefact": bare, "to": ["human:r1"]}, actor="service:desk")
    d("decide.override", {"task_id": t, "diff": [{"op": "add", "path": "/note", "value": "x"}],
                          "rationale": "Adds the condition.", "intent_preserved": False},
      actor="human:r1")

    # Declined, and recused.
    t = ids["declined"] = task("correction", "human:c1")
    d("task.complete", {"task_id": t, "output": {"entry": "IR-007"}}, actor="human:c1")
    d("review.request", {"task_id": t, "artefact": {"entry": "IR-007"}, "to": ["human:r2"]},
      actor="service:desk")
    d("decide.reject", {"task_id": t, "comment": "Out of the Radar's scope."}, actor="human:r2")
    t = ids["recused"] = task("correction", "human:c1")
    d("task.complete", {"task_id": t, "output": {"entry": "IR-008"}}, actor="human:c1")
    d("review.request", {"task_id": t, "artefact": {"entry": "IR-008"}, "to": ["human:r2"]},
      actor="service:desk")
    d("abstain.declare", {"task_id": t, "reason": "I proposed the entry.",
                          "category": "conflict_of_interest"}, actor="human:r2")
    # A review rating on the contribution, and a triage agent's advice on it.
    c = ids["contribution"]
    t = ids["rating"] = d("task.create", {"kind": "review_rating", "assignee": "human:r2",
                                          "input": {"judges": c, "criterion": "evidence-sufficiency"}},
                          actor="service:desk")["task_id"]
    d("task.complete", {"task_id": t, "output": {
        "assessment": "partly-sufficient", "confidence": "0.7",
        "reason": "One independent source; the second repeats the vendor's figure.",
        "sources": ["https://eval.example/repeat"], "tags": ["source-not-independent"]}},
      actor="human:r2")
    t = ids["advice"] = d("task.create", {"kind": "triage_advice", "assignee": "agent:a1",
                                          "input": {"judges": c, "criterion": "route"}},
                          actor="service:desk")["task_id"]
    d("task.complete", {"task_id": t, "output": {
        "assessment": "recommend-approve", "reason": "Two sources agree.",
        "sources": ["https://eval.example/repeat"],
        "assisted_by": {"model": "model-t", "harness": "triage 0.2.0"}}}, actor="agent:a1")

    # An appeal on the declined work, decided by vote.
    delib = d("deliberate.open", {"task_id": ids["declined"], "to": ["human:r1", "human:r2"],
                                  "rule": "any_one_approves",
                                  "question": "Was IR-007 out of scope?"},
              actor="human:r1")["deliberation_id"]
    d("deliberate.vote", {"deliberation_id": delib, "vote": "yea",
                          "comment": "The entry is retired."}, actor="human:r1")
    d("deliberate.vote", {"deliberation_id": delib, "vote": "nay"}, actor="human:r2")

    # An outcome that overturns the approval, and one on work never decided.
    def outcome(**given):
        return d("task.create", {"kind": "outcome", "assignee": "service:publisher",
                                 "input": given}, actor="service:publisher")["task_id"]

    ids["overturned"] = outcome(tests=c, verdict="overturns", kind="label-moved",
                                seen_at="2027-01-15T09:00:00Z",
                                reason="The next edition moved IR-028 back to Assess.",
                                source="edition 2027-01")
    undecided = d("task.create", {"kind": "label_change", "assignee": "human:c1",
                                  "input": {"entry": "IR-050"}}, actor="service:desk")["task_id"]
    d("task.complete", {"task_id": undecided, "output": {"entry": "IR-050", "label": "Wait"}},
      actor="human:c1")
    ids["undecided"] = undecided
    ids["untested"] = outcome(tests=undecided, verdict="confirms", kind="label-held")

    # A failure the publisher recorded, and a refused call the coordinator kept.
    ids["stale"] = d("task.create", {"kind": "failure", "assignee": "service:publisher",
                                     "input": {"what": "edit no longer applies",
                                               "where": "publisher", "category": "stale-edit",
                                               "held_up": ids["scoped_edit"],
                                               "reason": "IR-041 changed after the edit was approved.",
                                               "sources": ["actions/run/77"]}},
                     actor="service:publisher")["task_id"]
    ids["refused"] = d.attempt("decide.approve", {"task_id": undecided}, actor="human:c1")
    return d, ids


@pytest.fixture(scope="module")
def chain(built):
    d, _ = built
    return from_coordinator(d.coord, workspace=d.workspace)


@pytest.fixture(scope="module")
def audit_read(built):
    d, _ = built
    res = d.coord.dispatch({"jsonrpc": "2.0", "id": "r", "method": "audit.read",
                            "params": {"workspace": d.workspace, "from": "human:r2"}})
    return Chain(workspace=d.workspace, events=res["result"]["entries"], state=None,
                 source="audit.read")


@pytest.fixture(scope="module")
def L(chain):
    return ledgers.extract(chain)


def by_task(df, task_id):
    return df[df["task_id"] == task_id].reset_index(drop=True)


# ----------------------------------------------------------- the contract

def test_every_ledger_holds_exactly_its_declared_columns(L):
    for name, df in L:
        table = schema.LEDGER_BY_NAME[name]
        assert list(df.columns) == table.names, name
        for col in table.columns:
            if col.dtype in schema.UNTYPED:
                continue
            assert str(df[col.name].dtype) == col.dtype, (name, col.name)


def test_every_ledger_opens_and_closes_the_same_way():
    for table in schema.LEDGERS:
        assert table.names[-8:] == FLAGS, table.name
        assert table.names[:8] == ["row_id", "workspace", "seq", "entry_hash", "ts",
                                   "actor", "actor_kind", "role"], table.name
        assert "id_certain" in table.names, table.name


def test_describe_renders_the_ledgers():
    text = schema.describe(schema.LEDGERS)
    for name, grain in (("decision", "one row per decision on a review"),
                        ("judgement", "one row per judgement"),
                        ("override", "one row per override"),
                        ("outcome", "one row per outcome"),
                        ("failure", "one row per failure")):
        assert f"{name}  ({grain})" in text
    assert "events" not in text.split("\n")[0]


def test_the_ledgers_reconcile_with_the_tables(chain, L):
    f = frames(chain)
    assert sorted(L.decision["seq"]) == sorted(f.decisions["seq"])
    assert sorted(L.override["seq"]) == sorted(f.overrides["seq"])
    assert set(L.decision.loc[L.decision["choice"] == "edit", "seq"]) == set(L.override["seq"])


def test_row_ids_are_unique_and_name_their_entry(L):
    for name, df in L:
        assert df["row_id"].is_unique
        assert (df["row_id"] == name + ":" + df["seq"].astype(str)).all()
        assert df["id_certain"].all(), name


# ------------------------------------------------------- the decision ledger

def test_choices_name_each_kind_of_decision(L, built):
    _, ids = built
    d = L.decision
    assert list(by_task(d, ids["contribution"])["choice"]) == ["changes", "approve"]
    assert list(by_task(d, ids["scoped_edit"])["choice"]) == ["edit"]
    assert list(by_task(d, ids["declined"])["choice"]) == ["decline"]
    assert list(by_task(d, ids["recused"])["choice"]) == ["abstain"]
    assert not d["on_change"].any()


def test_a_decision_carries_its_reason_digest_evidence_and_assistant(L, built):
    _, ids = built
    first, second = by_task(L.decision, ids["contribution"]).to_dict("records")
    assert first["reason"] == "Only the vendor's own benchmark supports the move."
    assert first["digest"] == coord_content_hash(V1)
    assert second["digest"] == coord_content_hash(V2)
    assert first["task_kind"] == "label_change"
    assert first["role"] == "reviewer" and first["proposed_by"] == "human:c1"
    assert first["assisted_by"]["model"] == "model-a"
    assert first["evidence"] == ["https://vendor.example/bench"]
    assert second["evidence"] == ["https://eval.example/repeat", "https://vendor.example/bench"]
    assert first["tags"] == ["source-not-independent"]


def test_the_follow_up_answer_stays_with_the_decision_it_explains(L, built):
    _, ids = built
    first, second = by_task(L.decision, ids["contribution"]).to_dict("records")
    assert first["answer"] == "The benchmark is published by the vendor it ranks."
    assert first["answer_seq"] > first["seq"]
    assert second["answer"] is None or pd.isna(second["answer"])


def test_consent_comes_from_the_join_or_the_spec(chain, L, built):
    d = L.decision
    assert set(d.loc[d["actor"] == "human:r1", "consent"]) == {"Charter 4.2"}
    assert d.loc[d["actor"] == "human:r2", "consent"].isna().all()
    with_basis = ledgers.extract(chain, ledgers.LedgerSpec(consent_basis="Bylaws 3.4"))
    r2 = with_basis.decision[with_basis.decision["actor"] == "human:r2"]
    assert set(r2["consent"]) == {"Bylaws 3.4"}


def test_the_flags_follow_what_the_record_supplies(L, built):
    _, ids = built
    first = by_task(L.decision, ids["contribution"]).iloc[0]
    assert all(first[k] for k in FLAGS)
    declined = by_task(L.decision, ids["declined"]).iloc[0]
    # Declined by an editor with no consent of their own, under the review
    # rule: the authority they decide under. The work cited no evidence.
    assert declined["consented"] and declined["comparable"] and not declined["grounded"]
    assert declined["reasoned"] and declined["linked"] and declined["scoped"]


def test_a_vocabulary_makes_a_correction_comparable_only_on_it(chain, built):
    _, ids = built
    spec = ledgers.LedgerSpec(vocabulary=frozenset({"wording"}))
    o = ledgers.extract(chain, spec).override
    assert not o.loc[o["task_id"] == ids["scoped_edit"], "comparable"].iloc[0]
    assert ledgers.extract(chain).override.set_index("task_id").loc[ids["scoped_edit"], "comparable"]


# ------------------------------------------------------- the override ledger

def test_an_override_carries_the_difference_and_what_it_replaced(L, built):
    _, ids = built
    o = by_task(L.override, ids["scoped_edit"]).iloc[0]
    assert o["proposed_by"] == "agent:a1" and o["proposer_kind"] == "agent"
    assert o["replaced_digest"] == coord_content_hash(AGENT_DRAFT)
    assert o["result_digest"] == coord_content_hash({**AGENT_DRAFT, "label": "Evaluate"})
    assert o["diff"] == [{"op": "replace", "path": "/label", "value": "Evaluate"}]
    assert o["paths"] == ["/label"] and o["n_ops"] == 1
    assert bool(o["intent_preserved"]) is True
    assert o["scope"] == {"who": "this entry", "when": "next edition", "what": "IR-041"}
    assert o["evidence"][0] == "https://eval.example/independent"
    assert o["assisted_by"]["model"] == "model-b"
    assert all(o[k] for k in FLAGS)


def test_an_agent_draft_with_no_assistant_recorded_is_not_attributable(L, built):
    _, ids = built
    o = by_task(L.override, ids["bare_edit"]).iloc[0]
    assert o["assisted_by"] is None
    assert not o["attributable"] and not o["comparable"] and not o["grounded"]
    # With no scope proposed, a correction applies to the one item it corrects.
    assert o["scoped"] and o["scope"] is None


def test_the_rows_hold_copies_of_what_the_record_holds(chain, built):
    _, ids = built
    o = by_task(ledgers.extract(chain).override, ids["scoped_edit"]).iloc[0]
    o["diff"][0]["value"] = "changed"
    o["scope"]["who"] = "changed"
    again = by_task(ledgers.extract(chain).override, ids["scoped_edit"]).iloc[0]
    assert again["diff"][0]["value"] == "Evaluate" and again["scope"]["who"] == "this entry"


# ------------------------------------------------------------- the links

class _AsEntry:
    """An entry dict as the coordinator's AuditEntry reads, for entry_record."""

    def __init__(self, entry):
        self.envelope = entry.get("envelope")
        self.request = entry.get("request")
        self.outcome = entry.get("outcome")


def test_the_canonical_form_agrees_with_the_coordinator(chain):
    for entry in chain.events:
        record = entry_record(entry)
        assert record == coord_entry_record(_AsEntry(entry))
        assert link_hash(record, entry["prev_hash"]) == coord_link_hash(record, entry["prev_hash"])
    for artefact in (V1, V2, AGENT_DRAFT, {"a": [1, None, True, "é", {"z": 1, "a": 2}]},
                     {" ": "\x07😀", "": 1, "\U0001f600": 2}):
        assert content_hash(artefact) == coord_content_hash(artefact)
    assert content_hash({"x": 0.5}) is None


def test_each_row_holds_the_link_the_chain_carries(chain, L):
    entries = {e["seq"]: e for e in chain.events}
    last = max(entries)
    for _, df in L:
        for seq, held in zip(df["seq"], df["entry_hash"]):
            nxt = entries.get(seq + 1)
            expected = nxt["prev_hash"] if nxt else chain.state["chain_head"]
            assert held == expected
    assert L.chain_head == chain.state["chain_head"] and L.last_seq == last


def test_every_row_verifies_against_its_entry(L):
    v = L.verify()
    assert len(v) == sum(len(df) for _, df in L)
    assert v["ok"].all(), v[~v["ok"]]


def test_a_changed_entry_fails_verification(chain, L, built):
    _, ids = built
    events = copy.deepcopy(chain.events)
    target = int(by_task(L.decision, ids["declined"]).iloc[0]["seq"])
    for e in events:
        if e["seq"] == target:
            e["envelope"]["params"]["comment"] = "Within scope after all."
    tampered = Chain(workspace=chain.workspace, events=events, state=chain.state, source="tampered")
    v = L.verify(tampered)
    bad = v[~v["ok"]]
    row = bad[bad["seq"] == target].iloc[0]
    assert row["problem"].startswith("the entry's content does not give the row's entry_hash")
    assert "differs from what its entry gives in reason" in row["problem"]
    # Every row from the break on rests on content the chain no longer vouches for.
    assert set(bad["seq"]) == set(v.loc[v["seq"] >= target, "seq"])
    assert all(f"the chain breaks at seq {target}" in p for p in bad["problem"])


def test_a_change_to_an_entry_a_row_reads_fails_the_row(chain, L, built):
    _, ids = built
    events = copy.deepcopy(chain.events)
    contribution = ids["contribution"]
    request = next(e["seq"] for e in events if e.get("envelope", {}).get("method") == "review.request"
                   and e["envelope"]["params"].get("task_id") == contribution)
    for e in events:
        if e["seq"] == request:
            e["envelope"]["params"]["artefact"]["label"] = "Use"
    v = L.verify(Chain(workspace=chain.workspace, events=events, state=chain.state, source="tampered"))
    first = by_task(L.decision, contribution).iloc[0]
    row = v[v["row_id"] == first["row_id"]].iloc[0]
    assert not row["ok"] and f"the chain breaks at seq {request}" in row["problem"]


def test_a_changed_row_fails_verification(L, built):
    _, ids = built
    edited = copy.copy(L)
    edited.decision = L.decision.copy()
    i = edited.decision.index[edited.decision["task_id"] == ids["declined"]][0]
    edited.decision.loc[i, "choice"] = "approve"
    bad = edited.verify().query("ok == False")
    assert len(bad) == 1 and "choice" in bad.iloc[0]["problem"]


def test_a_signal_the_ledger_lacks_is_reported(L):
    short = copy.copy(L)
    short.decision = L.decision.iloc[1:].reset_index(drop=True)
    v = short.verify()
    missing = v[v["problem"] == "the record holds this signal and the ledger lacks it"]
    assert list(missing["row_id"]) == [L.decision["row_id"].iloc[0]]


def test_a_log_read_with_audit_read_gives_the_same_ledgers(L, audit_read):
    other = ledgers.extract(audit_read)
    for name, df in L:
        o = other[name]
        assert list(o["seq"]) == list(df["seq"]), name
        assert list(o["entry_hash"]) == list(df["entry_hash"]), name
        for col in ("choice", "digest", "reason", "answer", "consent", "proposed_by", "role",
                    "replaced_digest", "result_digest", *FLAGS):
            if col in df.columns:
                assert o[col].astype(object).where(o[col].notna(), None).tolist() == \
                    df[col].astype(object).where(df[col].notna(), None).tolist(), (name, col)
        # A task's kind rests on pairing its creation with its id. From the
        # log alone that pairing is a guess where tasks are created and left,
        # and the rows say so.
        kind = "held_up_kind" if name == "failure" else "task_kind"
        sure = o["id_certain"].fillna(False).astype(bool).to_numpy()
        assert list(o.loc[sure, kind]) == list(df.loc[sure, kind]), name
    # Without the chain head, the last entry's link has nothing later to be
    # checked against, and says so.
    v = other.verify()
    last = max(e["seq"] for e in audit_read.events)
    assert set(v.loc[~v["ok"], "seq"]) <= {last}
    assert set(v.loc[~v["ok"], "problem"]) <= {"no later entry or chain head holds this entry's link"}
    assert other.chain_head is None


def test_a_log_with_a_gap_is_read_without_blaming_the_entry(chain, L):
    target = int(L.decision["seq"].iloc[0])
    events = [e for e in chain.events if e["seq"] != target + 1]
    gapped = Chain(workspace=chain.workspace, events=events, state=None, source="filtered")
    v = ledgers.extract(gapped).verify()
    row = v[v["seq"] == target].iloc[0]
    assert row["problem"] == "no later entry or chain head holds this entry's link"


def test_an_unlinked_log_leaves_the_links_null():
    plain = sample.support_desk()
    events = copy.deepcopy(plain.events)
    for e in events:
        e["prev_hash"] = None
    unlinked = Chain(workspace=plain.workspace, events=events, state=None, source="unlinked")
    L2 = ledgers.extract(unlinked)
    assert L2.decision["entry_hash"].isna().all() and not L2.decision["timed"].any()
    assert set(L2.verify()["problem"]) == {"the entry is not hash-linked"}


# ------------------------------------------------- daily runs and the files

def test_a_later_copy_of_the_log_checks_the_rows_read_before(chain, built, L):
    d, _ = built
    earlier = Chain(workspace=chain.workspace, state=None, source="earlier",
                    events=[e for e in chain.events if e["seq"] <= int(L.decision["seq"].iloc[3])])
    old = ledgers.extract(earlier)
    v = old.verify(chain)
    assert v["ok"].all(), v[~v["ok"]]


def test_since_reads_what_arrived_after_the_last_run(chain, L):
    cut = int(L.decision["seq"].iloc[2])
    later = ledgers.extract(chain, since=cut)
    for name, df in L:
        after = df[df["seq"] > cut]
        assert set(after["row_id"]) <= set(later[name]["row_id"]), name
    assert later.manifest()["since"] == cut


def test_an_answer_after_the_cut_brings_its_decision_back(L, chain, built):
    _, ids = built
    first = by_task(L.decision, ids["contribution"]).iloc[0]
    cut = int(first["seq"])
    later = ledgers.extract(chain, since=cut)
    again = later.decision[later.decision["row_id"] == first["row_id"]]
    assert len(again) == 1 and again.iloc[0]["answer"] == first["answer"]
    beyond = ledgers.extract(chain, since=int(first["answer_seq"]))
    assert first["row_id"] not in set(beyond.decision["row_id"])


def test_the_manifest_names_the_record_and_each_ledger(L, chain):
    m = L.manifest()
    assert m["workspace"] == chain.workspace and m["spec"] == "default"
    assert m["log"]["chain_head"] == chain.state["chain_head"]
    assert m["log"]["entries"] == len(chain.events)
    for name, df in L:
        entry = m["ledgers"][name]
        assert entry["rows"] == len(df)
        assert entry["first_seq"] == int(df["seq"].min()) and entry["last_seq"] == int(df["seq"].max())
        assert entry["sha256"].startswith("sha256:")
    json.dumps(m)


@pytest.mark.parametrize("fmt", ["jsonl", "csv", "parquet"])
def test_the_manifest_holds_the_digest_of_every_file_written(L, tmp_path, fmt):
    if fmt == "parquet":
        pytest.importorskip("pyarrow")
    paths = L.write(str(tmp_path / fmt), format=fmt)
    m = json.loads((tmp_path / fmt / "manifest.json").read_text())
    for name, _ in L:
        data = (tmp_path / fmt / f"{name}.{fmt}").read_bytes()
        assert m["files"][name]["sha256"] == "sha256:" + hashlib.sha256(data).hexdigest()
        assert b"\r\n" not in data or fmt == "parquet"
    assert len(paths) == len(ledgers.NAMES) + 1


def test_the_json_lines_form_matches_the_ledger_digest(L, tmp_path):
    L.write(str(tmp_path), format="jsonl")
    m = json.loads((tmp_path / "manifest.json").read_text())
    for name, df in L:
        data = (tmp_path / f"{name}.jsonl").read_bytes()
        assert "sha256:" + hashlib.sha256(data).hexdigest() == m["ledgers"][name]["sha256"]
        rows = [json.loads(line) for line in data.decode().splitlines()]
        assert [r["row_id"] for r in rows] == list(df["row_id"])
        assert all(r["ts"].endswith("Z") for r in rows)


def test_csv_holds_one_line_per_row_and_json_in_its_containers(L, tmp_path):
    L.write(str(tmp_path / "csv"))
    for name, df in L:
        back = pd.read_csv(tmp_path / "csv" / f"{name}.csv")
        assert len(back) == len(df)
        assert all(isinstance(json.loads(v), list) for v in back["tags"])


def test_an_unknown_format_is_refused(L, tmp_path):
    with pytest.raises(ValueError):
        L.write(str(tmp_path / "x"), format="xlsx")


def test_a_ledger_is_read_by_name(L):
    assert L["decision"] is L.decision and L["failure"] is L.failure
    with pytest.raises(KeyError):
        L["observations"]
    assert all(name in repr(L) for name in ledgers.NAMES)
    assert ledgers.NAMES == ("decision", "judgement", "override", "outcome", "failure")


# ------------------------------------------------------ the judgement ledger

def test_a_rating_names_what_it_judged_and_on_which_version(L, built):
    _, ids = built
    j = L.judgement[L.judgement["task_id"] == ids["rating"]].iloc[0]
    assert j["source"] == "rating" and j["actor"] == "human:r2" and j["role"] == "editor"
    assert j["object_task"] == ids["contribution"] and j["task_kind"] == "label_change"
    assert j["object_digest"] == coord_content_hash(V2)
    assert j["criterion"] == "evidence-sufficiency" and j["assessment"] == "partly-sufficient"
    assert j["confidence"] == "0.7" and j["tags"] == ["source-not-independent"]
    assert j["evidence"] == ["https://eval.example/repeat"]
    assert j["attributable"] and j["linked"] and j["reasoned"] and j["grounded"] and j["scoped"]
    assert j["comparable"] and not j["consented"]


def test_the_judgement_kinds_are_the_spec_s(chain, L, built):
    _, ids = built
    assert ids["advice"] not in set(L.judgement["task_id"])
    radar = ledgers.extract(chain, ledgers.RADAR)
    advice = radar.judgement[radar.judgement["task_id"] == ids["advice"]].iloc[0]
    assert advice["actor_kind"] == "agent" and advice["assisted_by"]["model"] == "model-t"
    assert advice["attributable"] and advice["comparable"] and advice["consented"]


def test_a_scale_makes_a_judgement_comparable_only_on_it(chain, built):
    _, ids = built
    spec = ledgers.LedgerSpec(scale=frozenset({"sufficient", "insufficient"}))
    j = ledgers.extract(chain, spec).judgement
    assert not j.loc[j["task_id"] == ids["rating"], "comparable"].iloc[0]


def test_a_vote_is_a_judgement_on_the_deliberation_s_task(L, built):
    _, ids = built
    votes = L.judgement[L.judgement["source"] == "vote"]
    assert list(votes["assessment"]) == ["yea", "nay"]
    assert set(votes["object_task"]) == {ids["declined"]}
    assert set(votes["criterion"]) == {"Was IR-007 out of scope?"}
    assert list(votes["reasoned"]) == [True, False]
    assert votes["linked"].all() and votes["comparable"].all()
    no_votes = ledgers.extract(L.chain, ledgers.LedgerSpec(votes=False))
    assert (no_votes.judgement["source"] == "rating").all()


# -------------------------------------------------------- the outcome ledger

def test_an_outcome_finds_the_decision_it_tests(L, built):
    _, ids = built
    o = L.outcome[L.outcome["task_id"] == ids["overturned"]].iloc[0]
    approve = by_task(L.decision, ids["contribution"]).iloc[-1]
    assert o["tests_task"] == ids["contribution"]
    assert o["tests_seq"] == approve["seq"] and o["tests_row"] == approve["row_id"]
    assert o["tests_choice"] == "approve" and o["verdict"] == "overturns"
    assert o["kind"] == "label-moved" and o["task_kind"] == "label_change"
    assert o["seen_at"] == pd.Timestamp("2027-01-15T09:00:00Z")
    assert o["lag_days"] == pytest.approx((o["seen_at"] - approve["ts"]).total_seconds() / 86400)
    assert o["evidence"] == ["edition 2027-01"]
    assert all(o[k] for k in FLAGS)


def test_an_outcome_on_work_never_decided_is_not_linked(L, built):
    _, ids = built
    o = L.outcome[L.outcome["task_id"] == ids["untested"]].iloc[0]
    assert pd.isna(o["tests_seq"]) and not o["linked"] and o["scoped"]
    assert o["seen_at"] == o["ts"]


def test_a_later_run_still_links_an_outcome_to_an_earlier_decision(chain, L, built):
    _, ids = built
    o = L.outcome[L.outcome["task_id"] == ids["overturned"]].iloc[0]
    later = ledgers.extract(chain, since=int(o["seq"]) - 1)
    again = later.outcome[later.outcome["task_id"] == ids["overturned"]].iloc[0]
    assert again["tests_seq"] == o["tests_seq"]


# -------------------------------------------------------- the failure ledger

def test_a_failure_names_the_change_it_held_up(L, built):
    _, ids = built
    fl = L.failure[L.failure["task_id"] == ids["stale"]].iloc[0]
    assert fl["source"] == "task" and fl["category"] == "stale-edit"
    assert fl["what"] == "edit no longer applies" and fl["where"] == "publisher"
    assert fl["held_up"] == ids["scoped_edit"] and fl["held_up_kind"] == "label_change"
    assert fl["evidence"] == ["actions/run/77"] and fl["role"] == "publisher"
    assert all(fl[k] for k in FLAGS)


def test_a_refused_call_the_coordinator_kept_is_a_failure(L, built):
    _, ids = built
    refused = L.failure[L.failure["source"] == "refusal"]
    assert len(refused) == 1
    r = refused.iloc[0]
    assert r["what"] == "decide.approve" and r["where"] == "coordinator"
    assert r["code"] == ids["refused"]["code"] and r["category"] == f"refused:{ids['refused']['code']}"
    assert r["held_up"] == ids["undecided"] and r["actor"] == "human:c1"
    assert r["grounded"] and r["consented"]
    assert ledgers.extract(L.chain, ledgers.LedgerSpec(refusals=False)).failure["source"].eq("task").all()


def test_the_radar_spec_reads_the_radar_s_vocabulary():
    assert "source-not-independent" in ledgers.RADAR.vocabulary
    assert "partly-sufficient" in ledgers.RADAR.scale
    assert ledgers.RADAR.judgement_kinds == ("review_rating", "triage_advice")
    assert ledgers.RADAR.change_kinds == ("change_proposal",)


# ------------------------------------------------------------ pseudonyms

def test_a_pseudonymised_copy_hides_who_and_keeps_every_link(L):
    P = L.pseudonymised_copy("salt-kept-apart", keep={"service:desk", "service:publisher"})
    for name, df in P:
        original = L[name]
        assert list(df["entry_hash"]) == list(original["entry_hash"])
        humans = original["actor"].str.startswith("human:")
        assert not df.loc[humans, "actor"].isin(original["actor"]).any()
        assert df.loc[humans, "actor"].str.fullmatch(r"human:[0-9a-f]{12}").all()
        services = original["actor"].isin(["service:desk", "service:publisher"])
        assert (df.loc[services, "actor"] == original.loc[services, "actor"]).all()
    a = P.decision.set_index("seq")["actor"]
    b = P.override.set_index("seq")["actor"]
    assert (a.loc[b.index] == b).all()
    assert P.verify()["ok"].all()
    assert P.manifest()["pseudonymised"] is True and L.manifest()["pseudonymised"] is False


def test_the_same_salt_gives_the_same_pseudonyms(L):
    one = L.pseudonymised_copy("s1").decision["actor"]
    again = L.pseudonymised_copy("s1").decision["actor"]
    other = L.pseudonymised_copy("s2").decision["actor"]
    assert list(one) == list(again) and list(one) != list(other)
    kept = L.pseudonymised_copy("s1", keep="human:r1").decision
    assert "human:r1" in set(kept["actor"])
    with pytest.raises(ValueError):
        L.pseudonymised_copy("")


# ------------------------------------------- the record as members change

def _small(workspace):
    d = Driver(workspace)
    d("workspace.create", {"profiles": PROFILES}, actor="service:desk")
    d("participant.join", {"type": "service", "role": "desk"}, actor="service:desk")
    d("participant.join", {"type": "human", "role": "contributor"}, actor="human:c1")
    return d


def test_a_row_keeps_the_role_its_actor_held_then():
    d = _small("wsp_roles")
    d("participant.join", {"type": "human", "role": "reviewer", "consent": "Charter"}, actor="human:r9")
    t = d("task.create", {"kind": "k", "assignee": "human:c1", "review_required": True, "input": {}})["task_id"]
    d("task.complete", {"task_id": t, "output": {"a": 1}}, actor="human:c1")
    d("review.request", {"task_id": t, "artefact": {"a": 1}, "to": ["human:r9"]})
    d("decide.approve", {"task_id": t, "comment": "Fine."}, actor="human:r9")
    d("participant.leave", {}, actor="human:r9")
    d("participant.join", {"type": "human", "role": "contributor"}, actor="human:r9")
    row = ledgers.extract(from_coordinator(d.coord, workspace="wsp_roles")).decision.iloc[0]
    assert row["role"] == "reviewer" and row["consent"] == "Charter"


def test_odd_but_accepted_calls_do_not_stop_the_ledgers():
    d = _small("wsp_odd")
    d("participant.join", {"type": "human", "role": "reviewer"}, actor="human:r1")
    d("deliberate.open", {"task_id": "tsk_ghost", "to": ["human:r1"], "rule": "any_one_approves",
                          "question": "Ghost?"}, actor="human:r1")
    t = d("task.create", {"kind": "review_rating", "assignee": "human:r1",
                          "input": {"judges": ["not", "an", "id"]}})["task_id"]
    d("task.complete", {"task_id": t, "output": {"assessment": {"nested": True},
                                                 "judges": {"x": 1}}}, actor="human:r1")
    d("task.create", {"kind": "outcome", "assignee": "service:desk",
                      "input": {"tests": 7, "seen_at": 1700000000, "verdict": ["x"]}})
    L2 = ledgers.extract(from_coordinator(d.coord, workspace="wsp_odd"), ledgers.RADAR)
    j = L2.judgement[L2.judgement["source"] == "rating"].iloc[0]
    assert pd.isna(j["object_task"]) and pd.isna(j["assessment"]) and not j["comparable"]
    o = L2.outcome.iloc[0]
    assert pd.isna(o["tests_task"]) and o["seen_at"] == o["ts"] and pd.isna(o["verdict"])
    assert L2.verify()["ok"].all()


def test_an_outcome_does_not_link_to_a_decision_that_settled_nothing():
    d = _small("wsp_pending")
    for r in ("human:r1", "human:r2"):
        d("participant.join", {"type": "human", "role": "reviewer"}, actor=r)
    t = d("task.create", {"kind": "k", "assignee": "human:c1", "input": {}})["task_id"]
    d("task.complete", {"task_id": t, "output": {"a": 1}}, actor="human:c1")
    d("review.request", {"task_id": t, "artefact": {"a": 1}, "to": ["human:r1", "human:r2"],
                         "rule": "all_approve"})
    d("decide.approve", {"task_id": t}, actor="human:r1")
    d("task.create", {"kind": "outcome", "assignee": "service:desk",
                      "input": {"tests": t, "verdict": "confirms", "kind": "held"}})
    L2 = ledgers.extract(from_coordinator(d.coord, workspace="wsp_pending"))
    assert not L2.decision["is_final"].iloc[0]
    assert pd.isna(L2.outcome["tests_seq"].iloc[0]) and not L2.outcome["linked"].iloc[0]


def test_an_outcome_task_minted_by_a_supersede_is_read():
    d = _small("wsp_super")
    t = d("task.create", {"kind": "outcome", "assignee": "service:desk",
                          "input": {"tests": "tsk_x", "verdict": "confirms", "kind": "held"}})["task_id"]
    d("control.supersede", {"task_id": t, "reason": "Wrong verdict.",
                            "successor_task": {"kind": "outcome", "assignee": "service:desk",
                                               "input": {"tests": "tsk_x", "verdict": "overturns",
                                                         "kind": "moved"}}})
    out = ledgers.extract(from_coordinator(d.coord, workspace="wsp_super")).outcome
    assert list(out["verdict"]) == ["confirms", "overturns"]


# ------------------------------------------------- what the log alone settles

def test_from_the_log_alone_an_answer_needs_one_open_question():
    d = _small("wsp_answers")
    d("participant.join", {"type": "human", "role": "reviewer"}, actor="human:r1")
    tasks = []
    for n in range(2):
        t = d("task.create", {"kind": "k", "assignee": "human:c1", "review_required": True,
                              "input": {"n": n}})["task_id"]
        d("task.complete", {"task_id": t, "output": {"n": n}}, actor="human:c1")
        d("review.request", {"task_id": t, "artefact": {"n": n}, "to": ["human:r1"]})
        d("decide.reject", {"task_id": t, "request_revision": True, "comment": "No."}, actor="human:r1")
        tasks.append(t)
    asked = [d("whisper.ask", {"task_id": t, "to": ["human:r1"], "question": "Why?",
                               "deadline_ms": 86_400_000, "default_if_lapsed": "none"})["whisper_id"]
             for t in tasks]
    d("whisper.answer", {"whisper_id": asked[1], "answer": "About the second."}, actor="human:r1")
    d("whisper.answer", {"whisper_id": asked[0], "answer": "About the first."}, actor="human:r1")
    with_state = ledgers.extract(from_coordinator(d.coord, workspace="wsp_answers")).decision
    assert list(with_state.set_index("task_id").loc[tasks, "answer"]) == ["About the first.", "About the second."]
    res = d.coord.dispatch({"jsonrpc": "2.0", "id": "r", "method": "audit.read",
                            "params": {"workspace": "wsp_answers", "from": "human:r1"}})
    def alone(entries):
        log = Chain(workspace="wsp_answers", events=entries, state=None, source="audit.read")
        return ledgers.extract(log).decision.set_index("task_id")["answer"].loc[tasks]

    entries = res["result"]["entries"]
    if any("made" in entry for entry in entries):
        assert list(alone(entries)) == ["About the first.", "About the second."]
    # Both questions were open when each answer came. Where the entries do not
    # name their questions and the times say nothing, the log alone cannot say
    # which answer belongs to which decision, and neither is attached.
    assert alone(before_made(entries, other_clock=True)).isna().all()


def test_an_answer_given_as_an_option_reads_as_its_label():
    d = _small("wsp_option")
    d("participant.join", {"type": "human", "role": "reviewer"}, actor="human:r1")
    t = d("task.create", {"kind": "k", "assignee": "human:c1", "review_required": True, "input": {}})["task_id"]
    d("task.complete", {"task_id": t, "output": {"a": 1}}, actor="human:c1")
    d("review.request", {"task_id": t, "artefact": {"a": 1}, "to": ["human:r1"]})
    d("decide.reject", {"task_id": t, "request_revision": True, "comment": "No."}, actor="human:r1")
    w = d("whisper.ask", {"task_id": t, "to": ["human:r1"], "question": "Why?", "deadline_ms": 600_000,
                          "default_if_lapsed": "x",
                          "options": [{"id": "src", "label": "The source"}, {"id": "lbl", "label": "The label"}]})
    d("whisper.answer", {"whisper_id": w["whisper_id"], "answer_option": "src"}, actor="human:r1")
    row = ledgers.extract(from_coordinator(d.coord, workspace="wsp_option")).decision.iloc[0]
    assert row["answer"] == "The source"


def test_odd_values_in_state_and_in_tags_do_not_stop_the_ledgers():
    d = _small("wsp_odd_state")
    d("participant.join", {"type": "human", "role": "reviewer"}, actor="human:r1")
    d("task.create", {"kind": {"nested": "kind"}, "assignee": "human:c1", "input": {}})
    t = d("task.create", {"kind": "failure", "assignee": "service:desk",
                          "input": {"category": "x", "tags": [{"a": 1}, "kept"], "seen_at": "now"}})["task_id"]
    d("task.create", {"kind": "outcome", "assignee": "service:desk",
                      "input": {"tests": t, "verdict": "confirms", "kind": "held", "seen_at": "now"}})
    L2 = ledgers.extract(from_coordinator(d.coord, workspace="wsp_odd_state"))
    assert list(L2.failure["tags"].iloc[0]) == ["kept"]
    assert L2.outcome["seen_at"].iloc[0] == L2.outcome["ts"].iloc[0]


def test_an_outcome_minted_by_an_escalation_without_a_kind_is_read():
    d = _small("wsp_escalate")
    t = d("task.create", {"kind": "outcome", "assignee": "service:desk",
                          "input": {"tests": "tsk_x", "verdict": "confirms", "kind": "held"}})["task_id"]
    d("escalate.raise", {"original_task_id": t,
                         "new_task": {"assignee": "service:desk",
                                      "input": {"tests": "tsk_x", "verdict": "overturns", "kind": "moved"}}})
    out = ledgers.extract(from_coordinator(d.coord, workspace="wsp_escalate")).outcome
    assert list(out["verdict"]) == ["confirms", "overturns"]


def test_identical_outcomes_are_paired_with_certainty_only_where_the_log_settles_it():
    d = _small("wsp_twins")
    tested = d("task.create", {"kind": "k", "assignee": "service:desk", "input": {}})["task_id"]
    ids = [d("task.create", {"kind": "outcome", "assignee": "service:desk",
                             "input": {"tests": tested, "verdict": "confirms", "kind": "held"}})["task_id"]
           for _ in range(2)]
    chain = from_coordinator(d.coord, workspace="wsp_twins")
    if any(entry.get("made") for entry in chain.events):
        out = ledgers.extract(chain).outcome
        assert list(out["task_id"]) == ids and out["id_certain"].all()
    # Created in one millisecond as far as the log and the state can say.
    for task in chain.state["tasks"].values():
        task["created_at"] = "2020-01-01T00:00:00.000Z"
    older = Chain(workspace="wsp_twins", events=before_made(chain.events, other_clock=True),
                  state=chain.state, source="coordinator")
    out = ledgers.extract(older).outcome
    assert len(out) == 2 and not out["id_certain"].any()


def _audit_read(d, workspace):
    res = d.coord.dispatch({"jsonrpc": "2.0", "id": "r", "method": "audit.read",
                            "params": {"workspace": workspace, "from": "service:desk"}})
    return Chain(workspace=workspace, events=res["result"]["entries"], state=None, source="audit.read")


def _sent_back(d, n, reviewer="human:r1"):
    t = d("task.create", {"kind": "k", "assignee": "human:c1", "review_required": True,
                          "input": {"n": n}})["task_id"]
    d("task.complete", {"task_id": t, "output": {"n": n}}, actor="human:c1")
    d("review.request", {"task_id": t, "artefact": {"n": n}, "to": [reviewer]})
    d("decide.reject", {"task_id": t, "request_revision": True, "comment": "No."}, actor=reviewer)
    return t


def test_from_the_log_alone_a_question_stays_open_until_answered_or_lapsed():
    d = _small("wsp_open")
    d("participant.join", {"type": "human", "role": "reviewer"}, actor="human:r1")
    a, b = _sent_back(d, 1), _sent_back(d, 2)
    # A question on A with a short deadline, answered late but before any
    # lapse was recorded; then a question to the whole workspace on B.
    wa = d("whisper.ask", {"task_id": a, "to": ["human:r1"], "question": "Why A?",
                           "deadline_ms": 1, "default_if_lapsed": "none"})["whisper_id"]
    d("whisper.answer", {"whisper_id": wa, "answer": "About A."}, actor="human:r1")
    wb = d("whisper.ask", {"task_id": b, "to": ["workspace:wsp_open"], "question": "Why B?",
                           "deadline_ms": 86_400_000, "default_if_lapsed": "none"})["whisper_id"]
    d("whisper.answer", {"whisper_id": wb, "answer": "About B."}, actor="human:r1")
    alone = ledgers.extract(_audit_read(d, "wsp_open")).decision.set_index("task_id")["answer"]
    assert alone.loc[a] == "About A." and alone.loc[b] == "About B."


def test_from_the_log_alone_a_lapsed_question_is_closed():
    d = _small("wsp_lapsed")
    d("participant.join", {"type": "human", "role": "reviewer"}, actor="human:r1")
    a, b = _sent_back(d, 1), _sent_back(d, 2)
    d("whisper.ask", {"task_id": a, "to": ["human:r1"], "question": "Why A?",
                      "deadline_ms": 1, "default_if_lapsed": "none"})
    d.coord.check_whisper_lapses("wsp_lapsed", now="2999-01-01T00:00:00.000Z")
    wb = d("whisper.ask", {"task_id": b, "to": ["human:r1"], "question": "Why B?",
                           "deadline_ms": 86_400_000, "default_if_lapsed": "none"})["whisper_id"]
    d("whisper.answer", {"whisper_id": wb, "answer": "About B."}, actor="human:r1")
    alone = ledgers.extract(_audit_read(d, "wsp_lapsed")).decision.set_index("task_id")["answer"]
    assert pd.isna(alone.loc[a]) and alone.loc[b] == "About B."


def test_an_option_answer_matches_its_id_as_chap_compares_it():
    d = _small("wsp_numeric_option")
    d("participant.join", {"type": "human", "role": "reviewer"}, actor="human:r1")
    t = _sent_back(d, 1)
    w = d("whisper.ask", {"task_id": t, "to": ["human:r1"], "question": "Why?", "deadline_ms": 600_000,
                          "default_if_lapsed": "x", "options": [{"id": 1, "label": "The source"}]})
    d("whisper.answer", {"whisper_id": w["whisper_id"], "answer_option": 1}, actor="human:r1")
    alone = ledgers.extract(_audit_read(d, "wsp_numeric_option")).decision.iloc[0]
    assert alone["answer"] == "The source"


def test_ledgers_check_against_a_copy_read_another_way(chain, L, audit_read):
    # Without the chain head, only the last entry's link has nothing later to
    # be checked against.
    last = max(e["seq"] for e in audit_read.events)
    bad = L.verify(audit_read).query("ok == False")
    assert set(bad["seq"]) <= {last}
    assert set(bad["problem"]) <= {"no later entry or chain head holds this entry's link"}
    from_the_log = ledgers.extract(audit_read)
    v = from_the_log.verify(chain)
    assert v["ok"].all(), v[~v["ok"]]


def test_an_entry_missing_from_a_store_breaks_the_chain(chain, L):
    target = int(L.decision["seq"].iloc[2])
    holed = Chain(workspace=chain.workspace, state=chain.state, source="holed",
                  events=[e for e in chain.events if e["seq"] != target - 1])
    v = ledgers.extract(holed).verify()
    assert not v.loc[v["seq"] >= target, "ok"].any()
    assert v.loc[v["seq"] < target - 2, "ok"].all()
