# The CHAP demo

This page tells CHAP's story from start to finish, through a support agent
named Maya and the AI that drafts her replies. It is one self-contained file,
`index.html`, with no build step, server or dependencies. The people and
figures in it are illustrative.

## What is in it

The demo has seven sections:

| Section | What it shows |
|---|---|
| The story | Maya's afternoon at TechCorp Support. An AI agent has drafted 47 replies, and the page asks what the team could learn from every edit she makes. |
| Track changes | An edit as Maya makes it, beside the `decide.override` call that records it. |
| Where CHAP fits | MCP for an agent's tools, A2A for other agents and CHAP for the work agents do with people, then the seven Core methods. |
| A workspace at work | Six calls to click through. The audit log grows with each one, and the participants exchanging the message are highlighted. |
| Anatomy of an override | The four fields of an override (diff, rationale, tags and policy refs), laid out together. |
| A week later | A week of overrides counted by tag. `tone-softened` leads, and the page traces it to a prompt that one line would fix. |
| Turn on what you need | The profiles, and links to the Core spec, the Handbook and the reference implementation. |

## How to view

Double-click `index.html`, or open it from a terminal:

```bash
# macOS
open demo/index.html

# Linux
xdg-open demo/index.html

# Windows
start demo/index.html
```

## What it is for

In five minutes, and without a spec to read, the demo shows what CHAP does.
Use it:

- to show non-technical stakeholders why your team is adopting CHAP
- to introduce engineers to CHAP before they read [`core/SPEC.md`](../core/SPEC.md)
- in a conference talk, where you can walk through the sections live
- as a file to attach to an email or link from a slide

[`../reference/core-plus-review/`](../reference/core-plus-review/) runs the
same flow in working code, and writes audit log entries like the ones the
demo draws.

## Browser compatibility

The demo was tested in current Chrome, Safari, Firefox and Edge, and uses no
JavaScript features newer than ES2020. It loads no external resources (no
CDN, Google Fonts or analytics), so it works fully offline.
