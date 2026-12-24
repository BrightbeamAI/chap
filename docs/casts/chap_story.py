"""
Draws the animation that opens the CHAP README, docs/img/chap-story.gif.

    pip install vl-convert-python pillow numpy
    python docs/casts/chap_story.py --fonts DIR             # writes docs/img/chap-story.gif
    python docs/casts/chap_story.py --still 16.8 still.png  # writes one moment as a picture

The animation follows one job. The camera starts over hundreds of people,
agents and services and moves into one workspace. A service opens a job there,
an agent asks a question and hands in a draft, and a person answers and then
corrects the draft. Each step joins the record, which goes on to show what the
agent does well. The camera then moves back over the kinds of workspace to
where it began, so the animation runs round without a cut.

A person is a head and shoulders, an agent a cube and a service two slabs, as
in the other figures. The type is Zalando Sans. Put its static TTF files in a
folder and name it with ``--fonts``, or another sans font stands in.
"""
from __future__ import annotations

import argparse
import io
import math
import random
import struct
from pathlib import Path

#: The page is laid out at this size, and the GIF is drawn at WIDTH.
W, H = 1440, 810
WIDTH = 1280
FPS = 25
FONT = "'Zalando Sans', 'Liberation Sans', Helvetica, Arial, sans-serif"

INK, INK_LIT, BODY, PAPER, WHITE = "#1A1A1C", "#5A5A60", "#55524F", "#FFF8F2", "#FFFFFF"
EMBER, EMBER_LIT, EMBER_DARK, EMBER_PALE = "#EA4700", "#FF8247", "#BC3900", "#FFE3D5"
SIDE, SIDE_DARK, SHADOW, CONTACT, RIM, RULE = "#F1E3D8", "#E4D1C2", "#F8EADE", "#EFE2D7", "#F3EAE3", "#DCCFC4"
CASE, CASE_DARK, SLOT, LINE, CROWD = "#F6EEE8", "#E9DDD3", "#B9AEA5", "#D8D0C9", "#8A8580"
GREEN, AMBER, GREY = "#1B7F4B", "#B86A00", "#7C7671"
COLOURS = (PAPER, INK, INK_LIT, BODY, WHITE, EMBER, EMBER_LIT, EMBER_DARK, EMBER_PALE, SIDE, SIDE_DARK, SHADOW, CONTACT,
           RIM, RULE, CASE, CASE_DARK, SLOT, LINE, CROWD, GREEN, AMBER, GREY)

#: One unit of a workspace's floor, in pixels when the camera is close.
UNIT = 46.0
ACROSS, DOWN = math.cos(math.radians(30)), 0.5


# ------------------------------------------------------------------- movement

def smooth(p: float) -> float:
    """Slow at both ends."""
    return 4 * p ** 3 if p < 0.5 else 1 - (2 - 2 * p) ** 3 / 2


def glide(p: float) -> float:
    """Slow at both ends, and soon at speed. The camera moves this way."""
    return 0.5 - 0.5 * math.cos(math.pi * p)


def settle(p: float) -> float:
    """Fast at first, then slow."""
    return 1 - (1 - p) ** 3


def spring(p: float) -> float:
    """A little past the mark, and back to it."""
    return 1 + 2.4 * (p - 1) ** 3 + 1.4 * (p - 1) ** 2


def go(t: float, start: float, end: float, a: float = 0.0, b: float = 1.0, ease=settle) -> float:
    """Where something is at ``t`` that moves from ``a`` to ``b`` between ``start`` and ``end``."""
    if t <= start:
        return a
    return b if t >= end else a + (b - a) * ease((t - start) / (end - start))


def shown(t: float, start: float, end: float, fade: float = 0.28) -> float:
    """How visible something is that appears at ``start`` and has gone by ``end``."""
    return min(go(t, start, start + fade), go(t, end - 0.7 * fade, end, 1, 0))


# -------------------------------------------------------------------- drawing

def num(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".")


def at(x: float, y: float, z: float = 0.0) -> tuple[float, float]:
    """Where a point falls on the page. On the floor ``x`` runs down to the right and ``y`` down to the left."""
    return (x - y) * ACROSS * UNIT, (x + y) * DOWN * UNIT - z * UNIT


def path(points, fill="none", stroke="none", width=0.0, close=True, extra="") -> str:
    d = "M" + "L".join(f"{num(x)} {num(y)}" for x, y in points) + ("Z" if close else "")
    line = (f' stroke="{stroke}" stroke-width="{num(width)}" stroke-linejoin="round" stroke-linecap="round"'
            if width else "")
    return f'<path d="{d}" fill="{fill}"{line}{extra}/>'


def group(body: str, x=0.0, y=0.0, size=1.0, opacity=1.0) -> str:
    if opacity <= 0.004 or size <= 0 or not body:
        return ""
    fade = f' opacity="{opacity:.3f}"' if opacity < 0.996 else ""
    return f'<g transform="translate({num(x)} {num(y)}) scale({size:.4f})"{fade}>{body}</g>'


def words(x, y, s, size, weight=500, fill=INK, anchor="start", spacing=-0.02) -> str:
    """Text, with ``spacing`` between its letters as a share of its size."""
    return (f'<text x="{num(x)}" y="{num(y)}" font-family="{FONT}" font-size="{num(size)}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" letter-spacing="{spacing * size:.2f}">{s}</text>')


def panel(x, y, w, h, r, fill=WHITE, stroke=RULE, width=2.5) -> str:
    return (f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" rx="{num(r)}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{num(width)}"/>')


def dot(x, y, r, fill, stroke="none", width=0.0) -> str:
    return (f'<circle cx="{num(x)}" cy="{num(y)}" r="{num(r)}" fill="{fill}" stroke="{stroke}" '
            f'stroke-width="{num(width)}"/>')


def edge(across: float, along: float, corner: float) -> list[tuple[float, float, float]]:
    """The outline of a rounded rectangle on the floor, as (angle, x, y)."""
    a, b, points = across - corner, along - corner, []
    for cx, cy, first in ((a, -b, -90), (a, b, 0), (-a, b, 90), (-a, -b, 180)):
        for k in range(7):
            turn = math.radians(first + 15 * k)
            points.append((first + 15 * k, cx + corner * math.cos(turn), cy + corner * math.sin(turn)))
    return points


def slab(x, y, z, across, along, height, corner, top=WHITE, left=SIDE, right=SIDE_DARK, line="", width=0.8) -> str:
    """A block with rounded corners, lit from above. ``line`` outlines it."""
    ring, parts = edge(across, along, corner), []
    for low, high, colour in ((45, 135, left), (-45, 45, right)):
        side = [(px, py) for turn, px, py in ring if low <= turn <= high]
        parts.append(path([at(x + px, y + py, z + height) for px, py in side]
                          + [at(x + px, y + py, z) for px, py in reversed(side)], colour, line or colour, width))
    return "".join(parts) + path([at(x + px, y + py, z + height) for _, px, py in ring], top, line or top, width)


def disc(x, y, r, fill, stroke="none", width=0.0, z=0.0) -> str:
    """A circle lying on the floor."""
    cx, cy = at(x, y, z)
    return (f'<ellipse cx="{num(cx)}" cy="{num(cy)}" rx="{num(r * UNIT * 1.2247)}" ry="{num(r * UNIT * 0.7071)}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{num(width)}"/>')


def trail(*points, colour=INK, width=5.0, dash="") -> str:
    """A line on the floor."""
    extra = f' stroke-dasharray="{dash}"' if dash else ""
    return path([at(*p) for p in points], "none", colour, width, close=False, extra=extra)


def arrow(start, end, colour=INK, width=5.0, size=0.5) -> str:
    turn = math.atan2(end[1] - start[1], end[0] - start[0])
    barbs = [at(end[0] + size * math.cos(turn + d), end[1] + size * math.sin(turn + d)) for d in (2.6, -2.6)]
    neck = end[0] - size / 2 * math.cos(turn), end[1] - size / 2 * math.sin(turn)
    return trail(start, neck, colour=colour, width=width) + path([at(*end), *barbs], colour, colour, width / 2)


# ---------------------------------------------------------- who and what is there

def person(x, y, size=1.0) -> str:
    body = (f'<path d="M-45 -8C-45 -50 -30 -76 0 -76C30 -76 45 -50 45 -8A45 18 0 0 1 -45 -8Z" fill="{INK}"/>'
            + dot(0, -105, 27, INK)
            + f'<path d="M-33 -14C-33 -44 -24 -62 -9 -68M-15 -108A15 15 0 0 1 -5 -119" fill="none" stroke="{INK_LIT}" '
            'stroke-width="6" stroke-linecap="round"/>')
    return disc(x, y, 0.98 * size, CONTACT) + group(body, *at(x, y), size)


def cube(x, y, z, side) -> str:
    h = side / 2
    top = [at(x + a * h, y + b * h, z + side) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    left = [at(x - h, y + h, z + side), at(x + h, y + h, z + side), at(x + h, y + h, z), at(x - h, y + h, z)]
    right = [at(x + h, y - h, z + side), at(x + h, y + h, z + side), at(x + h, y + h, z), at(x + h, y - h, z)]
    return (path(left, EMBER, EMBER, 5) + path(right, EMBER_DARK, EMBER_DARK, 5) + path(top, EMBER_LIT, EMBER_LIT, 5))


def agent(x, y, side=1.9) -> str:
    return disc(x, y, 0.33 * side + 0.32, CONTACT) + cube(x, y, 0.32, side)


def service(x, y, size=1.0) -> str:
    half, height, parts = 1.06 * size, 0.72 * size, [disc(x, y, 1.25 * size, CONTACT)]
    for level in (0, 1):
        z = level * (height + 0.16 * size)
        lamp, a, b = (at(x + d * size, y + half, z + height / 2) for d in (-0.62, -0.2, 0.5))
        parts += [slab(x, y, z, half, half, height, 0.24 * size, WHITE, CASE, CASE_DARK, INK, 3.6 * max(size, 0.8)),
                  path([lamp, lamp], "none", EMBER, 9 * size, close=False),
                  path([a, b], "none", SLOT, 5 * size, close=False)]
    return "".join(parts)


def page(x, y, size=1.0, rows=()) -> str:
    """A page on the floor. A row is (how far down, start, end, colour, thickness), in shares of the page."""
    across, along = 1.75 * size, 2.25 * size
    body = slab(x, y, 0.04, across, along, 0.1, 0.22, WHITE, SIDE, SIDE_DARK, INK, 3.4)
    for far, a, b, colour, width in rows:
        if b > a:
            line = [at(x + across * (2 * share - 1), y + along * (2 * far - 1), 0.14) for share in (a, b)]
            body += path(line, "none", colour, width, close=False)
    return body


def note(x, y, size=1.0, mark=None) -> str:
    """A small page with a few lines on it, one of them marked."""
    rows = [(0.2 + 0.2 * k, 0.16, 0.66 if k % 2 else 0.84, EMBER if k == mark else LINE, 11 * size) for k in range(4)]
    return page(x, y, 0.68 * size, rows)


def ground() -> str:
    """A workspace's floor."""
    ring = [(x, y) for _, x, y in edge(5.0, 5.0, 1.15)]
    shade = path([(1.03 * px, 1.03 * py + 40) for px, py in (at(x, y) for x, y in ring)], SHADOW)
    return shade + slab(0, 0, -0.5, 5.0, 5.0, 0.5, 1.15) + path([at(0.93 * x, 0.93 * y) for x, y in ring], "none", RIM, 3)


# ---------------------------------------------------------- the kinds of workspace

#: Where the studio's workers stand, and where its page lies.
STAND = {"person": (-2.95, 2.95), "agent": (2.95, -2.95), "service": (-3.0, -3.0)}
PAGE = (0.55, 0.55)


def seat(angle: float, r: float) -> tuple[float, float]:
    return r * math.cos(math.radians(angle)), r * math.sin(math.radians(angle))


def draft(written=(1, 1, 1, 1, 1), handed_in=True, struck=1.0, moved=1.0, added=1.0) -> list:
    """The lines of the studio's page. The middle one is struck out and a new one put in below it."""
    rows = []
    for k, end in enumerate((0.8, 0.66, 0.84, 0.6, 0.76)):
        far = 0.17 + 0.165 * k + {3: 0.075, 4: 0.045}.get(k, 0) * moved
        rows.append((far, 0.13, 0.13 + (end - 0.13) * written[k], LINE if handed_in else EMBER, 13))
    return rows + [(0.5, 0.09, 0.09 + 0.79 * struck, EMBER, 5.5), (0.62, 0.13, 0.13 + 0.62 * added, INK, 13)]


def studio(paper: str | None = None) -> str:
    paper = page(*PAGE, rows=draft()) if paper is None else paper
    return service(*STAND["service"]) + agent(*STAND["agent"]) + paper + person(*STAND["person"])


def control_room() -> str:
    belt = slab(-0.2, 0.7, 0, 4.0, 0.75, 0.3, 0.3, CASE)
    packs = "".join(slab(x, 0.7, 0.3, 0.52, 0.52, 0.75, 0.1, WHITE, CASE, CASE_DARK, INK, 3.2)
                    for x in (-3.2, -1.3, 0.6, 2.5))
    x, y = at(-0.7, 3.0, 1.3)
    bars = path([(x - 11, y - 14), (x - 11, y + 14)], "none", WHITE, 10) + path([(x + 11, y - 14), (x + 11, y + 14)], "none", WHITE, 10)
    pause = disc(-0.7, 3.0, 0.55, CONTACT) + path([at(-0.7, 3.0), (x, y)], "none", INK, 7) + dot(x, y, 36, EMBER) + bars
    return service(-2.7, -2.7, 0.95) + agent(2.4, -2.6) + belt + packs + person(-3.2, 3.4, 0.95) + pause


def council() -> str:
    x, y = at(0, 0, 0.75)
    table = (disc(0, 0, 1.95, CONTACT) + disc(0, 0, 1.75, SIDE_DARK, z=0.5)
             + path([(x - 98.6, y), (x - 98.6, y + 11.5), (x + 98.6, y + 11.5), (x + 98.6, y)], SIDE_DARK)
             + disc(0, 0, 1.75, WHITE, INK, 3.6, z=0.75)
             + path([at(a, b, 0.78) for a, b in ((-0.62, -0.62), (0.62, -0.62), (0.62, 0.62), (-0.62, 0.62))], EMBER, EMBER, 4))
    behind, front = ("".join(person(*seat(a, 3.45), 0.88) for a in angles) for angles in ((225, 172, 278), (90, 0)))
    return behind + table + front


def exchange() -> str:
    return (note(-3.0, -3.0, 0.85) + arrow((-1.6, -3.0), (1.6, -3.0)) + arrow((-3.0, -1.4), (-3.0, 1.6))
            + trail((-1.9, -1.9), (0.1, 0.1), colour=LINE, width=6) + person(3.1, -3.1, 0.95) + person(-3.1, 3.1, 0.95)
            + agent(1.3, 1.3, 1.75) + arrow((3.3, -1.5), (3.3, 0.7), EMBER, 7, 0.6))


def arena() -> str:
    stands = "".join(slab(x, -0.6, 0, 0.98, 0.98, h, 0.2, WHITE, SIDE, SIDE_DARK, INK, 3.4) + cube(x, -0.6, h + 0.16, 1.4)
                     for x, h in ((-2.7, 1.0), (0.0, 2.3), (2.7, 0.5)))
    return stands + person(-2.9, 3.1, 0.95) + note(-0.1, 2.7, 0.85)


def commons() -> str:
    ways = "".join(trail((0, 0), seat(a, 3.3), colour=LINE, width=6) for a in (225, 278, 0, 90, 172))
    return (ways + person(*seat(225, 3.6), 0.88) + person(*seat(172, 3.5), 0.88) + service(*seat(278, 3.4), 0.76)
            + note(0, 0, 1.15, 1) + service(*seat(90, 3.4), 0.76) + person(*seat(0, 3.5), 0.88))


def guild() -> str:
    steps = "".join(slab(1.0, y, 0, 1.5, 1.0, h, 0.12, WHITE, SIDE, SIDE_DARK, INK, 3.4) + cube(1.0, y, h + 0.16, side)
                    for y, h, side in ((-3.0, 2.4, 1.6), (-1.0, 1.6, 1.4), (1.0, 0.8, 1.2)))
    return steps + person(-2.2, 3.0)


def rehearsal_hall() -> str:
    past = trail((-4.1, -2.4), (4.1, -2.4), width=6) + "".join(disc(x, -2.4, 0.32, INK) for x in (-3.0, -1.0, 1.0, 3.0))
    trial = (trail((-3.0, -1.7), (-3.0, 1.2), (-1.5, 1.2), colour=EMBER, width=7, dash="1 15")
             + trail((1.2, 1.2), (2.5, 1.2), colour=EMBER, width=7, dash="1 15"))
    return past + trial + disc(3.1, 1.2, 0.36, WHITE, EMBER, 6) + agent(-0.2, 1.2, 1.75)


#: Each kind: its drawing, and how wide its name is.
KINDS = {"Studio": (studio, 128), "Council": (council, 142), "Control room": (control_room, 210),
         "Exchange": (exchange, 158), "Arena": (arena, 118), "Guild": (guild, 108),
         "Rehearsal hall": (rehearsal_hall, 222), "Commons": (commons, 158)}
#: Where they stand when they are named, with the studio in the middle.
NAMED = dict(zip(((0, 0), (-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1)), KINDS))

#: The camera: where the middle of the studio falls on the page, and the size it is drawn at.
FAR, MIDDLE, NEAR = (850.0, 424.0, 0.2), (752.0, 414.0, 0.45), (872.0, 372.0, 1.0)


def place(i: int, j: int) -> tuple[float, float]:
    """Where a workspace stands, in columns and rows from the studio."""
    return at(13.4 * i, 13.4 * j)


def world() -> dict[tuple[int, int], str]:
    """Every workspace in view from far away, from the back to the front. The words have the top left corner."""
    in_view = []
    for i in range(-12, 13):
        for j in range(-12, 13):
            x, y = (c + FAR[2] * d for c, d in zip(FAR, place(i, j)))
            if -90 < x < W + 90 and -60 < y < H + 90 and not (x < 655 and y < 392):
                in_view.append((i, j))
    pick, kinds = random.Random(5), dict(NAMED)
    for i, j in in_view:  # no two neighbours are alike
        beside = {kinds.get((i + a, j + b)) for a in (-1, 0, 1) for b in (-1, 0, 1)}
        kinds.setdefault((i, j), pick.choice([k for k in KINDS if k not in beside] or list(KINDS)))
    return {spot: kinds[spot] for spot in sorted(in_view, key=lambda p: (p[0] + p[1], p[0]))}


WORLD = world()
#: The workspaces that light up as the animation opens, in turn.
LIT = ((2, 1), (-1, 2), (1, -3), (3, 3), (-3, -5), (0, 4), (4, 1), (2, -1), (0, -4), (3, 6))


# ------------------------------------------------------------------ the timetable

END = 32.0
CAPTIONS = [
    (-1.0, 2.9, "Hundreds of|people, agents|and services|work together."),
    (3.45, 6.0, "CHAP gives|each job a shared|workspace."),
    (6.05, 8.2, "A service|opens the job."),
    (8.25, 10.2, "An agent asks|a question."),
    (10.25, 12.2, "A person|answers."),
    (12.25, 14.5, "The agent hands|in a draft."),
    (14.55, 17.4, "A person corrects|it and says why."),
    (17.45, 19.95, "Every step lands|in one record that|can be checked."),
    (20.1, 23.7, "The record shows|what each agent|does well."),
    (23.8, 26.8, "Each task runs|in the mode|that suits it."),
    (27.0, 31.2, "The same calls|run many kinds|of workspace."),
    (31.62, 99.0, "Hundreds of|people, agents|and services|work together."),
]
#: The name CHAP gives each worker, and how far above it the name is written.
NAMES = (("human:alice", "person", 152), ("agent:drafter", "agent", 166), ("service:orders", "service", 142))
#: Who takes each step of the job, the call that records it, and when the call joins the record.
STEPS = [("service", "task.create", 6.75), ("agent", "whisper.ask", 9.0), ("person", "whisper.answer", 11.0),
         ("agent", "task.complete", 13.55), ("person", "decide.override", 15.9)]
#: The calls of the jobs that follow.
LATER = [("service", "task.create"), ("agent", "task.complete"), ("person", "decide.approve"), ("service", "task.create"),
         ("agent", "whisper.ask"), ("person", "whisper.answer"), ("agent", "task.complete"), ("person", "decide.override"),
         ("agent", "handoff.propose"), ("person", "handoff.accept"), ("service", "task.create"), ("agent", "task.update"),
         ("agent", "task.complete"), ("person", "decide.reject")]
#: When each worker takes a turn, which a ring on the floor shows.
TURNS = (("service", 6.1, 8.1), ("agent", 8.3, 10.1), ("person", 10.3, 12.1), ("agent", 12.3, 14.4), ("person", 14.6, 17.3))
#: When the camera moves in to the studio, and out over every workspace.
IN, OUT = (2.95, 3.6), (31.15, 31.75)
#: When the job gives way to the longer record, the plot to the kinds of workspace.
STREAM, CLEAR = (19.65, 21.0), (26.6, 26.88)
#: When most of the page changes at once, so the frames are drawn in fewer colours.
BUSY = (IN, (19.6, 21.0), OUT)

#: Kinds of task, how well one agent does each and how well people do. Illustrative.
TASKS = [("classify", 0.93, 0.70), ("edge cases", 0.34, 0.74), ("translate", 0.97, 0.69), ("citations", 0.55, 0.72),
         ("summarise", 0.90, 0.68), ("fraud", 0.27, 0.73), ("tagging", 0.95, 0.70), ("judgement", 0.40, 0.76)]
MODES = (("production", GREEN, 0.8, "The output goes out."), ("trial", AMBER, 0.38, "A person reviews it."),
         ("shadow", GREY, 0.0, "The output is kept back."))


# ---------------------------------------------------------------- the job, close up

def job(t: float) -> str:
    """The studio, with the job as far as it has got."""
    rings = ""
    for who, start, end in TURNS:
        size = min(go(t, start, start + 0.35, ease=spring), go(t, end - 0.25, end, 1, 0))
        if size > 0:
            reach = {"person": 1.42, "agent": 1.66, "service": 1.8}[who]
            rings += disc(*STAND[who], reach * size, EMBER_PALE, EMBER, 5)
    paper, came = "", go(t, 6.3, 7.05, ease=smooth)
    if t < IN[1]:  # the last job's page clears as the camera arrives
        paper = group(page(*PAGE, rows=draft()), opacity=go(t, IN[0], IN[0] + 0.3, 1, 0))
    elif came > 0:  # the service brings the page to the middle
        x, y = (a + (b - a) * came for a, b in zip(STAND["service"], PAGE))
        rows = draft([go(t, 12.45 + 0.2 * k, 12.68 + 0.2 * k) for k in range(5)], t >= 13.6,
                     go(t, 14.75, 15.05, ease=smooth), go(t, 14.95, 15.3), go(t, 15.25, 15.6))
        paper = page(x, y, 0.35 + 0.65 * came, rows)
    return ground() + rings + studio(paper)


def above(who: str) -> tuple[float, float]:
    """Where a worker of the studio stands on the page when the camera is close."""
    x, y = at(*STAND[who])
    return NEAR[0] + x, NEAR[1] + y


def bubble(s: str, x: float, y: float, size: float, width: float, below: bool) -> str:
    """Something said. Its tail ends at (x, y), and hangs below it or points to the right."""
    h = 78
    foot = f"H98L64 {h + 24}L60 {h}" if below else ""
    side = "" if below else f"V{h / 2 - 13}L{width + 24} {h / 2 + 8}L{width} {h / 2 + 13}"
    shape = (f'<path d="M22 0H{width - 22}A22 22 0 0 1 {width} 22{side}V{h - 22}A22 22 0 0 1 {width - 22} {h}{foot}H22'
             f'A22 22 0 0 1 0 {h - 22}V22A22 22 0 0 1 22 0Z" fill="{WHITE}" stroke="{INK}" stroke-width="3.4" stroke-linejoin="round"/>')
    tip = (64, h + 24) if below else (width + 24, h / 2 + 8)
    return group(group(shape + words(width / 2, 50, s, 34, anchor="middle"), -tip[0], -tip[1]), x, y, size)


def talk(t: float) -> str:
    """The names of the workers, and what they say."""
    parts = []
    for k, (name, who, up) in enumerate(NAMES):
        x, y = above(who)
        a = shown(t, 3.95 + 0.16 * k, 6.05)
        parts.append(group(words(0, 0, name, 30, 500, BODY, "middle", -0.01), x, y - up + 8 * (1 - a), 1, a))
    for s, who, start, end, width in (("Which date applies?", "agent", 8.4, 12.2, 364), ("The delivery date.", "person", 10.4, 12.2, 338),
                                      ("It was too formal.", "person", 15.35, 17.4, 336)):
        x, y = above(who)
        size = min(go(t, start, start + 0.35, ease=spring), go(t, end - 0.2, end, 1, 0))
        parts.append(bubble(s, x - 10, y - 160, size, width, True) if who == "agent" else bubble(s, x - 38, y - 100, size, width, False))
    return "".join(parts)


# ------------------------------------------------------------------------ the record

CARD, PITCH, ROW = (306.0, 84.0), 324.7, 730.0


def card(who: str, call: str) -> str:
    """An entry on the record, drawn about its middle."""
    w, h = CARD
    worker = {"person": group(person(0, 0), 0, 24, 0.42), "agent": group(cube(0, 0, 0, 1.0), 0, 12.5, 0.55),
              "service": group(service(0, 0), 0, 12, 0.31)}[who]
    return panel(-w / 2, -h / 2, w, h, 20) + group(worker, 42 - w / 2, 0) + words(76 - w / 2, 10.5, call, 29.5, spacing=-0.015)


def record(t: float) -> str:
    """The row of entries along the foot of the page."""
    last = STEPS[-1][2]
    along = go(t, last - 0.1, last + 0.5, ease=smooth) + go(t, *STREAM, 0, len(LATER), smooth)
    cards, links = [], []
    for k, (who, call, when) in enumerate(STEPS + [(who, call, STREAM[0]) for who, call in LATER]):
        x, new = 80 + CARD[0] / 2 + (k - along) * PITCH, k >= len(STEPS)
        came = float(t > when) if new else go(t, when, when + 0.62, ease=smooth)
        if came <= 0 or not -CARD[0] < x < W + CARD[0]:
            continue
        # The entry goes from the worker who made it to the end of the record.
        sx, sy = above(who)
        cards.append(group(card(who, call), sx + (x - sx) * came, sy - UNIT + (ROW - sy + UNIT) * came - 40 * math.sin(math.pi * came),
                           0.35 + 0.65 * came, min(1.0, 5 * came)))
        if k:
            tied = 1.0 if new else go(t, when + 0.55, when + 0.8)
            links.append(group(path([(-9.5, 0), (9.5, 0)], "none", INK, 5, close=False), x - PITCH / 2, ROW, 1, tied))
            tick = 0.0 if new else go(t, 17.6 + 0.22 * k, 17.95 + 0.22 * k, ease=spring)
            links.append(group(dot(0, 0, 21, GREEN, PAPER, 5) + path([(-8, 0.5), (-2.5, 6.5), (8.5, -6)], "none", WHITE, 5, close=False),
                               x - PITCH / 2, ROW, tick))
    return group("".join(cards + links), opacity=go(t, 23.6, 23.95, 1, 0))


# ------------------------------------------------------------- what the record shows

def mode_of(level: float) -> str:
    """The colour of the mode a task runs in when an agent does it this well."""
    return next(colour for _, colour, least, _ in MODES if level >= least)


def plot(t: float) -> str:
    """How well one agent and a group of people do each kind of task."""
    grid = go(t, 19.95, 20.4)
    if grid <= 0:
        return ""
    cx, cy, reach = 890.0, 356.0, 222.0

    def spoke(r: float, k: int) -> tuple[float, float]:
        turn = 2 * math.pi * k / len(TASKS) - math.pi / 2
        return cx + r * math.cos(turn), cy + r * math.sin(turn)

    parts = [dot(cx, cy, reach * share * (0.9 + 0.1 * grid), WHITE if share == 1 else "none", RULE, 2.4) for share in (1, 0.75, 0.5, 0.25)]
    parts += [path([(cx, cy), spoke(reach * grid, k)], "none", RULE, 2.4, close=False) for k in range(len(TASKS))]
    people, one, judged = go(t, 20.5, 21.1), go(t, 21.1, 21.8, ease=spring), go(t, 23.95, 24.4)
    if people > 0:
        parts.append(path([spoke(reach * level * people, k) for k, (_, _, level) in enumerate(TASKS)], CROWD, CROWD, 5,
                          extra=' fill-opacity="0.10"'))
    if one > 0:
        tips = [spoke(reach * level * one, k) for k, (_, level, _) in enumerate(TASKS)]
        parts.append(path(tips, EMBER, EMBER, 7, extra=' fill-opacity="0.14"'))
        for (x, y), (_, level, _) in zip(tips, TASKS):
            parts.append(dot(x, y, 11 + 8 * math.sin(math.pi * judged) + 3 * judged, mode_of(level) if judged >= 0.5 else EMBER, WHITE, 4))
    for k, (task, level, _) in enumerate(TASKS):
        x, y = spoke(reach + 26, k)
        side = "middle" if abs(x - cx) < 5 else "start" if x > cx else "end"
        weight, colour = (600, mode_of(level)) if judged >= 0.5 else (500, BODY)
        parts.append(words(x, y + {0: -4, 4: 26}.get(k, 10), task, 31, weight, colour, side))
    for k, (who, colour, start) in enumerate((("people", CROWD, 20.7), ("one agent", EMBER, 21.4))):
        parts.append(group(path([(0, 0), (52, 0)], "none", colour, 8, close=False) + words(72, 11, who, 32, 500, BODY), 84, 350 + 58 * k, 1,
                           min(go(t, start, start + 0.4), go(t, 23.5, 23.8, 1, 0))))
    for k, (mode, colour, _, does) in enumerate(MODES):
        came = go(t, 24.0 + 0.16 * k, 24.4 + 0.16 * k)
        parts.append(group(panel(0, 0, 408, 112, 22) + dot(42, 40, 14, colour) + words(72, 51, mode, 34, 600, colour)
                           + words(72, 88, does, 27.5, 400, BODY, spacing=-0.01), 80 + 436 * k, 664 + 22 * (1 - came), 1, came))
    return group("".join(parts), opacity=go(t, *CLEAR, 1, 0))


# -------------------------------------------------------------------- every workspace

def camera(t: float) -> tuple[float, float, float]:
    a, b, (start, end) = (FAR, NEAR, IN) if t < STREAM[1] else (MIDDLE, FAR, OUT)
    size = a[2] * (b[2] / a[2]) ** go(t, start, end, ease=glide)  # at an even pace
    share = (size - a[2]) / (b[2] - a[2])
    return a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share, size


def workspaces(t: float) -> str:
    """The workspaces in view: all of them, the studio with its job, or the eight that are named."""
    early = t < STREAM[1]
    x0, y0, size = camera(t)
    others = go(t, IN[0], IN[0] + 0.32, 1, 0, glide) if early else go(t, OUT[0] + 0.1, OUT[0] + 0.45, 0, 1, glide)
    behind, middle, front = [], [], []
    for spot, kind in WORLD.items():
        x, y = place(*spot)
        if early and spot == (0, 0) and t > IN[0]:
            middle.append(job(t))
        elif not early and spot in NAMED:  # the named ones come up one after another
            start = 26.95 + 0.17 * list(NAMED).index(spot)
            came = go(t, start, start + 0.35, ease=spring)
            middle.append(group(f'<use href="#ground"/><use href="#{kind[:3]}"/>', x, y + 90 * (1 - came), 0.88 + 0.12 * came, min(1.0, 2 * came)))
        elif others > 0 and abs(x0 + size * x - W / 2) < W / 2 + 420 * size and -240 * size < y0 + size * y < H + 400 * size:
            start = 0.15 + 0.17 * LIT.index(spot) if spot in LIT else 99
            light = min(go(t, start, start + 0.2), go(t, start + 0.45, start + 0.8, 1, 0))
            (front if middle else behind).append(group(f'<use href="#ground"/>{group(GLOW, opacity=light)}<use href="#{kind[:3]}"/>', x, y))
    body = group("".join(behind), opacity=others) + "".join(middle) + group("".join(front), opacity=others)
    return group(body, x0, y0, size, go(t, 19.6, 19.88, 1, 0) if early else 1.0)


def labels(t: float) -> str:
    """The names of the kinds of workspace."""
    parts = []
    for k, (spot, kind) in enumerate(NAMED.items()):
        size = min(go(t, 27.2 + 0.17 * k, 27.5 + 0.17 * k, ease=spring), go(t, OUT[0] - 0.2, OUT[0], 1, 0))
        x, y = (c + MIDDLE[2] * d for c, d in zip(MIDDLE, place(*spot)))
        w = KINDS[kind][1]
        parts.append(group(panel(-w / 2, -24.5, w, 49, 24.5, INK, "none", 0) + words(0, 10.5, kind, 30, 500, WHITE, "middle", -0.01), x, y + 80, size))
    return "".join(parts)


def caption(t: float) -> str:
    parts = []
    for start, end, s in CAPTIONS:
        lines = "".join(words(0, 62 * k, line, 55, spacing=-0.032) for k, line in enumerate(s.split("|")))
        parts.append(group(lines, 80, 138 - 16 * go(t, start, start + 0.4), 1, shown(t, start, end, 0.32)))
    return "".join(parts)


GLOW = path([at(0.955 * x, 0.955 * y) for _, x, y in edge(5.0, 5.0, 1.15)], "none", EMBER, 16)
DEFS = (f'<defs><g id="ground">{ground()}</g>' + "".join(f'<g id="{kind[:3]}">{draw()}</g>' for kind, (draw, _) in KINDS.items()) + "</defs>")


def picture(t: float) -> str:
    """The page at ``t`` seconds, as SVG."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{DEFS}'
            f'<rect width="{W}" height="{H}" fill="{PAPER}"/>{workspaces(t)}{plot(t)}{record(t)}{talk(t)}{labels(t)}{caption(t)}</svg>')


# --------------------------------------------------------------------------- the GIF

def frames(draw, end: float, busy) -> list[list[float]]:
    """When each frame starts and how long it stays. While nothing moves, one frame is enough."""
    kept, last, t = [], None, 0.0
    while t < end - 0.001:
        svg, step = draw(t), 0.05 if busy(t) or busy(t + 0.04) else 1 / FPS
        if svg == last:
            kept[-1][1] += step
        else:
            kept.append([t, step])
            last = svg
        t = round(t + step, 3)
    return kept


def render(svg: str):
    """A page, as rows of red, green and blue."""
    import numpy as np
    import vl_convert as vlc
    from PIL import Image
    png = vlc.svg_to_png(svg, scale=WIDTH / W)
    return np.asarray(Image.open(io.BytesIO(png)).convert("RGB")).astype("int32")


def choose_palette(pages: list[str]):
    """The colours the animation is drawn in, then the blends its soft edges need most."""
    import numpy as np
    from PIL import Image
    known = np.array([[int(c[k:k + 2], 16) for k in (1, 3, 5)] for c in COLOURS])
    seen, counts = np.unique(np.concatenate([render(svg).reshape(-1, 3) for svg in pages]), axis=0, return_counts=True)
    new = np.array([((known - c) ** 2).sum(1).min() for c in seen]) > 90
    strip = np.repeat(seen[new], np.maximum(1, np.minimum(counts[new], 4000) // 8), axis=0).astype("uint8")
    room = 255 - len(known)
    blends = Image.fromarray(strip.reshape(1, -1, 3)).quantize(room, Image.Quantize.MEDIANCUT).getpalette()
    return np.concatenate([known, np.array(blends).reshape(-1, 3)[:room]]).astype("int32")


def in_palette(pixels, palette, cache: dict):
    """Each pixel as the number of the nearest colour in the palette."""
    import numpy as np
    codes, where = np.unique(pixels[..., 0] << 16 | pixels[..., 1] << 8 | pixels[..., 2], return_inverse=True)
    for code in codes.tolist():
        if code not in cache:
            colour = np.array([code >> 16, code >> 8 & 255, code & 255])
            cache[code] = int(((palette - colour) ** 2 * (3, 4, 2)).sum(1).argmin())
    return np.array([cache[c] for c in codes.tolist()], dtype="uint8")[where].reshape(pixels.shape[:2])


def lighten(frame, palette, blends: int = 72):
    """A frame that stays for a twentieth of a second, in fewer colours. Flat areas keep theirs, and the soft
    edges between them are evened out along each row, which halves the frame's size."""
    import numpy as np
    gap = np.sqrt(((palette[:, None] - palette[None]) ** 2).sum(2))
    fewer = np.where(np.arange(len(palette)) < blends, np.arange(len(palette)), gap[:, :blends].argmin(1)).astype("uint8")
    row = np.pad(fewer[frame], ((0, 0), (2, 2)), mode="edge")
    here, left, right = row[:, 2:-2], row[:, 1:-3] == row[:, 2:-2], row[:, 3:-1] == row[:, 2:-2]
    flat = (left & right) | (left & (row[:, :-4] == here)) | (right & (row[:, 4:] == here))
    even = here.copy()
    for x in range(1, frame.shape[1]):
        same = ~flat[:, x] & (gap[even[:, x], even[:, x - 1]] < 60)
        even[same, x] = even[same, x - 1]
    return even


def packed(frame, table: bytes) -> bytes:
    """The pixels of a frame as a GIF holds them, compressed by Pillow."""
    from PIL import Image
    im, buffer = Image.fromarray(frame), io.BytesIO()
    im.putpalette(table)
    im.save(buffer, "GIF", optimize=False, interlace=False)
    raw = buffer.getvalue()
    start = 13 + 3 * (2 << (raw[10] & 7))
    while raw[start] == 0x21:  # step over the extensions
        start += 2
        while raw[start]:
            start += raw[start] + 1
        start += 1
    return raw[start + 10:-1]


def write_gif(to: Path, pictures: list, stays: list[float], palette) -> None:
    """A GIF that runs round. Each frame holds the pixels that changed and lets the others show through."""
    import numpy as np
    clear, table = len(palette), palette.astype("uint8").tobytes().ljust(768, b"\0")
    high, wide = pictures[0].shape
    data = [b"GIF89a", struct.pack("<HHBBB", wide, high, 0xF7, 0, 0), table, b"!\xff\x0bNETSCAPE2.0\x03\x01\0\0\0"]
    before, clock, spent = None, 0.0, 0
    for now, stay in zip(pictures, stays):
        clock += stay
        delay = round(100 * clock) - spent
        spent += delay
        x = y = 0
        body = now
        if before is not None:
            changed = now != before
            rows, columns = np.flatnonzero(changed.any(1)), np.flatnonzero(changed.any(0))
            if len(rows):
                y, x = rows[0], columns[0]
                body = np.where(changed, now, clear)[y:rows[-1] + 1, x:columns[-1] + 1].astype("uint8")
            else:
                body = np.full((1, 1), clear, dtype="uint8")
        data += [b"!\xf9\x04", struct.pack("<BHB", 4 if before is None else 5, delay, clear), b"\0,",
                 struct.pack("<HHHHB", x, y, body.shape[1], body.shape[0], 0), packed(body, table)]
        before = now
    to.write_bytes(b"".join(data) + b";")


def build(to: Path, draw, end: float, moments, spells=()) -> None:
    """Draw an animation. ``draw`` gives the page at a time, as SVG. The colours are chosen from the pages at
    ``moments``, and most of the page changes at once during the ``spells``."""
    def busy(t: float) -> bool:
        return any(start < t < stop for start, stop in spells)

    plan, cache, pictures = frames(draw, end, busy), {}, []
    palette = choose_palette([draw(t) for t in moments])
    for t, _ in plan:
        frame = in_palette(render(draw(t)), palette, cache)
        pictures.append(lighten(frame, palette) if busy(t) else frame)
    write_gif(to, pictures, [stay for _, stay in plan], palette)


def main(draw, end: float, moments, spells=(), name: str = "chap-story.gif", about: str = "", argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=about)
    parser.add_argument("--fonts", help="a folder with the static TTF files of Zalando Sans")
    parser.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "img" / name), help="where to write it")
    parser.add_argument("--still", nargs=2, metavar=("SECONDS", "FILE"), help="write one moment as a PNG")
    args = parser.parse_args(argv)
    import vl_convert as vlc
    if args.fonts:
        vlc.register_font_directory(args.fonts)
    if args.still:
        Path(args.still[1]).write_bytes(vlc.svg_to_png(draw(float(args.still[0])), scale=2))
        return 0
    made = Path(args.out)
    build(made, draw, end, moments, spells)
    print(f"wrote {made} ({made.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(picture, END, (0.0, 5.5, 11.9, 13.2, 16.9, 18.9, 22.9, 26.0, 30.0), BUSY,
                          about="Draws the animation that opens the CHAP README."))
