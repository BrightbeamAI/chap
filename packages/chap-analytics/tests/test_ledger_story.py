"""
The ledgers story that opens the ledgers in the README, the docs and the notebook.

``docs/build_ledger_story.py`` draws it from the synthetic Radar sample. Every
frame has to be a well-formed SVG at every step of every scene and say the data
is synthetic, every line of text has to fit the room it has, the numbers
drawn have to be the sample's own, and the pictures the documentation embeds
have to be in ``docs/images``.
"""
from __future__ import annotations

import importlib.util
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[1]
SCRIPT = PACKAGE / "docs" / "build_ledger_story.py"

pytestmark = pytest.mark.skipif(not SCRIPT.exists(), reason="this copy of the package has no docs folder")

#: Numbers of the shape ``sample_patterns`` returns, to draw without a coordinator.
DATA = {
    "vendor": [0.1, 0.12, 0.09, 0.02, 0.01, 0.02],
    "release_week": 3,
    "vendor_note": "'source not independent' in 9% of decisions before v2 and 2% after",
    "advice": [1.0, 0.08],
    "misread": [0.03, 0.04, 0.25, 0.2, 0.03, 0.02],
    "model_weeks": [2, 4],
    "misread_note": "misread sources in 21% of the new model's drafts and 3% of earlier ones",
    "overturned": [0.76, 0.05],
    "failures": [0.69, 0.3],
}


@pytest.fixture(scope="module")
def story():
    spec = importlib.util.spec_from_file_location("build_ledger_story", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_frame_is_well_formed_and_says_the_data_is_synthetic(story):
    for moving, held, draw in story.scenes(DATA):
        assert moving > 0 and held > 0
        for p in (0.0, 0.05, 0.3, 0.6, 0.95, 1.0):
            svg = story.frame(draw(p))
            assert ET.fromstring(svg).tag.endswith("svg")
            assert "synthetic sample of contributions to TheIntelligenceRadar.com" in svg


def test_the_stills_leave_out_the_scene_numbers(story):
    assert "3 / 5" in story.frame(story.scenes(DATA)[2][2](1.0))
    assert "/ 5" not in story.frame(story.scenes(DATA, numbered=False)[2][2](1.0))


def test_the_text_fits_the_room_it_has(story):
    assert story.overflows(DATA) == []
    for size in (story.TITLE_SIZE, story.SUBTITLE_SIZE, story.LABEL_SIZE, story.NOTE_SIZE):
        assert size >= 13


def test_every_entry_feeds_only_the_ledgers_that_read_it(story):
    ledgers = {key for key, *_ in story.LEDGERS}
    read = {kind for _, _, kinds, _ in story.ENTRIES for kind in kinds}
    assert read == ledgers
    for method, _, kinds, _ in story.ENTRIES:
        if method.startswith("decide."):
            assert "decision" in kinds, method
        if method == "decide.override":
            assert "override" in kinds


def test_the_numbers_drawn_are_the_sample_s(story):
    pytest.importorskip("pandas")
    pytest.importorskip("chap_coordinator", reason="the sample drives a real coordinator")
    data = story.sample_patterns()
    assert set(data) == set(DATA)
    before, after = (int(n) for n in re.findall(r"(\d+)%", data["vendor_note"]))
    assert before > 2 * after
    new, earlier = (int(n) for n in re.findall(r"(\d+)%", data["misread_note"]))
    assert new > 3 * earlier
    assert data["advice"][0] > 0.8 > data["advice"][1]
    assert data["overturned"][0] > 3 * data["overturned"][1]
    assert data["failures"][0] > data["failures"][1]
    assert 0 < data["release_week"] < len(data["vendor"])
    assert 0 < data["model_weeks"][0] < data["model_weeks"][1] < len(data["misread"])


def test_each_scene_renders(story):
    pytest.importorskip("vl_convert", reason="the frames render through vl-convert")
    for _, _, draw in story.scenes(DATA):
        png = story.render(story.frame(draw(1.0)))
        assert png[:8] == b"\x89PNG\r\n\x1a\n"


def test_the_pictures_the_documentation_embeds_are_in_docs_images():
    images = PACKAGE / "docs" / "images"
    embeds = {
        PACKAGE / "README.md": {"ledgers-story.gif", "ledgers-map.png"},
        PACKAGE / "docs" / "ledgers.md": {"ledgers-story.gif", "ledgers-map.png", "ledgers-patterns.png"},
        PACKAGE / "examples" / "build_ledgers_notebook.py": {"ledgers-story.gif", "ledgers-map.png",
                                                             "ledgers-patterns.png"},
    }
    for path, names in embeds.items():
        found = set(re.findall(r"ledgers-[a-z]+\.(?:gif|png)", path.read_text(encoding="utf-8")))
        assert found == names, path.name
        for name in found:
            assert (images / name).is_file(), name
