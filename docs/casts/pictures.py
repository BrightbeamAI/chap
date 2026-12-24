"""
Draws the still figures in docs/img.

    pip install fonttools uharfbuzz
    python docs/casts/pictures.py --fonts DIR                      # draws every figure
    python docs/casts/pictures.py --fonts DIR override-anatomy     # draws the ones you name

The figures share the shapes, the colours and the type of chap_story.py, which
draws the README's animation. Their words are written as outlines, so a figure
looks the same wherever it is opened. DIR holds the static TTF files of Zalando
Sans, and of JetBrains Mono for the JSON.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chap_story import (  # noqa: E402
    BODY,
    CASE,
    CASE_DARK,
    CONTACT,
    DEFS,
    EMBER,
    EMBER_DARK,
    EMBER_LIT,
    GREEN,
    GREY,
    INK,
    INK_LIT,
    KINDS,
    LINE,
    PAPER,
    RULE,
    SHADOW,
    SIDE,
    SIDE_DARK,
    WHITE,
    agent,
    at,
    cube,
    disc,
    dot,
    edge,
    ground,
    group,
    note,
    page,
    panel,
    path,
    person,
    service,
    slab,
    trail,
    workspaces,
)

W = 1440


# ------------------------------------------------------------------------ type


class Type:
    """The typefaces, and the letters the figure in hand has used so far."""

    def __init__(self) -> None:
        self.folder, self.faces, self.letters = Path("."), {}, {}

    def shape(self, s: str, face: str) -> list[tuple[str, float, float]]:
        """The letters of a line as (name, start, width), in thousandths of the type's size."""
        import uharfbuzz as hb

        if face not in self.faces:
            from fontTools.ttLib import TTFont

            file = self.folder / f"{face}.ttf"
            if not file.exists():
                raise SystemExit(f"{file} is missing. Name the folder that holds the TTF files with --fonts.")
            self.faces[face] = hb.Font(hb.Face(file.read_bytes())), TTFont(file)
        font, tables = self.faces[face]
        buffer = hb.Buffer()
        buffer.add_str(s or " ")
        buffer.guess_segment_properties()
        hb.shape(font, buffer)
        scale, x, placed = 1000 / tables["head"].unitsPerEm, 0.0, []
        for info, position in zip(buffer.glyph_infos, buffer.glyph_positions):
            placed.append(
                (tables.getGlyphName(info.codepoint), (x + position.x_offset) * scale, position.x_advance * scale)
            )
            x += position.x_advance
        return placed

    def outline(self, name: str, face: str) -> str:
        """The key under which a letter's outline is kept."""
        from fontTools.pens.svgPathPen import SVGPathPen

        key = "".join(c for c in face if c.isupper() or c.isdigit()) + "-" + name.replace(".", "_")
        if key not in self.letters:
            glyphs = self.faces[face][1].getGlyphSet()
            pen = SVGPathPen(glyphs)
            glyphs[name].draw(pen)
            self.letters[key] = pen.getCommands()
        return key


TYPE = Type()


def face(weight: int, mono: bool) -> str:
    return f"JetBrainsMono-{weight}" if mono else f"ZalandoSans-{weight}"


def width(s: str, size: float, weight: int = 500, mono: bool = False, spacing: float | None = None) -> float:
    """How wide a line is on the page."""
    spacing = (0.0 if mono else -0.015) if spacing is None else spacing
    return size * (sum(w for _, _, w in TYPE.shape(s, face(weight, mono))) / 1000 + spacing * (len(s) - 1))


def say(
    x: float,
    y: float,
    s: str,
    size: float,
    weight: int = 500,
    fill: str = INK,
    anchor: str = "start",
    mono: bool = False,
    spacing: float | None = None,
) -> str:
    """A line of text, as outlines."""
    s = s.replace("'", "\u2019")
    spacing = (0.0 if mono else -0.015) if spacing is None else spacing
    x -= {"start": 0, "middle": 0.5, "end": 1}[anchor] * width(s, size, weight, mono, spacing)
    marks = []
    for k, (name, start, _) in enumerate(TYPE.shape(s, face(weight, mono))):
        key = TYPE.outline(name, face(weight, mono))
        if TYPE.letters[key]:
            marks.append(f'<use href="#{key}" x="{start + 1000 * spacing * k:.0f}"/>')
    return f'<g transform="translate({x:.1f} {y:.1f}) scale({size / 1000:.4f} {-size / 1000:.4f})" fill="{fill}">{"".join(marks)}</g>'


def wrap(s: str, size: float, room: float, weight: int = 400) -> list[str]:
    """The text broken into lines no wider than ``room``. A bar in the text forces a break."""
    lines: list[str] = []
    for part in s.split("|"):
        lines.append("")
        for word in part.split():
            longer = f"{lines[-1]} {word}".strip()
            if lines[-1] and width(longer, size, weight) > room:
                lines.append(word)
            else:
                lines[-1] = longer
    return lines


def write(
    x: float,
    y: float,
    s: str,
    size: float,
    room: float,
    weight: int = 400,
    fill: str = BODY,
    anchor: str = "start",
    leading: float = 1.28,
) -> str:
    """A few lines of text, the first of them at ``y``."""
    return "".join(
        say(x, y + k * leading * size, line, size, weight, fill, anchor)
        for k, line in enumerate(wrap(s, size, room, weight))
    )


def figure(
    high: float, title: str, desc: str, body: str, wide: float = W, shown_at: float | None = None, defs: str = ""
) -> str:
    """The finished picture. ``shown_at`` is the width it opens at, where that is not the width it is drawn at."""
    letters, TYPE.letters = "".join(f'<path id="{k}" d="{d}"/>' for k, d in sorted(TYPE.letters.items()) if d), {}
    share = (shown_at or wide) / wide
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {wide:g} {high:g}" width="{wide * share:g}" height="{high * share:g}" '
        f'role="img" aria-labelledby="title desc"><title id="title">{escape(title)}</title><desc id="desc">{escape(desc)}</desc>'
        f"<defs>{letters}{defs}</defs>{body}</svg>\n"
    )


def sheet(high: float, wide: float = W, fill: str = PAPER) -> str:
    """The paper a figure is drawn on."""
    return panel(1.5, 1.5, wide - 3, high - 3, 30, fill, RULE, 3)


# ------------------------------------------------------- the question and its answers


def tick(size: float = 1.0) -> str:
    return group(
        dot(0, 0, 21, GREEN, WHITE, 5) + path([(-8, 0.5), (-2.5, 6.5), (8.5, -6)], "none", WHITE, 5, close=False),
        size=size,
    )


def bubble(s: str, size: float, x: float, y: float) -> str:
    """Something said by a person whose head is to the left of (x, y)."""
    w, h, r = width(s, size) + 1.7 * size, 2.1 * size, 26
    shape = (
        f'<path d="M{r} 0H{w - r:.1f}A{r} {r} 0 0 1 {w:.1f} {r}V{h - r:.1f}A{r} {r} 0 0 1 {w - r:.1f} {h:.1f}H{r}'
        f'A{r} {r} 0 0 1 0 {h - r:.1f}V{h / 2 + 15:.1f}L-24 {h / 2:.1f}L0 {h / 2 - 15:.1f}V{r}A{r} {r} 0 0 1 {r} 0Z" '
        f'fill="{WHITE}" stroke="{INK}" stroke-width="4" stroke-linejoin="round"/>'
    )
    return group(shape + say(w / 2, h / 2 + 0.35 * size, s, size, anchor="middle"), x, y - h / 2)


def trace(kind: str) -> str:
    """What is left of a decision in one of the places that people look for it."""
    size = 0.58
    across, along = 1.75 * size, 2.25 * size

    def row(far: float, end: float, colour: str = LINE) -> tuple:
        return far, 0.14, end, colour, 9

    def hollow(left: float, right: float, near: float, far: float, corner: float) -> str:
        middle = at(across * (left + right - 1), along * (near + far - 1), 0.14)
        ring = [
            (middle[0] + x, middle[1] + y)
            for x, y in (at(a, b) for _, a, b in edge(across * (right - left), along * (far - near), corner))
        ]
        long = sum(math.dist(a, b) for a, b in zip(ring, ring[1:] + ring[:1]))
        return path(ring, "none", GREY, 4, extra=f' stroke-dasharray="0.1 {long / round(long / 10) - 0.1:.3f}"')

    if kind == "expired":
        return hollow(0, 1, 0, 1, 0.22)
    if kind == "buried":
        pile = "".join(group(page(0, 0, size), 0, 9 - 17 * k) for k in range(3))
        return pile + group(
            page(0, 0, size, [row(0.2, 0.8), row(0.4, 0.6), row(0.6, 0.84), row(0.8, 0.66)]), 0, 9 - 17 * 3
        )
    if kind == "last line":
        return page(0, 0, size, [row(0.8, 0.8, INK)])
    if kind == "blank":
        return page(0, 0, size, [row(0.17, 0.84), row(0.34, 0.6)]) + hollow(0.13, 0.87, 0.5, 0.86, 0.12)
    hands = [[(-9, -9), (9, 9)], [(9, -9), (-9, 9)]] if kind == "locked" else [[(0, -14), (0, 0), (10, 6)]]
    x, y = at(across * 0.6, along * 0.6, 0.1)
    return page(0, 0, size, [row(0.2, 0.84), row(0.4, 0.66), row(0.6, 0.84), row(0.8, 0.5)]) + group(
        dot(0, 0, 26, WHITE, INK, 4) + "".join(path(h, "none", INK, 5, close=False) for h in hands), x, y - 14
    )


def entry(who: str, call: str, holds: str, w: float, h: float) -> str:
    """An entry on the record, drawn from its top left corner."""
    worker = {
        "person": group(person(0, 0), 0, 46, 0.78),
        "agent": group(cube(0, 0, 0, 1.0), 0, 22, 1.0),
        "service": group(service(0, 0), 0, 24, 0.6),
    }[who]
    return (
        panel(0, 0, w, h, 24, WHITE, INK, 3.4)
        + group(worker, 66, h / 2)
        + say(124, 55, call, 32, 600)
        + write(124, 94, holds, 28, w - 140, leading=1.25)
    )


def before_after() -> str:
    high, asked = 912, "How was my refund decided last month?"
    x = (W - width(asked, 48) - 1.7 * 48 - 130) / 2
    out = [sheet(high), group(person(0, 0), x + 46, 160, 1.05), bubble(asked, 48, x + 130, 100)]

    top, band = 218, 346
    out.append(
        panel(40, top, W - 80, band, 28, SHADOW, "none", 0)
        + say(80, top + 64, "Without CHAP", 42, 600)
        + say(W - 80, top + 64, "The reason is in none of these.", 30, 400, BODY, "end")
    )
    lost = (
        ("Model logs", "expired after|30 days", "expired"),
        ("Support thread", "final reply|only", "last line"),
        ("Team chat", "scrolled|past", "buried"),
        ("Tracker", "no reason|recorded", "blank"),
        ("Webhook log", "keys|rotated", "locked"),
        ("Runbook", "out of|date", "old"),
    )
    for k, (name, state, kind) in enumerate(lost):
        cx = 40 + (W - 80) * (k + 0.5) / 6
        out.append(
            group(trace(kind), cx, top + 168)
            + say(cx, top + 262, name, 30, 600, INK, "middle")
            + write(cx, top + 296, state, 27, 210, anchor="middle", leading=1.15)
        )

    top = top + band + 24
    out.append(
        panel(40, top, W - 80, 286, 28, WHITE, RULE, 3)
        + say(80, top + 64, "With CHAP", 42, 600)
        + say(W - 80, top + 64, "One call returns every step in order.", 30, 400, BODY, "end")
    )
    held = (
        ("service", "task.create", "The customer's|request"),
        ("agent", "task.complete", "The draft an|agent handed in"),
        ("person", "decide.override", "What a person|changed and why"),
    )
    w, h, gap = 386, 150, 61
    for k, (who, call, holds) in enumerate(held):
        x = 80 + k * (w + gap)
        if k:
            out.append(
                path([(x - gap, top + 98 + h / 2), (x, top + 98 + h / 2)], "none", INK, 5, close=False)
                + group(tick(), x - gap / 2, top + 98 + h / 2)
            )
        out.append(group(entry(who, call, holds, w, h), x, top + 98))
    return figure(
        high,
        "One question, asked without CHAP and with it",
        "A customer asks how a refund was decided last month. Without CHAP there are six places to look: model logs that "
        "expired after 30 days, a support thread with the final reply only, a team chat that has scrolled past, a tracker "
        "with no reason recorded, a webhook log whose keys were rotated and a runbook that is out of date. With CHAP one "
        "call returns three linked entries in order: the request, the agent's draft, and what a person changed and why.",
        "".join(out),
    )


def override() -> str:
    high, left, y, step, wide = 1062, 76, 220.0, 44, 17.1
    code, notes = [], []

    def put(text: str, indent: int = 0) -> None:
        """A line of JSON, with its names in ember."""
        nonlocal y
        for part in re.finditer(r'("\w+")(?=:)|[^"]+|"[^"]*"?', text):
            colour = EMBER_DARK if part.group(1) else INK
            code.append(
                say(
                    left + wide * (indent + part.start()),
                    y,
                    part.group(),
                    28.5,
                    600 if part.group(1) else 500,
                    colour,
                    mono=True,
                )
            )
        y += step

    def field(head: str, detail: str, *lines: str) -> None:
        """A field of the call and the note beside it. Lines after the first are set in a little."""
        nonlocal y
        start = y
        notes.append((y - 10, head, detail))
        for text in lines:
            put(text.lstrip(), len(text) - len(text.lstrip()))
        y = max(y + 30, start + 92)

    field("The task under review", "The log has every step that led here.", '"task_id": "tsk_pr_482",')
    field("Who decided", "A signature can prove it was them.", '"from": "human:alice@example.org",')
    field("What the work is about", "The same id on every revision.", '"logical_id": "lgl_pr_482_review",')
    field("Better words or a new decision", "True keeps what the agent decided.", '"intent_preserved": true,')
    field(
        "What changed",
        "A JSON Patch, the format in RFC 6902.",
        '"diff": [{ "op": "replace",',
        '    "path": "/comments/0/severity",',
        '    "value": "info" }],',
    )
    field(
        "Why it changed",
        "Read again when the prompt or the|guidance is revised.",
        '"rationale": "False positive.',
        "  Handlers follow a rule of the",
        '  framework.",',
    )
    field(
        "Words the team agreed",
        "Count them to see what keeps going wrong.",
        '"tags": ["false-positive",',
        '  "framework-pattern-misread"]',
    )

    out = [
        sheet(high),
        panel(40, 40, 716, high - 80, 28, WHITE, INK, 3.4),
        group(person(0, 0), 112, 143, 0.7),
        say(174, 122, "decide.override", 46, 600),
        path([(42, 168), (754, 168)], "none", RULE, 3, close=False),
        *code,
    ]
    for at_y, head, detail in notes:
        out.append(path([(756, at_y), (806, at_y)], "none", INK, 4, close=False) + dot(756, at_y, 10, EMBER, WHITE, 4))
        out.append(say(826, at_y + 11, head, 34, 600) + write(826, at_y + 48, detail, 28, 580, leading=1.25))
    return figure(
        high,
        "A decide.override call, field by field",
        "A decide.override call with a note beside each field. task_id is the task under review. from is who decided. logical_id "
        "is what the work is about, and stays the same on every revision. intent_preserved says whether the person kept what "
        "the agent decided. diff is what changed, as a JSON Patch. rationale is why it changed. tags are words the team agreed, "
        "which can be counted.",
        "".join(out),
    )


def star() -> str:
    high, wide = 300, 1120
    crew = service(-3.1, -3.1, 1.0) + agent(3.0, -3.0) + person(-3.0, 3.0) + note(0.6, 0.6, 1.2, 1)
    x, y, w, h, words = 424, 70, 620, 104, "Star CHAP on GitHub"
    points = [
        (r * math.sin(math.pi * k / 5), -r * math.cos(math.pi * k / 5))
        for k in range(10)
        for r in ((25,) if k % 2 == 0 else (11,))
    ]
    label = 74 + width(words, 46, 600)
    out = [
        sheet(high, wide),
        group(ground() + crew, 212, 151, 0.4),
        panel(x, y, w, h, h / 2, INK, "none", 0),
        group(path(points, EMBER_LIT, EMBER_LIT, 6), x + (w - label) / 2 + 26, y + h / 2 + 1),
        say(x + (w - label) / 2 + 74, y + h / 2 + 16, words, 46, 600, WHITE),
        write(
            x + w / 2,
            y + h + 58,
            "It helps more people find and test the protocol.",
            30,
            660,
            fill=INK,
            anchor="middle",
        ),
    ]
    return figure(
        high, "Star CHAP on GitHub", "A star helps more people find and test the protocol.", "".join(out), wide, 560
    )


def rehearsal_hall() -> str:
    """The rehearsal hall, drawn so that the whole of the trial shows."""
    past = trail((-4.1, -2.9), (4.1, -2.9), width=6) + "".join(disc(x, -2.9, 0.32, INK) for x in (-2.7, -0.9, 0.9, 2.7))
    trial = "".join(
        trail(*points, colour=EMBER, width=8, dash="0.1 15.5")
        for points in (((-2.7, -2.1), (-2.7, 1.7), (0.5, 1.7)), ((2.8, 1.7), (3.4, 1.7)))
    )
    return (
        past
        + trial
        + disc(-1.2, 1.7, 0.36, WHITE, EMBER, 6)
        + disc(3.8, 1.7, 0.36, WHITE, EMBER, 6)
        + agent(1.6, 1.7, 1.75)
    )


def kinds() -> str:
    about = {
        "Studio": "People and agents make|something together",
        "Control room": "People and agents run|a live process",
        "Council": "People weigh the|evidence and vote",
        "Exchange": "Requests are shared out|and passed on",
        "Arena": "Candidates are scored|on the same task",
        "Commons": "Organisations keep|an asset together",
        "Guild": "People and agents|learn a job",
        "Rehearsal hall": "A change is tried|on past work first",
    }
    high, cell, row = 936, (W - 60) / 4, 398
    out = [sheet(high)]
    for k, (kind, does) in enumerate(about.items()):
        x, y = 30 + cell * (k % 4 + 0.5), 36 + row * (k // 4)
        out.append(
            group(ground() + (rehearsal_hall if kind == "Rehearsal hall" else KINDS[kind][0])(), x, y + 122, 0.41)
            + say(x, y + 280, kind, 36, 600, INK, "middle")
            + write(x, y + 319, does, 28, cell, anchor="middle", leading=1.25)
        )
    parts = (
        (group(person(0, 0), 0, 20, 0.42), 60, "a person"),
        (group(cube(0, 0, 0, 1.0), 0, 14, 0.52), 62, "an AI agent"),
        (group(service(0, 0), 0, 14, 0.3), 66, "a service"),
    )
    x = (W - sum(gap + width(name, 30, 400) for _, gap, name in parts) - 2 * 64) / 2
    for mark, gap, name in parts:
        out.append(group(mark, x + 20, high - 52) + say(x + gap - 8, high - 41, name, 30, 400, BODY))
        x += gap + width(name, 30, 400) + 64
    return figure(
        high,
        "Kinds of workspace",
        " ".join(f"{kind}: {does.replace('|', ' ')}." for kind, does in about.items()),
        "".join(out),
    )


# ----------------------------------------------------------------------- the roadmap

#: How each stage of the road is coloured: the top, the two sides and the outline.
STAGE = {
    "released": ("#3FA873", GREEN, "#12613A", ""),
    "in progress": (EMBER_LIT, EMBER, EMBER_DARK, ""),
    "planned": (WHITE, CASE, CASE_DARK, INK),
}
ROAD = (
    ("0.2", "Public draft", "released"),
    ("0.3", "The documents match the code", "in progress"),
    ("0.4", "One message format and one audit chain", "planned"),
    ("0.5", "Every part says how settled it is", "planned"),
    ("0.6", "Who may join and act", "planned"),
    ("0.7", "Tested from outside", "planned"),
    ("1.0-rc", "Freeze and verify", "planned"),
    ("1.0", "Release", "planned"),
)


def standing(size: float) -> str:
    """A person without a shadow, to stand on something."""
    return group(person(0, 0).replace(disc(0, 0, 0.98, CONTACT), ""), size=size)


def block(x: float, y: float, height: float, stage: str, half: float = 0.92, corner: float = 0.2) -> str:
    top, left, right, line = STAGE[stage]
    return slab(x, y, 0, half, half, height, corner, top, left, right, line, 3.6 if line else 0.8)


def release() -> str:
    """The current release. scripts/check-versions.mjs changes it with the other places that name the release,
    so its letters are all kept in the picture, and each of them is 600 wide."""
    names = {**{c: c for c in "0123456789"}, ".": "dot", "-": "dash"}
    for c, name in names.items():
        [(glyph, _, _)] = TYPE.shape(c, face(600, True))
        TYPE.letters[f"v{name}"] = TYPE.letters.pop(TYPE.outline(glyph, face(600, True)))
    version = json.loads((Path(__file__).resolve().parents[2] / "package.json").read_text(encoding="utf-8"))["version"]
    return "".join(f'<use href="#v{names[c]}" x="{600 * k}"/>' for k, c in enumerate(version))


def road() -> str:
    high, foot, pitch = 612, 372, 174.5
    out = [sheet(high)]
    for k, (name, goal, stage) in enumerate(ROAD):
        x, tall, on_top = 109 + pitch * k, 0.45 + 0.5 * k, ""
        if stage == "in progress":
            on_top = group(standing(0.86), 0, 6 - 46 * tall)
            shape = (
                f'<path d="M-50 -30H50A20 20 0 0 1 70 -10V14A20 20 0 0 1 50 34H14L0 54L-14 34H-50A20 20 0 0 1 -70 14V-10A20 20 0 0 1 -50 -30Z" '
                f'fill="{WHITE}" stroke="{INK}" stroke-width="4" stroke-linejoin="round"/>'
            )
            on_top += group(
                shape
                + f'<g id="release" transform="translate(-51 14) scale(0.034 -0.034)" fill="{INK}">{release()}</g>',
                0,
                -200,
            )
        if name == "1.0":
            on_top = group(
                path([(0, 0), (0, -112)], "none", INK, 7, close=False)
                + path([(3, -110), (64, -89), (3, -66)], EMBER, EMBER, 5),
                0,
                -46 * tall,
            )
        out.append(group(disc(0.12, 0.12, 1.25, CONTACT) + block(0, 0, tall, stage) + on_top, x, foot - 30))
        out.append(
            say(x, foot + 62, name, 40, 600, INK, "middle")
            + write(x, foot + 103, goal, 26.5, 168, anchor="middle", leading=1.24)
        )
    x = 72.0
    for stage in STAGE:
        out.append(group(block(0, 0, 0.6, stage), x, 76, 0.32) + say(x + 36, 82, stage.capitalize(), 32, 500))
        x += 36 + width(stage.capitalize(), 32) + 62
    return figure(
        high, "The road to CHAP 1.0", " ".join(f"{name}: {goal}, {stage}." for name, goal, stage in ROAD), "".join(out)
    )


def ticks(*places: tuple[float, float, float], size: float = 1.5) -> str:
    return "".join(group(tick(size), *at(*place)) for place in places)


def spoken() -> str:
    """A person who has something to raise."""
    dots = "".join(dot(x, 0, 11, EMBER) for x in (-36, 0, 36))
    say_it = (
        f'<path d="M-62 -48H62A22 22 0 0 1 84 -26V26A22 22 0 0 1 62 48H-34L-66 78L-62 48A22 22 0 0 1 -84 26V-26A22 22 0 0 1 -62 -48Z" '
        f'fill="{WHITE}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>'
    )
    return person(-0.5, 1.5, 1.4) + group(say_it + dots, 62, -122, 1.2)


def written() -> str:
    rows = [(0.13, 0.13, 0.6, EMBER, 15)] + [
        (0.3 + 0.14 * k, 0.13, end, LINE, 12) for k, end in enumerate((0.86, 0.78, 0.86, 0.62))
    ]
    return page(0.75, 0.0, 1.4, rows) + person(-3.0, 2.9, 1.05)


def discussed() -> str:
    lines = [(0.2 + 0.2 * k, 0.15, 0.62 if k % 2 else 0.84, LINE, 11) for k in range(4)]
    return person(-2.9, -2.9, 1.1) + person(3.0, -3.0, 1.1) + page(0.7, 0.7, 1.2, lines) + person(-3.0, 3.0, 1.1)


def tested() -> str:
    stand = slab(-0.6, -0.6, 0, 1.9, 1.9, 0.7, 0.3, WHITE, SIDE, SIDE_DARK, INK, 3.4)
    return stand + cube(-0.6, -0.6, 0.86, 2.3) + ticks((-2.2, 3.6, 0.4), (0.7, 3.6, 0.4), (3.6, 3.6, 0.4), size=1.9)


def decided() -> str:
    lines = [(0.2 + 0.2 * k, 0.15, 0.62 if k % 2 else 0.84, LINE, 11) for k in range(4)]
    return person(-2.6, 2.4, 1.2) + page(1.0, -1.0, 1.15, lines) + ticks((2.2, 0.6, 0.5), size=2.3)


def shipped() -> str:
    half, tall = 1.75, 2.1
    box = slab(0, 0, 0, half, half, tall, 0.12, WHITE, CASE, CASE_DARK, INK, 3.6)
    tape = path(
        [at(-0.3, -half, tall), at(0.3, -half, tall), at(0.3, half, tall), at(-0.3, half, tall)], EMBER_LIT
    ) + path([at(-0.3, half, tall), at(0.3, half, tall), at(0.3, half, tall - 0.8), at(-0.3, half, tall - 0.8)], EMBER)
    return disc(0, 0, 2.3, CONTACT) + box + tape


CHANGE = (
    ("Raise it", "Open an issue|or a discussion.", spoken),
    ("Write a CEP", "The change, its reasons|and how to test it.", written),
    ("Discuss", "Fourteen days for Core|and seven for a profile.", discussed),
    ("Build and test", "A working build passes|the conformance tests.", tested),
    ("Decide", "Accepted or rejected|with the reasons.", decided),
    ("Release", "With a changelog and|migration notes.", shipped),
)


def change() -> str:
    high, cell, row = 872, (W - 60) / 3, 410
    out = [sheet(high)]
    for k, (name, does, scene) in enumerate(CHANGE):
        x, y = 30 + cell * (k % 3 + 0.5), 44 + row * (k // 3)
        out.append(group(ground() + scene(), x, y + 124, 0.42))
        w = width(name, 38, 600) + 60
        out.append(
            dot(x - w / 2 + 22, y + 276, 23, EMBER)
            + say(x - w / 2 + 22, y + 287, str(k + 1), 31, 600, WHITE, "middle")
            + say(x - w / 2 + 60, y + 289, name, 38, 600)
            + write(x, y + 332, does, 30, cell, anchor="middle", leading=1.25)
        )
    return figure(
        high,
        "How a change becomes part of CHAP",
        " ".join(f"{k + 1}. {n}: {d.replace('|', ' ')}" for k, (n, d, _) in enumerate(CHANGE)),
        "".join(out),
    )


LEVELS = (
    ("Draft", "Proposed, and anything can change", ""),
    (
        "Candidate",
        "Complete and tested, and only a CEP can break it",
        "An accepted CEP, a build in both coordinators, and tests",
    ),
    (
        "Stable",
        "Under the 1.x promise, with additions only",
        "A release cycle with no breaking change, and use outside Brightbeam",
    ),
    ("Deprecated", "Still works, with a migration path", "A CEP with the reason and a migration path"),
    ("Removed", "Gone from the current revision", "Twelve months' notice, and a major release for a Stable part"),
)


def levels() -> str:
    high, foot, pitch, tall = 676, 192, 274, 1.15
    look = {
        "Candidate": ("#FFB84D", "#F29A1A", "#C97700", ""),
        "Stable": STAGE["released"],
        "Deprecated": ("#B5ADA6", "#968E87", "#77706A", ""),
    }
    out = [
        sheet(high),
        panel(40, 440, W - 80, 196, 26, WHITE, RULE, 3),
        write(74, 490, "What it takes|to get there", 30, 240, 600, INK),
    ]
    for k, (name, means, needs) in enumerate(LEVELS):
        x = 168 + pitch * k
        if name in look:
            top, left, right, line = look[name]
            drawn = disc(0.12, 0.12, 1.35, CONTACT) + slab(0, 0, 0, 1, 1, tall, 0.2, top, left, right, line)
        else:
            low = [at(a, b) for _, a, b in edge(1, 1, 0.2)]
            dash = ' stroke-dasharray="0.1 11"'
            drawn = path(low, "none", GREY, 4.5, extra=dash)
            if name == "Draft":
                up = 46 * tall
                sides = "".join(
                    path([(px, py), (px, py - up)], "none", GREY, 4.5, close=False, extra=dash)
                    for px, py in (low[3], low[10], low[17])
                )
                drawn = (
                    path([low[k] for k in range(3, 18)], "none", GREY, 4.5, close=False, extra=dash)
                    + path([(px, py - up) for px, py in low], "none", GREY, 4.5, extra=dash)
                    + sides
                )
        out.append(group(drawn, x, foot - 40))
        if k:
            tip = x - pitch / 2 + 42
            out.append(
                path([(tip - 84, foot - 66), (tip - 14, foot - 66)], "none", INK, 5, close=False)
                + path([(tip, foot - 66), (tip - 20, foot - 77), (tip - 20, foot - 55)], INK, INK, 3)
            )
        out.append(
            say(x, foot + 74, name, 38, 600, INK, "middle")
            + write(x, foot + 116, means, 28, 250, anchor="middle", leading=1.24)
        )
        if needs:
            out.append(write(x - 122, 490, needs, 27, 250, leading=1.24))
    desc = " ".join(
        f"{name}: {means}." + (f" It takes {needs[0].lower() + needs[1:]}." if needs else "")
        for name, means, needs in LEVELS
    )
    return figure(high, "How parts of CHAP mature", desc, "".join(out))


MILESTONES = ("0.3", "0.4", "0.5", "0.6", "0.7", "1.0-rc")
TRACKS = (
    (
        "Workspaces",
        (
            "A guide with a tested design for each kind",
            "One way for an entry to refer to another",
            "A mode ceiling per agent and kind of task",
            "Charters that a coordinator can check",
            "Rehearsals on an exported log",
            "Designs run on every implementation",
        ),
    ),
    (
        "Protocol",
        (
            "Refused attempts go on the record",
            "Message format, versions and the chain",
            "One list of Core methods",
            "Admission, export and retention",
            "Corrections from the first outside tests",
            "Feature freeze",
        ),
    ),
    (
        "Engineering",
        (
            "MCP and A2A adapters up to date",
            "Release checks run in the build",
            "Types generated from the catalogue",
            "An offline verifier in each implementation",
            "The test kit as a package",
            "Release candidates",
        ),
    ),
    (
        "Conformance",
        (
            "Vectors for refusals and the profile gate",
            "A claim names its profiles and its kit",
            "The build checks every level",
            "Kit tests for admission",
            "Every requirement traced to a test",
            "Independent implementations pass",
        ),
    ),
    (
        "Security",
        (
            "One threat model and an agreed reviewer",
            "Rules for keys and for what the hash covers",
            "Safe retries for every change",
            "Redaction, and limits on refusals",
            "The external review",
            "Every finding closed",
        ),
    ),
    (
        "Governance",
        (
            "Governance as it is practised",
            "A CEP for every change to Core",
            "Stability policy and patent commitment",
            "A maintainer from a second organisation",
            "Options for a long-term home",
            "The home is decided",
        ),
    ),
    (
        "Ecosystem",
        (
            "SCITT cites RFC 9943",
            "The implementer's guide starts",
            "Draft profiles tried in the open",
            "Logs that outside verifiers can read",
            "Mappings to A2A and AG-UI",
            "A second interoperability event",
        ),
    ),
)


def tracks() -> str:
    left, name_w, top, row = 40, 182, 126, 112
    cell = (W - 2 * left - name_w) / len(MILESTONES)
    high = top + row * len(TRACKS) + 34
    out = [sheet(high), panel(left + name_w, 26, cell, high - 54, 22, WHITE, EMBER, 3.4)]
    for i, name in enumerate(MILESTONES):
        x = left + name_w + cell * i + 16
        out.append(
            group(block(0, 0, 0.7, "planned" if i else "in progress"), x + 20, 80, 0.3) + say(x + 54, 88, name, 36, 600)
        )
    for r, (name, cells) in enumerate(TRACKS):
        y = top + row * r
        out.append(
            path([(left, y), (W - left, y)], "none", RULE, 2.4, close=False)
            + say(left, y + row / 2 + 9, name, 26.5, 600)
        )
        for i, text in enumerate(cells):
            lines = len(wrap(text, 23.5, cell - 24))
            out.append(
                write(
                    left + name_w + cell * i + 16,
                    y + row / 2 + 8 - 14.4 * (lines - 1),
                    text,
                    23.5,
                    cell - 24,
                    fill=BODY if i else INK,
                    leading=1.225,
                )
            )
    desc = " ".join(f"{name}. " + " ".join(f"{m}: {c}." for m, c in zip(MILESTONES, cells)) for name, cells in TRACKS)
    return figure(high, "Tracks of work", desc, "".join(out))


def bars() -> str:
    """A chart, as blocks."""
    return "".join(
        slab(2.0 * k - 3.0, 0.4, 0, 0.8, 0.8, tall, 0.12, *STAGE["in progress" if k == 2 else "planned"][:3], INK, 3.6)
        for k, tall in enumerate((1.3, 2.3, 3.9, 2.9))
    )


def framework() -> str:
    """Agents that share a frame."""
    return slab(0, 0, 0, 3.9, 1.8, 0.7, 0.3, WHITE, SIDE, SIDE_DARK, INK, 3.6) + "".join(
        cube(x, 0, 0.86, 1.85) for x in (-2.45, 0.0, 2.45)
    )


def front_end() -> str:
    """A person at a page that holds a question."""
    rows = [
        (0.2, 0.14, 0.84, LINE, 14),
        (0.4, 0.14, 0.62, LINE, 14),
        (0.74, 0.17, 0.42, EMBER, 24),
        (0.74, 0.6, 0.84, INK, 24),
    ]
    return person(-2.3, 2.3, 1.5) + page(1.4, -1.0, 1.35, rows)


def witness() -> str:
    """A service that has checked an entry."""
    lines = [(0.2 + 0.2 * k, 0.15, 0.62 if k % 2 else 0.84, LINE, 11) for k in range(4)]
    return service(-1.4, -2.2, 1.5) + page(1.0, 1.9, 1.0, lines) + ticks((1.9, 2.8, 0.4), size=2.3)


def coordinator() -> str:
    """The coordinator, and the log it keeps in a workspace."""
    log = "".join(
        (trail((-3.4 + 1.7 * k - 1.1, 2.6), (-3.4 + 1.7 * k - 0.5, 2.6), width=9) if k else "")
        + slab(-3.4 + 1.7 * k, 2.6, 0.02, 0.62, 0.9, 0.22, 0.16, WHITE, SIDE, SIDE_DARK, INK, 3.6)
        + trail((-3.4 + 1.7 * k - 0.22, 2.6), (-3.4 + 1.7 * k + 0.22, 2.6), colour=EMBER, width=9)
        for k in range(5)
    )
    return ground() + service(-0.4, -0.9, 2.0) + log


FITS = (
    ("AI agents and tools", "Open tasks, ask for reviews|and read the log", "MCP", lambda: agent(0, 0, 3.6)),
    (
        "Other agents",
        "Work with CHAP|as a peer agent",
        "A2A",
        lambda: agent(-1.9, -1.9, 2.5) + agent(2.1, -2.1, 2.5) + agent(0.2, 2.2, 2.5),
    ),
    ("Agent frameworks", "LangGraph, Pydantic AI,|LlamaIndex, AG2|and Google ADK", "Python bridges", framework),
    ("People and front ends", "Answer reviews|and questions", "HTTP", front_end),
    ("Analysis", "chap-analytics turns the|log into tables and charts", "Log", bars),
    ("Transparency services", "Register a statement|and return a receipt", "SCITT", witness),
)


def fits() -> str:
    high, middle, cx, size = 1056, 452, W / 2, 0.65
    behind, front = [sheet(high)], []
    for k, (name, does, way, scene) in enumerate(FITS):
        side, level = (-1 if k < 3 else 1), k % 3 - 1
        x, y = cx + side * 522, middle - 8 + 322 * level
        reach = (
            (x - side * 128, y),
            (cx + side * (250 if level == 0 else 172), middle + level * 92 - (8 if level == 0 else 0)),
        )
        behind.append(path(reach, "none", INK, 5, close=False))
        front.append(
            group(ground() + scene(), x, y, 0.33)
            + say(x, y + 134, name, 33, 600, INK, "middle")
            + write(x, y + 171, does, 27, 400, anchor="middle", leading=1.24)
        )
        w, share = width(way, 28, 600) + 44, 0.5 if level == 0 else 0.6
        px, py = (a + (b - a) * share for a, b in zip(*reach))
        front.append(
            panel(px - w / 2, py - 25, w, 50, 25, WHITE, INK, 3.4) + say(px, py + 10, way, 28, 600, INK, "middle")
        )
    text = say(cx, middle + 258, "CHAP coordinator", 42, 600, INK, "middle") + write(
        cx, middle + 302, "Runs workspaces and|keeps their logs", 30, 420, anchor="middle", leading=1.24
    )
    desc = "A CHAP coordinator runs workspaces and keeps their logs. " + " ".join(
        f"{n}, through {w}: {d.replace('|', ' ')}." for n, d, w, _ in FITS
    )
    return figure(
        high, "Where CHAP fits", desc, "".join(behind) + group(coordinator(), cx, middle, size) + text + "".join(front)
    )


# ------------------------------------------------------------------------ the films

NIGHT, STAFF = "#2C2C30", "#5E5E66"


def poster(title: str, long: str, art: str, about: str, defs: str = "") -> str:
    """What a film opens from. ``long`` is how long it runs."""
    wide, high = 1440, 810
    clip = f'<clipPath id="edge"><rect width="{wide}" height="{high}" rx="36"/></clipPath>'
    play = dot(134, high - 134, 66, EMBER) + path(
        [(114, high - 170), (114, high - 98), (174, high - 134)], WHITE, WHITE, 8
    )
    lines = "".join(
        say(78, 156 + 104 * k, line, 98, 600, WHITE, spacing=-0.025) for k, line in enumerate(title.split("|"))
    )
    body = (
        f'<g clip-path="url(#edge)"><rect width="{wide}" height="{high}" fill="{INK}"/>{art}</g>'
        + lines
        + play
        + say(226, high - 114, long, 60, 500, WHITE)
    )
    return figure(high, title.replace("|", " "), about, body, wide, defs=defs + clip)


def why() -> str:
    dusk = "".join(
        f'<stop offset="{at_x}" stop-color="{INK}" stop-opacity="{share}"/>'
        for at_x, share in ((0.16, 1), (0.34, 0.82), (0.56, 0))
    )
    crowd = workspaces(0.0).replace(SHADOW, NIGHT) + '<rect width="1440" height="810" fill="url(#dusk)"/>'
    return poster(
        "Why CHAP",
        "2:08",
        crowd,
        "A film of two minutes on why the work that people and agents share needs a record.",
        DEFS.replace(SHADOW, NIGHT).removeprefix("<defs>").removesuffix("</defs>")
        + f'<linearGradient id="dusk">{dusk}</linearGradient>',
    )


def symphony() -> str:
    """People, agents and services as the notes of a score."""

    def line(k: float, x: float) -> float:
        return 392 + 48 * k + 44 * math.sin((x - 250) / 300) - 0.05 * (x - 700)

    staves = "".join(
        path([(x, line(k, x)) for x in range(-20, 1480, 20)], "none", STAFF, 4, close=False) for k in range(5)
    )
    notes = []
    for who, x, k in (
        ("service", 150, 2.0),
        ("agent", 300, 1.0),
        ("person", 446, 2.5),
        ("agent", 590, 3.0),
        ("person", 734, 1.5),
        ("agent", 880, 0.5),
        ("person", 1024, 2.0),
        ("service", 1172, 3.0),
        ("agent", 1310, 1.5),
    ):
        y = line(k, x)
        drawn = {
            "person": group(standing(1.0).replace(INK_LIT, GREY).replace(INK, WHITE), 0, 44, 0.84),
            "agent": group(cube(0, 0, 0, 1.0), 0, 25, 1.12),
            "service": group(service(0, 0).replace(disc(0, 0, 1.25, CONTACT), ""), 0, 26, 0.62),
        }[who]
        notes.append(group(drawn, x, y))
    return poster(
        "Notation for the|human-agent symphony",
        "6:02",
        staves + "".join(notes),
        "A film of six minutes on how CHAP writes down the work that people and agents share, as notation does for an orchestra.",
    )


FIGURES = {
    "hero-before-after": before_after,
    "override-anatomy": override,
    "star-chap-cta": star,
    "workspace-kinds": kinds,
    "roadmap-road-to-1.0": road,
    "roadmap-how-a-change-lands": change,
    "roadmap-maturity-levels": levels,
    "roadmap-tracks": tracks,
    "roadmap-where-chap-fits": fits,
    "watch-why-chap": why,
    "watch-notation": symphony,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Draws the still figures in docs/img.")
    parser.add_argument(
        "names", nargs="*", metavar="NAME", help="figures to draw, all of them if none is named: " + ", ".join(FIGURES)
    )
    parser.add_argument(
        "--fonts", required=True, help="a folder with the static TTF files of Zalando Sans and JetBrains Mono"
    )
    parser.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "img"), help="where to write them")
    args = parser.parse_args(argv)
    TYPE.folder = Path(args.fonts)
    for name in args.names or FIGURES:
        to = Path(args.out) / f"{name}.svg"
        to.write_text(FIGURES[name](), encoding="utf-8")
        print(f"wrote {to} ({to.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
