"""
Which call made which id.

The coordinator returns an id in its answer, and the log holds the call. These
tests build logs whose true pairs are known: by hand, from a simulated
coordinator with a clock of its own, and from the answers of a real one. A
pair the projection calls certain has to be the true one on every log.
"""
from __future__ import annotations

import random
from datetime import datetime, timezone

import pytest

pytest.importorskip("pandas")

from chap_analytics import frames, ledgers  # noqa: E402
from chap_analytics._origins import Origins  # noqa: E402
from chap_analytics.load import Chain  # noqa: E402
from older_logs import before_made  # noqa: E402

T0 = 1_790_000_000_000
ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
ANA, BO, BOT = "human:ana", "human:bo", "agent:bot"


def ident(prefix: str, ms: int, n: int) -> str:
    """An id made in millisecond ``ms``, as a coordinator makes one: a ULID after a prefix."""
    def base32(value, length):
        return "".join(ALPHABET[value >> 5 * i & 31] for i in reversed(range(length)))
    return f"{prefix}_{base32(ms, 10)}{base32(n * 0x9E3779B97F4A7C15 & (1 << 80) - 1, 16)}"


def stamp(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Log:
    """A log written by hand, one accepted call at a time, with a clock the test sets."""

    def __init__(self, first_seq: int = 0):
        self.entries: list[dict] = []
        self.first_seq, self.n = first_seq, 0

    def __call__(self, ms: int, method: str, actor: str = ANA, made=None, **params) -> None:
        entry = {"seq": self.first_seq + len(self.entries), "arrived": stamp(T0 + ms),
                 "envelope": {"jsonrpc": "2.0", "id": str(len(self.entries)), "method": method,
                              "params": {"workspace": "w", "from": actor, **params}}}
        if made is not None:
            entry["made"] = made
        self.entries.append(entry)

    def task(self, ms: int, kind: str, made_after: int = 0, named: bool = False) -> str:
        """A task.create arriving at ``ms`` whose id is made ``made_after`` milliseconds later."""
        self.n += 1
        tid = ident("tsk", T0 + ms + made_after, self.n)
        self(ms, "task.create", kind=kind, assignee=BOT, input={}, made={"task_id": tid} if named else None)
        return tid

    def start(self, ms: int, tid: str) -> None:
        self(ms, "task.update", BOT, task_id=tid, state="in_progress")

    def tasks(self):
        f = frames(Chain(workspace="w", events=self.entries, state=None, source="test"))
        return f.tasks.set_index("task_id")


def opened() -> Log:
    log = Log()
    log(0, "workspace.create", profiles=["core/1.0", "whisper/1.0"], mode="production")
    log(1, "participant.join", type="human")
    log(2, "participant.join", BOT, type="agent")
    return log


# ------------------------------------------------------- the entry names the id

def test_an_entry_that_names_the_task_settles_it():
    log = opened()
    a, b, c = (log.task(10, k, named=True) for k in ("first", "second", "third"))
    log.start(10, c)
    log.start(10, a)
    rows = log.tasks()
    assert rows["kind"].to_dict() == {a: "first", b: "second", c: "third"}
    assert rows["id_certain"].all()


def test_a_task_nothing_named_again_has_its_id():
    log = opened()
    tid = log.task(10, "left alone", named=True)
    assert log.tasks().index.tolist() == [tid]


@pytest.mark.parametrize("made", [None, {}, "tsk_1", {"task_id": 7}, {"task_id": ""}, {"artefact_id": "art_1"}])
def test_a_field_that_names_no_task_is_passed_by(made):
    log = opened()
    tid = log.task(10, "k")
    log.entries[-1]["made"] = made
    log.start(500, tid)
    assert log.tasks().loc[tid, "kind"] == "k"


def test_one_id_named_by_two_entries_belongs_to_the_first():
    log = opened()
    tid = log.task(10, "first", named=True)
    log.task(500, "second")
    log.entries[-1]["made"] = {"task_id": tid}
    rows = log.tasks()
    assert len(rows) == 2
    assert rows.loc[tid, "kind"] == "first"
    assert not rows.drop(index=tid)["id_certain"].any()


# --------------------------------------------------------- the times settle it

@pytest.mark.parametrize("made_after", [0, 2, -1], ids=["same millisecond", "from 0.3.0", "before 0.3.0"])
def test_tasks_picked_up_in_another_order_are_told_apart_by_their_times(made_after):
    # An entry's arrived is taken as its call begins, from 0.3.0, and was
    # taken once the call had run before that.
    log = opened()
    ids = [log.task(at, k, made_after) for at, k in ((100, "first"), (140, "second"), (180, "third"))]
    for n, tid in enumerate(reversed(ids)):
        log.start(300 + n, tid)
    rows = log.tasks()
    assert [rows.loc[t, "kind"] for t in ids] == ["first", "second", "third"]
    assert rows["id_certain"].all()


def test_a_task_created_beside_one_nobody_picked_up_is_paired_with_the_nearest_call():
    # The second id was made as the second call arrived. The first call might
    # have run until then, so the pair is right and still not beyond doubt.
    log = opened()
    log.task(100, "waiting")
    tid = log.task(140, "picked up")
    log.start(300, tid)
    rows = log.tasks()
    assert rows.loc[tid, "kind"] == "picked up"
    assert not rows["id_certain"].any()


def test_a_pause_between_two_calls_settles_the_task_picked_up():
    log = opened()
    log.task(100, "waiting")
    log(120, "participant.join", BO, type="human")
    tid = log.task(140, "picked up")
    log.start(300, tid)
    rows = log.tasks()
    assert rows.loc[tid, "kind"] == "picked up" and bool(rows.loc[tid, "id_certain"])


def test_two_tasks_made_in_one_millisecond_are_left_to_the_order_of_events():
    log = opened()
    a, b = log.task(100, "first"), log.task(100, "second")
    log.start(300, b)
    log.start(301, a)
    assert not log.tasks()["id_certain"].any()

    log = opened()
    a = log.task(100, "first")
    log.start(100, a)
    b = log.task(100, "second")
    log.start(100, b)
    rows = log.tasks()
    assert rows["kind"].to_dict() == {a: "first", b: "second"}
    assert rows["id_certain"].all(), "the first was picked up before the second was created"


@pytest.mark.parametrize("spoil", [
    lambda e: e[4].pop("arrived"),
    lambda e: e[4].update(arrived="this morning"),
    lambda e: e[4].update(arrived=stamp(T0 - 60_000)),
    lambda e: [x.update(arrived=stamp(T0 - 86_400_000 + i)) for i, x in enumerate(e)],
    lambda e: [x.update(arrived=stamp(T0 + 86_400_000 + i)) for i, x in enumerate(e)],
], ids=["missing", "not a time", "the clock went back", "a clock a day behind", "a clock a day ahead"])
def test_times_that_do_not_fit_the_ids_are_left_out_of_it(spoil):
    log = opened()
    ids = [log.task(at, "k") for at in (100, 140, 180)]
    for tid in reversed(ids):
        log.start(300, tid)
    spoil(log.entries)
    rows = log.tasks()
    assert len(rows) == 3 and not rows["id_certain"].any()


# -------------------------------------------- a log that begins part-way through

def test_a_task_from_before_the_log_begins_is_not_given_a_call_that_is_in_it():
    older = ident("tsk", T0 - 5_000, 99)
    log = Log(first_seq=200)
    mine = log.task(10, "mine")
    log.start(500, older)
    log.start(600, mine)
    rows = log.tasks()
    assert rows.loc[mine, "kind"] == "mine"
    assert rows["kind"].isna().to_dict() == {older: True, mine: False}
    # The first entry in this part arrived in the millisecond the task was
    # made in, and so may the call before it have, which is not here.
    assert not rows["id_certain"].any()


def test_nothing_is_certain_in_the_rest_of_a_log_whose_times_say_nothing():
    log = Log(first_seq=200)
    log.task(10, "mine")
    log.start(500, "tsk_from_before")
    assert not log.tasks()["id_certain"].any()


def test_an_id_the_coordinator_never_checked_is_not_certain():
    # A deliberation may name any task, so the id may come from elsewhere.
    for other_clock in (False, True):
        log = opened()
        log.task(100, "mine")
        elsewhere = ident("tsk", T0 + 100, 77)
        log(300, "deliberate.open", to=[ANA, BO], question="q", rule="all_approve", task_id=elsewhere)
        log.entries = before_made(log.entries, other_clock=other_clock)
        assert not log.tasks()["id_certain"].any()


# ------------------------------------------------ whispers and other questions

def asked(log: Log, ms: int, question: str) -> str:
    log.n += 1
    wid = ident("art", T0 + ms, log.n)
    log(ms, "whisper.ask", BOT, to=[ANA], question=question, deadline_ms=600_000, default_if_lapsed="no")
    return wid


def test_two_questions_to_one_person_answered_out_of_order_keep_their_answers():
    log = opened()
    first, second = asked(log, 100, "Which account?"), asked(log, 140, "How much?")
    log(300, "whisper.answer", ANA, whisper_id=second, answer="EUR 40")
    log(400, "whisper.answer", ANA, whisper_id=first, answer="Current")
    f = frames(Chain(workspace="w", events=log.entries, state=None, source="test"))
    rows = f.whispers.set_index("question")
    assert rows["answer"].to_dict() == {"Which account?": "Current", "How much?": "EUR 40"}
    assert rows["id_certain"].all()


def test_the_question_left_over_from_a_guess_is_a_guess_too():
    # Either answer could be to either question. Once the first answer had
    # been attached to one of them on a guess, the other was reported as
    # beyond doubt.
    log = opened()
    first, second = asked(log, 100, "Which account?"), asked(log, 140, "How much?")
    log(300, "whisper.answer", ANA, whisper_id=second, answer="EUR 40")
    log(400, "whisper.answer", ANA, whisper_id=first, answer="Current")
    events = before_made(log.entries, other_clock=True)
    f = frames(Chain(workspace="w", events=events, state=None, source="test"))
    assert not f.whispers["id_certain"].any()


# ------------------------------------------------------- against known answers

def simulated(seed: int, arrived_first: bool) -> tuple[list[dict], dict[int, str]]:
    """
    A random log, and the id each call made, by the entry's seq.

    Calls come from 0 to 40 milliseconds apart and run for up to 4. ``arrived``
    is taken as a call begins, as chap-coordinator does from 0.3.0, or once it
    has run, as it did before.
    """
    rnd = random.Random(seed)
    log, truth, now, n = Log(), {}, 0, 0
    live, asks, talks, offers = [], [], [], []

    def call(method, actor=ANA, prefix=None, **params):
        nonlocal now, n
        now += rnd.choice([0, 0, 1, 3, 40])
        began, now = now, now + rnd.choice([0, 0, 0, 1, 2])
        made = None
        if prefix:
            n += 1
            made = truth[len(log.entries)] = ident(prefix, T0 + now, n)
        now += rnd.choice([0, 0, 1, 2])
        log(began if arrived_first else now, method, actor, **params)
        return made

    call("workspace.create", profiles=["core/1.0"], mode="production")
    for uri in (ANA, BO, BOT):
        call("participant.join", uri, type=uri.split(":")[0])
    for _ in range(rnd.randint(5, 60)):
        act = rnd.random()
        if act < 0.35 or not live:
            for _ in range(rnd.choice([1, 1, 2, 5])):
                live.append(call("task.create", prefix="tsk", kind=f"k{n}", assignee=BOT, input={}))
            continue
        tid = rnd.choice(live)
        if act < 0.55:
            call("task.update", BOT, task_id=tid, state="in_progress")
        elif act < 0.62:
            live.append(call("control.supersede", prefix="tsk", task_id=tid, successor_task={"kind": f"k{n}"}))
            live.remove(tid)
        elif act < 0.66:
            live.append(call("escalate.raise", BOT, prefix="tsk", original_task_id=tid, new_task={"kind": f"k{n}", "assignee": BO}))
            live.remove(tid)
        elif act < 0.74:
            asks.append((call("whisper.ask", BOT, prefix="art", task_id=tid, to=[to := rnd.choice([ANA, BO])],
                              question=f"q{n}", deadline_ms=1000, default_if_lapsed="no"), to))
        elif act < 0.80 and asks:
            wid, to = asks.pop(rnd.randrange(len(asks)))
            call("whisper.answer", to, whisper_id=wid, answer="yes")
        elif act < 0.86:
            talks.append(call("deliberate.open", prefix="dlb", to=[ANA, BO], question=f"q{n}", rule="all_approve"))
        elif act < 0.92 and talks:
            call(rnd.choice(["deliberate.vote", "deliberate.comment"]), rnd.choice([ANA, BO]),
                 deliberation_id=rnd.choice(talks), vote="yea")
        elif act < 0.96:
            offers.append(call("handoff.propose", BOT, prefix="hnd", to=BO, tasks=[{"task_id": tid}]))
        elif offers:
            call("handoff.accept", BO, handoff_id=offers.pop(rnd.randrange(len(offers))))
    return log.entries, truth


def pairs(entries: list[dict]) -> dict[str, tuple[int | None, bool]]:
    """Each id the tables hold, with the seq of the call it is paired with and whether that is certain."""
    from chap_analytics.frames import _replay
    ix = _replay(Chain(workspace="w", events=entries, state=None, source="test"))
    seqs = [e["seq"] for e in entries]
    out = {}
    for things, at in ((ix.tasks, "created_pos"), (ix.whispers, "pos"), (ix.delibs, "pos"), (ix.handoffs, "pos")):
        for i, thing in things.items():
            pos = getattr(thing, at)
            out[i] = (None if pos is None else seqs[pos], thing.id_certain)
    return out


@pytest.mark.parametrize("arrived_first", [True, False], ids=["from 0.3.0", "before 0.3.0"])
@pytest.mark.parametrize("cut", [0, 0.4], ids=["whole", "the rest of a log"])
def test_a_pair_reported_as_certain_is_the_true_one(arrived_first, cut):
    certain = right = named = 0
    for seed in range(150):
        entries, truth = simulated(seed, arrived_first)
        entries = entries[int(len(entries) * cut):]
        maker = {i: seq for seq, i in truth.items()}
        for i, (seq, sure) in pairs(entries).items():
            if i.startswith("("):
                continue
            named += 1
            made_by = maker[i] if maker[i] >= entries[0]["seq"] else None
            right += seq == made_by
            certain += sure
            assert not sure or seq == made_by, f"seed {seed}: {i} is reported as made by {seq}, and {made_by} made it"
    # Floors for these crowded logs, where many calls share a millisecond.
    assert named > 1000 and right / named > 0.8
    assert certain / named > (0.1 if cut else 0.4)


def test_the_order_of_events_alone_reports_no_wrong_pair_as_certain():
    for seed in range(150):
        entries, truth = simulated(seed, True)
        maker = {i: seq for seq, i in truth.items()}
        for i, (seq, sure) in pairs(before_made(entries, other_clock=True)).items():
            assert not sure or i.startswith("(") or seq == maker[i], f"seed {seed}: {i}"


def test_a_log_whose_entries_name_everything_leaves_nothing_open():
    for seed in range(40):
        entries, truth = simulated(seed, True)
        names = {"tsk": "task_id", "art": "whisper_id", "dlb": "deliberation_id", "hnd": "handoff_id"}
        for entry in entries:
            if entry["seq"] in truth:
                entry["made"] = {names[truth[entry["seq"]][:3]]: truth[entry["seq"]]}
        assert pairs(before_made(entries, other_clock=True)) != {} and pairs(entries) == {
            i: (seq, True) for seq, i in truth.items()}


def test_a_real_coordinator_and_the_ids_it_answered_with():
    coordinator = pytest.importorskip("chap_coordinator")
    for seed in range(20):
        rnd, n = random.Random(seed), 0
        coord = coordinator.Coordinator(coordinator.CoordinatorOptions())

        def send(method, actor=ANA, **params):
            nonlocal n
            n += 1
            answer = coord.dispatch({"jsonrpc": "2.0", "id": str(n), "method": method,
                                     "params": {"workspace": "w", "from": actor, **params}})
            assert "result" in answer, answer
            return answer["result"]

        send("workspace.create", profiles=["core/1.0"], mode="production")
        for uri in (ANA, BOT):
            send("participant.join", uri, type=uri.split(":")[0])
        made = {}
        for _ in range(30):
            if made and rnd.random() < 0.6:
                send("task.update", BOT, task_id=rnd.choice(list(made)), state="in_progress")
            else:
                kind = f"k{n}"
                made[send("task.create", kind=kind, assignee=BOT, input={})["task_id"]] = kind
        log = send("audit.read")["entries"]
        for entries in (log, before_made(log), before_made(log, other_clock=True)):
            f = frames(Chain(workspace="w", events=entries, state=None, source="audit.read"))
            sure = f.tasks[f.tasks["id_certain"]].set_index("task_id")["kind"].to_dict()
            assert sure.items() <= made.items()
        named = frames(Chain(workspace="w", events=log, state=None, source="audit.read")).tasks
        if any("made" in entry for entry in log):
            assert named.set_index("task_id")["kind"].to_dict() == made and named["id_certain"].all()


def test_an_empty_log_settles_nothing():
    assert Origins([]).made == {}
    assert Origins([None, "stray", {"seq": 1}]).made == {}
    assert ledgers.extract(Chain(workspace="w", events=[], state=None, source="test")).decision.empty
