"""
Six months of The Intelligence Radar's contribution review, against a real coordinator.

Every contribution, reviewer and decision here is synthetic: generated data
that represents contributions to the Radar, made to show what the ledgers
read. None of it is a record of real contributions or real people.

The review desk opens a task for each contribution, the contributor completes
it with the contribution, the desk asks a reviewer to review it, and the
reviewer approves it, asks for changes, declines it, or edits it and approves
the result. Specialist reviewers rate the evidence, a triage agent advises
from August, a monthly edition publishes what was approved, later editions
show which labels held, and the desk and the publisher record what failed.
All of it is recorded under the conventions ``ledgers.RADAR`` reads.

Some of what happens is planted, so the ledgers have something to find and
the tests can check they find it. ``TIMELINE`` names each planted event, and
an event after the end of a shorter run does not happen.

* Until review guidance version 2 is released with the July edition, label
  changes resting on a vendor's own benchmark are common, and most are sent
  back tagged ``source-not-independent``. Some slip through, and a later
  edition moves the label back.
* The editors approve the vendor-benchmark test in July. From the release,
  fewer label changes rest on vendor benchmarks, reviewers catch nearly all
  of them, and decisions come sooner.
* On 1 September a new model goes behind contributors' assistants. Drafts it
  helps with misread sources more often, and edits tagged ``source-misread``
  rise. The change is withdrawn on 12 October.
* One reviewer, ``human:r-04``, asks for changes more often than the rest.

``detailed`` records more on each call: a reason on every decision, the
evidence a decision rests on, a scope on every edit, a consent basis for
every person who joins, and a follow-up question after most requests for
changes.
"""
from __future__ import annotations

import heapq
import math
import numbers
import random
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from ._canonical import content_hash

WORKSPACE = "wsp_intelligence_radar_demo"
PROFILES = ["core/1.0", "review/1.0", "whisper/1.0", "deliberation/1.0", "audit-scitt/1.0"]
START = datetime(2026, 6, 1, 9, 0, tzinfo=timezone.utc)  # a Monday

DESK = "service:review-desk"
PUBLISHER = "service:publisher"
TRIAGE = "agent:triage"
REVIEWERS = [f"human:r-{i:02d}" for i in range(1, 7)]
EDITORS = [f"human:e-{i:02d}" for i in range(1, 4)]
BOARD = [f"human:b-{i:02d}" for i in range(1, 4)]
STRICT = "human:r-04"

#: The planted events, by date. The notebook and the tests read them here.
TIMELINE: dict[str, Any] = {
    "start": START,
    "guidance_proposed": datetime(2026, 7, 14, 10, 0, tzinfo=timezone.utc),
    "guidance_release": datetime(2026, 7, 31, 16, 0, tzinfo=timezone.utc),
    "model_change": datetime(2026, 9, 1, 9, 0, tzinfo=timezone.utc),
    "model_withdrawn": datetime(2026, 10, 12, 9, 0, tzinfo=timezone.utc),
    "strict_reviewer": STRICT,
    "models": {"before": "model-a", "changed": "model-b"},
}

KINDS = ["correction", "new_evidence", "label_change", "new_entry"]
KIND_WEIGHTS = [0.32, 0.28, 0.30, 0.10]
LABELS = ["Use", "Trial", "Evaluate", "Wait", "Prepare"]

REASONS = {
    "source-not-independent": [
        "Only the vendor's own benchmark supports the move.",
        "The benchmark is published by the vendor it ranks.",
        "No independent source repeats the figure.",
    ],
    "approve": [
        "Two independent sources confirm the figure.",
        "A public evaluation repeats the result.",
        "The evidence carries the label under the stated conditions.",
    ],
    "evidence-added": ["New independent evidence supports the entry."],
    "counterevidence-added": ["The counterevidence is sound and changes the judgement."],
    "scope-narrowed": ["Conditions narrowed to what the evidence shows."],
    "wording": ["Wording tightened; the judgement is unchanged."],
    "conditions-missing": ["Adds the conditions the label holds under."],
    "source-misread": ["The draft reads the source's figure as its own claim.",
                       "The source reports a pilot, and the draft reads it as adoption."],
    "label-unsupported": ["The evidence does not carry the label proposed."],
    "out-of-scope": ["Out of the Radar's scope."],
    "duplicate": ["Duplicates a contribution already decided."],
}
ANSWERS = {
    "source-not-independent": [
        "The benchmark is published by the vendor it ranks.",
        "Every figure traces back to the vendor's own press release.",
    ],
    "label-unsupported": ["The pilot results are from one site only."],
}


def _iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _working(t: datetime) -> datetime:
    """The same moment, or the next working hour if it falls outside one."""
    while True:
        if t.weekday() >= 5:
            t = (t + timedelta(days=7 - t.weekday())).replace(hour=9, minute=0, second=0)
            continue
        if t.hour < 9:
            return t.replace(hour=9, minute=0, second=0)
        if t.hour >= 17:
            t = (t + timedelta(days=1)).replace(hour=9, minute=0, second=0)
            continue
        return t


class _Item:
    """One contribution, and what is true of it."""

    def __init__(self, **kw: Any):
        self.__dict__.update(kw)
        self.task_id: str | None = None
        self.passes = 0
        self.approved_digest: str | None = None
        self.final: str | None = None
        self.reviewer: str | None = None
        self.body: dict | None = None
        self.published = False
        self.edition: str | None = None
        self.recused = False
        self.judged = False
        self.appealed = False


class Radar:
    """Drives the coordinator through the months, one timed event at a time."""

    def __init__(self, seed: int, months: int, detailed: bool, store: Any = None):
        try:
            from chap_coordinator import Coordinator, CoordinatorOptions
        except ImportError as exc:  # pragma: no cover - depends on the environment
            raise ImportError("Generating the sample needs chap-coordinator: "
                              "pip install 'chap-analytics[coordinator]'") from exc
        if not isinstance(months, numbers.Integral) or isinstance(months, bool) or months < 1:
            raise ValueError("months is a whole number of months, one or more")
        months = int(months)
        options = dict(default_profiles=PROFILES, deterministic_clock=True, enable_chain=True)
        if store is not None:
            options["store"] = store
        self.coord = Coordinator(CoordinatorOptions(**options))
        self.rnd = random.Random(seed)
        # The follow-up questions and their answers draw from a stream of
        # their own, and an approval's reason from another, so ``detailed``
        # changes what is recorded about the work and leaves the work, and
        # every reason it gives, the same.
        self.prose = random.Random(f"{seed}:prose")
        self.reasons = random.Random(f"{seed}:reasons")
        self.detailed = detailed
        self.appeals = 0
        self.now = START
        self.end = START + timedelta(days=round(months * 365.25 / 12))
        self.queue: list = []
        self.n = 0
        self.items: list[_Item] = []
        self.contributors: list[str] = []
        self.guidance = 1
        self.guidance_approved = False
        self.model, self.harness = "model-a", "radar-mcp 1.4.0"
        self.editions: list[str] = []

    # -- the clock and the calls -------------------------------------------

    def at(self, when: datetime, fn: Callable, *args: Any, aside: bool = False) -> None:
        """
        Schedule ``fn`` at ``when``. An event ``aside`` from the work, such
        as a follow-up question, sorts after the work's own events at the
        same moment, so adding one never reorders the work.
        """
        if when <= self.end:
            heapq.heappush(self.queue, (when, int(aside), self.n, fn, args))
            self.n += 1

    def dispatch(self, method: str, params: dict, actor: str) -> dict:
        if hasattr(self.coord, "_clock_ms") and self.coord._clock_ms is not None:
            self.coord._clock_ms = int(self.now.timestamp() * 1000) - 1000
        return self.coord.dispatch({"jsonrpc": "2.0", "id": method, "method": method,
                                    "params": {"workspace": WORKSPACE, "from": actor,
                                               "ts": _iso(self.now), **params}})

    def call(self, method: str, params: dict, actor: str) -> dict:
        res = self.dispatch(method, params, actor)
        if "error" in res:
            raise RuntimeError(
                f"{method} refused: {res['error']['code']} {res['error']['message']}. "
                "The sample drives the coordinator that is installed, so a refusal "
                "means the protocol has moved and the sample has to follow.")
        return res.get("result", {})

    def later(self, days: float) -> datetime:
        return _working(self.now + timedelta(days=days))

    def chance(self, p: float) -> bool:
        return self.rnd.random() < p

    def pick(self, options: list) -> Any:
        return options[self.rnd.randrange(len(options))]

    # -- the run -------------------------------------------------------------

    def run(self) -> None:
        self.call("workspace.create", {"profiles": PROFILES}, DESK)
        self.join(DESK, "service", "review-desk")
        self.join(PUBLISHER, "service", "publisher")
        self.join(TRIAGE, "agent", "triage")
        for uri in REVIEWERS:
            self.join(uri, "human", "reviewer", "Bylaws 3.4")
        for uri in EDITORS:
            self.join(uri, "human", "editor", "Bylaws 3.4")
        for uri in BOARD:
            self.join(uri, "human", "board", "Bylaws 3.4")
        for _ in range(40):
            uri = f"human:c-{self.rnd.getrandbits(16):04x}"
            while uri in self.contributors:
                uri = f"human:c-{self.rnd.getrandbits(16):04x}"
            self.contributors.append(uri)
            self.join(uri, "human", "contributor", "Contributor terms 2.1" if self.detailed else None)

        day = START
        while day <= self.end:
            if day.weekday() < 5:
                for _ in range(self.rnd.randint(15, 25)):
                    self.at(day + timedelta(minutes=self.rnd.randint(0, 479)), self.arrive)
            day += timedelta(days=1)
        month = START
        while month <= self.end:
            nxt = (month.replace(day=28) + timedelta(days=4)).replace(day=1)
            last = nxt - timedelta(days=1)
            while last.weekday() >= 5:
                last -= timedelta(days=1)
            self.at(last.replace(hour=16, minute=0), self.edition)
            month = nxt
        self.at(TIMELINE["guidance_proposed"], self.propose_change, "review guidance",
                {"version": 2, "change": "Add one test: is a benchmark published by the vendor it ranks?"},
                EDITORS[0], EDITORS[1], "Label changes sent back for the same reason, again and again.")
        self.at(TIMELINE["model_change"] - timedelta(days=4), self.propose_change,
                "assistant harness", {"model": "model-b", "harness": "radar-mcp 1.5.0"},
                EDITORS[2], EDITORS[0], "A newer model behind contributors' assistants.")
        self.at(TIMELINE["model_change"], self.set_model, "model-b", "radar-mcp 1.5.0")
        self.at(TIMELINE["model_withdrawn"] - timedelta(days=3), self.propose_change,
                "assistant harness", {"model": "model-a", "harness": "radar-mcp 1.5.1",
                                      "withdraws": "model-b"},
                EDITORS[0], EDITORS[1], "Edits tagged source-misread rose on drafts the new model helped with.")
        self.at(TIMELINE["model_withdrawn"], self.set_model, "model-a", "radar-mcp 1.5.1")
        for when in (datetime(2026, 7, 8, 11, 0, tzinfo=timezone.utc),
                     datetime(2026, 9, 16, 14, 0, tzinfo=timezone.utc),
                     datetime(2026, 11, 4, 10, 0, tzinfo=timezone.utc)):
            self.at(when, self.self_approval)
        for when in (datetime(2026, 8, 19, 10, 0, tzinfo=timezone.utc),
                     datetime(2026, 10, 21, 10, 0, tzinfo=timezone.utc)):
            self.at(when, self.appeal)

        while self.queue:
            when, _, _, fn, args = heapq.heappop(self.queue)
            self.now = max(self.now, when)
            fn(*args)

    def join(self, uri: str, kind: str, role: str, consent: str | None = None) -> None:
        params: dict[str, Any] = {"type": kind, "role": role}
        if consent:
            params["consent"] = {"basis": consent}
        self.call("participant.join", params, uri)

    def set_model(self, model: str, harness: str) -> None:
        self.model, self.harness = model, harness

    # -- a contribution --------------------------------------------------------

    def arrive(self) -> None:
        kind = self.rnd.choices(KINDS, KIND_WEIGHTS)[0]
        released = self.now >= TIMELINE["guidance_release"]
        vendor = kind == "label_change" and self.chance(0.05 if released else 0.45)
        assisted = self.chance(0.7)
        model = self.model if assisted else None
        misread = assisted and self.chance(0.25 if model == "model-b" else 0.05)
        entry = f"IR-{self.rnd.randint(1, 103):03d}"
        item = _Item(kind=kind, vendor=vendor, model=model, harness=self.harness if assisted else None,
                     misread=misread, entry=entry, contributor=self.pick(self.contributors))
        self.items.append(item)
        item.task_id = self.call("task.create", {
            "kind": kind, "assignee": item.contributor, "review_required": True,
            "input": {"entry": entry, "base": {"edition": self.editions[-1] if self.editions else "2026-05"}},
        }, DESK)["task_id"]
        if self.chance(0.06):
            self.call("task.create", {"kind": "failure", "assignee": DESK, "input": {
                "what": "contribution incomplete", "where": "review desk",
                "category": "needs-info", "held_up": item.task_id,
                "reason": "The contribution names no source for its claim."}}, DESK)
            self.at(self.later(self.rnd.uniform(1, 3)), self.submit, item)
        else:
            self.at(self.now + timedelta(minutes=self.rnd.randint(5, 90)), self.submit, item)

    def artefact(self, item: _Item) -> dict:
        if item.vendor and item.passes == 0:
            sources = [f"https://vendor-{self.rnd.randint(1, 9)}.example/benchmark"]
        else:
            sources = [f"https://eval.example/{self.rnd.randint(100, 999)}"]
            if self.chance(0.5):
                sources.append(f"https://arxiv.org/abs/2609.{self.rnd.randint(10000, 99999)}")
        body: dict[str, Any] = {"entry": item.entry, "kind": item.kind, "sources": sources,
                                "summary": f"{item.kind.replace('_', ' ')} for {item.entry}"}
        if item.kind in ("label_change", "new_entry"):
            body["label"] = self.pick(LABELS)
            body["conditions"] = "Where the stated conditions hold."
        if item.model:
            body["assisted_by"] = {"app": "Claude", "model": item.model, "harness": item.harness}
        return body

    def submit(self, item: _Item) -> None:
        item.body = self.artefact(item)
        self.call("task.complete", {"task_id": item.task_id, "output": item.body}, item.contributor)
        if item.reviewer is None:
            pool = EDITORS if item.kind in ("label_change", "new_entry") else REVIEWERS
            item.reviewer = self.pick(pool)
        self.call("review.request", {"task_id": item.task_id, "artefact": item.body,
                                     "to": [item.reviewer]}, DESK)
        if item.passes == 0 and item.kind == "label_change" and not item.judged:
            item.judged = True
            if self.now >= datetime(2026, 8, 3, tzinfo=timezone.utc):
                self.at(self.now + timedelta(minutes=self.rnd.randint(10, 120)), self.advise, item)
            if self.chance(0.6):
                self.at(self.later(self.rnd.uniform(0.2, 1.5)), self.rate, item)
        released = self.now >= TIMELINE["guidance_release"]
        median = 2.0 if released else 3.2
        wait = math.exp(math.log(median) + self.rnd.gauss(0, 0.45))
        self.at(self.later(wait), self.decide, item)

    def advise(self, item: _Item) -> None:
        tid = self.call("task.create", {"kind": "triage_advice", "assignee": TRIAGE, "input": {
            "judges": item.task_id, "criterion": "route"}}, DESK)["task_id"]
        flagged = item.vendor and self.chance(0.7)
        self.call("task.complete", {"task_id": tid, "output": {
            "judges": item.task_id, "criterion": "route",
            "assessment": "recommend-changes" if flagged else "recommend-approve",
            "reason": ("The only source is the vendor's own benchmark." if flagged
                       else "The sources are independent of the vendor."),
            "sources": item.body["sources"], "confidence": "0.8" if flagged else "0.6",
            "assisted_by": {"model": "triage-model-1", "harness": "radar-triage 0.3.0"}}}, TRIAGE)

    def rate(self, item: _Item) -> None:
        rater = self.pick([r for r in REVIEWERS if r != item.reviewer])
        tid = self.call("task.create", {"kind": "review_rating", "assignee": rater, "input": {
            "judges": item.task_id, "criterion": "evidence-sufficiency"}}, DESK)["task_id"]
        if item.vendor:
            assessment, tags = self.pick(["insufficient", "partly-sufficient"]), ["source-not-independent"]
            reason = "Published by the vendor whose product it ranks."
        else:
            assessment, tags = self.pick(["sufficient", "sufficient", "partly-sufficient"]), []
            reason = "Run by a group with no stake in the result."
        self.call("task.complete", {"task_id": tid, "output": {
            "judges": item.task_id, "criterion": "evidence-sufficiency",
            "assessment": assessment, "reason": reason, "tags": tags,
            "sources": item.body["sources"]}}, rater)

    def decide(self, item: _Item) -> None:
        reviewer = item.reviewer
        if item.passes == 0 and not item.recused and self.chance(0.012):
            # The reviewer recuses, and the desk carries the contribution on
            # in a successor for another reviewer.
            item.recused = True
            self.call("abstain.declare", {"task_id": item.task_id, "category": "conflict_of_interest",
                                          "reason": "I contributed to the entry this changes."}, reviewer)
            pool = EDITORS if item.kind in ("label_change", "new_entry") else REVIEWERS
            item.reviewer = self.pick([r for r in pool if r != reviewer])
            item.task_id = self.call("escalate.raise", {
                "original_task_id": item.task_id,
                "reason": "The reviewer recused.",
                "new_task": {"kind": item.kind, "assignee": item.contributor, "review_required": True,
                             "input": {"entry": item.entry}}}, DESK)["new_task_id"]
            self.at(self.now + timedelta(minutes=self.rnd.randint(5, 60)), self.submit, item)
            return
        released = self.now >= TIMELINE["guidance_release"]
        strict = 0.15 if reviewer == STRICT else 0.0
        if item.passes == 0 and item.vendor and self.chance(0.95 if released else 0.72):
            return self.send_back(item, "source-not-independent")
        if item.passes == 0 and item.misread and self.chance(0.85):
            return self.edit(item, "source-misread")
        roll = self.rnd.random()
        if item.passes == 0:
            if roll < 0.04:
                return self.decline(item)
            if roll < 0.14 + strict:
                return self.send_back(item, self.pick(["label-unsupported", "conditions-missing"]))
            if roll < 0.14 + strict + (0.12 if item.kind in ("label_change", "new_entry") else 0.06):
                return self.edit(item, self.pick(["scope-narrowed", "wording", "conditions-missing"]))
        elif roll < 0.05 + strict / 2:
            return self.send_back(item, "label-unsupported")
        elif roll < 0.15:
            return self.edit(item, self.pick(["scope-narrowed", "wording"]))
        self.approve(item)

    def evidence(self, item: _Item) -> dict:
        """What a decision rests on beyond the contribution's own sources: the reviewer's notes."""
        return {"evidence": [f"review-notes:{item.entry}"]} if self.detailed else {}

    def approve(self, item: _Item) -> None:
        tag = "evidence-added" if item.passes else self.pick(
            [None, None, "evidence-added", "counterevidence-added"])
        params: dict[str, Any] = {"task_id": item.task_id,
                                  "approved_artefact_digest": content_hash(item.body),
                                  **self.evidence(item)}
        if tag:
            params["tags"] = [tag]
        reasons = REASONS.get(tag) or REASONS["approve"]
        text = reasons[self.reasons.randrange(len(reasons))]
        given = self.reasons.random() < 0.8
        if self.detailed or tag or given:
            params["comment"] = text
        self.call("decide.approve", params, item.reviewer)
        self.settle(item, "approve", item.body)

    def send_back(self, item: _Item, tag: str) -> None:
        self.call("decide.reject", {"task_id": item.task_id, "request_revision": True,
                                    "comment": self.pick(REASONS[tag]), "tags": [tag],
                                    **self.evidence(item)}, item.reviewer)
        item.passes += 1
        asked = self.prose.random() < (0.9 if self.detailed else 0.5)
        delay = timedelta(minutes=self.prose.randint(2, 30))
        if asked:
            self.at(self.now + delay, self.ask, item, item.task_id, item.reviewer, tag, aside=True)
        self.at(self.later(self.rnd.uniform(1, 4)), self.submit, item)

    def ask(self, item: _Item, task_id: str, reviewer: str, tag: str) -> None:
        wid = self.call("whisper.ask", {"task_id": task_id, "to": [reviewer],
                                        "question": "What in the evidence decided it?",
                                        "deadline_ms": 86_400_000, "default_if_lapsed": "no_answer"},
                        DESK)["whisper_id"]
        self.at(self.now + timedelta(days=1, minutes=1), self.lapse, aside=True)
        if self.prose.random() < 0.8:
            delay = timedelta(minutes=self.prose.randint(5, 240))
            self.at(self.now + delay, self.answer, wid, reviewer, tag, aside=True)

    def answer(self, wid: str, reviewer: str, tag: str) -> None:
        options = ANSWERS.get(tag) or REASONS.get(tag) or ["The evidence did not carry it."]
        text = options[self.prose.randrange(len(options))]
        self.call("whisper.answer", {"whisper_id": wid, "answer": text}, reviewer)

    def lapse(self) -> None:
        """The coordinator marks a question nobody answered by its deadline."""
        if hasattr(self.coord, "_clock_ms") and self.coord._clock_ms is not None:
            self.coord._clock_ms = int(self.now.timestamp() * 1000) - 1000
        self.coord.check_whisper_lapses(WORKSPACE, now=_iso(self.now))

    def edit(self, item: _Item, tag: str) -> None:
        body = item.body
        if tag == "source-misread":
            diff = [{"op": "replace", "path": "/summary",
                     "value": f"{body['summary']}: the source's figure, attributed to the source"}]
        elif "conditions" in body:
            diff = [{"op": "replace", "path": "/conditions",
                     "value": "Only for regulated workloads with an evaluation in place."}]
        else:
            diff = [{"op": "replace", "path": "/summary", "value": f"{body['summary']}, reworded"}]
        params: dict[str, Any] = {"task_id": item.task_id, "diff": diff,
                                  "rationale": self.pick(REASONS[tag]), "tags": [tag],
                                  "intent_preserved": tag != "source-misread" or self.chance(0.6),
                                  **self.evidence(item)}
        if self.detailed:
            params["scope"] = {"who": "this entry", "when": "from the next edition",
                               "what": item.entry}
        self.call("decide.override", params, item.reviewer)
        result = dict(body)
        result[diff[0]["path"].lstrip("/")] = diff[0]["value"]
        self.settle(item, "edit", result)

    def decline(self, item: _Item) -> None:
        tag = self.pick(["out-of-scope", "duplicate"])
        self.call("decide.reject", {"task_id": item.task_id, "comment": self.pick(REASONS[tag]),
                                    "tags": [tag], **self.evidence(item)}, item.reviewer)
        item.final = "decline"

    def settle(self, item: _Item, final: str, approved: dict) -> None:
        item.final = final
        item.approved_digest = content_hash(approved)

    # -- the editions, the outcomes and the failures ------------------------

    def edition(self) -> None:
        name = self.now.strftime("%Y-%m")
        if self.now >= TIMELINE["guidance_release"] and self.guidance_approved:
            self.guidance = 2
        published = []
        for item in self.items:
            if not item.approved_digest or item.published:
                continue
            if self.chance(0.03):
                self.call("task.create", {"kind": "failure", "assignee": PUBLISHER, "input": {
                    "what": "edit no longer applies", "where": "publisher",
                    "category": "stale-edit", "held_up": item.task_id,
                    "reason": f"{item.entry} changed after the edit was approved.",
                    "sources": [f"actions/run/{self.rnd.randint(1000, 9999)}"]}}, PUBLISHER)
                continue
            item.published, item.edition = True, name
            published.append({"task": item.task_id, "digest": item.approved_digest})
        tid = self.call("task.create", {"kind": "radar.publication", "assignee": EDITORS[0], "input": {
            "edition": name, "guidance_version": self.guidance, "contributions": published}},
            PUBLISHER)["task_id"]
        self.call("task.complete", {"task_id": tid, "output": {"edition": name,
                                                               "published": len(published)}},
                  EDITORS[0])
        self.outcomes(name)
        self.editions.append(name)

    def outcomes(self, edition: str) -> None:
        """A later edition tests the label changes earlier editions published."""
        if not self.editions:
            return
        previous = self.editions[-1]
        for item in self.items:
            if not item.published or item.edition != previous:
                continue
            if item.kind == "label_change":
                missed = item.vendor and item.passes == 0
                if self.chance(0.6 if missed else 0.003):
                    self.outcome(item, "overturns", "label-moved",
                                 f"The {edition} edition moved {item.entry}'s label back.",
                                 f"edition {edition}")
                elif self.chance(0.25):
                    self.outcome(item, "confirms", "label-held",
                                 f"{item.entry}'s label held in the {edition} edition.",
                                 f"edition {edition}")
            elif item.kind == "correction":
                if self.chance(0.02):
                    self.outcome(item, "overturns", "reader-correction",
                                 "A reader reported the corrected figure is still wrong.",
                                 "reader report")
                elif self.chance(0.2):
                    self.outcome(item, "confirms", "correction-held",
                                 f"The corrected figure for {item.entry} stood in the {edition} edition.",
                                 f"edition {edition}")

    def outcome(self, item: _Item, verdict: str, kind: str, reason: str, source: str) -> None:
        self.call("task.create", {"kind": "outcome", "assignee": PUBLISHER, "input": {
            "tests": item.task_id, "verdict": verdict, "kind": kind, "seen_at": _iso(self.now),
            "reason": reason, "source": source}}, PUBLISHER)

    def propose_change(self, obj: str, change: dict, author: str, decider: str, why: str) -> None:
        tid = self.call("task.create", {"kind": "change_proposal", "assignee": author,
                                        "review_required": True,
                                        "input": {"object": obj, "why": why}}, author)["task_id"]
        proposal = {"object": obj, **change, "why": why}
        self.call("task.complete", {"task_id": tid, "output": proposal}, author)
        self.call("review.request", {"task_id": tid, "artefact": proposal, "to": [decider]}, DESK)
        self.at(self.later(2), self.decide_change, tid, proposal, obj, decider)

    def decide_change(self, tid: str, proposal: dict, obj: str, decider: str) -> None:
        self.call("decide.approve", {"task_id": tid, "approved_artefact_digest": content_hash(proposal),
                                     "comment": "Tested against last month's cases.",
                                     "evidence": ["the decisions the proposal cites"]}, decider)
        if obj == "review guidance":
            self.guidance_approved = True

    def self_approval(self) -> None:
        """A contributor tries to approve their own contribution, and the coordinator refuses."""
        open_items = [i for i in self.items if i.final is None and i.body is not None]
        if open_items:
            item = open_items[-1]
            res = self.dispatch("decide.approve", {"task_id": item.task_id}, item.contributor)
            if "error" not in res:  # pragma: no cover - the protocol would have moved
                raise RuntimeError("decide.approve by the work's author was accepted")

    def appeal(self) -> None:
        declined = [i for i in self.items if i.final == "decline" and not i.appealed]
        if not declined:
            return
        item = declined[-1]
        item.appealed = True
        did = self.call("deliberate.open", {
            "task_id": item.task_id, "to": BOARD, "rule": "quorum:2",
            "question": f"Should the appeal against the decline of the {item.entry} contribution be upheld?"},
            BOARD[0])["deliberation_id"]
        # The first appeal is upheld and the second dismissed, so the record
        # holds one of each.
        self.appeals += 1
        votes = ["yea", "yea", "nay"] if self.appeals == 1 else ["nay", "yea", "nay"]
        when = self.now
        for member, vote in zip(BOARD, votes):
            when = when + timedelta(hours=self.rnd.randint(2, 30))
            self.at(when, self.vote, did, member, vote)
        self.at(when + timedelta(hours=1), self.close, did, item)

    def vote(self, did: str, member: str, vote: str) -> None:
        self.call("deliberate.vote", {"deliberation_id": did, "vote": vote,
                                      "comment": "The entry is within scope." if vote == "yea"
                                      else "The scope rule applies."}, member)

    def close(self, did: str, item: _Item) -> None:
        result = self.call("deliberate.close", {"deliberation_id": did}, BOARD[0])
        upheld = result.get("outcome") == "approved"
        self.outcome(item, "overturns" if upheld else "confirms",
                     "appeal-upheld" if upheld else "appeal-dismissed",
                     "The Board heard the appeal.", "Board minutes")
