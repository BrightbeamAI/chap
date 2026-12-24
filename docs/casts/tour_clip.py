"""
Draws the clip in docs/tour.md, docs/img/hero.gif.

    pip install vl-convert-python pillow numpy
    python docs/casts/tour_clip.py --fonts DIR            # writes docs/img/hero.gif
    python docs/casts/tour_clip.py --still 9.8 still.png  # writes one moment as a picture

The clip follows the page it stands on. A person and an agent share a workspace,
the agent reviews a pull request and flags a warning, and the person overrides
it and says why. The tags on two months of overrides then show what the next
prompt should fix. chap_story.py holds the figures, the type and the GIF writer.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chap_story import (  # noqa: E402
    AMBER,
    BODY,
    CARD,
    CROWD,
    EMBER,
    EMBER_PALE,
    GREEN,
    GREY,
    H,
    INK,
    LINE,
    NEAR,
    PAPER,
    PITCH,
    ROW,
    RULE,
    STAND,
    W,
    WHITE,
    agent,
    at,
    bubble,
    card,
    disc,
    dot,
    go,
    ground,
    group,
    main,
    page,
    panel,
    path,
    person,
    shown,
    smooth,
    spring,
    words,
)

END = 23.2
CAPTIONS = [
    (-1.0, 2.9, "You and|an agent share|a workspace."),
    (3.0, 5.7, "The agent reviews|a pull request."),
    (5.8, 8.5, "It flags a warning|and asks you."),
    (8.6, 12.4, "You disagree|and say why."),
    (12.5, 14.9, "Every step joins|the record."),
    (15.15, 18.7, "Two months later|the tags show|a pattern."),
    (18.8, 22.3, "The next prompt|names what|to fix."),
    (22.7, 99.0, "You and|an agent share|a workspace."),
]
#: Who takes each step, the call that records it, and when the call joins the record.
STEPS = [
    ("agent", "task.create", 3.3),
    ("agent", "task.complete", 5.0),
    ("agent", "review.request", 7.2),
    ("person", "decide.override", 11.2),
]
#: The calls of the reviews that follow.
LATER = STEPS[:3] + [("person", "decide.approve", 0)] + STEPS + STEPS[:3] + [("person", "decide.reject", 0)] + STEPS[:3]
TURNS = (("agent", 3.1, 7.9), ("person", 8.7, 12.3))
#: When the workspace gives way to the longer record, and when it comes back.
STREAM, BACK = (14.9, 16.2), (22.3, 22.8)
#: The tags on two months of overrides, and how many of the 47 carry each. Illustrative.
TAGS = (("false-positive", 31), ("framework-pattern-misread", 22), ("cosmetic-pref", 8))
#: The agent's review lies here.
PAGE = (0.5, 0.5)


def above(who: str) -> tuple[float, float]:
    x, y = at(*STAND[who])
    return NEAR[0] + x, NEAR[1] + y


def workspace(t: float) -> str:
    """The workspace, with the review as far as it has got."""
    rings = ""
    for who, start, end in TURNS:
        size = min(go(t, start, start + 0.35, ease=spring), go(t, end - 0.25, end, 1, 0))
        if size > 0:
            rings += disc(*STAND[who], {"person": 1.42, "agent": 1.66}[who] * size, EMBER_PALE, EMBER, 5)
    came, paper = go(t, 3.4, 4.1, ease=smooth), ""
    if 0 < came and t < BACK[0]:
        x, y = (a + (b - a) * came for a, b in zip(STAND["agent"], PAGE))
        rows = [
            (
                0.17 + 0.165 * k,
                0.13,
                0.13 + (end - 0.13) * go(t, 4.0 + 0.16 * k, 4.2 + 0.16 * k),
                (AMBER if t < 10.3 else GREY) if k == 2 and t > 5.9 else LINE if t > 5.0 else EMBER,
                13,
            )
            for k, end in enumerate((0.8, 0.66, 0.84, 0.6, 0.76))
        ]
        paper = page(x, y, 0.35 + 0.65 * came, rows)
    seen = go(t, 14.9, 15.2, 1, 0) if t < BACK[0] else go(t, *BACK)
    body = ground() + rings + agent(*STAND["agent"]) + paper + person(*STAND["person"])
    return group(body, *NEAR, seen)


def flag(t: float) -> str:
    """What the agent says about the line it flagged. The person changes how much it matters."""
    size = min(go(t, 6.0, 6.4, ease=spring), go(t, 12.4, 12.65, 1, 0))
    if size <= 0:
        return ""
    turned = go(t, 10.0, 10.5, ease=smooth)
    level, colour, wide = ("warning", AMBER, 170) if turned < 0.5 else ("info", GREY, 104)
    squash = abs(1 - 2 * turned)
    label = f'<g transform="translate({24 + wide / 2} 45) scale(1 {squash:.3f})">{panel(-wide / 2, -25, wide, 50, 25, colour, "none", 0)}{words(0, 10.5, level, 30, 600, WHITE, "middle", -0.01)}</g>'
    w = 520 - (170 - wide) * turned
    x, y = NEAR[0] + at(*PAGE)[0], 82
    stem = path([(0, 90), (0, 300)], "none", INK, 4, close=False) + dot(0, 304, 9, INK)
    return group(
        stem
        + group(
            panel(0, 0, w, 90, 24, WHITE, INK, 3.4) + label + words(wide + 44, 56, "Unused parameter.", 32), -w / 2, 0
        ),
        x,
        y,
        0.6 + 0.4 * size,
        min(1, 2 * size),
    )


def talk(t: float) -> str:
    """The names of the two, and what the person says."""
    parts = []
    for k, (name, who, up) in enumerate((("human:me@local", "person", 152), ("agent:cursor#v1", "agent", 166))):
        x, y = above(who)
        a = max(shown(t, -1, 3.0), shown(t, 22.75, 99))
        parts.append(group(words(0, 0, name, 30, 500, BODY, "middle", -0.01), x, y - up, 1, a))
    x, y = above("person")
    size = min(go(t, 9.2, 9.55, ease=spring), go(t, 12.2, 12.4, 1, 0))
    parts.append(bubble("A framework convention.", x - 38, y - 100, size, 424, False))
    return "".join(parts)


def record(t: float) -> str:
    """The row of entries along the foot of the page."""
    along, cards, links = go(t, *STREAM, 0, len(LATER), smooth), [], []
    for k, (who, call, when) in enumerate(STEPS + LATER):
        x, new = 80 + CARD[0] / 2 + (k - along) * PITCH, k >= len(STEPS)
        came = float(t > STREAM[0]) if new else go(t, when, when + 0.62, ease=smooth)
        if came <= 0 or not -CARD[0] < x < W + CARD[0]:
            continue
        sx, sy = above(who)
        cards.append(
            group(
                card(who, call),
                sx + (x - sx) * came,
                sy - 46 + (ROW - sy + 46) * came - 40 * math.sin(math.pi * came),
                0.35 + 0.65 * came,
                min(1.0, 5 * came),
            )
        )
        if k:
            tied = 1.0 if new else go(t, when + 0.55, when + 0.8)
            links.append(group(path([(-9.5, 0), (9.5, 0)], "none", INK, 5, close=False), x - PITCH / 2, ROW, 1, tied))
            ticked = 0.0 if new else go(t, 12.8 + 0.25 * k, 13.15 + 0.25 * k, ease=spring)
            links.append(
                group(
                    dot(0, 0, 21, GREEN, PAPER, 5)
                    + path([(-8, 0.5), (-2.5, 6.5), (8.5, -6)], "none", WHITE, 5, close=False),
                    x - PITCH / 2,
                    ROW,
                    ticked,
                )
            )
    return group("".join(cards + links), opacity=go(t, 16.2, 16.6, 1, 0))


def tags(t: float) -> str:
    """How often each tag comes up."""
    seen = min(go(t, 15.6, 16.0), go(t, 22.0, 22.3, 1, 0))
    if seen <= 0:
        return ""
    left, parts = 610.0, []
    fix = go(t, 19.0, 19.4)
    for k, (tag, count) in enumerate(TAGS):
        y = 190 + 178 * k
        grown = go(t, 16.3 + 0.25 * k, 17.3 + 0.25 * k, ease=smooth)
        marked = k == 1 and fix > 0.5
        parts.append(words(left, y, tag, 38, 600 if marked else 500, EMBER if marked else INK))
        parts.append(panel(left, y + 26, 670, 62, 31, WHITE, RULE, 3))
        if grown > 0:
            long = 62 + (670 * count / 47 - 62) * grown
            parts.append(panel(left, y + 26, long, 62, 31, EMBER if marked else CROWD, "none", 0))
        parts.append(
            group(words(0, 0, str(round(count * grown)), 46, 600, EMBER if marked else INK, "end"), 1360, y + 73)
        )
    return group("".join(parts) + words(left, 104, "Tags on 47 overrides", 34, 400, BODY), opacity=seen)


def caption(t: float) -> str:
    parts = []
    for start, end, s in CAPTIONS:
        lines = "".join(words(0, 62 * k, line, 55, spacing=-0.032) for k, line in enumerate(s.split("|")))
        parts.append(group(lines, 80, 138 - 16 * go(t, start, start + 0.4), 1, shown(t, start, end, 0.32)))
    return "".join(parts)


def picture(t: float) -> str:
    """The page at ``t`` seconds, as SVG."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><rect width="{W}" height="{H}" fill="{PAPER}"/>'
        f"{workspace(t)}{record(t)}{flag(t)}{talk(t)}{tags(t)}{caption(t)}</svg>"
    )


if __name__ == "__main__":
    raise SystemExit(
        main(
            picture,
            END,
            (0.5, 4.6, 8.0, 9.8, 11.9, 14.2, 15.05, 15.75, 18.2, 21.0, 22.45, 22.6),
            name="hero.gif",
            about="Draws the clip in docs/tour.md.",
        )
    )
