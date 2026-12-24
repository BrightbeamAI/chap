"""
Run the calls in an example and print what a coordinator answers.

    python examples/run.py        the examples there are
    python examples/run.py 05     every call on the page of example 05, with its answer

Works from a clone with Python alone, or with chap-coordinator installed.

The calls come from the page itself. Each JSON block that holds a call is
sent, and so is every call in a block that holds a list of them. A block that
holds a `result` or an `error` is the answer to the call before it. The page
shows the ids this script prints, because the coordinator here takes its ids
and its clock from a counter.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

if sys.version_info < (3, 10):
    raise SystemExit(f"CHAP needs Python 3.10 or newer. This is {sys.version_info.major}.{sys.version_info.minor}.")

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "packages" / "coordinator-py"))

from chap_coordinator import Coordinator, CoordinatorOptions  # noqa: E402

#: The examples' pages. 00 is a walk through the reference server with curl.
PAGES = [p for p in sorted(HERE.glob("[0-9][0-9]-*.md")) if not p.name.startswith("00")]

#: An example that begins where another ends.
CARRIES_ON_FROM = {"03": "02"}

#: What the coordinator's clock decides, which a page shows as its story has it.
TIMES = {"created", "joined", "arrived", "requested_at", "valid_from"}


def page(number: str) -> Path:
    """The page of an example, by the number its name begins with."""
    for path in PAGES:
        if path.name.startswith(f"{number}-"):
            return path
    raise SystemExit(f"no example {number}. Run without a number to list them.")


def blocks(path: Path):
    """What the page's JSON blocks hold, in order."""
    for text in re.findall(r"^```json\n(.*?)^```$", path.read_text(encoding="utf-8"), re.S | re.M):
        value = json.loads(text)
        yield from value if isinstance(value, list) else [value]


def steps(number: str):
    """Each call of an example with the answer its page shows, or None where it shows none."""
    before = CARRIES_ON_FROM.get(number)
    if before:
        yield from steps(before)
    call = None
    for block in blocks(page(number)):
        if "method" in block:
            if call:
                yield call, None
            call = block
        elif "result" in block or "error" in block:
            yield call, block
            call = None
    if call:
        yield call, None


def agrees(shown, answer) -> bool:
    """Whether an answer holds everything the page shows of it, times aside."""
    if isinstance(shown, dict):
        return isinstance(answer, dict) and all(
            k in answer and (k in TIMES or agrees(v, answer[k])) for k, v in shown.items())
    if isinstance(shown, list):
        return isinstance(answer, list) and len(shown) == len(answer) and all(map(agrees, shown, answer))
    return type(shown) is type(answer) and shown == answer


def run(number: str, say=lambda call, answer: None) -> Coordinator:
    """Send an example's calls to a new coordinator. An answer the page does not show must be a result."""
    coord = Coordinator(CoordinatorOptions(deterministic_ids=True, deterministic_clock=True, enable_chain=True))
    for call, shown in steps(number):
        answer = coord.dispatch(call)
        say(call, answer)
        if not (agrees(shown, answer) if shown else "result" in answer):
            raise SystemExit(f"{call['id']} {call['method']}: the coordinator answers {json.dumps(answer)}, "
                             f"and the page shows {json.dumps(shown)}")
    return coord


def main(args: list[str]) -> None:
    if not args:
        for path in PAGES:
            print(path.read_text(encoding="utf-8").split("\n", 1)[0].lstrip("# "))
        return

    def say(call, answer) -> None:
        print(f"{call['id']:7} {call['method']:22} {call['params'].get('from', '')}")
        print("        " + json.dumps(answer.get("result", answer.get("error")), ensure_ascii=False))

    run(args[0].zfill(2), say)


if __name__ == "__main__":
    main(sys.argv[1:])
