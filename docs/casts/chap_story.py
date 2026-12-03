"""
Draw the animation that opens the CHAP README, docs/img/chap-story.gif, and on
request the four still pictures it is made of.

    pip install vl-convert-python pillow
    python docs/casts/chap_story.py                  # writes docs/img/chap-story.gif
    python docs/casts/chap_story.py --stills         # adds the four stills, for slides
    python docs/casts/chap_story.py --fonts DIR      # sets the type in the TTF fonts in DIR

The animation runs in five scenes: one workspace shared by people, agents and
services; who does the work; agents are jagged; one notation for how work
moves; and what CHAP gives them. The pictures are set in Zalando Sans with
light display weights. Pass a folder of its static TTF instances (300 to 700)
with ``--fonts`` to match them. Without it, any sans font stands in.
"""
from __future__ import annotations

import argparse
import io
import math
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
IMAGES = HERE.parent / "img"

W, H = 1200, 675
#: The animation's own size: wide enough for a README, small enough to load quickly.
GIF_W, GIF_H = 1080, 608
FPS = 10
FONT = "'Zalando Sans', 'DejaVu Sans', Helvetica, Arial, sans-serif"
M = 72
X1 = W - M

INK, BODY, MUTED, FAINT = "#232324", "#3c3c3b", "#6b6b68", "#a3a39e"
PAPER, PANEL, PANEL_2, LINE = "#fbfaf7", "#f4f2ec", "#e8e5df", "#e2e0da"
EMBER, EMBER_INK, AMBER, GREEN, BROWN = "#ea4700", "#b63800", "#ff9900", "#1b834e", "#ab6300"
GREEN_SOFT, AMBER_SOFT, GREY_SOFT = "#e6f2ea", "#fff2dc", "#eeede9"

#: The type scale: light display weights with tight tracking.
DISPLAY = dict(weight=350, spacing=-0.045)
TITLE = dict(size=46, weight=350, spacing=-0.04)
SUBTITLE = dict(size=21, weight=400)
HEAD = dict(weight=450, spacing=-0.02)
LABEL = dict(weight=600)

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

DEFS = ('<filter id="soft" x="-20%" y="-20%" width="140%" height="160%"><feDropShadow dx="0" dy="10" '
        'stdDeviation="14" flood-color="#232324" flood-opacity="0.09"/></filter>'
        '<filter id="lift" x="-20%" y="-20%" width="140%" height="170%"><feDropShadow dx="0" dy="4" '
        'stdDeviation="6" flood-color="#232324" flood-opacity="0.09"/></filter>'
        '<radialGradient id="bg" cx="50%" cy="30%" r="85%"><stop offset="0" stop-color="#fffefb"/>'
        '<stop offset="1" stop-color="#f1eee7"/></radialGradient>')


# ----------------------------------------------------------------- drawing

def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def ease(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def span(p: float, start: float, end: float) -> float:
    """How far, eased, a step running from ``start`` to ``end`` of a scene has got at ``p``."""
    return ease((p - start) / (end - start))


def text(x, y, s, size=18, weight=400, fill=INK, anchor="start", opacity=1.0, spacing=0.0):
    """Text, with ``spacing`` as letter spacing in em."""
    if opacity <= 0:
        return ""
    ls = f' letter-spacing="{spacing * size:.2f}"' if spacing else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" opacity="{opacity:.3f}"{ls}>{esc(s)}</text>')


def width_of(s: str, size: float, weight: int = 400, spacing: float = 0.0) -> float:
    """The width ``s`` takes, by an average glyph width a little above Zalando Sans's own."""
    return len(s) * size * ((0.52 if weight >= 600 else 0.49 if weight >= 450 else 0.47) + spacing)


def lines_of(s: str, size: float, width: float, weight: int = 400, spacing: float = 0.0) -> list[str]:
    out, line = [], ""
    for word in s.split():
        trial = f"{line} {word}".strip()
        if line and width_of(trial, size, weight, spacing) > width:
            out.append(line)
            line = word
        else:
            line = trial
    return out + [line] if line else out


def wrapped(x, y, s, size, weight, fill, width, leading=None, opacity=1.0, anchor="start", spacing=0.0):
    leading = leading or size * 1.32
    return "".join(text(x, y + k * leading, ln, size, weight, fill, anchor, opacity, spacing)
                   for k, ln in enumerate(lines_of(s, size, width, weight, spacing)))


def rect(x, y, w, h, rx=14, fill="#fff", stroke=LINE, sw=1.2, opacity=1.0, shadow=""):
    if opacity <= 0:
        return ""
    f = f' filter="url(#{shadow})"' if shadow else ""
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}" opacity="{opacity:.3f}"{f}/>')


def bar(x, y, w, h, colour, opacity=1.0):
    if opacity <= 0:
        return ""
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{min(w, h) / 2:.1f}" '
            f'fill="{colour}" opacity="{opacity:.3f}"/>')


def dot(x, y, r, fill, opacity=1.0):
    if opacity <= 0:
        return ""
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" opacity="{opacity:.3f}"/>'


def ring(x, y, r, colour, opacity=1.0, width=2.0, dash=""):
    if opacity <= 0:
        return ""
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="none" stroke="{colour}" '
            f'stroke-width="{width}" opacity="{opacity:.3f}"{d}/>')


def person(x, y, r=15, opacity=1.0):
    """A person: an ember disc in a soft ring."""
    if opacity <= 0:
        return ""
    return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r * 1.55:.1f}" fill="{EMBER}" opacity="{0.12 * opacity:.3f}"/>'
            + dot(x, y, r, EMBER, opacity))


def agent(x, y, w=70, opacity=1.0):
    if opacity <= 0:
        return ""
    h = w * 156 / 192
    return (f'<use href="#agent-fig" x="{x - w / 2:.1f}" y="{y - h / 2:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'opacity="{opacity:.3f}"/>')


def service(x, y, s=40, opacity=1.0, sw=2.2):
    if opacity <= 0:
        return ""
    k = s * 0.32
    return (f'<g opacity="{opacity:.3f}">{rect(x - s / 2, y - s / 2, s, s, rx=s / 4, fill="#fff", stroke=INK, sw=sw)}'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{s * 0.17:.1f}" fill="none" stroke="{INK}" stroke-width="{sw}"/>'
            f'<path d="M{x:.1f} {y - k:.1f}V{y - k * 0.6:.1f}M{x:.1f} {y + k * 0.6:.1f}V{y + k:.1f}'
            f'M{x - k:.1f} {y:.1f}H{x - k * 0.6:.1f}M{x + k * 0.6:.1f} {y:.1f}H{x + k:.1f}" '
            f'stroke="{INK}" stroke-width="{sw}" stroke-linecap="round"/></g>')


def control(x1, y1, x2, y2, bend):
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    return mx - (y2 - y1) * bend, my + (x2 - x1) * bend


def curve(x1, y1, x2, y2, progress=1.0, colour=INK, width=2.0, bend=0.15, opacity=1.0, arrow=False):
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
        a1, a2 = angle + math.pi * 0.83, angle - math.pi * 0.83
        out += (f'<path d="M{x2 + 10 * math.cos(a1):.1f} {y2 + 10 * math.sin(a1):.1f}L{x2:.1f} {y2:.1f}'
                f'L{x2 + 10 * math.cos(a2):.1f} {y2 + 10 * math.sin(a2):.1f}" fill="none" stroke="{colour}" '
                f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round" opacity="{opacity:.3f}"/>')
    return out


def verb_card(cx, cy, verb, w=112, h=60, opacity=1.0, accent=False, shadow="lift"):
    """A step in the notation: the verb's family above its name."""
    if opacity <= 0:
        return ""
    family, name = verb.split(".")
    return (rect(cx - w / 2, cy - h / 2, w, h, rx=14, fill="#fff", stroke=EMBER if accent else LINE,
                 sw=1.8 if accent else 1.2, opacity=opacity, shadow=shadow)
            + text(cx, cy - 6, f"{family}.", 14, 400, MUTED, "middle", opacity)
            + text(cx, cy + 16, name, 19, 500, INK, "middle", opacity, -0.01))


def heading(title: str, subtitle: str, opacity: float = 1.0) -> str:
    return (text(M, 112, title, TITLE["size"], TITLE["weight"], INK, opacity=opacity, spacing=TITLE["spacing"])
            + text(M, 154, subtitle, SUBTITLE["size"], SUBTITLE["weight"], MUTED, opacity=opacity))


def frame(body: str, flat: bool = False) -> str:
    """A picture. ``flat`` paints the background in one colour, which a GIF's palette holds without bands."""
    background = PAPER if flat else "url(#bg)"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{W}" '
            f'height="{H}" viewBox="0 0 {W} {H}"><defs>{AGENT}{DEFS}</defs>'
            f'<rect width="{W}" height="{H}" fill="{background}"/>{body}</svg>')


# ------------------------------------------------------------------- the cover

COVER_HEADLINE = "Hundreds of people, agents and services share one workspace."
COVER_LINE = "CHAP gives them one notation for how work moves between them and one record of every step."
COVER_RECORD = ["task.create", "whisper.ask", "review.request", "decide.override", "handoff.propose"]
CARD = (634, 112, 506, 352)


def _crowd() -> list[tuple[float, float, int]]:
    """The faint crowd behind the workspace: people, agents and services in their hundreds."""
    rnd = random.Random(11)
    x0, y0, w, h = CARD
    clear = [(x0 - 14, y0 - 14, x0 + w + 14, y0 + h + 14), (x0 - 14, y0 + h + 14, x0 + w + 14, y0 + h + 140)]
    out = []
    for r in range(15):
        for c in range(17):
            x = 600 + c * 36 + (18 if r % 2 else 0) + rnd.uniform(-5, 5)
            y = 40 + r * 40 + rnd.uniform(-5, 5)
            kind = rnd.choice((0, 0, 0, 1, 2))
            if not any(a <= x <= c2 and b <= y <= d for a, b, c2, d in clear):
                out.append((x, y, kind))
    return out


def cover(p: float) -> str:
    out = []
    for i, (x, y, kind) in enumerate(_crowd()):
        a = 0.16 * span(p, 0.0 + (i % 40) * 0.004, 0.2 + (i % 40) * 0.004)
        if kind == 0:
            out.append(dot(x, y, 3.2, EMBER, a))
        elif kind == 1:
            out.append(f'<path d="M{x:.1f} {y - 4:.1f}l4 2.2-4 2.2-4-2.2z" fill="{EMBER_INK}" opacity="{a:.3f}"/>')
        else:
            out.append(rect(x - 3.5, y - 3.5, 7, 7, rx=1.5, fill="none", stroke=INK, sw=1.2, opacity=a))
    a = span(p, 0, 0.12)
    out += [wrapped(M, 232, COVER_HEADLINE, 56, DISPLAY["weight"], INK, 520, 62, a, spacing=DISPLAY["spacing"]),
            wrapped(M, 424, COVER_LINE, 21, 400, MUTED, 500, 32, span(p, 0.05, 0.18))]
    x0, y0, w, h = CARD
    out += [rect(x0, y0, w, h, rx=28, fill="#fff", stroke=LINE, opacity=span(p, 0.04, 0.16), shadow="soft"),
            text(x0 + 30, y0 + 44, "One CHAP workspace", 17, 500, MUTED, opacity=span(p, 0.06, 0.16))]
    la = span(p, 0.2, 0.32)
    lx = x0 + 30
    for label in ("people", "agents", "services"):
        if label == "people":
            out.append(dot(lx + 6, y0 + 72, 6, EMBER, la))
            lx += 18
        elif label == "agents":
            out.append(agent(lx + 14, y0 + 72, 30, la))
            lx += 34
        else:
            out.append(service(lx + 9, y0 + 72, 17, la, 1.4))
            lx += 24
        out.append(text(lx, y0 + 77, label, 15, 500, MUTED, opacity=la))
        lx += width_of(label, 15, 500) + 22
    task = (x0 + 140, y0 + 150, 226, 92)
    tx, ty, tw, th = task
    ga = span(p, 0.12, 0.24)
    # When every worker has joined the job, it glows once.
    glow = span(p, 0.62, 0.7) * (1 - span(p, 0.74, 0.92))
    if glow > 0:
        out.append(rect(tx - 10 * glow, ty - 10 * glow, tw + 20 * glow, th + 20 * glow, rx=24, fill="none",
                        stroke=EMBER, sw=2.5, opacity=0.5 * glow))
    out += [rect(tx, ty, tw, th, rx=18, fill=PANEL, stroke=LINE, opacity=ga),
            text(tx + tw / 2, ty + th / 2 + 8, "A shared job", 24, HEAD["weight"], INK, "middle", ga, HEAD["spacing"])]
    workers = [("p", x0 + 66, y0 + 130), ("p", x0 + 66, y0 + 202), ("p", x0 + 66, y0 + 274),
               ("a", x0 + w - 70, y0 + 128), ("a", x0 + w - 70, y0 + 214), ("s", x0 + w - 70, y0 + 294),
               ("s", tx + tw / 2, y0 + h - 44)]
    for i, (kind, x, y) in enumerate(workers):
        a = span(p, 0.14 + i * 0.03, 0.26 + i * 0.03)
        out.append(person(x, y, 15, a) if kind == "p" else agent(x, y, 74, a) if kind == "a" else service(x, y, 42, a))
    for i, (kind, x, y) in enumerate(workers):
        g = span(p, 0.3 + i * 0.04, 0.46 + i * 0.04)
        if kind == "p":
            sx, sy, ex, ey, bend = x + 26, y, tx, ty + th / 2, 0.12
        elif kind == "a":
            sx, sy, ex, ey, bend = x - 42, y, tx + tw, ty + th / 2, -0.12
        elif x < x0 + w - 100:
            sx, sy, ex, ey, bend = x, y - 26, x, ty + th, 0.0
        else:
            sx, sy, ex, ey, bend = x - 26, y, tx + tw, ty + th - 14, -0.1
        out.append(curve(sx, sy, ex, ey, g, FAINT, 2, bend, 0.9))
    # Every step lands in one record, in the same notation.
    ry = y0 + h + 66
    out.append(text(x0, ry - 46, "One record", 17, 500, MUTED, opacity=span(p, 0.6, 0.7)))
    step = (w + 14) / len(COVER_RECORD)
    for i, verb in enumerate(COVER_RECORD):
        a = span(p, 0.62 + i * 0.05, 0.74 + i * 0.05)
        cx = x0 + i * step + (step - 14) / 2
        out.append(verb_card(cx, ry, verb, step - 14, 60, a))
        if i:
            lx = cx - step / 2
            out.append(f'<path d="M{lx - 7:.1f} {ry:.1f}H{lx + 7:.1f}" stroke="{FAINT}" stroke-width="1.8" '
                       f'opacity="{a:.3f}"/>')
    return "".join(out)


# --------------------------------------------------------------- who does the work

WORKERS = [
    ("People", "human:alice@example.org", ["judgement on hard cases", "answers for the outcome"],
     ["a clear question", "the evidence in one place"]),
    ("Agents", "agent:triage", ["speed at any hour", "many tasks at once"],
     ["review where they are weak", "a way to ask a person"]),
    ("Services", "service:payments", ["the same result each time", "rules applied in full"],
     ["a clear contract", "an owner who answers for it"]),
]
WHO = ("Who does the work",
       "Each kind of worker brings something different and needs something different from the others.")
WHO_FOOT = "CHAP names each worker with a URI and gives each a role in the same workspace."
CARD3_W = (W - 2 * M - 2 * 30) / 3


def who(p: float) -> str:
    out = [heading(*WHO, opacity=span(p, 0, 0.08))]
    top, height = 214, 386
    for j, (name, uri, brings, needs) in enumerate(WORKERS):
        x = M + j * (CARD3_W + 30)
        a = span(p, 0.05 + j * 0.12, 0.25 + j * 0.12)
        out += [rect(x, top, CARD3_W, height, rx=24, fill="#fff", stroke=LINE, opacity=a, shadow="soft"),
                bar(x + 28, top, 64, 4, EMBER, a)]
        icon = (person(x + 52, top + 66, 20, a) if j == 0 else agent(x + 56, top + 66, 84, a) if j == 1
                else service(x + 52, top + 66, 50, a))
        out += [icon, text(x + 108, top + 70, name, 30, HEAD["weight"], INK, opacity=a, spacing=HEAD["spacing"]),
                text(x + 108, top + 96, uri, 15.5, 400, MUTED, opacity=a),
                f'<path d="M{x + 28:.1f} {top + 126:.1f}H{x + CARD3_W - 28:.1f}" stroke="{LINE}" stroke-width="1.2" '
                f'opacity="{a:.3f}"/>']
        for k, (label, items) in enumerate((("What they bring", brings), ("What they need", needs))):
            y0 = top + 164 + k * 118
            g = span(p, 0.2 + j * 0.12 + k * 0.06, 0.4 + j * 0.12 + k * 0.06)
            out.append(text(x + 30, y0, label, 15.5, LABEL["weight"], EMBER if k == 0 else EMBER_INK, opacity=g))
            for m, item in enumerate(items):
                out.append(dot(x + 35, y0 + 30 + m * 34, 3, FAINT, g))
                out.append(text(x + 50, y0 + 37 + m * 34, item, 19.5, 400, BODY, opacity=g))
        if j == 1:
            g = span(p, 0.62, 0.78)
            pts = [(0, 0.85), (1, 0.2), (2, 0.9), (3, 0.3), (4, 0.95), (5, 0.25), (6, 0.8)]
            bx = x + CARD3_W - 104
            path = "M" + " L".join(f"{bx + px * 12.5:.1f} {top + 70 - py * 34:.1f}" for px, py in pts)
            out.append(f'<path d="{path}" fill="none" stroke="{EMBER}" stroke-width="2.6" stroke-linejoin="round" '
                       f'stroke-linecap="round" opacity="{g:.3f}"/>')
            out.append(text(x + CARD3_W - 28, top + 96, "jagged", 15, 500, EMBER, "end", g))
    out.append(text(W / 2, 648, WHO_FOOT, 21, 450, EMBER_INK, "middle", span(p, 0.8, 0.95), -0.01))
    return "".join(out)


# ------------------------------------------------------------------ jagged agents

JAGGED = ("Agents are jagged",
          "An agent can do one task better than most people and fail at the task beside it.")
#: Each task: its name, an agent's ability at it, and people's.
TASKS = [
    ("classify", 0.94, 0.72), ("refunds", 0.34, 0.7), ("summarise", 0.92, 0.69), ("translate", 0.97, 0.74),
    ("edge cases", 0.4, 0.71), ("routing", 0.9, 0.7), ("fraud", 0.24, 0.73), ("tone", 0.62, 0.71),
    ("citations", 0.56, 0.68), ("tagging", 0.95, 0.72), ("drafting", 0.86, 0.7), ("judgement", 0.3, 0.75),
]
BAR = 0.8
MODES = [("production", GREEN, "output takes full effect"), ("trial", BROWN, "output is reviewed"),
         ("shadow", MUTED, "output reaches no one")]
JAGGED_SIDE = "CHAP sets the mode task by task."


def mode_of(level: float) -> tuple[str, str]:
    if level >= BAR:
        return "production", GREEN
    if level >= 0.5:
        return "trial", BROWN
    return "shadow", MUTED


def _polar(cx, cy, r, i, n):
    angle = -math.pi / 2 + 2 * math.pi * i / n
    return cx + r * math.cos(angle), cy + r * math.sin(angle)


def jagged(p: float) -> str:
    out = [heading(*JAGGED, opacity=span(p, 0, 0.08))]
    cx, cy, radius = 384, 428, 188
    n = len(TASKS)
    grid = span(p, 0.04, 0.2)
    for k in (0.25, 0.5, 0.75, 1.0):
        out.append(ring(cx, cy, radius * k, LINE, grid, 1.2))
    for i in range(n):
        ex, ey = _polar(cx, cy, radius, i, n)
        out.append(f'<path d="M{cx:.1f} {cy:.1f}L{ex:.1f} {ey:.1f}" stroke="{LINE}" stroke-width="1.2" '
                   f'opacity="{grid:.3f}"/>')
    # People: a near circle.
    g1 = span(p, 0.12, 0.32)
    pts = [_polar(cx, cy, radius * level * g1, i, n) for i, (_, _, level) in enumerate(TASKS)]
    out.append('<path d="M' + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + 'Z" fill="#a3a39e" '
               f'fill-opacity="0.12" stroke="{FAINT}" stroke-width="3" stroke-linejoin="round" opacity="{g1:.3f}"/>')
    # An agent: a jagged star.
    g2 = span(p, 0.3, 0.55)
    pts = [_polar(cx, cy, radius * level * g2, i, n) for i, (_, level, _) in enumerate(TASKS)]
    out.append('<path d="M' + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + f'Z" fill="{EMBER}" '
               f'fill-opacity="0.10" stroke="{EMBER}" stroke-width="3.2" stroke-linejoin="round" opacity="{g2:.3f}"/>')
    for x, y in pts:
        out.append(dot(x, y, 6.5, "#fff", g2) + dot(x, y, 4.8, EMBER, g2))
    # The bar for running without review.
    gb = span(p, 0.55, 0.68)
    out.append(ring(cx, cy, radius * BAR, INK, gb, 1.8, "7 6"))
    # Each task's name, with the mode it runs in.
    gm = span(p, 0.68, 0.85)
    for i, (task, level, _) in enumerate(TASKS):
        lx, ly = _polar(cx, cy, radius + 30, i, n)
        anchor = "middle" if abs(lx - cx) < 20 else ("start" if lx > cx else "end")
        _, colour = mode_of(level)
        tw = width_of(task, 16.5, 450)
        out.append(text(lx, ly + 6, task, 16.5, 450, BODY, anchor, span(p, 0.04, 0.16)))
        dx = {"start": -10, "end": 10, "middle": -(tw / 2) - 10}[anchor]
        out.append(dot(lx + dx, ly, 5, colour, gm))
    # What it shows, beside the plot.
    px = 736
    items = [("an agent", EMBER, "", g2), ("people", FAINT, "", g1),
             ("the bar for running without review", INK, "7 6", gb)]
    for k, (label, colour, dash, a) in enumerate(items):
        y = 250 + k * 40
        style = f' stroke-dasharray="{dash}"' if dash else ""
        out.append(f'<path d="M{px:.1f} {y:.1f}H{px + 34:.1f}" stroke="{colour}" stroke-width="{2 if dash else 4}" '
                   f'stroke-linecap="round"{style} opacity="{a:.3f}"/>')
        out.append(text(px + 48, y + 6, label, 18, 450, BODY, opacity=a))
    out.append(text(px, 430, JAGGED_SIDE, 21, 450, INK, opacity=gm, spacing=-0.01))
    for k, (mode, colour, does) in enumerate(MODES):
        y = 476 + k * 44
        out += [dot(px + 7, y - 6, 6, colour, gm), text(px + 24, y, mode, 19, 500, colour, opacity=gm),
                text(px + 140, y, does, 19, 400, BODY, opacity=gm)]
    return "".join(out)


# --------------------------------------------------------------- the shared notation

NOTATION = ("One notation for how work moves",
            "The same verbs describe each step whoever takes it, and every step lands in the record.")
LANES = [("People", 268), ("Agents", 376), ("Services", 484)]
#: Each step: the lane it happens in, its verb, and what it does.
STEPS = [
    (2, "task.create", "opens the job"),
    (1, "task.complete", "drafts the work"),
    (1, "whisper.ask", "asks a question"),
    (0, "whisper.answer", "answers it"),
    (1, "review.request", "asks for review"),
    (0, "decide.override", "corrects the work"),
    (2, "task.complete", "sends the result"),
]
STEP_X0, STEP_GAP, STEP_W, STEP_H = 292, 130, 118, 86


def step_card(cx, cy, verb, does, opacity=1.0, accent=False):
    """A step: the verb's family, its name, and what the step does."""
    if opacity <= 0:
        return ""
    family, name = verb.split(".")
    return (rect(cx - STEP_W / 2, cy - STEP_H / 2, STEP_W, STEP_H, rx=14, fill="#fff",
                 stroke=EMBER if accent else LINE, sw=1.8 if accent else 1.2, opacity=opacity, shadow="lift")
            + text(cx, cy - 18, f"{family}.", 13.5, 400, MUTED, "middle", opacity)
            + text(cx, cy + 5, name, 19, 500, INK, "middle", opacity, -0.01)
            + text(cx, cy + 28, does, 13, 400, BODY, "middle", opacity))


def notation(p: float) -> str:
    out = [heading(*NOTATION, opacity=span(p, 0, 0.08))]
    for k, (name, y) in enumerate(LANES):
        a = span(p, 0.02 + k * 0.04, 0.12 + k * 0.04)
        out.append(rect(M, y - 50, W - 2 * M, 100, rx=22, fill=PANEL, stroke=PANEL, sw=0, opacity=a))
        icon = (person(M + 34, y, 12, a) if k == 0 else agent(M + 36, y, 56, a) if k == 1
                else service(M + 34, y, 32, a, 1.9))
        out += [icon, text(M + 70, y + 7, name, 21, HEAD["weight"], INK, opacity=a, spacing=HEAD["spacing"])]
    points = [(STEP_X0 + i * STEP_GAP, LANES[lane][1]) for i, (lane, _, _) in enumerate(STEPS)]
    for i in range(1, len(points)):
        (x1, y1), (x2, y2) = points[i - 1], points[i]
        g = span(p, 0.16 + i * 0.08, 0.24 + i * 0.08)
        if y1 == y2:
            out.append(curve(x1 + STEP_W / 2 + 1, y1, x2 - STEP_W / 2 - 2, y2, g, FAINT, 2, 0.0, 0.95, arrow=True))
        else:
            up = y2 < y1
            sy = y1 - STEP_H / 2 if up else y1 + STEP_H / 2
            ey = y2 + STEP_H / 2 + 2 if up else y2 - STEP_H / 2 - 2
            out.append(curve(x1 + 26, sy, x2 - 26, ey, g, FAINT, 2, 0.0, 0.95, arrow=True))
    for i, ((x, y), (_, verb, does)) in enumerate(zip(points, STEPS)):
        a = span(p, 0.12 + i * 0.08, 0.2 + i * 0.08)
        out.append(step_card(x, y, verb, does, a, accent=verb.startswith("decide")))
    # The record, with one entry under each step.
    ry = 608
    out.append(text(M, ry + 7, "The record", 19, 500, MUTED, opacity=span(p, 0.15, 0.25)))
    for i, (x, _) in enumerate(points):
        a = span(p, 0.2 + i * 0.08, 0.28 + i * 0.08)
        out.append(verb_card(x, ry, STEPS[i][1], STEP_W, 54, a, shadow=""))
        if i:
            lx = x - STEP_GAP / 2
            out.append(f'<path d="M{lx - 5:.1f} {ry:.1f}H{lx + 5:.1f}" stroke="{FAINT}" stroke-width="1.8" '
                       f'opacity="{a:.3f}"/>')
    return "".join(out)


# --------------------------------------------------------------------- the film

CLOSING = "CHAP gives people, agents and services one workspace, one notation and one record of the work."


def closing(p: float) -> str:
    return wrapped(W / 2, 318, CLOSING, 42, DISPLAY["weight"], INK, 1000, 54, span(p, 0.05, 0.45), "middle",
                   DISPLAY["spacing"] + 0.015)


def film() -> list[tuple[float, float, object]]:
    """Each scene's seconds of movement, the seconds it holds, and its drawing."""
    return [(4.2, 2.4, cover), (3.4, 3.2, who), (4.0, 3.6, jagged), (4.2, 3.4, notation), (2.0, 2.6, closing)]


def overflows() -> list[str]:
    """Every piece of text that would run past the room it has."""
    found = []

    def check(s, size, weight, width, most=1, spacing=0.0):
        if len(lines_of(s, size, width, weight, spacing)) > most:
            found.append(s)

    check(COVER_HEADLINE, 56, 350, 520, 3, DISPLAY["spacing"])
    check(COVER_LINE, 21, 400, 500, 2)
    for t, s in (WHO, JAGGED, NOTATION):
        check(t, TITLE["size"], 350, W - 2 * M)
        check(s, SUBTITLE["size"], 400, W - 2 * M)
    check(WHO_FOOT, 21, 450, W - 2 * M)
    check(CLOSING, 42, 350, 1000, 2, DISPLAY["spacing"] + 0.015)
    for _, _, brings, needs in WORKERS:
        for item in brings + needs:
            check(item, 19.5, 400, CARD3_W - 70)
    for _, _, does in MODES:
        check(does, 19, 400, X1 - 736 - 140)
    for _, _, does in STEPS:
        check(does, 13, 400, STEP_W - 10)
    return found


def render(svg: str, scale: float = 1.0) -> bytes:
    import vl_convert as vlc
    return vlc.svg_to_png(svg, scale=scale)


STILLS = {"chap-cover.png": cover, "chap-who-does-the-work.png": who, "chap-agents-are-jagged.png": jagged,
          "chap-one-notation.png": notation}


def build(fonts: str | None = None, out: Path = IMAGES, fps: int = FPS, stills: bool = False) -> list[Path]:
    import vl_convert as vlc
    from PIL import Image

    if fonts:
        vlc.register_font_directory(str(fonts))
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for name, draw in STILLS.items() if stills else ():
        still = Image.open(io.BytesIO(render(frame(draw(1.0)), scale=2.0))).convert("RGB")
        path = out / name
        still.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG).save(
            path, optimize=True)
        written.append(path)

    def picture(body: str) -> Image.Image:
        # Drawn at twice the size and scaled down, so the light type keeps smooth edges.
        big = Image.open(io.BytesIO(render(frame(body, flat=True), scale=2 * GIF_W / W))).convert("RGB")
        return big.resize((GIF_W, GIF_H), Image.Resampling.LANCZOS)

    plan = film()
    frames, durations = [], []
    for n, (moving, held, draw) in enumerate(plan):
        count = max(2, int(moving * fps))
        for f in range(count):
            im = picture(draw(f / (count - 1)))
            if n and f < 3:
                im = Image.blend(picture(plan[n - 1][2](1.0)), im, (f + 1) / 4)
            frames.append(im)
            durations.append(round(1000 / fps))
        durations[-1] += round(held * 1000)
    ends = [picture(draw(1.0)) for _, _, draw in plan]
    sheet = Image.new("RGB", (GIF_W, GIF_H * len(ends)))
    for k, im in enumerate(ends):
        sheet.paste(im, (0, GIF_H * k))
    palette = sheet.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    paletted = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in frames]
    gif = out / "chap-story.gif"
    paletted[0].save(gif, save_all=True, append_images=paletted[1:], duration=durations, loop=0,
                     optimize=False, disposal=1)
    written.append(gif)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--fonts", help="a folder of TTF fonts to draw in, such as Zalando Sans")
    parser.add_argument("--out", default=str(IMAGES), help="where to write the pictures")
    parser.add_argument("--stills", action="store_true", help="also write the four still pictures")
    args = parser.parse_args(argv)
    for path in build(args.fonts, Path(args.out), stills=args.stills):
        print(f"wrote {path.name} ({path.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
