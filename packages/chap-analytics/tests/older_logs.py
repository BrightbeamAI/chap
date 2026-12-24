"""
Logs as coordinators wrote them before an entry named what its call made.

chap-coordinator names it under ``made`` from 0.3.7. A log from an earlier
release is the same log without that field, so the tests take the field out of
a log a real coordinator wrote.
"""
from __future__ import annotations

import pytest

from chap_analytics import frames, from_coordinator
from chap_analytics.load import Chain

#: Runs a test on the log a coordinator writes now, and on the log an earlier one wrote.
on_both_logs = pytest.mark.parametrize("older", [False, True], ids=["the entries name it", "before 0.3.7"])


def before_made(entries: list[dict], *, other_clock: bool = False) -> list[dict]:
    """
    ``entries`` as a coordinator before 0.3.7 would have written them.

    With ``other_clock`` the entries are also timed by a clock the ids were
    not made by, as in simulated data. The times then say nothing about which
    call made which id, and the order of events is all there is.
    """
    out = []
    for n, entry in enumerate(entries):
        entry = {k: v for k, v in entry.items() if k != "made"}
        if other_clock:
            entry["arrived"] = f"2020-01-01T{n // 3600:02d}:{n // 60 % 60:02d}:{n % 60:02d}.000Z"
        out.append(entry)
    return out


def read_both_ways(coord, workspace: str = "w", *, older: bool = False):
    """
    The tables of one workspace read from the log alone, and with server state.

    ``older`` reads the log an earlier coordinator would have written, and
    leaves the order of events as all it says about which call made which id.
    """
    log = coord.dispatch({"jsonrpc": "2.0", "id": "r", "method": "audit.read",
                          "params": {"workspace": workspace, "from": "human:ana"}})["result"]["entries"]
    whole = from_coordinator(coord, workspace=workspace)
    events = whole.events
    if older:
        log, events = before_made(log, other_clock=True), before_made(events, other_clock=True)
    return (frames(Chain(workspace=workspace, events=log, state=None, source="audit.read")),
            frames(Chain(workspace=workspace, events=events, state=whole.state, source="coordinator")))
