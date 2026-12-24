"""
Which call made which id.

A coordinator gives an id to each task, whisper, deliberation and handoff, and
returns it in the answer to the call that made the thing. The log holds the
call, which was sent before the id existed. Three things can settle which call
made an id:

- The entry names the id under ``made``, as chap-coordinator writes it from
  0.3.7.
- The caller chose the id, as it may for a whisper, a deliberation or a
  handoff.
- The times leave one answer. An id from either coordinator begins with the
  millisecond it was made in, and each entry holds the millisecond its call
  ``arrived``. A coordinator handles one call at a time, so an id was made no
  earlier than the entry before its call and no later than the entry after it.

``Origins`` reads those from a log. What they leave open is paired in the order
of events by ``Openings``, which says of each pairing whether a second call
could have made the id.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right, insort
from collections import Counter
from datetime import datetime
from itertools import islice
from typing import Any, Callable, Iterator

from .load import is_refusal

#: The calls that make something, and the name its id goes by in later calls.
MAKERS = {
    "task.create": "task_id", "control.supersede": "task_id", "escalate.raise": "task_id",
    "whisper.ask": "whisper_id", "deliberate.open": "deliberation_id",
    "handoff.propose": "handoff_id",
}

#: The calls a coordinator accepts only where the workspace holds the task,
#: whisper, deliberation or handoff they name. A mention in any other call may
#: be a slip, or an id from somewhere else.
_CHECKED = {
    "task_id": {"task.update", "task.complete", "review.request", "review.acknowledge",
                "decide.approve", "decide.reject", "decide.override", "abstain.declare",
                "control.cancel", "control.supersede", "whisper.ask", "task.route",
                "review.depth", "escalate.auto"},
    "original_task_id": {"escalate.raise"},
    "whisper_id": {"whisper.answer", "notify.message"},
    "deliberation_id": {"deliberate.vote", "deliberate.comment", "deliberate.close"},
    "handoff_id": {"handoff.accept", "handoff.decline"},
}

_BASE32 = {c: i for i, c in enumerate("0123456789ABCDEFGHJKMNPQRSTVWXYZ")}


def _made_at(made: str) -> int | None:
    """The millisecond an id was made in: a ULID holds it in its first ten characters."""
    ulid = made.partition("_")[2]
    if len(ulid) != 26 or not all(c in _BASE32 for c in ulid):
        return None
    ms = 0
    for c in ulid[:10]:
        ms = ms * 32 + _BASE32[c]
    return ms


def _arrived_at(entry: Any) -> int | None:
    """The millisecond an entry says its call arrived."""
    try:
        return round(datetime.fromisoformat(entry["arrived"].replace("Z", "+00:00")).timestamp() * 1000)
    except (AttributeError, KeyError, TypeError, ValueError):
        return None


def _named(method: str, params: dict) -> Iterator[tuple[str, str]]:
    """Each id a call names that the coordinator checked, with what it is an id of."""
    for name, methods in _CHECKED.items():
        if method in methods and isinstance(params.get(name), str):
            yield "task_id" if name == "original_task_id" else name, params[name]
    if method == "handoff.propose" and isinstance(params.get("tasks"), list):
        for task in params["tasks"]:
            if isinstance(task, dict) and isinstance(task.get("task_id"), str):
                yield "task_id", task["task_id"]


def _match(ids: list[tuple[int, str]], calls: list[int], arrived: list[int]) -> dict[int, str] | None:
    """
    The pairs of call and id that the times leave no choice about.

    ``ids`` holds each id with its millisecond, oldest first, and ``calls`` the
    positions of the calls that could have made them. Ids are made in the order
    of the calls, so the earliest call each id could belong to, and the latest,
    follow from giving the ids out from the front and from the back. Where the
    two agree there is one answer. None means that some id fits no call, so the
    ids and the entries were not timed by the same clock.
    """
    end = len(arrived) - 1
    opens = [arrived[max(p - 1, 0)] for p in calls]
    closes = [arrived[min(p + 1, end)] for p in calls]
    first, at = [], -1
    for ms, _ in ids:
        at = max(at + 1, bisect_left(closes, ms))
        if at >= len(calls) or opens[at] > ms:
            return None
        first.append(at)
    last, at = [], len(calls)
    for ms, _ in reversed(ids):
        at = min(at - 1, bisect_right(opens, ms) - 1)
        last.append(at)
    # Two ids made in the same millisecond cannot be told apart by it.
    together = Counter(ms for ms, _ in ids)
    return {calls[a]: made for (ms, made), a, b in zip(ids, first, reversed(last))
            if a == b and together[ms] == 1}


class Origins:
    """
    What a log settles about which call made which id.

    ``made`` holds the id each call made, by the call's position in the log,
    where there is no doubt.
    """

    def __init__(self, events: list[Any]) -> None:
        self.made: dict[int, str] = {}
        #: When each entry arrived, kept only where the ids fit those times.
        self._arrived: list[int] = []
        calls: dict[str, list[int]] = {name: [] for name in MAKERS.values()}
        named: dict[str, set[str]] = {name: set() for name in MAKERS.values()}
        settled: set[str] = set()
        for pos, entry in enumerate(events):
            env = entry.get("envelope") if isinstance(entry, dict) and not is_refusal(entry) else None
            params = env.get("params") if isinstance(env, dict) else None
            if not isinstance(params, dict):
                continue
            method = env.get("method")
            for name, i in _named(method, params):
                named[name].add(i)
            name = MAKERS.get(method)
            if name is None:
                continue
            made = entry.get("made")
            made = made.get(name) if isinstance(made, dict) else None
            if made is None and name != "task_id":
                made = params.get(name)
            if isinstance(made, str) and made and made not in settled:
                self.made[pos] = made
                settled.add(made)
            else:
                calls[name].append(pos)
        self._named = set().union(*named.values())
        named = {name: ids - settled for name, ids in named.items()}
        first = events[0].get("seq") if events and isinstance(events[0], dict) else None
        self._partial = isinstance(first, int) and first > 0
        self._whole = not self._partial and all(len(named[n]) <= len(calls[n]) for n in calls)
        if any(calls.values()) and any(named.values()):
            self._read_times(events, calls, named)

    def _read_times(self, events: list[Any], calls: dict[str, list[int]],
                    named: dict[str, set[str]]) -> None:
        """Settle what the times settle, unless an id shows that they do not fit this log."""
        arrived = [_arrived_at(entry) for entry in events]
        if None in arrived or any(b < a for a, b in zip(arrived, arrived[1:])):
            return
        settled: dict[int, str] = {}
        for name, ids in named.items():
            times = sorted((ms, i) for i in ids if (ms := _made_at(i)) is not None)
            if self._partial:
                # A log that begins part-way through names ids made before it.
                times = [(ms, i) for ms, i in times if ms > arrived[0]]
            pairs = _match(times, calls[name], arrived)
            if pairs is None:
                return
            settled.update(pairs)
        self.made.update(settled)
        self._arrived = arrived

    def _time_of(self, made: str) -> int | None:
        return _made_at(made) if self._arrived else None

    def made_here(self, made: str) -> bool:
        """Whether the call that made this id is known to be in the log."""
        if made not in self._named:
            return False
        ms = self._time_of(made)
        return self._whole if ms is None else not self._partial or ms > self._arrived[0]

    def could_have_made(self, made: str, calls: list[int],
                        admits: Callable[[int], bool]) -> list[int]:
        """
        Those of ``calls``, positions in order, that could have made an id, likeliest first.

        ``admits`` is any other rule on them. Where the times say nothing the
        oldest call is the likeliest, and one more is listed if there is one,
        which is enough to doubt it.
        """
        ms = self._time_of(made)
        if ms is None:
            return list(islice(filter(admits, calls), 2))
        if ms < self._arrived[0]:
            return []
        fits = calls[bisect_left(calls, bisect_left(self._arrived, ms) - 1):
                     bisect_right(calls, bisect_right(self._arrived, ms))]
        return sorted(filter(admits, fits), key=lambda p: abs(self._arrived[p] - ms))


class Openings:
    """
    The calls of one kind whose ids a log leaves open.

    An id shows up when a later call names it, and ``claim`` attributes it to a
    call. A call that was given an id on a guess might have made another one,
    so it stays a candidate when the next id is judged.
    """

    def __init__(self, origins: Origins) -> None:
        self._origins = origins
        self._items: dict[int, Any] = {}
        self._waiting: list[int] = []
        self._guessed: list[int] = []

    def add(self, pos: int, item: Any) -> None:
        self._items[pos] = item
        self._waiting.append(pos)

    @property
    def waiting(self) -> list[Any]:
        """The calls no id has been attributed to, oldest first."""
        return [self._items[p] for p in self._waiting]

    @property
    def guessed(self) -> bool:
        """Whether any id was attributed on a guess."""
        return bool(self._guessed)

    def claim(self, made: str, admits: Callable[[Any], bool] = lambda item: True) -> tuple[Any | None, bool]:
        """
        The call that made an id, and whether no other call could have.

        ``admits`` is the coordinator's rule for the call that names the id.
        It accepts a vote from someone the deliberation was put to, so an
        accepted vote rules out every deliberation its voter was not in.
        """
        def candidates(rule: Callable[[Any], bool]) -> tuple[list[int], list[int]]:
            return tuple(self._origins.could_have_made(made, calls, lambda p: rule(self._items[p]))
                         for calls in (self._waiting, self._guessed))

        could, rivals = candidates(admits)
        if not could:
            # Every call that waits is ruled out, so the rule does not hold on this log.
            could, rivals = candidates(lambda item: True)
        if not could:
            return None, False
        sure = len(could) == 1 and not rivals and self._origins.made_here(made)
        self._waiting.remove(could[0])
        if not sure:
            insort(self._guessed, could[0])
        return self._items[could[0]], sure
