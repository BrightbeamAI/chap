"""
The notebooks run, and their committed outputs came from a clean run.

Each notebook's code cells are executed here in one namespace, in order, with
a plain Python interpreter, so the check needs no kernel and runs in the
ordinary suite. Each committed notebook is required to have been executed in
order without an error cell, so the outputs a reader sees on GitHub are
outputs the code produced. For the ledgers notebook, whose every value comes
from a seeded run, the text each cell prints and shows has to match a fresh
run, once the ids the coordinator mints and the hashes over them are masked.
"""
from __future__ import annotations

import ast
import contextlib
import io
import json
import re
from pathlib import Path

import pytest

pytest.importorskip("pandas")
pytest.importorskip("chap_coordinator")

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"

#: Each notebook, and the script that writes it.
NOTEBOOKS = {
    "walkthrough": (EXAMPLES / "chap_analytics_walkthrough.ipynb", EXAMPLES / "build_notebook.py"),
    "ledgers": (EXAMPLES / "ledgers_walkthrough.ipynb", EXAMPLES / "build_ledgers_notebook.py"),
}

#: Values that differ from run to run of the same seed: minted ids, the hashes
#: over them, and the temporary folder.
MASKS = [
    (re.compile(r"\b(tsk|art|dlb|hnd|wsp_tmp)_[0-9A-Z]{26}\b"), r"\1_*"),
    (re.compile(r"sha256:[0-9a-f]{8,64}"), "sha256:*"),
    (re.compile(r"/[^\s'\"]*radar-[a-z0-9_]+"), "radar-*"),
]


def cells(name):
    return json.loads(NOTEBOOKS[name][0].read_text(encoding="utf-8"))["cells"]


def masked(text: str) -> str:
    for pattern, replacement in MASKS:
        text = pattern.sub(replacement, text)
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


#: The kinds of output compared with a fresh run: the text, a table's HTML and
#: a chart's specification. A chart's SVG is left out, since its bytes depend
#: on the renderer; its specification carries the data drawn.
COMPARED = ("text/plain", "text/html", "application/vnd.vegalite.v5+json")


def shown(value) -> dict[str, str]:
    """What a notebook shows for a cell's last value, by kind of output."""
    if value is None:
        return {}
    if hasattr(value, "_repr_mimebundle_"):
        bundle = value._repr_mimebundle_()
    else:
        bundle = {"text/plain": repr(value)}
        if hasattr(value, "_repr_html_"):
            html = value._repr_html_()
            if html is not None:
                bundle["text/html"] = html
    return {kind: _as_text(bundle[kind], kind) for kind in COMPARED if kind in bundle}


def _as_text(data, kind: str) -> str:
    if kind.endswith("json"):
        return json.dumps(data, sort_keys=True, indent=1)
    return "".join(data) if isinstance(data, list) else str(data)


def run_cell(source: str, namespace: dict) -> tuple[str, dict[str, str]]:
    """Run a cell as a notebook does: everything, then the last expression's value."""
    tree = ast.parse(source)
    last = tree.body.pop() if tree.body and isinstance(tree.body[-1], ast.Expr) else None
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        exec(compile(tree, "<cell>", "exec"), namespace)
        value = eval(compile(ast.Expression(last.value), "<cell>", "eval"), namespace) if last else None
    return out.getvalue(), shown(value)


def committed_text(cell) -> tuple[str, dict[str, str]]:
    printed = "".join("".join(o.get("text", "")) for o in cell.get("outputs", [])
                      if o.get("output_type") == "stream" and o.get("name") == "stdout")
    result = next((o["data"] for o in cell.get("outputs", [])
                   if o.get("output_type") == "execute_result"), {})
    return printed, {kind: _as_text(result[kind], kind) for kind in COMPARED if kind in result}


@pytest.mark.parametrize("name", NOTEBOOKS)
def test_every_code_cell_runs_in_order(name):
    namespace: dict = {"__name__": "__notebook__"}
    for i, cell in enumerate(cells(name)):
        if cell["cell_type"] != "code":
            continue
        source = "".join(cell["source"])
        try:
            exec(compile(source, f"<cell {i}>", "exec"), namespace)
        except Exception as exc:  # pragma: no cover - the message is the point
            raise AssertionError(f"{name} notebook cell {i} failed: {exc}\n{source}") from exc


@pytest.mark.parametrize("name", NOTEBOOKS)
def test_the_committed_outputs_are_from_a_clean_run(name):
    code_cells = [c for c in cells(name) if c["cell_type"] == "code"]
    assert code_cells, "the notebook has code in it"
    assert [c.get("execution_count") for c in code_cells] == list(range(1, len(code_cells) + 1))
    for i, cell in enumerate(code_cells):
        kinds = {o.get("output_type") for o in cell.get("outputs", [])}
        assert "error" not in kinds, f"code cell {i} carries an error output"


def test_the_ledgers_notebook_shows_what_a_fresh_run_shows():
    import pandas as pd

    namespace: dict = {"__name__": "__notebook__"}
    try:
        _compare_with_a_fresh_run(namespace)
    finally:
        pd.reset_option("^display")


def _compare_with_a_fresh_run(namespace: dict) -> None:
    for i, cell in enumerate(cells("ledgers")):
        if cell["cell_type"] != "code":
            continue
        printed, result = run_cell("".join(cell["source"]), namespace)
        was_printed, was_shown = committed_text(cell)
        assert masked(printed) == masked(was_printed), f"cell {i} printed something else"
        assert set(result) == set(was_shown), f"cell {i} shows other kinds of output"
        for kind, text in was_shown.items():
            assert masked(result[kind]) == masked(text), f"cell {i} shows something else as {kind}"


@pytest.mark.parametrize("name", NOTEBOOKS)
def test_the_notebook_is_the_one_its_builder_writes(name):
    # Each notebook is generated from its builder, so the prose and code are
    # reviewed there. The committed copy has to match, cell for cell.
    pytest.importorskip("nbformat", reason="the builder writes the notebook with nbformat")
    import importlib.util

    spec = importlib.util.spec_from_file_location(f"build_{name}", NOTEBOOKS[name][1])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    built = module.build()
    committed = cells(name)
    assert len(built.cells) == len(committed)
    for a, b in zip(built.cells, committed):
        assert a["cell_type"] == b["cell_type"]
        assert a["source"] == "".join(b["source"])
