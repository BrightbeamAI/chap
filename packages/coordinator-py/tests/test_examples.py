"""
The calls in examples/01 to 10 run as their pages show them.

Every JSON block on a page that holds a call is sent to a coordinator, and
every answer the page shows is compared with the one the coordinator gives.
The TypeScript suite sends the same pages to its coordinator, so each page is
true of both.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

RUN = Path(__file__).resolve().parents[3] / "examples" / "run.py"
spec = importlib.util.spec_from_file_location("chap_examples_run", RUN)
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)

NUMBERS = [p.name[:2] for p in run.PAGES]


def test_there_are_ten_examples():
    assert NUMBERS == [f"{n:02}" for n in range(1, 11)]


@pytest.mark.parametrize("number", NUMBERS)
def test_every_call_on_the_page_gets_the_answer_the_page_shows(number):
    sent = []
    run.run(number, lambda call, answer: sent.append(call))
    assert len(sent) > 5
    ids = [call["id"] for call in sent]
    assert len(ids) == len(set(ids)), "each call has an id of its own"
    for call in sent:
        # core/SPEC.md 2.2: every method's params name these four.
        assert {"workspace", "from", "to", "ts"} <= call["params"].keys(), call["id"]


def test_an_answer_that_differs_from_its_page_stops_the_run(tmp_path, monkeypatch):
    page = tmp_path / "01-wrong.md"
    text = run.page("01").read_text(encoding="utf-8")
    assert text.count('"audit_count": 4') == 1
    page.write_text(text.replace('"audit_count": 4', '"audit_count": 5'), encoding="utf-8")
    monkeypatch.setattr(run, "PAGES", [page])
    with pytest.raises(SystemExit, match="workspace.describe"):
        run.run("01")


def test_the_command_lists_the_examples_and_prints_each_answer(capsys):
    run.main([])
    assert len(capsys.readouterr().out.splitlines()) == len(NUMBERS)
    run.main(["5"])
    out = capsys.readouterr().out
    assert "05-3    decide.override" in out
    assert json.dumps("completed") in out
