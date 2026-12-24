"""
Ledgers read from the CHAP record with one row for each signal.

A CHAP record holds every decision, judgement and correction made in a
workspace together with its reason, and it keeps them in order and
hash-linked. A ledger reads one kind of signal out of that record, so many
cases can be read at once. A ledger holds only what the record holds. Every
row names the entry it reads and that entry's chain link, so any row can be
checked against the record.

    from chap_analytics import from_sqlite, ledgers

    chain = from_sqlite("./chap.db", workspace="wsp_radar")
    L = ledgers.extract(chain)

    L.decision.groupby("choice").size()
    assert L.verify().ok.all()
    L.write("ledgers/2026-12-03")

Five ledgers: decisions, judgements, overrides, outcomes and failures. Each
ledger's columns are declared in ``schema.py``, and each row closes with
eight properties as flags: attributable, timed, linked, reasoned, grounded,
consented, scoped and comparable. A flag says whether the record supplies
that property for the row; ``schema.describe(schema.LEDGERS)`` says, ledger by
ledger, what supplies each one.

The decision and override ledgers read the review profile's own calls. The
judgement, outcome and failure ledgers read conventions a workspace adopts,
since CHAP has no call of its own for them:

* a judgement is the output of a task of a judgement kind, such as
  ``review_rating``, whose input names the task it judges under ``judges``
  and whose output carries ``assessment``, ``reason``, ``sources`` and, where
  given, ``criterion``, ``confidence`` and ``tags``; a vote in a deliberation
  is a judgement too;
* an outcome is a task of an outcome kind whose input names the task it
  tests under ``tests``, a ``verdict`` of confirms or overturns, the ``kind``
  of thing seen, and, where given, ``seen_at``, ``reason`` and ``source``;
* a failure is a task of a failure kind whose input says ``what`` failed,
  ``where``, the ``category`` and, under ``held_up``, the task whose change it
  held up; a refused call the coordinator recorded is a failure too;
* ``assisted_by`` in a piece of work's artefact or input names the
  assistant, model and harness that helped produce it.

:class:`LedgerSpec` names the kinds, the fields that hold evidence, a consent
basis that covers every member, and the vocabulary tags and assessments draw
on. :data:`RADAR` is the spec that the synthetic sample workspace of The
Intelligence Radar's review is recorded under.

The functions after :func:`extract` read the ledgers: how far each property
holds, how many rows each ledger gains, which choices decisions make, which
tags recur, how each decider decides, what an assistant's model does to the
work, what judgements foretell, which decisions later outcomes overturn, and
what fails. ``charts`` draws each.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Iterator

import numpy as np
import pandas as pd

from . import schema
from ._canonical import canonicalize, content_hash, entry_record, link_hash
from .frames import Frames, _enforce
from .frames import frames as _project
from .load import Chain

__all__ = [
    "DEFAULT", "LedgerSpec", "Ledgers", "NAMES", "RADAR", "RADAR_SCALE", "RADAR_TAGS",
    "extract", "coverage", "volume", "choices", "tag_shares", "by_actor", "by_assistant",
    "judgements_against_decisions", "outcomes_against_decisions", "overturns", "failures",
]

#: The ledgers, in the order they are built and written.
NAMES: tuple[str, ...] = tuple(t.name for t in schema.LEDGERS)

#: The eight properties every row carries as flags, in order.
PROPERTIES: tuple[str, ...] = ("attributable", "timed", "linked", "reasoned", "grounded",
                               "consented", "scoped", "comparable")

#: The choices a decision makes. A decision is comparable because it is one of them.
CHOICES: tuple[str, ...] = ("approve", "changes", "decline", "edit", "abstain")


@dataclass(frozen=True)
class LedgerSpec:
    """
    The conventions a workspace records its signals under.

    ``judgement_kinds``, ``outcome_kinds`` and ``failure_kinds`` are the task
    kinds that record a judgement, an outcome and a failure. ``change_kinds``
    are the task kinds that propose a change to how the work is done, such as
    new review guidance, so a decision on one can be read apart from a
    decision in the work. ``votes`` reads a deliberation's votes as
    judgements, and ``refusals`` reads the refused calls the coordinator
    recorded as failures. ``evidence_fields`` are the fields of an artefact,
    an output or an input that cite the evidence it rests on.
    ``consent_basis`` is a basis that covers every member, such as a charter
    every member agrees to when they join; a member who joined with a
    ``consent`` of their own keeps it. ``vocabulary`` is the set of tags a
    comparable correction draws on, and ``scale`` the set of assessments a
    comparable judgement draws on; with none set, any tag or assessment
    counts.
    """

    name: str = "default"
    judgement_kinds: tuple[str, ...] = ("review_rating", "judgement")
    outcome_kinds: tuple[str, ...] = ("outcome",)
    failure_kinds: tuple[str, ...] = ("failure",)
    change_kinds: tuple[str, ...] = ()
    votes: bool = True
    refusals: bool = True
    evidence_fields: tuple[str, ...] = ("sources", "evidence")
    consent_basis: str | None = None
    vocabulary: frozenset[str] | None = None
    scale: frozenset[str] | None = None


#: The conventions any CHAP workspace can be read under.
DEFAULT = LedgerSpec()

#: The tags The Intelligence Radar's reviewers give a decision or an edit.
RADAR_TAGS: frozenset[str] = frozenset({
    "source-not-independent", "evidence-added", "counterevidence-added",
    "scope-narrowed", "source-misread", "conditions-missing",
    "label-unsupported", "out-of-scope", "duplicate", "wording",
})

#: The assessments a Radar review rating, and a triage agent's advice, draw on.
RADAR_SCALE: frozenset[str] = frozenset({
    "sufficient", "partly-sufficient", "insufficient",
    "recommend-approve", "recommend-changes",
})

#: The Intelligence Radar's conventions, as its sample workspace records them.
RADAR = LedgerSpec(
    name="intelligence-radar",
    judgement_kinds=("review_rating", "triage_advice"),
    outcome_kinds=("outcome",),
    failure_kinds=("failure",),
    change_kinds=("change_proposal",),
    evidence_fields=("sources",),
    vocabulary=RADAR_TAGS,
    scale=RADAR_SCALE,
)

_CHOICE = {"approve": "approve", "override": "edit", "abstain": "abstain"}


# ---------------------------------------------------------------- helpers

def _blank(value: Any) -> bool:
    """True for a value that carries nothing: null, NaN, an empty string or container."""
    if value is None or value is pd.NA or value is pd.NaT:
        return True
    if isinstance(value, float) and value != value:
        return True
    if isinstance(value, (str, list, tuple, dict, set)):
        return len(value) == 0
    return False


def _str(value: Any) -> str | None:
    """A string, or None for anything else: what an id, a kind or a label must be."""
    return value if isinstance(value, str) and value else None


def _text(value: Any) -> str | None:
    """Free text as recorded: a string, or a scalar rendered as one; never a container."""
    if _blank(value) or isinstance(value, (dict, list, tuple, set)):
        return None
    return value if isinstance(value, str) else str(value)


def _uri_kind(uri: Any) -> str | None:
    if not isinstance(uri, str) or ":" not in uri:
        return None
    return uri.split(":", 1)[0]


def _as_list(value: Any) -> list:
    if _blank(value):
        return []
    if isinstance(value, (list, tuple)):
        return copy.deepcopy(list(value))
    return [copy.deepcopy(value)]


def _merged(*values: Any) -> list:
    """The items of every list given, in order, each once."""
    seen: list = []
    keys: set[str] = set()
    for value in values:
        for item in _as_list(value):
            key = json.dumps(item, sort_keys=True, default=str)
            if key not in keys:
                keys.add(key)
                seen.append(item)
    return seen


def _tags(value: Any) -> list[str]:
    """The tags a call carries: its strings, in order."""
    return [t for t in _as_list(value) if isinstance(t, str) and t]


def _tagged(tags: list, spec: LedgerSpec) -> bool:
    if not tags:
        return False
    return spec.vocabulary is None or all(t in spec.vocabulary for t in tags)


_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")


def _when(value: Any) -> pd.Timestamp | None:
    """A timestamp from an ISO 8601 string; anything else is no time at all."""
    if not isinstance(value, str) or not _ISO_DATE.match(value):
        return None
    ts = pd.to_datetime(value, utc=True, errors="coerce")
    return None if pd.isna(ts) else ts


def _entries(chain: Chain) -> list[dict]:
    return sorted((e for e in chain.events if isinstance(e, dict) and isinstance(e.get("seq"), int)),
                  key=lambda e: e["seq"])


def _links(chain: Chain) -> tuple[dict[int, str], set[int]]:
    """
    The chain link the record holds for each entry, and which of them the
    record itself carries.

    The next entry's prev_hash carries an entry's link where the next entry
    is the very next seq, and the workspace's chain head carries the last
    one. Where neither is read, as at the end of a log read without its head
    or before a gap, the link is recomputed from the entry, and the entry is
    left out of the anchored set.
    """
    entries = _entries(chain)
    links: dict[int, str] = {}
    anchored: set[int] = set()
    head = (chain.state or {}).get("chain_head") if chain.has_state else None
    for i, entry in enumerate(entries):
        seq = entry["seq"]
        if entry.get("prev_hash") is None:
            continue
        nxt = entries[i + 1] if i + 1 < len(entries) else None
        if nxt is not None and nxt["seq"] == seq + 1 and nxt.get("prev_hash") is not None:
            links[seq] = nxt["prev_hash"]
            anchored.add(seq)
        else:
            try:
                links[seq] = link_hash(entry_record(entry), entry["prev_hash"])
            except (TypeError, ValueError):
                continue
            if nxt is None and links[seq] == head:
                anchored.add(seq)
    return links, anchored


def _first_break(chain: Chain) -> int | None:
    """
    The seq of the first entry whose content does not give the link the
    record holds for it, or of the first entry missing from a log read from a
    store, or None where every link holds. Every row read from that entry or a
    later one rests on content the chain no longer vouches for.
    """
    entries = _entries(chain)
    head = (chain.state or {}).get("chain_head") if chain.has_state else None
    for i, entry in enumerate(entries):
        if entry.get("prev_hash") is None:
            continue
        try:
            link = link_hash(entry_record(entry), entry["prev_hash"])
        except (TypeError, ValueError):
            return entry["seq"]
        nxt = entries[i + 1] if i + 1 < len(entries) else None
        if nxt is not None and nxt["seq"] == entry["seq"] + 1:
            if nxt.get("prev_hash") is not None and nxt["prev_hash"] != link:
                return entry["seq"]
        elif nxt is not None and chain.has_state:
            # A store holds the whole log, so a missing entry is a break.
            return entry["seq"] + 1
        elif nxt is None and isinstance(head, str) and head != link:
            return entry["seq"]
    return None


def _params_by_seq(chain: Chain) -> dict[int, dict]:
    """The params of every accepted call, by seq."""
    out: dict[int, dict] = {}
    for entry in _entries(chain):
        env = entry.get("envelope")
        if isinstance(env, dict) and isinstance(env.get("params"), dict):
            out[entry["seq"]] = env["params"]
    return out


def _memberships(chain: Chain) -> dict[str, list[tuple[int, str | None, str | None]]]:
    """
    Each participant's joins, in order: the seq of the join, the role and the
    consent basis it carried. A row reads the membership in force at its own
    entry, so a member who leaves and rejoins in another role keeps the role
    each of their signals was made in.
    """
    out: dict[str, list[tuple[int, str | None, str | None]]] = {}
    for entry in _entries(chain):
        env = entry.get("envelope")
        if not isinstance(env, dict) or env.get("method") != "participant.join":
            continue
        p = env.get("params") or {}
        who = _str(p.get("from"))
        if who is None:
            continue
        given = p.get("consent")
        if isinstance(given, dict):
            basis = given.get("basis")
            given = basis if isinstance(basis, str) else json.dumps(given, sort_keys=True, default=str)
        out.setdefault(who, []).append((entry["seq"], _str(p.get("role")), _str(given)))
    return out


def _member_at(ctx: dict, actor: Any, seq: int) -> tuple[str | None, str | None]:
    """The role and the consent basis an actor held at an entry."""
    role = consent = None
    for at, r, c in ctx["members"].get(actor, ()):
        if at >= seq:
            break
        role, consent = r, c
    return role, consent or ctx["spec"].consent_basis


def _task_inputs(f: Frames) -> dict[str, Any]:
    """Each task's input: the stored task's where the source has state, else its creation's."""
    chain = f.chain
    out: dict[str, Any] = {}
    if chain.has_state:
        for tid, task in ((chain.state or {}).get("tasks") or {}).items():
            if isinstance(task, dict):
                out[tid] = task.get("input")
    params = _params_by_seq(chain)
    for tid, seq in f.created.items():
        if tid not in out:
            out[tid] = _spec_of(params.get(seq) or {}).get("input")
    return out


def _spec_of(params: dict) -> dict:
    """The task a creating call describes: its own params, or the successor it mints."""
    for key in ("new_task", "successor_task"):
        if isinstance(params.get(key), dict):
            return params[key]
    return params


def _assisted_by(*holders: Any) -> dict | None:
    for holder in holders:
        if isinstance(holder, dict) and isinstance(holder.get("assisted_by"), dict):
            return copy.deepcopy(holder["assisted_by"])
    return None


def _evidence_in(holder: Any, spec: LedgerSpec) -> list:
    if not isinstance(holder, dict):
        return []
    return _merged(*(holder.get(name) for name in spec.evidence_fields))


def _versions(f: Frames) -> dict[str, list[tuple[int, Any, str | None, str]]]:
    """
    Every version of each task's work, in log order: completions, review
    requests and edits, with who submitted each and how.
    """
    out: dict[str, list[tuple[int, Any, str | None, str]]] = {}
    for entry in _entries(f.chain):
        env = entry.get("envelope")
        if not isinstance(env, dict):
            continue
        p = env.get("params") or {}
        tid = _str(p.get("task_id"))
        if tid is None:
            continue
        method = env.get("method")
        if method == "task.complete" and "output" in p:
            out.setdefault(tid, []).append((entry["seq"], p["output"], _str(p.get("from")), method))
        elif method == "review.request" and "artefact" in p:
            out.setdefault(tid, []).append((entry["seq"], p["artefact"], _str(p.get("from")), method))
    for seq, tid, who, result in zip(f.overrides["seq"], f.overrides["task_id"],
                                     f.overrides["reviewer"], f.overrides["result"]):
        if result is not None and isinstance(tid, str):
            out.setdefault(tid, []).append((int(seq), result, _str(who), "decide.override"))
    for versions in out.values():
        versions.sort(key=lambda v: v[0])
    return out


def _version_before(ctx: dict, task_id: Any, seq: int) -> Any:
    last = None
    for at, artefact, _, _ in ctx["versions"].get(task_id, ()):
        if at >= seq:
            break
        last = artefact
    return last


def _producer_before(ctx: dict, task_id: Any, seq: int) -> str | None:
    """
    Who produced the version decided at ``seq``: the last member to complete
    the task before it, or, where the work was never completed through
    CHAP, the last to submit it for review.
    """
    completed = requested = None
    for at, _, who, method in ctx["versions"].get(task_id, ()):
        if at >= seq:
            break
        if method == "task.complete":
            completed = who
        elif method == "review.request":
            requested = who
    return completed or requested


def _option_key(value: Any) -> str:
    """An option id as CHAP compares it: its canonical form, so 1 and 1.0 are one id."""
    try:
        return canonicalize(value).decode("utf-8")
    except (TypeError, ValueError):
        return json.dumps(value, sort_keys=True, default=str)


def _answers(f: Frames) -> dict[int, tuple[str, int]]:
    """
    Each decision's follow-up answer and the seq of the answer, by the decision's seq.

    An answer counts for a decision when it answers a question asked on the
    decision's task, the decider answered it, and the question was asked
    after the decision and before the decider's next decision on the task,
    in the order of the log. An answer given as an option reads as the
    option's label.

    An answer names the question's id, and from chap-coordinator 0.3.7 the
    question's own entry names it too. In an older log the times or the order
    of the entries can settle which question had that id (``Frames.asked``),
    and otherwise the stored question says, where the source has state. From
    the log alone, an answer is then paired with a question only where one
    question open to the person answering, addressed to them or to a whole
    workspace or group, was waiting when they answered; otherwise it is left
    out. A question stays open until it is answered or the coordinator's
    notice that it lapsed.
    """
    chain = f.chain
    stored = ((chain.state or {}).get("whispers") or {}) if chain.has_state else {}
    asks: list[dict] = []
    by_key: dict[tuple, list] = {}

    def settled_ask(whisper_id: Any) -> dict | None:
        seq = f.asked.get(whisper_id)
        return None if seq is None else next((a for a in asks if a["seq"] == seq and not a["closed"]), None)

    def stored_ask(record: dict) -> dict | None:
        when = _when(record.get("asked_at"))
        candidates = [a for a in asks if not a["closed"] and a["task_id"] == record.get("task_id")
                      and a["asker"] == record.get("asker") and a["question"] == record.get("question")]
        exact = [a for a in candidates if when is not None and when in (a["ts"], a["arrived"])]
        return (exact or candidates or [None])[0]

    # One pass in log order: a question opens when asked and closes when it
    # is answered or lapses, so each answer meets the questions open at that
    # moment.
    for entry in _entries(chain):
        env = entry.get("envelope")
        if not isinstance(env, dict):
            continue
        p = env.get("params") or {}
        method = env.get("method")
        if method == "whisper.ask":
            to = p.get("to")
            to = [to] if isinstance(to, str) else [t for t in (to or []) if isinstance(t, str)]
            options = {_option_key(o.get("id")): o.get("label") for o in p.get("options") or []
                       if isinstance(o, dict) and "id" in o}
            asks.append({"seq": entry["seq"], "task_id": _str(p.get("task_id")),
                         "asker": _str(p.get("from")), "to": to, "question": p.get("question"),
                         "ts": _when(p.get("ts")), "arrived": _when(entry.get("arrived")),
                         "options": options, "closed": False})
        elif method == "notify.message" and p.get("kind") == "whisper_lapsed":
            # The coordinator's notice names the question's task and the
            # people it was put to; the earliest open question that fits lapsed.
            to = [t for t in (p.get("to") or []) if isinstance(t, str)]
            record = stored.get(p.get("whisper_id")) if isinstance(stored.get(p.get("whisper_id")), dict) else None
            lapsed = settled_ask(p.get("whisper_id")) or (stored_ask(record) if record is not None else next(
                (a for a in asks if not a["closed"] and a["task_id"] == _str(p.get("task_id"))
                 and any(t in to for t in a["to"])), None))
            if lapsed is not None:
                lapsed["closed"] = True
        elif method == "whisper.answer" and isinstance(p.get("whisper_id"), str):
            by = _str(p.get("from"))
            record = stored.get(p["whisper_id"]) if isinstance(stored.get(p["whisper_id"]), dict) else None
            ask = settled_ask(p["whisper_id"])
            if ask is None and record is not None:
                ask = stored_ask(record)
            elif ask is None:
                waiting = [a for a in asks if not a["closed"]
                           and (by in a["to"] or any(t.startswith(("workspace:", "group:")) for t in a["to"]))]
                ask = waiting[0] if len(waiting) == 1 else None
            if ask is None:
                continue
            ask["closed"] = True
            text = p.get("answer") if p.get("answer") is not None else p.get("answer_text")
            if _blank(text) and p.get("answer_option") is not None:
                text = ask["options"].get(_option_key(p["answer_option"]), p["answer_option"])
            if _blank(text) or ask["task_id"] is None:
                continue
            by_key.setdefault((ask["task_id"], by), []).append((ask["seq"], str(text), entry["seq"]))
    if not by_key:
        return {}
    for v in by_key.values():
        v.sort(key=lambda x: x[0])
    out: dict[int, tuple[str, int]] = {}
    d = f.decisions.sort_values("seq")
    for (tid, who), rows in d.groupby(["task_id", "reviewer"], sort=False):
        mine = by_key.get((tid, who))
        if not mine:
            continue
        seqs = [int(s) for s in rows["seq"]]
        for i, seq in enumerate(seqs):
            until = seqs[i + 1] if i + 1 < len(seqs) else None
            for asked, text, answer_seq in mine:
                if asked > seq and (until is None or asked < until):
                    out[seq] = (text, answer_seq)
                    break
    return out


def _input_key(kind: Any, given: Any) -> tuple | None:
    """What a stored task and its creation share: the kind, and the input's digest."""
    kind = _str(kind)
    digest = content_hash(given if given is not None else {})
    return None if kind is None or digest is None else (kind, digest)


def _creations(f: Frames, kinds: tuple[str, ...], ctx: dict) -> list[dict]:
    """
    The creation entries of the tasks of these kinds: seq, time, actor, task and input.

    What a row says comes from the creation entry itself, so it always agrees
    with the entry the row links to. A successor minted without a kind of its
    own takes the kind the task it replaces had. The task id is the one the
    stored task with that exact kind and input carries, where the source has
    state and that creation and that stored task alone share them; otherwise
    the one the replay paired with the creation, which ``id_certain``
    qualifies.
    """
    stored: dict[tuple, list[str]] = {}
    if f.chain.has_state:
        for tid, task in ((f.chain.state or {}).get("tasks") or {}).items():
            if isinstance(task, dict):
                key = _input_key(task.get("kind"), task.get("input"))
                if key is not None:
                    stored.setdefault(key, []).append(tid)
    made_list = []
    for tid, seq in f.created.items():
        p = ctx["params"].get(seq) or {}
        made = _spec_of(p)
        kind = _str(made.get("kind")) or ctx["kinds"].get(tid)
        if kind not in kinds:
            continue
        made_list.append((tid, seq, p, made, kind, _input_key(kind, made.get("input"))))
    shared: dict[tuple, int] = {}
    for *_, key in made_list:
        if key is not None:
            shared[key] = shared.get(key, 0) + 1
    out = []
    for tid, seq, p, made, kind, key in made_list:
        given = made.get("input") if isinstance(made.get("input"), dict) else {}
        certain = ctx["certain"].get(tid, False)
        matches = stored.get(key, []) if key is not None else []
        if len(matches) == 1 and shared.get(key) == 1:
            tid, certain = matches[0], True
        out.append({"seq": seq, "ts": ctx["ts"].get(seq), "actor": _str(p.get("from")),
                    "task_id": tid, "input": copy.deepcopy(given), "certain": certain})
    return sorted(out, key=lambda c: c["seq"])


def _head(ctx: dict, ledger: str, seq: int, ts: Any, actor: Any) -> dict:
    role, consent = _member_at(ctx, actor, seq)
    return {"row_id": f"{ledger}:{seq}", "workspace": ctx["workspace"], "seq": seq,
            "entry_hash": ctx["links"].get(seq), "ts": ts, "actor": actor,
            "actor_kind": _uri_kind(actor), "role": role, "_consent": consent}


def _person_consented(row: dict) -> bool:
    """A person's signal needs a consent basis; an agent's or a service's records under its operator."""
    return row["actor_kind"] not in ("human", None) or not _blank(row["_consent"])


# ----------------------------------------------------------- the ledgers

def _decision_rows(f: Frames, spec: LedgerSpec, ctx: dict) -> list[dict]:
    overrides = {int(s): r for s, r in zip(f.overrides["seq"], f.overrides["rationale"])}
    answered = _answers(f)
    rows: list[dict] = []
    for d in f.decisions.to_dict("records"):
        seq = int(d["seq"])
        kind = d["kind"]
        if kind == "reject":
            choice = "changes" if d.get("request_revision") is True else "decline"
        else:
            choice = _CHOICE.get(kind, kind)
        params = ctx["params"].get(seq, {})
        artefact = d.get("artefact")
        tid = d["task_id"]
        reason = overrides.get(seq) if kind == "override" else d.get("comment")
        if kind == "abstain" and _blank(reason):
            reason = d.get("abstain_category")
        reason = _text(reason)
        answer, answer_seq = answered.get(seq, (None, None))
        evidence = _merged(params.get("evidence"), params.get("policy_refs"),
                           _evidence_in(artefact, spec))
        digest = content_hash(artefact)
        task_kind = ctx["kinds"].get(tid)
        row = _head(ctx, "decision", seq, d["ts"], d["reviewer"])
        row.update({
            "task_id": tid, "task_kind": task_kind, "on_change": task_kind in spec.change_kinds,
            "choice": choice, "review_index": d.get("review_index"), "is_final": d.get("is_final"),
            "rule": d.get("rule"), "digest": digest, "digest_bound": d.get("digest_bound"),
            "reason": reason, "answer": answer, "answer_seq": answer_seq,
            "tags": _tags(d.get("tags")), "evidence": evidence,
            "proposed_by": _producer_before(ctx, tid, seq),
            "assisted_by": _assisted_by(artefact, ctx["inputs"].get(tid)),
            "consent": row.pop("_consent"),
            "scope": copy.deepcopy(params["scope"]) if isinstance(params.get("scope"), dict) else None,
            "id_certain": ctx["certain"].get(tid, False),
        })
        row.update(
            attributable=not _blank(row["actor"]) and not _blank(row["role"]),
            timed=not _blank(d["ts"]) and row["entry_hash"] is not None,
            linked=not _blank(tid) and digest is not None,
            reasoned=reason is not None or answer is not None,
            grounded=bool(evidence),
            consented=(not _blank(row["role"]) and not _blank(row["rule"])) or not _blank(row["consent"]),
            scoped=not _blank(task_kind) and digest is not None,
            comparable=choice in CHOICES,
        )
        rows.append(row)
    return rows


def _override_rows(f: Frames, spec: LedgerSpec, ctx: dict) -> list[dict]:
    rules = {int(s): r for s, r in zip(f.decisions["seq"], f.decisions["rule"])}
    rows: list[dict] = []
    for o in f.overrides.to_dict("records"):
        seq = int(o["seq"])
        tid = o["task_id"]
        params = ctx["params"].get(seq, {})
        diff = copy.deepcopy(params["diff"]) if isinstance(params.get("diff"), list) else []
        paths = [op.get("path") for op in diff if isinstance(op, dict)]
        proposer = _producer_before(ctx, tid, seq)
        based_on = o.get("based_on")
        assisted = _assisted_by(based_on, ctx["inputs"].get(tid))
        tags = _tags(o.get("tags"))
        evidence = _merged(params.get("evidence"), o.get("policy_refs"),
                           _evidence_in(o.get("result"), spec))
        reason = _text(o.get("rationale"))
        replaced, result = content_hash(based_on), content_hash(o.get("result"))
        task_kind = ctx["kinds"].get(tid)
        scope = copy.deepcopy(params["scope"]) if isinstance(params.get("scope"), dict) else None
        row = _head(ctx, "override", seq, o["ts"], o["reviewer"])
        row.update({
            "task_id": tid, "task_kind": task_kind,
            "proposed_by": proposer, "proposer_kind": _uri_kind(proposer),
            "assisted_by": assisted, "replaced_digest": replaced,
            "result_digest": result, "diff": diff, "n_ops": len(diff),
            "paths": paths, "reason": reason,
            "intent_preserved": o.get("intent_preserved"), "tags": tags,
            "evidence": evidence, "scope": scope, "consent": row.pop("_consent"),
            "id_certain": ctx["certain"].get(tid, False),
        })
        row.update(
            attributable=(not _blank(row["actor"]) and not _blank(row["role"]) and not _blank(proposer)
                          and (_uri_kind(proposer) != "agent" or assisted is not None)),
            timed=not _blank(o["ts"]) and row["entry_hash"] is not None,
            linked=not _blank(tid) and replaced is not None and result is not None,
            reasoned=reason is not None and not _blank(o.get("intent_preserved")),
            grounded=bool(evidence),
            consented=(not _blank(row["role"]) and not _blank(rules.get(seq))) or not _blank(row["consent"]),
            scoped=scope is not None or (not _blank(task_kind) and replaced is not None),
            comparable=_tagged(tags, spec),
        )
        rows.append(row)
    return rows


def _judgement_rows(f: Frames, spec: LedgerSpec, ctx: dict) -> list[dict]:
    rows: list[dict] = []
    judged = {t for t, k in ctx["kinds"].items() if k in spec.judgement_kinds}

    def add(seq, ts, actor, source, task_id, obj, criterion, assessment, confidence,
            reason, tags, evidence, assisted, on_scale, certain):
        version = _version_before(ctx, obj, seq) if obj else None
        digest = content_hash(version)
        row = _head(ctx, "judgement", seq, ts, actor)
        row.update({
            "source": source, "task_id": task_id, "object_task": obj,
            "object_digest": digest, "task_kind": ctx["kinds"].get(obj),
            "criterion": _text(criterion), "assessment": _str(assessment),
            "confidence": _text(confidence), "reason": _text(reason), "tags": tags,
            "evidence": evidence, "assisted_by": assisted, "consent": row.pop("_consent"),
            "id_certain": certain and (obj is None or ctx["certain"].get(obj, False)),
        })
        row.update(
            attributable=(not _blank(actor) and not _blank(row["role"])
                          and (_uri_kind(actor) != "agent" or assisted is not None)),
            timed=not _blank(ts) and row["entry_hash"] is not None,
            linked=obj is not None and digest is not None,
            reasoned=row["reason"] is not None,
            grounded=bool(evidence),
            consented=_person_consented({**row, "_consent": row["consent"]}),
            scoped=row["criterion"] is not None and digest is not None,
            comparable=row["assessment"] is not None and on_scale,
        )
        rows.append(row)

    for entry in _entries(f.chain):
        env = entry.get("envelope")
        if not isinstance(env, dict) or env.get("method") != "task.complete":
            continue
        p = env.get("params") or {}
        tid = _str(p.get("task_id"))
        if tid not in judged:
            continue
        seq = entry["seq"]
        given = p.get("output") if isinstance(p.get("output"), dict) else {}
        asked = ctx["inputs"].get(tid) if isinstance(ctx["inputs"].get(tid), dict) else {}
        assessment = _str(given.get("assessment"))
        add(seq, ctx["ts"].get(seq), _str(p.get("from")), "rating", tid,
            _str(given.get("judges")) or _str(asked.get("judges")),
            given.get("criterion") or asked.get("criterion"), assessment,
            given.get("confidence"), given.get("reason"), _tags(given.get("tags")),
            _evidence_in(given, spec), _assisted_by(given, asked),
            spec.scale is None or assessment in spec.scale, ctx["certain"].get(tid, False))

    if spec.votes and not f.votes.empty:
        topics = {d: (t, q) for d, t, q in zip(f.deliberations["deliberation_id"],
                                               f.deliberations["task_id"],
                                               f.deliberations["question"])}
        for v in f.votes.to_dict("records"):
            seq = int(v["seq"])
            p = ctx["params"].get(seq, {})
            task, question = topics.get(v["deliberation_id"], (None, None))
            task = _str(task)
            add(seq, v["ts"], v["voter"], "vote", task, task, question, _str(v.get("vote")), None,
                v.get("comment"), _tags(p.get("tags")), _merged(p.get("evidence")),
                _assisted_by(p), True, True)
    return rows


def _outcome_rows(f: Frames, spec: LedgerSpec, ctx: dict) -> list[dict]:
    rows: list[dict] = []
    settled: dict[str, list[dict]] = {}
    for d in ctx["decision_rows"]:
        if d["is_final"] is True:
            settled.setdefault(d["task_id"], []).append(d)
    for made in _creations(f, spec.outcome_kinds, ctx):
        seq, given = made["seq"], made["input"]
        tests = _str(given.get("tests"))
        earlier = [d for d in settled.get(tests, ()) if d["seq"] < seq]
        tested = max(earlier, key=lambda d: d["seq"]) if earlier else None
        seen = _when(given.get("seen_at")) or made["ts"]
        lag = None
        if tested is not None and seen is not None and not _blank(tested["ts"]):
            lag = (seen - tested["ts"]).total_seconds() / 86400
        evidence = _merged(given.get("source"), _evidence_in(given, spec))
        row = _head(ctx, "outcome", seq, made["ts"], made["actor"])
        row.update({
            "task_id": made["task_id"], "kind": _str(given.get("kind")),
            "verdict": _str(given.get("verdict")), "seen_at": seen, "tests_task": tests,
            "tests_seq": tested["seq"] if tested else None,
            "tests_row": tested["row_id"] if tested else None,
            "tests_choice": tested["choice"] if tested else None,
            "task_kind": ctx["kinds"].get(tests), "lag_days": lag,
            "reason": _text(given.get("reason")), "tags": _tags(given.get("tags")),
            "evidence": evidence, "consent": row.pop("_consent"),
            "id_certain": made["certain"] and (tests is None or ctx["certain"].get(tests, False)),
        })
        row.update(
            attributable=not _blank(row["actor"]) and not _blank(row["role"]),
            timed=not _blank(made["ts"]) and row["entry_hash"] is not None,
            linked=tested is not None, reasoned=row["reason"] is not None,
            grounded=bool(evidence),
            consented=_person_consented({**row, "_consent": row["consent"]}),
            scoped=not _blank(row["task_kind"]),
            comparable=row["kind"] is not None and row["verdict"] is not None,
        )
        rows.append(row)
    return rows


def _failure_rows(f: Frames, spec: LedgerSpec, ctx: dict) -> list[dict]:
    rows: list[dict] = []

    def add(seq, ts, actor, source, task_id, category, what, where, held, code, reason,
            tags, evidence, certain):
        kind = ctx["kinds"].get(held)
        row = _head(ctx, "failure", seq, ts, actor)
        row.update({
            "source": source, "task_id": task_id, "category": _str(category),
            "what": _text(what), "where": _text(where), "held_up": held,
            "held_up_kind": kind, "code": code, "reason": _text(reason), "tags": tags,
            "evidence": evidence, "consent": row.pop("_consent"),
            "id_certain": certain and (held is None or ctx["certain"].get(held, False)),
        })
        row.update(
            attributable=not _blank(actor) and not _blank(row["role"]),
            timed=not _blank(ts) and row["entry_hash"] is not None,
            linked=held is not None and held in ctx["kinds"],
            reasoned=row["reason"] is not None,
            grounded=bool(evidence) or row["where"] is not None,
            consented=_person_consented({**row, "_consent": row["consent"]}),
            scoped=not _blank(kind), comparable=row["category"] is not None,
        )
        rows.append(row)

    for made in _creations(f, spec.failure_kinds, ctx):
        given = made["input"]
        add(made["seq"], made["ts"], made["actor"], "task", made["task_id"],
            given.get("category"), given.get("what"), given.get("where"),
            _str(given.get("held_up")), None, given.get("reason"), _tags(given.get("tags")),
            _evidence_in(given, spec), made["certain"])

    if spec.refusals and not f.refusals.empty:
        entries = {e["seq"]: e for e in _entries(f.chain)}
        for r in f.refusals.to_dict("records"):
            seq = int(r["seq"])
            outcome = (entries.get(seq) or {}).get("outcome") or {}
            task = _str(r.get("task_id"))
            code = None if _blank(r.get("code")) else int(r["code"])
            add(seq, r["ts"], r["actor"], "refusal", task, f"refused:{code}", r["method"],
                "coordinator", task, code, outcome.get("message") if isinstance(outcome, dict) else None,
                [], [], True)
    return rows


_BUILDERS = {"decision": _decision_rows, "judgement": _judgement_rows,
             "override": _override_rows, "outcome": _outcome_rows,
             "failure": _failure_rows}


# ------------------------------------------------------- the result

def _json_value(value: Any) -> Any:
    """A cell as JSON carries it: timestamps in UTC ISO 8601, nulls as null."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, pd.Timestamp):
        ts = value.tz_convert("UTC") if value.tzinfo else value.tz_localize("UTC")
        return ts.strftime("%Y-%m-%dT%H:%M:%S.") + f"{ts.microsecond // 1000:03d}Z"
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return None if value != value else float(value)
    if isinstance(value, dict):
        return {str(k): _json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_value(v) for v in value]
    return value


def _json_rows(df: pd.DataFrame) -> list[dict]:
    return [{k: _json_value(v) for k, v in row.items()} for row in df.to_dict("records")]


def _jsonl(df: pd.DataFrame) -> str:
    lines = [json.dumps(r, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
             for r in _json_rows(df)]
    return "".join(line + "\n" for line in lines)


def _flat(df: pd.DataFrame, table: schema.Table) -> pd.DataFrame:
    """A copy with list and object cells as JSON text, for CSV and Parquet."""
    out = df.copy()
    for col in table.columns:
        if col.dtype in schema.UNTYPED:
            out[col.name] = out[col.name].map(
                lambda v: None if v is None else json.dumps(_json_value(v), sort_keys=True,
                                                            ensure_ascii=False))
    return out


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return "sha256:" + h.hexdigest()


#: Columns a pseudonymised copy rewrites, so verify compares the rest.
_PARTICIPANT_COLUMNS = ("actor", "proposed_by")


@dataclass
class Ledgers:
    """
    The ledgers of one workspace. Each ledger can be read as an attribute, by
    name as ``L["decision"]``, or by iteration.

    ``chain`` is kept so :meth:`verify` can check every row against the
    record it was read from.
    """

    decision: pd.DataFrame
    judgement: pd.DataFrame
    override: pd.DataFrame
    outcome: pd.DataFrame
    failure: pd.DataFrame
    chain: Chain = field(repr=False)
    spec: LedgerSpec = DEFAULT
    since: int | None = None
    pseudonymised: bool = False
    _links: dict = field(default_factory=dict, repr=False)
    _anchored: set = field(default_factory=set, repr=False)

    def __getitem__(self, name: str) -> pd.DataFrame:
        if name not in NAMES:
            raise KeyError(f"no ledger named {name!r}; the ledgers are {', '.join(NAMES)}")
        return getattr(self, name)

    def __iter__(self) -> Iterator[tuple[str, pd.DataFrame]]:
        for name in NAMES:
            yield name, getattr(self, name)

    def as_dict(self) -> dict[str, pd.DataFrame]:
        return dict(iter(self))

    @property
    def workspace(self) -> str:
        return self.chain.workspace

    @property
    def last_seq(self) -> int | None:
        seqs = [e["seq"] for e in _entries(self.chain)]
        return max(seqs) if seqs else None

    @property
    def chain_head(self) -> str | None:
        """The link of the last entry read, where the record holds it: the head of the chain."""
        last = self.last_seq
        return None if last is None or last not in self._anchored else self._links.get(last)

    def __repr__(self) -> str:
        counts = ", ".join(f"{name} {len(df)}" for name, df in self)
        return f"<Ledgers {self.workspace!r}: {counts}>"

    def summary(self) -> str:
        lines = [repr(self)]
        for name, df in self:
            if df.empty:
                lines.append(f"  {name:<10} no rows")
                continue
            ts = df["ts"].dropna()
            span = f", {ts.min():%Y-%m-%d} to {ts.max():%Y-%m-%d}" if len(ts) else ""
            lines.append(f"  {name:<10} {len(df):>6} rows, seq {int(df['seq'].min())} to "
                         f"{int(df['seq'].max())}{span}")
        return "\n".join(lines)

    def manifest(self, *, extracted_at: datetime | None = None) -> dict:
        """
        What the ledgers were read from and what they hold.

        The log's last seq and chain head name the record. Each ledger's
        ``sha256`` is the digest of its JSON Lines form, which holds one row on
        each line with the keys sorted, so any copy can be checked by writing it
        the same way.
        ``write`` adds the digest of every file it writes under ``files``.
        """
        from . import __version__
        when = extracted_at or datetime.now(timezone.utc)
        out: dict[str, Any] = {
            "workspace": self.workspace,
            "extracted_at": _json_value(pd.Timestamp(when)),
            "chap_analytics": __version__,
            "spec": self.spec.name,
            "since": self.since,
            "pseudonymised": self.pseudonymised,
            "log": {"entries": len(self.chain.events), "last_seq": self.last_seq,
                    "chain_head": self.chain_head},
            "ledgers": {},
        }
        for name, df in self:
            seqs = df["seq"].dropna()
            out["ledgers"][name] = {
                "rows": int(len(df)),
                "first_seq": int(seqs.min()) if len(seqs) else None,
                "last_seq": int(seqs.max()) if len(seqs) else None,
                "sha256": "sha256:" + hashlib.sha256(_jsonl(df).encode("utf-8")).hexdigest(),
            }
        return out

    def verify(self, chain: Chain | None = None) -> pd.DataFrame:
        """
        Check every row against the record.

        Three checks, and one row per ledger row with ``ok`` and, where it
        fails, the ``problem``:

        * the row's entry is canonicalised and hashed with the link before
          it, and the result must equal the row's ``entry_hash`` and the link
          the record holds for that entry: the next entry's prev_hash, or the
          chain head;
        * every link in the chain must hold, since a row also reads earlier
          entries, such as the version it decided and the role its actor
          joined with, and later ones, such as a follow-up answer. A row also
          fails when it, or the answer it carries, sits at or after the first
          link that fails;
        * the row must be the row the record gives: the ledgers are read
          again from the record, up to the last entry they were read from,
          and every column compared, apart from the participants of a
          pseudonymised copy. A signal the record holds and the ledgers lack
          is reported too.

        ``chain`` is the record to check against. By default it is the record
        the ledgers were read from. A later copy of the log can be given, and
        the entries after the last entry that the ledgers read are left out of
        the comparison, which reads them with the state the ledgers were read
        with. A row
        whose entry is the last one read, from a log read without its chain
        head, has no later link to be checked against, and fails as
        unanchored. A chain read with redaction fails, since the content it
        holds is no longer the content the links were made over.
        """
        chain = chain or self.chain
        entries = {e["seq"]: e for e in _entries(chain)}
        links, anchored = _links(chain)
        broken = _first_break(chain)
        last = self.last_seq
        if chain is self.chain or last is None:
            upto = chain
        else:
            # The entries the ledgers were read from, as the given copy holds
            # them, with the state the ledgers were read with: a ledger read
            # from a store is checked as a store reads, and one read from the
            # log alone as the log alone reads.
            upto = Chain(workspace=chain.workspace, state=self.chain.state, source=chain.source,
                         events=[e for e in _entries(chain) if e["seq"] <= last])
        fresh = _build(_project(upto), self.spec, self.since, links, anchored)
        out: list[dict] = []
        for name, df in self:
            again = {r["row_id"]: r for r in _json_rows(fresh[name])}
            for row in _json_rows(df):
                seq = row["seq"]
                problems = []
                entry = entries.get(seq)
                if entry is None:
                    problems.append("the log holds no entry at this seq")
                elif entry.get("prev_hash") is None:
                    problems.append("the entry is not hash-linked")
                else:
                    try:
                        link = link_hash(entry_record(entry), entry["prev_hash"])
                    except (TypeError, ValueError):
                        link = None
                    if link is None:
                        problems.append("the entry has no canonical form")
                    elif row["entry_hash"] != link:
                        problems.append("the entry's content does not give the row's entry_hash")
                    elif seq not in anchored:
                        problems.append("no later entry or chain head holds this entry's link")
                    elif links.get(seq) != link:
                        problems.append("the chain does not hold this entry's link")
                reach = max(seq, row.get("answer_seq") or seq)
                if broken is not None and reach >= broken:
                    problems.append(f"the chain breaks at seq {broken}, at or before what this row reads")
                expected = again.pop(row["row_id"], None)
                if expected is None:
                    problems.append("the record gives no such row")
                else:
                    skip = _PARTICIPANT_COLUMNS if self.pseudonymised else ()
                    differ = [c for c in expected if c not in skip and expected[c] != row.get(c)]
                    if differ:
                        problems.append("the row differs from what its entry gives in " + ", ".join(differ))
                out.append({"ledger": name, "row_id": row["row_id"], "seq": seq,
                            "ok": not problems, "problem": "; ".join(problems) or None})
            for row_id, row in again.items():
                out.append({"ledger": name, "row_id": row_id, "seq": row["seq"], "ok": False,
                            "problem": "the record holds this signal and the ledger lacks it"})
        return pd.DataFrame(out, columns=["ledger", "row_id", "seq", "ok", "problem"])

    def pseudonymised_copy(self, salt: str, *, keep: str | Iterable[str] = ()) -> "Ledgers":
        """
        A copy with every participant replaced by a pseudonym, for sharing the
        ledgers beyond the people who may read the record.

        A pseudonym is the URI's scheme and the first twelve hex digits of
        SHA-256 over the salt and the URI, as ``human:3f2a9c1b7d04``. The same
        participant has the same pseudonym in every ledger, and in every run
        made with the same salt, so rows can still be read together. ``keep``
        names a URI, or several, left as they are, such as the services. The
        entry hashes are untouched, so whoever holds the record can trace any
        row back to its entry. Free text, such as reasons, and roles are left
        as recorded, so a copy for a wider audience may need those removed
        too.
        """
        if not salt:
            raise ValueError("a pseudonym needs a salt, kept apart from the ledgers")
        kept = {keep} if isinstance(keep, str) else set(keep)

        def alias(uri: Any) -> Any:
            if not isinstance(uri, str) or uri in kept or ":" not in uri:
                return uri
            scheme = uri.split(":", 1)[0]
            digest = hashlib.sha256((salt + "\n" + uri).encode("utf-8")).hexdigest()[:12]
            return f"{scheme}:{digest}"

        copies: dict[str, pd.DataFrame] = {}
        for name, df in self:
            out = df.copy()
            for col in _PARTICIPANT_COLUMNS:
                if col in out.columns:
                    out[col] = out[col].map(alias).astype("string")
            copies[name] = out
        return Ledgers(**copies, chain=self.chain, spec=self.spec, since=self.since,
                       pseudonymised=True, _links=self._links, _anchored=self._anchored)

    def write(self, folder: str, format: str = "csv") -> list[str]:
        """
        Write each ledger, and a ``manifest.json`` beside them.

        ``format`` is ``csv``, ``jsonl`` or ``parquet``; Parquet needs
        pyarrow, the ``parquet`` extra. In CSV and Parquet, list and object
        cells are written as JSON text. Lines end in ``\\n`` on every
        platform. The manifest gives the SHA-256 of each file written under
        ``files``. Returns the paths written.
        """
        if format not in ("csv", "jsonl", "parquet"):
            raise ValueError("format is csv, jsonl or parquet")
        os.makedirs(folder, exist_ok=True)
        paths: list[str] = []
        files: dict[str, dict] = {}
        for name, df in self:
            table = schema.LEDGER_BY_NAME[name]
            path = os.path.join(folder, f"{name}.{format}")
            if format == "jsonl":
                with open(path, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(_jsonl(df))
            elif format == "csv":
                _flat(df, table).to_csv(path, index=False, lineterminator="\n")
            else:
                try:
                    _flat(df, table).to_parquet(path, index=False)
                except ImportError as exc:
                    raise ImportError("Parquet needs pyarrow: pip install 'chap-analytics[parquet]'") from exc
            files[name] = {"path": os.path.basename(path), "sha256": _sha256_file(path)}
            paths.append(path)
        manifest = self.manifest()
        manifest["files"] = files
        path = os.path.join(folder, "manifest.json")
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(manifest, fh, indent=2, sort_keys=True)
            fh.write("\n")
        paths.append(path)
        return paths


def extract(source: Chain | Frames, spec: LedgerSpec | None = None, *,
            since: int | None = None) -> Ledgers:
    """
    Read the ledgers out of a chain, or out of the frames already projected from one.

    ``since`` keeps the rows whose entry comes after that seq, for a daily
    run that reads what arrived since the last: pass the ``log.last_seq`` of
    the previous run's manifest. The rows are read with the whole chain in
    view, so an outcome recorded today still finds the decision it tests from
    months before. A decision whose follow-up answer arrived after ``since``
    is read again, with the answer, under the same ``row_id``, so a reader
    keeps the latest copy of each row.
    """
    f = source if isinstance(source, Frames) else _project(source)
    links, anchored = _links(f.chain)
    return _build(f, spec or DEFAULT, since, links, anchored)


def _build(f: Frames, spec: LedgerSpec, since: int | None, links: dict, anchored: set) -> Ledgers:
    chain = f.chain
    kinds = {t: _str(k) for t, k in zip(f.tasks["task_id"], f.tasks["kind"])}
    certain = {t: bool(c) if not _blank(c) else False
               for t, c in zip(f.tasks["task_id"], f.tasks["id_certain"])}
    ctx = {
        "workspace": chain.workspace,
        "links": links,
        "params": _params_by_seq(chain),
        "members": _memberships(chain),
        "spec": spec,
        "inputs": _task_inputs(f),
        "kinds": kinds,
        "certain": certain,
        "ts": dict(zip(f.events["seq"], f.events["ts"])),
        "versions": _versions(f),
    }
    built: dict[str, pd.DataFrame] = {}
    for name in NAMES:
        rows = _BUILDERS[name](f, spec, ctx)
        if name == "decision":
            # An outcome finds the decision it tests among every decision,
            # whichever run read that decision.
            ctx["decision_rows"] = rows
        if since is not None:
            rows = [r for r in rows if r["seq"] > since
                    or (r.get("answer_seq") is not None and r["answer_seq"] > since)]
        rows.sort(key=lambda r: r["seq"])
        built[name] = _enforce(schema.LEDGER_BY_NAME[name], rows).reset_index(drop=True)
    return Ledgers(**built, chain=chain, spec=spec, since=since, _links=links, _anchored=anchored)


# ------------------------------------------------- reading the ledgers

_FREQS = {"D": "D", "W": "W", "M": "M", "MS": "M", "ME": "M"}


def _period(ts: pd.Series, freq: str) -> pd.Series:
    """
    The start of each timestamp's period, in UTC: ``D`` a day, ``W`` a week
    from Monday, ``M`` a month from the 1st.
    """
    unit = _FREQS.get(freq)
    if unit is None:
        raise ValueError("freq is D, W or M")
    t = pd.to_datetime(ts, utc=True).dt.tz_convert("UTC").dt.tz_localize(None)
    if unit == "W":
        return (t.dt.normalize() - pd.to_timedelta(t.dt.weekday, unit="D")).dt.tz_localize("UTC")
    return t.dt.to_period(unit).dt.start_time.dt.tz_localize("UTC")


def _wilson(k: pd.Series, n: pd.Series) -> tuple[pd.Series, pd.Series]:
    from .stats import wilson
    low, high = wilson(k.to_numpy(dtype=float), n.to_numpy(dtype=float))
    return pd.Series(low, index=k.index), pd.Series(high, index=k.index)


def _in_the_work(L: Ledgers) -> pd.DataFrame:
    d = L.decision
    return d[~d["on_change"].fillna(False).astype(bool)]


def coverage(L: Ledgers) -> pd.DataFrame:
    """
    How far each property holds, ledger by ledger.

    One row per ledger and property: the rows the ledger holds, how many hold
    the property, and the share. A share below one says what the record
    leaves out for that kind of signal.
    """
    out = []
    for name, df in L:
        for prop in PROPERTIES:
            values = df[prop].dropna().astype(bool) if prop in df else pd.Series(dtype=bool)
            out.append({"ledger": name, "property": prop, "rows": int(len(df)),
                        "holds": int(values.sum()),
                        "share": float(values.mean()) if len(values) else float("nan")})
    return pd.DataFrame(out, columns=["ledger", "property", "rows", "holds", "share"])


def volume(L: Ledgers, freq: str = "W") -> pd.DataFrame:
    """Rows each ledger gains per period: ``period``, ``ledger``, ``rows``."""
    parts = []
    for name, df in L:
        if df.empty:
            continue
        g = df.assign(period=_period(df["ts"], freq)).groupby("period").size()
        parts.append(pd.DataFrame({"period": g.index, "ledger": name, "rows": g.to_numpy()}))
    if not parts:
        return pd.DataFrame(columns=["period", "ledger", "rows"])
    return pd.concat(parts, ignore_index=True).sort_values(["period", "ledger"]).reset_index(drop=True)


def choices(L: Ledgers, freq: str = "W", *, in_the_work: bool = True) -> pd.DataFrame:
    """
    The choices decisions make per period, with each choice's share of the
    period's decisions. ``in_the_work`` leaves out decisions on a change.
    """
    d = _in_the_work(L) if in_the_work else L.decision
    cols = ["period", "choice", "n", "share"]
    if d.empty:
        return pd.DataFrame(columns=cols)
    d = d.assign(period=_period(d["ts"], freq))
    n = d.groupby(["period", "choice"]).size().rename("n").reset_index()
    n["share"] = n["n"] / n.groupby("period")["n"].transform("sum")
    return n[cols].sort_values(["period", "choice"]).reset_index(drop=True)


def tag_shares(L: Ledgers, tags: Iterable[str] | None = None, freq: str = "W", *,
               ledger: str = "decision", top: int = 5) -> pd.DataFrame:
    """
    How often each tag recurs: per period, the rows of a ledger that carry it
    and their share of the period's rows. Without ``tags``, the ``top`` most
    common. A reason that keeps recurring is a candidate for a change to how
    the work is done. A share that falls after the change shows its effect.
    """
    df = _in_the_work(L) if ledger == "decision" else L[ledger]
    cols = ["period", "tag", "rows", "tagged", "share", "low", "high"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    if tags is None:
        counts = df["tags"].explode().dropna().value_counts()
        tags = list(counts.index[:top])
    tags = list(tags)
    df = df.assign(period=_period(df["ts"], freq))
    rows = df.groupby("period").size()
    parts = []
    for tag in tags:
        has = df["tags"].apply(lambda t, tag=tag: tag in t)
        k = has.groupby(df["period"]).sum().reindex(rows.index, fill_value=0)
        low, high = _wilson(k, rows)
        parts.append(pd.DataFrame({"period": rows.index, "tag": tag, "rows": rows.to_numpy(),
                                   "tagged": k.to_numpy(), "share": (k / rows).to_numpy(),
                                   "low": low.to_numpy(), "high": high.to_numpy()}))
    if not parts:
        return pd.DataFrame(columns=cols)
    return pd.concat(parts, ignore_index=True)[cols]


def by_actor(L: Ledgers, choice: str = "changes", *, role: str | None = None,
             min_rows: int = 1) -> pd.DataFrame:
    """
    How each decider decides: per decider, the decisions in the work, how
    many made ``choice``, the share and its 95% Wilson interval. ``role``
    keeps one role. A decider whose interval sits apart from the rest decides
    differently on the work they see.
    """
    d = _in_the_work(L)
    if role is not None:
        d = d[d["role"] == role]
    cols = ["actor", "role", "n", "k", "share", "low", "high"]
    if d.empty:
        return pd.DataFrame(columns=cols)
    g = d.groupby("actor")
    out = pd.DataFrame({"role": g["role"].agg(lambda r: r.dropna().mode().iloc[0] if r.notna().any() else None),
                        "n": g.size(), "k": g["choice"].apply(lambda c: int((c == choice).sum()))})
    out = out[out["n"] >= min_rows]
    out["share"] = out["k"] / out["n"]
    out["low"], out["high"] = _wilson(out["k"], out["n"])
    return out.reset_index()[cols].sort_values("share", ascending=False).reset_index(drop=True)


def by_assistant(L: Ledgers, tag: str, *, field: str = "model", freq: str = "W") -> pd.DataFrame:
    """
    What an assistant does to the work: per period and per value of
    ``assisted_by[field]``, the decisions on work it helped produce and the
    share carrying ``tag``. Work with no assistant recorded is left out.
    """
    d = _in_the_work(L)
    d = d[d["assisted_by"].apply(lambda a: isinstance(a, dict) and isinstance(a.get(field), str))]
    cols = ["period", "assistant", "n", "k", "share", "low", "high"]
    if d.empty:
        return pd.DataFrame(columns=cols)
    d = d.assign(period=_period(d["ts"], freq),
                 assistant=d["assisted_by"].apply(lambda a: a[field]),
                 hit=d["tags"].apply(lambda t: tag in t))
    g = d.groupby(["period", "assistant"])
    out = pd.DataFrame({"n": g.size(), "k": g["hit"].sum().astype(int)})
    # A period with no work from an assistant between two with some is a gap
    # in its line, so a chart does not join across it.
    every = sorted(set(_period(_in_the_work(L)["ts"], freq)))
    full = []
    for name, rows in out.groupby(level="assistant"):
        periods = rows.index.get_level_values("period")
        span = [q for q in every if periods.min() <= q <= periods.max()]
        full.append(rows.reindex(pd.MultiIndex.from_product([span, [name]], names=["period", "assistant"])))
    out = pd.concat(full).reset_index()
    out["n"] = out["n"].fillna(0).astype(int)
    out["k"] = out["k"].fillna(0).astype(int)
    out["share"] = (out["k"] / out["n"]).where(out["n"] > 0)
    out["low"], out["high"] = _wilson(out["k"], out["n"])
    return out[cols].sort_values(["assistant", "period"]).reset_index(drop=True)


def judgements_against_decisions(L: Ledgers) -> pd.DataFrame:
    """
    Each judgement beside the decision that followed it: the first decision
    in the work on the task judged, after the judgement in the log. Judgements
    with no decision after them are left out.
    """
    j = L.judgement[L.judgement["object_task"].notna()]
    d = _in_the_work(L)
    cols = ["row_id", "source", "actor", "actor_kind", "assessment", "object_task",
            "decision_row", "choice", "days_before"]
    if j.empty or d.empty:
        return pd.DataFrame(columns=cols)
    by_task = {t: g.sort_values("seq") for t, g in d.groupby("task_id")}
    out = []
    for r in j.itertuples(index=False):
        g = by_task.get(r.object_task)
        if g is None:
            continue
        after = g[g["seq"] > r.seq]
        if after.empty:
            continue
        nxt = after.iloc[0]
        out.append({"row_id": r.row_id, "source": r.source, "actor": r.actor,
                    "actor_kind": r.actor_kind, "assessment": r.assessment,
                    "object_task": r.object_task, "decision_row": nxt["row_id"],
                    "choice": nxt["choice"],
                    "days_before": (nxt["ts"] - r.ts).total_seconds() / 86400})
    return pd.DataFrame(out, columns=cols)


def outcomes_against_decisions(L: Ledgers) -> pd.DataFrame:
    """
    Each outcome that found the decision it tests, beside that decision. The
    frame holds the outcome's columns and the decision's columns, which are
    prefixed ``decision_``, and it keeps the outcome ledger's own index. The decision is looked up in the same
    ledgers, so for ledgers read with ``since`` an outcome testing an earlier
    decision has its columns null.
    """
    o = L.outcome.dropna(subset=["tests_seq"])
    if o.empty:
        return o.assign(**{f"decision_{c}": pd.Series(dtype="object") for c in L.decision.columns})
    d = L.decision.add_prefix("decision_").set_index("decision_seq", drop=False)
    joined = d.reindex(o["tests_seq"].astype(int).to_numpy())
    joined.index = o.index
    return pd.concat([o, joined], axis=1)


def overturns(L: Ledgers, by: str | pd.Series = "decision_task_kind") -> pd.DataFrame:
    """
    How often later outcomes overturn the decisions they test, per group:
    ``by`` is a column of :func:`outcomes_against_decisions`, or a Series on
    the outcome ledger's index, such as one computed from ``L.outcome``. The
    share comes with its 95% Wilson interval.
    """
    joined = outcomes_against_decisions(L)
    cols = ["group", "n", "overturned", "share", "low", "high"]
    if joined.empty:
        return pd.DataFrame(columns=cols)
    if isinstance(by, pd.Series):
        if not joined.index.isin(by.index).all():
            raise ValueError("by needs a value for every row of outcomes_against_decisions, on its index")
        group = by.reindex(joined.index)
    else:
        group = joined[by]
    group = group.astype("string").fillna("unknown")
    g = joined.assign(group=group, over=joined["verdict"] == "overturns").groupby("group")
    out = pd.DataFrame({"n": g.size(), "overturned": g["over"].sum().astype(int)}).reset_index()
    out["share"] = out["overturned"] / out["n"]
    out["low"], out["high"] = _wilson(out["overturned"], out["n"])
    return out[cols].sort_values("share", ascending=False).reset_index(drop=True)


def failures(L: Ledgers, freq: str = "M") -> pd.DataFrame:
    """Failures per period and category, and the kind of work each held up."""
    fl = L.failure
    cols = ["period", "category", "held_up_kind", "n"]
    if fl.empty:
        return pd.DataFrame(columns=cols)
    fl = fl.assign(period=_period(fl["ts"], freq),
                   category=fl["category"].astype("string").fillna("none"),
                   held_up_kind=fl["held_up_kind"].astype("string").fillna("none"))
    out = fl.groupby(["period", "category", "held_up_kind"]).size().rename("n").reset_index()
    return out[cols]
