"""
Draw the ledgers story: an animated GIF and two still pictures.

    pip install 'chap-analytics[coordinator,viz]' pillow
    python docs/build_ledger_story.py                  # writes docs/images/ledgers-*
    python docs/build_ledger_story.py --fonts DIR      # draws in the TTF fonts in DIR

The story runs in five scenes:

1. one CHAP workspace in which people, agents and services work on shared tasks;
2. every action landing in one hash-linked record;
3. five ledgers read from that record and the question each ledger answers;
4. a pattern each ledger shows across months of work;
5. the changes to the work those patterns point to.

The patterns and their numbers are read from the package's synthetic sample of
contributions to TheIntelligenceRadar.com, and every frame says so. Each frame
is an SVG, rendered to PNG by ``vl-convert`` and joined into a GIF by Pillow.
The pictures in the repository are drawn in Zalando Sans: pass a folder holding
its static TTF files with ``--fonts`` to match them. Without it, any sans font
stands in.
"""
from __future__ import annotations

import argparse
import io
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
IMAGES = HERE / "images"

W, H = 960, 540
FPS = 10
FONT = "'Zalando Sans', 'DejaVu Sans', Helvetica, Arial, sans-serif"
#: The left and right edges of the content.
X0, X1 = 40, 920

INK, BODY, MUTED, FAINT = "#282829", "#3c3c3b", "#646462", "#9a9a96"
PAPER, PANEL, PANEL_2, LINE = "#fbfaf7", "#f1efea", "#e8e5df", "#deded9"
EMBER, EMBER_INK, AMBER, GREEN, BROWN = "#ea4700", "#b63800", "#ff9900", "#1b834e", "#ab6300"

FOOTER = ("Illustration drawn from chap-analytics' synthetic sample of contributions to "
          "TheIntelligenceRadar.com")

#: The five ledgers: key, name, colour, what one row is, and the question the ledger answers.
LEDGERS = [
    ("decision", "Decisions", EMBER, "one row per decision", "What do we decide and why?"),
    ("judgement", "Judgements", AMBER, "one row per rating, advice or vote", "What do judgements foretell?"),
    ("override", "Overrides", EMBER_INK, "one row per edit", "What do people change and where?"),
    ("outcome", "Outcomes", GREEN, "one row per later finding", "Which decisions held up later?"),
    ("failure", "Failures", BROWN, "one row per failure", "What fails and what is held up?"),
]
COLOUR = {key: colour for key, _, colour, _, _ in LEDGERS}
NAME = {key: name for key, name, _, _, _ in LEDGERS}

#: The agent figure: a model tied to its memory and its tools, with a review gate below.
AGENT = (
    '<symbol id="agent-fig" viewBox="4 30 192 156" overflow="visible">'
    '<path d="M52 78H74M126 78H148M100 108V133" stroke="#E8561B" stroke-width="5" stroke-linecap="round" fill="none"/>'
    '<path d="M59.6 60.3A45 45 0 0 1 139.0 57.5" fill="none" stroke="#E8561B" stroke-width="4" stroke-linecap="round"/>'
    '<path d="M141.2 61.4L130.8 55.3L141.2 49.3z" fill="#E8561B"/>'
    '<path d="M140.4 99.7A45 45 0 0 1 61.0 102.5" fill="none" stroke="#E8561B" stroke-width="4" stroke-linecap="round"/>'
    '<path d="M58.8 98.6L69.2 104.7L58.8 110.7z" fill="#E8561B"/>'
    '<path d="M100 52l26 14-26 14-26-14z" fill="#F68D46"/>'
    '<path d="M74 66l26 14v28L74 94z" fill="#EC6224"/><path d="M100 80l26-14v28l-26 14z" fill="#D24B14"/>'
    '<rect x="8" y="56" width="44" height="44" rx="11" fill="#FDF0E7" stroke="#E8561B" stroke-width="3.2"/>'
    '<rect x="21" y="65" width="18" height="25" rx="2.6" fill="#FFFFFF" stroke="#1C1714" stroke-width="2.2"/>'
    '<path d="M25.5 72h9M25.5 77.5h9M25.5 83h6" stroke="#1C1714" stroke-width="1.9" stroke-linecap="round"/>'
    '<circle cx="21" cy="70" r="1.9" fill="#E8561B"/><circle cx="21" cy="77.5" r="1.9" fill="#E8561B"/>'
    '<circle cx="21" cy="85" r="1.9" fill="#E8561B"/>'
    '<rect x="148" y="56" width="44" height="44" rx="11" fill="#FDF0E7" stroke="#E8561B" stroke-width="3.2"/>'
    '<g transform="translate(158 66)">'
    '<path d="M7 10h3v-3l-3.5 -3.5a6 6 0 0 1 8 8l6 6a2 2 0 0 1 -3 3l-6 -6a6 6 0 0 1 -8 -8l3.5 3.5" fill="none" stroke="#1C1714" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>'
    '</g><path d="M100 134l24 24-24 24-24-24z" fill="#FDF0E7" stroke="#E8561B" stroke-width="3.2"/>'
    '<path d="M89 158l7.5 7.5 14-14" fill="none" stroke="#E8561B" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>'
    '</symbol>'
)


# ----------------------------------------------------------------- drawing

def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def ease(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def span(p: float, start: float, end: float) -> float:
    """How far, eased, a step running from ``start`` to ``end`` of a scene has got at ``p``."""
    return ease((p - start) / (end - start))


def text(x, y, s, size=13, weight=400, fill=INK, anchor="start", opacity=1.0):
    if opacity <= 0:
        return ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" opacity="{opacity:.3f}">{esc(s)}</text>')


def width_of(s: str, size: float, weight: int = 400) -> float:
    """The width ``s`` takes, by an average glyph width a little above Zalando Sans's own."""
    return len(s) * size * (0.52 if weight >= 600 else 0.48)


def lines_of(s: str, size: float, width: float, weight: int = 400) -> list[str]:
    """``s`` broken into lines that fit ``width`` pixels."""
    out, line = [], ""
    for word in s.split():
        trial = f"{line} {word}".strip()
        if line and width_of(trial, size, weight) > width:
            out.append(line)
            line = word
        else:
            line = trial
    return out + [line] if line else out


def wrapped(x, y, s, size, weight, fill, width, leading=None, opacity=1.0):
    leading = leading or size * 1.3
    return "".join(text(x, y + k * leading, ln, size, weight, fill, opacity=opacity)
                   for k, ln in enumerate(lines_of(s, size, width, weight)))


def rect(x, y, w, h, rx=12, fill="#fff", stroke=LINE, sw=1.2, opacity=1.0):
    if opacity <= 0:
        return ""
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}" opacity="{opacity:.3f}"/>')


def bar(x, y, w, h, colour, opacity=1.0):
    """A filled strip with no outline, such as a card's coloured top edge."""
    if opacity <= 0:
        return ""
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{min(w, h) / 2:.1f}" '
            f'fill="{colour}" opacity="{opacity:.3f}"/>')


def dot(x, y, r, fill, opacity=1.0):
    if opacity <= 0:
        return ""
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" opacity="{opacity:.3f}"/>'


def ring(x, y, r, colour, opacity=1.0, width=2.0):
    if opacity <= 0:
        return ""
    return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="none" stroke="{colour}" '
            f'stroke-width="{width}" opacity="{opacity:.3f}"/>')


def agent(x, y, w=58, opacity=1.0):
    h = w * 156 / 192
    if opacity <= 0:
        return ""
    return (f'<use href="#agent-fig" x="{x - w / 2:.1f}" y="{y - h / 2:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'opacity="{opacity:.3f}"/>')


def service(x, y, s=32, opacity=1.0):
    if opacity <= 0:
        return ""
    k = s * 0.32
    return (f'<g opacity="{opacity:.3f}">{rect(x - s / 2, y - s / 2, s, s, rx=8, fill=PANEL_2, stroke=INK, sw=1.8)}'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{s * 0.17:.1f}" fill="none" stroke="{INK}" stroke-width="1.8"/>'
            f'<path d="M{x:.1f} {y - k:.1f}V{y - k * 0.6:.1f}M{x:.1f} {y + k * 0.6:.1f}V{y + k:.1f}'
            f'M{x - k:.1f} {y:.1f}H{x - k * 0.6:.1f}M{x + k * 0.6:.1f} {y:.1f}H{x + k:.1f}" '
            f'stroke="{INK}" stroke-width="1.8" stroke-linecap="round"/></g>')


def control(x1, y1, x2, y2, bend):
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    return mx - (y2 - y1) * bend, my + (x2 - x1) * bend


def curve(x1, y1, x2, y2, progress=1.0, colour=INK, width=1.6, bend=0.15, opacity=1.0, arrow=False):
    """A curved line between two points, drawn as far as ``progress``."""
    if progress <= 0 or opacity <= 0:
        return ""
    cx, cy = control(x1, y1, x2, y2, bend)
    length = math.hypot(x2 - x1, y2 - y1) * (1 + 2 * bend * bend) + 2
    shown = length * min(1.0, progress)
    out = (f'<path d="M{x1:.1f} {y1:.1f}Q{cx:.1f} {cy:.1f} {x2:.1f} {y2:.1f}" fill="none" stroke="{colour}" '
           f'stroke-width="{width}" stroke-linecap="round" stroke-dasharray="{shown:.1f} {length:.1f}" '
           f'opacity="{opacity:.3f}"/>')
    if arrow and progress >= 1:
        angle = math.atan2(y2 - cy, x2 - cx)
        a1, a2 = angle + math.pi * 0.85, angle - math.pi * 0.85
        out += (f'<path d="M{x2 + 8 * math.cos(a1):.1f} {y2 + 8 * math.sin(a1):.1f}L{x2:.1f} {y2:.1f}'
                f'L{x2 + 8 * math.cos(a2):.1f} {y2 + 8 * math.sin(a2):.1f}" fill="none" stroke="{colour}" '
                f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" opacity="{opacity:.3f}"/>')
    return out


def along(x1, y1, x2, y2, t, bend=0.15):
    """The point a share ``t`` of the way along ``curve`` between two points."""
    cx, cy = control(x1, y1, x2, y2, bend)
    return ((1 - t) ** 2 * x1 + 2 * (1 - t) * t * cx + t ** 2 * x2,
            (1 - t) ** 2 * y1 + 2 * (1 - t) * t * cy + t ** 2 * y2)


def travel(x1, y1, x2, y2, g, colour, bend=0.15, r=5):
    """A dot partway along a curve for as long as the step it marks is under way."""
    if not 0 < g < 1:
        return ""
    px, py = along(x1, y1, x2, y2, g, bend)
    return dot(px, py, r, colour)


#: The sizes of the header's three lines.
STEP_SIZE, TITLE_SIZE, SUBTITLE_SIZE = 15, 34, 18


def heading(step: int | None, title: str, subtitle: str) -> str:
    """A scene's title and subtitle, under its number in the story where it has one."""
    number = text(X0, 44, f"{step} / 5", STEP_SIZE, 700, EMBER) if step else ""
    return (number + text(X0, 84, title, TITLE_SIZE, 600, INK)
            + text(X0, 113, subtitle, SUBTITLE_SIZE, 400, MUTED))


def footer() -> str:
    return text(X1, H - 13, FOOTER, 12, 400, FAINT, "end")


def frame(body: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" '
            f'height="{H}" viewBox="0 0 {W} {H}"><defs>{AGENT}</defs><rect width="{W}" height="{H}" '
            f'fill="{PAPER}"/>{body}</svg>')


# --------------------------------------------------------------- the workspace

LABEL_SIZE = 16
PEOPLE = {"contributor": ("Contributor", 104, 244), "reviewer": ("Reviewer", 104, 322),
          "editor": ("Editor", 104, 400)}
TASKS = {"contribution": ("Contribution", "a label change to an entry", 330, 240),
         "review": ("Review", "a rating of the evidence", 330, 318),
         "edition": ("Edition", "the monthly edition", 330, 396)}
TASK_W = 240
AGENTS = {"assistant": ("Contributor's assistant", 668, 240), "triage": ("Triage agent", 668, 316)}
SERVICES = {"desk": ("Review desk", 668, 382), "publisher": ("Publisher", 668, 428)}
#: Who works on which task.
WORKS_ON = [("contributor", "contribution"), ("assistant", "contribution"), ("reviewer", "review"),
            ("triage", "review"), ("desk", "review"), ("editor", "edition"), ("publisher", "edition")]


def anchor(who: str, side: str = "out") -> tuple[float, float]:
    """Where a line to or from a participant or a task meets it."""
    if who in PEOPLE:
        label, x, y = PEOPLE[who]
        return x + 30 + width_of(label, LABEL_SIZE, 700), y
    if who in AGENTS:
        _, x, y = AGENTS[who]
        return x - 32, y
    if who in SERVICES:
        _, x, y = SERVICES[who]
        return x - 19, y
    _, _, x, y = TASKS[who]
    return (x, y) if side == "left" else (x + TASK_W, y)


def _centre(who: str) -> tuple[float, float]:
    for group in (PEOPLE, AGENTS, SERVICES):
        if who in group:
            return group[who][-2], group[who][-1]
    raise KeyError(who)


def workspace(p: float = 1.0, glow: dict[str, tuple[str, float]] | None = None) -> str:
    """The shared workspace: people, tasks, agents and services, and the work between them."""
    out = [rect(X0, 136, X1 - X0, 320, rx=32, fill=PANEL, stroke=LINE),
           text(68, 168, "One CHAP workspace", 14, 700, MUTED),
           text(92, 200, "people", 14, 700, EMBER, opacity=span(p, 0, 0.15)),
           text(330, 200, "shared tasks", 14, 700, INK, opacity=span(p, 0.1, 0.25)),
           text(640, 200, "agents and services", 14, 700, EMBER_INK, opacity=span(p, 0.05, 0.2))]
    for i, (label, x, y) in enumerate(PEOPLE.values()):
        a = span(p, 0.02 + i * 0.05, 0.2 + i * 0.05)
        out += [dot(x, y, 11, EMBER, a), text(x + 22, y + 6, label, LABEL_SIZE, 700, INK, opacity=a)]
    for i, (name, sub, x, y) in enumerate(TASKS.values()):
        a = span(p, 0.15 + i * 0.05, 0.35 + i * 0.05)
        out += [rect(x, y - 28, TASK_W, 56, rx=13, fill="#fff", stroke=LINE, opacity=a),
                text(x + 16, y - 4, name, LABEL_SIZE, 700, INK, opacity=a),
                text(x + 16, y + 16, sub, 13, 400, MUTED, opacity=a)]
    for i, (label, x, y) in enumerate(AGENTS.values()):
        a = span(p, 0.1 + i * 0.05, 0.3 + i * 0.05)
        out += [agent(x, y, 58, a), text(x + 38, y + 6, label, LABEL_SIZE, 700, INK, opacity=a)]
    for i, (label, x, y) in enumerate(SERVICES.values()):
        a = span(p, 0.2 + i * 0.05, 0.4 + i * 0.05)
        out += [service(x, y, 32, a), text(x + 38, y + 6, label, LABEL_SIZE, 700, INK, opacity=a)]
    for i, (who, task) in enumerate(WORKS_ON):
        g = span(p, 0.35 + i * 0.06, 0.55 + i * 0.06)
        x1, y1 = anchor(who)
        x2, y2 = anchor(task, "left" if who in PEOPLE else "right")
        bend = 0.12 if who in PEOPLE else -0.12
        out += [curve(x1, y1, x2, y2, g, INK, 1.5, bend, 0.7), travel(x1, y1, x2, y2, g, EMBER, bend, 4.5)]
    for who, (colour, a) in (glow or {}).items():
        grow = 0.7 + 0.3 * a
        if who in TASKS:
            _, _, x, y = TASKS[who]
            w, h = (TASK_W + 14) * grow, 70 * grow
            out.append(rect(x + TASK_W / 2 - w / 2, y - h / 2, w, h, rx=16, fill="none", stroke=colour, sw=3.5,
                            opacity=a))
        else:
            x, y = _centre(who)
            out.append(ring(x, y, (20 if who in PEOPLE else 33) * grow, colour, a, 3.5))
    return "".join(out)


#: The workspace drawn small at the top of a scene: its scale, then its offsets.
SMALL = (0.56, 211.2, 51.84)


def small(svg: str) -> str:
    s, dx, dy = SMALL
    return f'<g transform="translate({dx} {dy}) scale({s})">{svg}</g>'


def to_small(x: float, y: float) -> tuple[float, float]:
    s, dx, dy = SMALL
    return dx + s * x, dy + s * y


# ------------------------------------------------------------------ the record

#: Entries in the record: method, what it records, the ledgers that read it, and who made it. The
#: first two give the decisions after them their task, proposer and assistant, and are no ledger's row.
ENTRIES = [
    ("task.create", "contribution", (), "desk"),
    ("task.complete", "draft", (), "contributor"),
    ("task.complete", "rating", ("judgement",), "reviewer"),
    ("decide.reject", "changes", ("decision",), "reviewer"),
    ("whisper.answer", "reason", ("decision",), "reviewer"),
    ("decide.override", "edit", ("decision", "override"), "editor"),
    ("task.create", "outcome", ("outcome",), "publisher"),
    ("task.create", "failure", ("failure",), "desk"),
    ("decide.approve", "approval", ("decision",), "editor"),
]
CHAIN_TOP = 142


def chain_box(i: int, y: float, compact: bool) -> tuple[float, float, float, float]:
    bw, bh = (80, 46) if compact else (88, 70)
    gap = (X1 - X0 - len(ENTRIES) * bw) / (len(ENTRIES) - 1)
    return X0 + i * (bw + gap), y, bw, bh


def chain(p: float, y: float, compact: bool = False, tinted: float = 0.0) -> str:
    """The record: entries in order, each holding the hash of the one before."""
    out = []
    for i, (method, what, kinds, _) in enumerate(ENTRIES):
        a = span(p, i * 0.08, 0.12 + i * 0.08)
        if a <= 0:
            continue
        x, y0, bw, bh = chain_box(i, y, compact)
        out.append(rect(x, y0, bw, bh, rx=9, fill="#fff", stroke=LINE, opacity=a))
        for k, kind in enumerate(kinds if tinted > 0 else ()):
            share = bw / len(kinds)
            out.append(bar(x + k * share, y0, share, 5, COLOUR[kind], a * tinted))
        out.append(text(x + bw / 2, y0 - 8, f"#{1180 + i * 3}", 11.5 if compact else 12, 700, FAINT, "middle", a))
        family, verb = method.split(".")
        if compact:
            out.append(text(x + bw / 2, y0 + 20, family, 11, 400, MUTED, "middle", a))
            out.append(text(x + bw / 2, y0 + 37, verb, 13, 700, INK, "middle", a))
        else:
            out.append(text(x + bw / 2, y0 + 21, f"{family}.", 12, 400, MUTED, "middle", a))
            out.append(text(x + bw / 2, y0 + 41, verb, 14.5, 700, INK, "middle", a))
            out.append(text(x + bw / 2, y0 + 59, what, 12, 400, MUTED, "middle", a))
        if i:
            px, _, pw, _ = chain_box(i - 1, y, compact)
            mid = y0 + bh / 2
            out.append(f'<path d="M{px + pw + 1:.1f} {mid:.1f}H{x - 1:.1f}" stroke="{FAINT}" stroke-width="1.6" '
                       f'opacity="{a:.3f}"/>')
            out.append(f'<circle cx="{(px + pw + x) / 2:.1f}" cy="{mid:.1f}" r="3.2" fill="{PAPER}" stroke="{FAINT}" '
                       f'stroke-width="1.5" opacity="{a:.3f}"/>')
    return "".join(out)


# ----------------------------------------------------------------- the ledgers

LEDGER_ROWS = {
    "decision": ["approve · e-02", "changes · r-04", "edit · e-01", "decline · r-03"],
    "judgement": ["insufficient · r-02", "sufficient · r-05", "recommend-changes"],
    "override": ["/summary · misread", "/conditions"],
    "outcome": ["held · confirms", "moved · overturns"],
    "failure": ["needs-info · desk", "stale-edit"],
}
CARD_W = 164
CARD_GAP = (X1 - X0 - 5 * CARD_W) / 4
#: Inside a card: its padding, the width of its text, and the sizes of that text.
PAD = 14
INNER = CARD_W - 2 * PAD
ROW_SIZE, ROW_TEXT = 12.5, CARD_W - 24 - 14
SUB_SIZE, QUESTION_SIZE = 13, 14.5
LEDGER_TOP = 220


def card_x(j: int) -> float:
    return X0 + j * (CARD_W + CARD_GAP)


def card_head(x, y, key, a, sub=True):
    _, name, colour, row, _ = next(item for item in LEDGERS if item[0] == key)
    out = [bar(x, y, CARD_W, 5, colour, a), dot(x + 20, y + 30, 7, colour, a),
           text(x + 36, y + 36, name, 17, 700, INK, opacity=a)]
    if sub:
        out.append(wrapped(x + PAD, y + 60, row, SUB_SIZE, 400, MUTED, INNER, 16, opacity=a))
    return "".join(out)


def ledgers(p: float, questions: float = 0.0, top: float = LEDGER_TOP) -> str:
    out = []
    for j, (key, _, colour, _, question) in enumerate(LEDGERS):
        x = card_x(j)
        a = span(p, 0.05 + j * 0.05, 0.22 + j * 0.05)
        out += [rect(x, top, CARD_W, 280, rx=16, fill="#fff", stroke=LINE, opacity=a), card_head(x, top, key, a)]
        for r, row in enumerate(LEDGER_ROWS[key]):
            g = span(p, 0.4 + j * 0.05 + r * 0.06, 0.52 + j * 0.05 + r * 0.06)
            ry = top + 88 + r * 31
            out += [rect(x + 12, ry, CARD_W - 24, 25, rx=6, fill=PAPER, stroke=LINE, sw=1, opacity=g),
                    bar(x + 12, ry, 4, 25, colour, g),
                    text(x + 23, ry + 17.5, row, ROW_SIZE, 600, BODY, opacity=g)]
        if questions > 0:
            out.append(f'<path d="M{x + PAD:.1f} {top + 216:.1f}H{x + CARD_W - PAD:.1f}" stroke="{LINE}" '
                       f'stroke-width="1" opacity="{questions:.3f}"/>')
            out.append(wrapped(x + PAD, top + 240, question, QUESTION_SIZE, 700, INK, INNER, 18.5, questions))
    # Each entry's rows drop from the record into the ledgers that read it, and the lines settle back.
    keys = [key for key, *_ in LEDGERS]
    inbound = {key: [i for i, entry in enumerate(ENTRIES) if key in entry[2]] for key in keys}
    for i, (_, _, kinds, _) in enumerate(ENTRIES):
        bx, by, bw, bh = chain_box(i, CHAIN_TOP, True)
        g = span(p, 0.3 + i * 0.045, 0.5 + i * 0.045)
        for kind in kinds:
            spread = inbound[kind]
            share = spread.index(i) / (len(spread) - 1) if len(spread) > 1 else 0.5
            tx = card_x(keys.index(kind)) + CARD_W / 2 + (share - 0.5) * (CARD_W - 60)
            settle = 0.45 - 0.27 * span(p, 0.55 + i * 0.045, 0.75 + i * 0.045)
            out.append(curve(bx + bw / 2, by + bh, tx, top, g, COLOUR[kind], 1.4, 0.04, settle))
            out.append(travel(bx + bw / 2, by + bh, tx, top, g, COLOUR[kind], 0.04, 4.5))
    return "".join(out)


# ---------------------------------------------------------------- the patterns

PATTERN_TOP = 134
TITLE_LINE, NOTE_SIZE = 15, 13
CHART_W, CHART_H = INNER, 62


def sparkline(x, y, w, h, values, colour, progress, marks=()):
    """
    A small line of ``values`` drawn as far as ``progress``, with a dashed line
    and its label at each (index, label, side, row) in ``marks``.
    """
    top = max(values) or 1
    pts = [(x + w * i / (len(values) - 1), y + h - h * v / top) for i, v in enumerate(values)]
    k = max(2, int(round(len(pts) * min(1.0, progress))))
    out = [f'<path d="M{x:.1f} {y + h:.1f}H{x + w:.1f}" stroke="{LINE}" stroke-width="1.2"/>']
    for m, label, side, row in marks:
        mx = x + w * m / (len(values) - 1)
        out.append(f'<path d="M{mx:.1f} {y - 8 - 14 * row:.1f}V{y + h:.1f}" stroke="{FAINT}" stroke-width="1.2" '
                   f'stroke-dasharray="3 3"/>')
        out.append(text(mx + (4 if side == "start" else -4), y - 4 - 14 * row, label, 11.5, 600, MUTED, side))
    path = "M" + " L".join(f"{px:.1f} {py:.1f}" for px, py in pts[:k])
    out.append(f'<path d="{path}" fill="none" stroke="{colour}" stroke-width="2.8" stroke-linejoin="round" '
               f'stroke-linecap="round"/>')
    return "".join(out)


def bars(x, y, w, h, values, labels, colours, progress):
    bw = w / len(values) * 0.5
    out = [f'<path d="M{x:.1f} {y + h:.1f}H{x + w:.1f}" stroke="{LINE}" stroke-width="1.2"/>']
    for i, (v, label, colour) in enumerate(zip(values, labels, colours)):
        bx = x + w * (i + 0.5) / len(values) - bw / 2
        bh = h * v * ease(progress)
        out += [rect(bx, y + h - bh, bw, max(bh, 0.5), rx=3, fill=colour, stroke=colour, sw=0.5),
                text(bx + bw / 2, y + h - bh - 7, f"{v:.0%}", 14, 700, INK, "middle", ease(progress)),
                text(bx + bw / 2, y + h + 18, label, 12.5, 600, MUTED, "middle")]
    return "".join(out)


def pattern_cards(data: dict) -> list[tuple[str, str, object, str]]:
    release = [(data["release_week"], "guidance v2", "start", 0)]
    model = [(data["model_weeks"][0], "new model", "end", 0), (data["model_weeks"][1], "withdrawn", "end", 1)]
    return [
        ("decision", "A reason recurs until the guidance changes",
         lambda x, y, g: sparkline(x, y, CHART_W, CHART_H, data["vendor"], EMBER, g, release),
         data["vendor_note"]),
        ("judgement", "Advice foretells the next decision",
         lambda x, y, g: bars(x, y, CHART_W, CHART_H, data["advice"], ["changes", "approval"], [AMBER, PANEL_2], g),
         "how often the work went back after each kind of advice"),
        ("override", "A new model misreads sources",
         lambda x, y, g: sparkline(x, y, CHART_W, CHART_H, data["misread"], EMBER_INK, g, model),
         data["misread_note"]),
        ("outcome", "Vendor-only evidence is overturned later",
         lambda x, y, g: bars(x, y, CHART_W, CHART_H, data["overturned"], ["vendor only", "other"],
                              [GREEN, PANEL_2], g),
         "how often decisions were overturned for each kind of evidence"),
        ("failure", "Most failures are missing sources",
         lambda x, y, g: bars(x, y, CHART_W, CHART_H, data["failures"], ["no source", "stale edit"],
                              [BROWN, PANEL_2], g),
         "share of failures from missing sources and from stale edits"),
    ]


def patterns(p: float, data: dict) -> str:
    out = []
    top = PATTERN_TOP
    for j, (key, title, draw, note) in enumerate(pattern_cards(data)):
        x = card_x(j)
        a = span(p, j * 0.09, 0.2 + j * 0.09)
        g = span(p, 0.15 + j * 0.09, 0.6 + j * 0.09)
        out += [rect(x, top, CARD_W, 354, rx=16, fill="#fff", stroke=LINE, opacity=a),
                card_head(x, top, key, a, False),
                wrapped(x + PAD, top + 70, title, TITLE_LINE, 700, INK, INNER, 19, a)]
        if a > 0:
            out.append(f'<g opacity="{a:.3f}">{draw(x + PAD, top + 166, g)}</g>')
        out.append(wrapped(x + PAD, top + 276, note, NOTE_SIZE, 400, MUTED, INNER, 16.5, g))
    return "".join(out)


# ----------------------------------------------------------------- the changes

#: What each pattern points to: the ledger, the change, what it does, and where in the work it lands.
CHANGES = [
    ("decision", "Guidance v2", "answers the reason that kept recurring", "reviewer"),
    ("judgement", "Advice sent first", "advised changes go back before review", "triage"),
    ("override", "Model change withdrawn", "assistants return to the earlier model", "assistant"),
    ("outcome", "A second source", "is asked for before a label moves", "contribution"),
    ("failure", "A source on submission", "the desk asks for one before review", "desk"),
]
CHANGE_TOP = 334
CLOSING = "Five ledgers from one record show how people, agents and services can work better together."


def changes(p: float) -> str:
    out, glow = [], {}
    edge = to_small(0, 456)[1] + 5
    for j, (key, title, does, where) in enumerate(CHANGES):
        x = card_x(j)
        a = span(p, 0.05 + j * 0.1, 0.25 + j * 0.1)
        g = span(p, 0.2 + j * 0.1, 0.45 + j * 0.1)
        drop = 19 * (len(lines_of(title, TITLE_LINE, INNER, 700)) - 1)
        out += [rect(x, CHANGE_TOP, CARD_W, 142, rx=16, fill="#fff", stroke=LINE, opacity=a),
                bar(x, CHANGE_TOP, CARD_W, 5, COLOUR[key], a),
                dot(x + 20, CHANGE_TOP + 26, 6, COLOUR[key], a),
                text(x + 32, CHANGE_TOP + 31, f"from {NAME[key].lower()}", 12.5, 700, MUTED, opacity=a),
                wrapped(x + PAD, CHANGE_TOP + 58, title, TITLE_LINE, 700, INK, INNER, 19, a),
                wrapped(x + PAD, CHANGE_TOP + 82 + drop, does, NOTE_SIZE, 400, MUTED, INNER, 16, a)]
        # The change goes into the workspace, and lands where its ring shows.
        out.append(curve(x + CARD_W / 2, CHANGE_TOP - 3, 290 + j * 95, edge, g, COLOUR[key], 2.2, 0.0, 0.95,
                         arrow=True))
        if g > 0:
            glow[where] = (COLOUR[key], g)
    return small(workspace(1.0, glow)) + "".join(out)


# --------------------------------------------------------------------- the data

def sample_patterns() -> dict:
    """The five patterns, read from the package's synthetic sample."""
    import pandas as pd

    from chap_analytics import ledgers as lg
    from chap_analytics import sample

    L = lg.extract(sample.intelligence_radar(), lg.RADAR)
    T = sample.RADAR_TIMELINE
    work = L.decision[~L.decision["on_change"]]
    released = work["ts"] >= T["guidance_release"]
    recurs = work["tags"].apply(lambda tags: "source-not-independent" in tags)
    shares = lg.tag_shares(L, ["source-not-independent"], "W")
    assisted = lg.by_assistant(L, "source-misread", freq="W")
    weeks = pd.Index(sorted(set(assisted["period"])))
    weekly = assisted.groupby("period")[["n", "k"]].sum().reindex(weeks).fillna(0)
    totals = assisted.groupby("assistant")[["n", "k"]].sum()
    misread = totals["k"] / totals["n"]
    paired = lg.judgements_against_decisions(L)
    advice = paired[paired["actor_kind"] == "agent"]
    sent_back = advice.groupby("assessment")["choice"].apply(lambda c: (c == "changes").mean())
    joined = lg.outcomes_against_decisions(L)
    vendor = joined["decision_evidence"].apply(lambda ev: bool(ev) and all("vendor-" in str(e) for e in ev))
    overturned = joined["verdict"] == "overturns"
    failed = L.failure["category"].value_counts(normalize=True)
    return {
        "vendor": shares["share"].fillna(0).tolist(),
        "release_week": int(shares["period"].searchsorted(pd.Timestamp(T["guidance_release"]))),
        "vendor_note": f"'source not independent' in {recurs[~released].mean():.0%} of decisions before v2 and "
                       f"{recurs[released].mean():.0%} after",
        "advice": [float(sent_back.get("recommend-changes", 0)), float(sent_back.get("recommend-approve", 0))],
        "misread": (weekly["k"] / weekly["n"].where(weekly["n"] > 0)).fillna(0).tolist(),
        "model_weeks": [int(weeks.searchsorted(pd.Timestamp(T["model_change"]))),
                        int(weeks.searchsorted(pd.Timestamp(T["model_withdrawn"])))],
        "misread_note": f"misread sources in {misread['model-b']:.0%} of the new model's drafts and "
                        f"{misread['model-a']:.0%} of earlier ones",
        "overturned": [float(overturned[vendor].mean()), float(overturned[~vendor].mean())],
        "failures": [float(failed.get("needs-info", 0)), float(failed.get("stale-edit", 0))],
    }


# --------------------------------------------------------------------- the film

TITLES = {
    1: "One CHAP workspace",
    2: "Every action lands in one record",
    3: "Five ledgers as a result of one record",
    4: "Patterns that a single decision cannot show",
    5: "Better ways to work together",
}
SUBTITLES = {
    1: "People, agents and services work together on shared tasks, and each of them acts in a recorded role.",
    2: "Each call becomes an entry that records the decision with its reason.",
    3: "Each ledger holds one row for each signal of its kind, and every row links back to its entry.",
    4: "Each ledger shows something to change when it is read across six months of work.",
    5: "Each pattern points to a change, and the record then shows whether the change worked.",
}
CAPTION = ("Each entry holds the hash of the one before it, so a change to any entry shows when the record "
           "is checked.")


def scenes(data: dict, numbered: bool = True) -> list[tuple[float, float, object]]:
    """
    Each scene's seconds of movement, the seconds it holds at its end, and its
    drawing at progress p. A still picture leaves the scene's number out.
    """
    def header(step):
        return heading(step if numbered else None, TITLES[step], SUBTITLES[step])

    def s1(p):
        return header(1) + workspace(p) + footer()

    def s2(p):
        flows = []
        for i, (*_, who) in enumerate(ENTRIES):
            g = span(p, i * 0.08 - 0.06, i * 0.08 + 0.06)
            x1, y1 = to_small(*_centre(who))
            bx, by, bw, _ = chain_box(i, 356, False)
            flows.append(travel(x1, y1, bx + bw / 2, by, g, EMBER, 0.08, 5))
        return (header(2) + small(workspace(1.0)) + chain(p, 356) + "".join(flows)
                + text(W / 2, 464, CAPTION, 14, 400, MUTED, "middle", span(p, 0.75, 0.95)) + footer())

    def s3(p):
        return (header(3) + chain(1.0, CHAIN_TOP, compact=True, tinted=span(p, 0, 0.25))
                + ledgers(p, span(p, 0.78, 0.95)) + footer())

    def s4(p):
        return header(4) + patterns(p, data) + footer()

    def s5(p):
        return (header(5) + changes(p)
                + text(W / 2, 506, CLOSING, 16, 700, EMBER_INK, "middle", span(p, 0.8, 0.98)) + footer())

    return [(3.0, 1.6, s1), (3.4, 1.8, s2), (4.2, 2.4, s3), (4.6, 3.8, s4), (4.2, 3.4, s5)]


def overflows(data: dict) -> list[str]:
    """Every piece of text that would run past the room it has, by the width estimate the drawing uses."""
    found = []

    def check(s, size, weight, width, most=1):
        if len(lines_of(s, size, width, weight)) > most:
            found.append(s)

    for step in TITLES:
        check(TITLES[step], TITLE_SIZE, 600, X1 - X0)
        check(SUBTITLES[step], SUBTITLE_SIZE, 400, X1 - X0)
    check(CAPTION, 14, 400, X1 - X0)
    check(CLOSING, 16, 700, X1 - X0)
    check(FOOTER, 12, 400, X1 - X0)
    for _, _, _, row, question in LEDGERS:
        check(row, SUB_SIZE, 400, INNER, 2)
        check(question, QUESTION_SIZE, 700, INNER, 2)
    for rows in LEDGER_ROWS.values():
        for row in rows:
            check(row, ROW_SIZE, 600, ROW_TEXT)
    for _, title, _, note in pattern_cards(data):
        check(title, TITLE_LINE, 700, INNER, 3)
        check(note, NOTE_SIZE, 400, INNER, 4)
    for _, title, does, _ in CHANGES:
        check(title, TITLE_LINE, 700, INNER, 2)
        check(does, NOTE_SIZE, 400, INNER, 2)
    for label, x, _ in AGENTS.values():
        check(label, LABEL_SIZE, 700, X1 - 14 - (x + 38))
    for _, sub, _, _ in TASKS.values():
        check(sub, 13, 400, TASK_W - 32)
    return found


def render(svg: str, scale: float = 1.0) -> bytes:
    import vl_convert as vlc
    return vlc.svg_to_png(svg, scale=scale)


def build(fonts: str | None = None, out: Path = IMAGES, fps: int = FPS) -> list[Path]:
    import vl_convert as vlc
    from PIL import Image

    if fonts:
        vlc.register_font_directory(str(fonts))
    data = sample_patterns()
    plan = scenes(data)
    out.mkdir(parents=True, exist_ok=True)

    def picture(body: str) -> Image.Image:
        return Image.open(io.BytesIO(render(frame(body)))).convert("RGB")

    frames, durations = [], []
    for n, (moving, held, draw) in enumerate(plan):
        count = max(2, int(moving * fps))
        for f in range(count):
            body = draw(f / (count - 1))
            if n and f < 4:
                # The scene before fades out over the first few frames.
                before, mix = plan[n - 1][2](1.0), (f + 1) / 5
                body = f'<g opacity="{1 - mix:.2f}">{before}</g><g opacity="{mix:.2f}">{body}</g>'
            frames.append(picture(body))
            durations.append(round(1000 / fps))
        durations[-1] += round(held * 1000)
    # One palette for every frame, taken from each scene's last frame, so the colours hold steady.
    ends = [picture(draw(1.0)) for _, _, draw in plan]
    sheet = Image.new("RGB", (W, H * len(ends)))
    for k, im in enumerate(ends):
        sheet.paste(im, (0, H * k))
    palette = sheet.quantize(colors=192, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    paletted = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in frames]
    gif = out / "ledgers-story.gif"
    paletted[0].save(gif, save_all=True, append_images=paletted[1:], duration=durations, loop=0,
                     optimize=False, disposal=1)
    written = [gif]
    stills = scenes(data, numbered=False)
    for name, draw in {"ledgers-map.png": stills[2][2], "ledgers-patterns.png": stills[3][2]}.items():
        path = out / name
        still = Image.open(io.BytesIO(render(frame(draw(1.0)), scale=2.0))).convert("RGB")
        still.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=True)
        written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--fonts", help="a folder of TTF fonts to draw in, such as Zalando Sans")
    parser.add_argument("--out", default=str(IMAGES), help="where to write the pictures")
    args = parser.parse_args(argv)
    for path in build(args.fonts, Path(args.out)):
        print(f"wrote {path.name} ({path.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
