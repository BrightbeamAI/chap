# CHAP scenarios

Each folder here turns one of the twelve stories in
[`IN_PRACTICE.md`](../IN_PRACTICE.md) into a program you can run, and shows
what CHAP records as the story unfolds. Some are written, and the rest are
open to anyone who wants one.

Writing a scenario is a good way to start using CHAP.
[Scenario 1](./01-solo-dev-overrides/) is the one to copy, and it comes in
two tiers. [`scenario.py`](./01-solo-dev-overrides/scenario.py) has no
dependencies and shows the CHAP calls.
[`system/`](./01-solo-dev-overrides/system/) puts the same story into a
real agent framework, Pydantic AI, where the agent stops and waits for a
person's decision. You can contribute at either tier.

## How this differs from `examples/` and adapter demos

The repository keeps five kinds of example, and each kind has one home:

| Home | Contents | How many |
|---|---|---|
| [`start-here/`](../start-here/) | The first run, with one review desk in the browser and the few lines that put your output in front of a person. | exactly one |
| [`examples/*.md`](../examples/) | Walkthroughs of what CHAP can do, written as documents. | one per capability |
| `packages/chap-*/examples/` | Adapter demos, which show the same exchange once in each framework (LangGraph, Pydantic AI, AG2, LlamaIndex, Google ADK). | one per adapter |
| `scenarios/NN-slug/` (here) | Stories from one domain on CHAP Core, and what CHAP records in each. | one per scenario |
| [`packages/create-chap-app/templates/`](../packages/create-chap-app/templates/) | Generated projects a developer runs against their agent and data, with a desk, one profile setting, tests and `diff-profiles`. | one per use case |

A scenario is written once, on CHAP Core, in Python, as the adapters are.
Each adapter shows its framework once, in its `examples/`, so no scenario
is repeated for every framework. If someone contributes a TypeScript
version of a scenario, it goes in a named subfolder.

## Layout

```
scenarios/
  README.md                     <- this catalog
  01-solo-dev-overrides/
    scenario.py                 <- runnable; prints the resulting chain
    README.md                   <- recap + CHAP methods used + how to run
  NN-slug/
    ...
```

## The catalogue

A scenario marked done has a program you can run, and one marked open is
there to claim. The regulated ones are labelled `help wanted`, since they
are more than beginner work.

| # | Scenario | Narrative | Status | Label |
|---|---|---|---|---|
| 1 | The solo dev who cannot remember what they overrode | [§1](../IN_PRACTICE.md#1-the-solo-dev-who-cannot-remember-what-they-overrode) | done ([code](./01-solo-dev-overrides/)) | good first issue |
| 2 | Marketing copy with one drafter and one editor | [§2](../IN_PRACTICE.md#2-marketing-copy-with-one-drafter-and-one-editor) | done ([code](./02-marketing-copy/)) | good first issue |
| 3 | The indie founder, the inbox, and the angry customer | [§3](../IN_PRACTICE.md#3-the-indie-founder-the-inbox-and-the-angry-customer) | done ([code](./03-founder-inbox/)) | good first issue |
| 4 | Support ops at 03:00 | [§4](../IN_PRACTICE.md#4-support-ops-at-0300) | open | |
| 5 | Sixty engineers and a code-review bot they do not trust the same way | [§5](../IN_PRACTICE.md#5-sixty-engineers-and-a-code-review-bot-they-do-not-trust-the-same-way) | open | |
| 6 | A junior, a partner, and a contract that ships tonight | [§6](../IN_PRACTICE.md#6-a-junior-a-partner-and-a-contract-that-ships-tonight) | open | |
| 7 | A Trust and Safety queue that answers to three auditors | [§7](../IN_PRACTICE.md#7-a-trust-and-safety-queue-that-answers-to-three-auditors) | open | |
| 8 | The creative shop and the client who "never approved that" | [§8](../IN_PRACTICE.md#8-the-creative-shop-and-the-client-who-never-approved-that) | open | |
| 9 | The internal Q&A bot that keeps getting the same thing wrong | [§9](../IN_PRACTICE.md#9-the-internal-qa-bot-that-keeps-getting-the-same-thing-wrong) | open | |
| 10 | A pressure drop on the fill-finish line | [§10](../IN_PRACTICE.md#10-a-pressure-drop-on-the-fill-finish-line) | open | help wanted, regulated |
| 11 | Motor claims and the bereavement that changes everything | [§11](../IN_PRACTICE.md#11-motor-claims-and-the-bereavement-that-changes-everything) | open | help wanted, regulated |
| 12 | Five years on, the regulator asks | [§12](../IN_PRACTICE.md#12-five-years-on-the-regulator-asks) | open | help wanted, regulated |

## Contributing a scenario

1. Comment on the scenario's tracking issue, so that it has one owner. If
   there is no issue yet, open one.
2. Start from [`01-solo-dev-overrides/`](./01-solo-dev-overrides/). It has
   a `scenario.py` that runs against `coordinator-py` and prints its
   result, and a `README.md` that recaps the story, lists the CHAP methods
   it uses and says how to run it.
3. Write the story on CHAP Core, with whatever profiles it needs. A version
   for one framework belongs in that adapter's `examples/`.
4. Add your row to the catalogue above.

### System implementations (a richer tier)

A `scenario.py` shows the CHAP calls with no dependencies. A system
implementation puts the same story into a real agent framework, where a
person decides in the middle of the agent's run. These are especially
welcome, because they show CHAP as a production system would use it.

[Scenario 1's `system/`](./01-solo-dev-overrides/system/) is the one to
copy. Its Pydantic AI agent has an action that needs approval, and the
[`chap-pydantic-ai`](../packages/chap-pydantic-ai/) bridge records each
decision in the audit log. A system implementation meets these conditions:

- A real agent framework drives the workflow, through any of the five
  adapters:
  [`chap-langgraph`](../packages/chap-langgraph/),
  [`chap-pydantic-ai`](../packages/chap-pydantic-ai/),
  [`chap-ag2`](../packages/chap-ag2/),
  [`chap-llama-index`](../packages/chap-llama-index/),
  [`chap-google-adk`](../packages/chap-google-adk/).
- CHAP mediates the person's decision and records it.
- It runs offline and gives the same result each time, with a stub model
  and scripted decisions, so that CI and a first-time reader can run it.
  The README gives the one-line change to a live model.
- The README says what is real and what is stubbed.

Put it in the scenario's folder, as `scenarios/NN-slug/system/`, and
mention it in your row.

### Templates (a scenario a developer can run on their data)

A scenario can also become a template in
[`packages/create-chap-app`](../packages/create-chap-app/). From it
`npx create-chap-app` generates a project that a developer runs on their
agent and data. One process owns the store and serves the review desk. The
agent is a separate process, attached through an MCP client, a framework
bridge or `POST /chap`. The developer decides in the desk, and
`diff-profiles` shows what each profile changes.

[`DESIGN.md`](../packages/create-chap-app/DESIGN.md) says what every
template must have. Copy `support-desk` for a Python template or `mcp-gate`
for a TypeScript one. The `code-gate` template is scenario 5, as a project
that a team runs on its repositories. CI generates every template and runs
its tests when the code changes, and once a week with the published packages
the template pins, so a template has to work with the released
coordinators. Scenarios 4, 7 and 9 are the most ready to become templates.

### Definition of done

Every scenario:

- [ ] Runs end to end against `coordinator-py`, or names the adapter it
      needs.
- [ ] Produces a valid chain, with the same envelopes the
      [conformance harness](../conformance/) validates against the
      reference coordinators.
- [ ] Shows what the story is about, such as its report or the chain it
      reconstructs.
- [ ] Has a `README.md` that says which CHAP method carries each part of
      the story.
- [ ] Respects authorisation. Participants join before they act, and a
      review is decided by a reviewer it was addressed to (see
      [`profiles/review.md`](../profiles/review.md) §3.2).

### A note on the regulated scenarios

Scenarios 10, 11 and 12 combine several profiles, for identity, signing,
SCITT anchoring, deliberation and handoff. A first version can start on
Core and add the rest later. Its README says which profiles are in and
which are still to come.
