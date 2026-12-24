# chap-analytics

[![PyPI](https://img.shields.io/pypi/v/chap-analytics?style=flat-square&logo=pypi&logoColor=white&label=PyPI)](https://pypi.org/project/chap-analytics/)
[![Python](https://img.shields.io/pypi/pyversions/chap-analytics?style=flat-square)](https://pypi.org/project/chap-analytics/)
[![Licence](https://img.shields.io/badge/licence-Apache_2.0-7c3aed?style=flat-square)](https://github.com/BrightbeamAI/chap/blob/main/LICENSE)

[CHAP](https://github.com/BrightbeamAI/chap) is a protocol for work that
people and agents do together under review. An agent submits a draft, a person
approves it or corrects it and says why, and a server called a coordinator
records what they did in an audit log. Every call that changed their shared
workspace has an entry there, and so do certain refused calls, such as an
attempt to approve a review addressed to someone else. Each entry holds the
JSON-RPC envelope that was sent and, where the coordinator chains its log, the
hash of the entry before it. When a person corrects a draft, which CHAP calls
an override, the envelope carries the patch and the reason. Decisions carry
who made them and when, and every question an agent asked, every handoff, vote
and escalation is an envelope in the same log.

This package loads that log, which it calls a chain, and answers what a team
running agents needs to know. It measures how often the work is changed and
whether that is falling, which corrections keep recurring, whether an agent's
reported confidence means anything, how long reviews wait, and whether
reviewers agree with each other. It also says when an agent has earned a
lighter mode of oversight (a CHAP task runs in shadow, trial or production
mode), and whether every outcome that went out had a person on its path.

Each answer comes as a table with its interval and sample size, a chart, and a
paragraph that gives the number and the decision it supports. One HTML report
holds them all and recomputes as the reader filters.

## Install

```bash
pip install chap-analytics
```

The package runs on Python 3.10 or later and depends on pandas and numpy.
These are the extras:

```bash
pip install 'chap-analytics[coordinator]'   # read a live coordinator in-process; generate the sample chains
pip install 'chap-analytics[viz]'           # Altair objects; SVG and PNG without Node
pip install 'chap-analytics[graph]'         # hand the graph to networkx
pip install 'chap-analytics[notebook]'      # regenerate the notebooks with their outputs
pip install 'chap-analytics[parquet]'       # write ledgers as Parquet
```

Charts render in Jupyter with the base install, and the report needs nothing
more. A chart saved as SVG goes through `vl-convert` where it is installed,
and otherwise through the Vega runtime the package ships, which needs Node. A
PNG always needs `vl-convert`.

## Quick start

```python
from chap_analytics import from_sqlite, frames, briefs, charts, report

chain = from_sqlite("./chap.db", workspace="wsp_support")   # or from_url, from_json, from_coordinator
f = frames(chain)

# Every decision in the table below, answered in a sentence.
for b in briefs.everything(f):
    print(b.headline)
    print("  ", b.decision)

# The same answers as charts. In a notebook, the last line draws it.
c = charts.everything(f)
c["rate_over_time"]

# One file, opens from disk, filters and recomputes in the browser.
report.write(f, "support.html")
```

To try the package without a chain, generate one:

```python
from chap_analytics.sample import support_desk, synthetic

f = frames(support_desk())                       # a week at a support desk, driven against a real coordinator
f = frames(synthetic(seed=1, tasks=400,          # a workspace generated from stated rates, for checking statistics
                     override_rate=0.15, quorum_share=0.25, drift=(300, 0.4)))
```

Both need `chap-coordinator`, which the `coordinator` extra installs. The
section on sample data describes a third, larger one.

## What the chain makes decidable

Each row below is a decision a team makes about its agents.
`briefs.everything` puts every row that has a number into words,
`charts.everything` draws every row that has a chart, and the report carries
both. A "substantive correction" is an override that reversed the agent's
decision, or a rejection. A whisper is an agent's question to a person, with a
deadline and a default.

| Decision | Question | Statistic | Chart |
|---|---|---|---|
| Revise the prompt or revise the policy | How often do reviewers change the agent's output, and do they refine it or reverse it? | Override, rejection and approval rates with Wilson intervals, and the refining share from `intent_preserved` | Rate over time with its interval band, and the refine and reverse split by task kind |
| Which part of the prompt to fix | Where do the corrections land in the artefact? | Patch path frequency by task kind | Heatmap of `top_path` (the first segment of the corrected path) against kind, with the rationales behind each cell one click away |
| Retune the routing thresholds | Does the agent's reported confidence track its outcomes? | Reliability curve, expected calibration error and Brier score | Reliability diagram with per-bin counts |
| Promote an agent from trial to production | Is the substantive correction rate below the bar, given how many tasks have been seen? | Beta posterior probability that the true rate is under the threshold, and Wald's sequential test | Posterior density against the threshold, and the sequential test between its bounds |
| Add reviewers or reroute | Where do decisions wait, and for whom? | Time to decision as a Kaplan-Meier curve with open reviews censored, latency by reviewer, and the open queue. Where reviewers acknowledge opening a review, the time to open and the time to decide. Decisions a framework bridge recorded from outside CHAP are counted apart, and decisions too quick to have been read are pointed out | Survival curve, and the median and 90th percentile for each reviewer |
| Rewrite an ambiguous policy | Do reviewers agree with each other on the same artefact? | Fleiss' kappa across multi-reviewer passes, pairwise Cohen's kappa, and abstentions by category | Agreement matrix |
| Clarify the task inputs | How often do agents have to ask, and does anyone answer in time? | Whispers per task, the share with no answer by the deadline, and response time | Lapse rate by asker |
| Cover the shift | Are handoffs accepted, and how fast? | Acceptance rate, response time and declines by recipient | Acceptance by recipient |
| Trust the record | Is the chain verifiable end to end? | Hash-linked, signed and transparency-log-submitted fractions | Coverage over time |
| Notice a change early | Has the correction rate moved since the last prompt or model change? | Bernoulli CUSUM with a stated false-alarm rate | Control chart with the alarms marked |
| Trace one outcome to its origin | What led to this action, and who was involved at each step? | The lineage of one task, with its draft, review, decisions, override and supersession in order | A swimlane with a lane for each participant |
| Find the bottleneck | Who does most of the reviewing, and does one reviewer decide most of one agent's work? | Betweenness on the collaboration graph, and each agent's top reviewer share and Herfindahl index | Collaboration graph with edges weighted by work |
| Confirm there is a person in the loop | Which outcomes that went out had a person on their path? | Share of shipped outcomes with a person's decision on the task or a predecessor, or a person doing the work. `coverage(f).attrs["uncovered"]` names the rest | The lineage view for any uncovered outcome |
| Separate duties | Does the same actor draft and approve, or propose and accept? | Same-actor pairs across roles, with one row for each finding in `duties(f)` | The report's count of each finding, beside the collaboration graph. The graph has no visible line for a self-review |

## The pictures

Every chart is a Vega-Lite specification built from a DataFrame and held as a
plain dictionary, which a notebook and the report both render. The pictures
below come from ten generated weeks in which the override rate is set at 15%
until late in the period and at 40% after that, a quarter of the tasks go to
two reviewers, and one reviewer is stricter than the others. For the
reliability diagram the agent of a second generated workspace reports a
confidence that tracks its outcomes.
[`docs/build_images.py`](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-analytics/docs/build_images.py)
makes them all.

| | |
|---|---|
| ![Override rate over time](https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/rate_over_time.png) | ![Drift in the correction rate](https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/cusum.png) |
| The rate per week with its 95% interval. The rise in June is visible here, and the chart on the right says when it became more than noise. | The CUSUM, tuned to the shift it should catch and the false-alarm rate it should keep, with the alarms marked. |
| ![Reliability diagram](https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/reliability.png) | ![Promotion readiness](https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/promotion.png) |
| Reported confidence against the share of work accepted as drafted. An agent whose confidence tracks its outcomes sits on the diagonal, and routing thresholds can be read off the curve. | The posterior for the substantive correction rate against the promotion threshold. The area to the left of the line is the chance the agent is already under it. |
| ![Where corrections land](https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/patch_heatmap.png) | ![Refining against reversing](https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/refine_reverse.png) |
| Which part of the artefact reviewers touch, by task kind. In the report, a click on a cell lists the rationales behind it. | Whether corrections kept the agent's decision and improved the wording, or reversed it. The two call for different fixes. |
| ![Time to first decision](https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/survival.png) | ![Sequential test](https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/sequential.png) |
| The share of reviews still waiting after each hour. Reviews that are still open count as censored. | Wald's sequential probability ratio test on the substantive correction rate. It stops at its first crossing and says which way. |

## The chain as a graph

The same chain is also a graph. Its nodes are the workspace, its participants,
tasks, review passes, artefacts, decisions, whispers, deliberations and
handoffs. Its edges say who delegated a task and who was assigned it, who was
asked to review it and who decided, what an override was based on, which task
superseded which, who handed work to whom, who asked and who answered, and who
voted. Every edge is an envelope or a field on one. `graph.NODE_TYPES` and
`graph.EDGE_TYPES` fix the vocabulary, the diagram below is drawn from them,
and the node-link export carries them under `ontology`.

<p align="center">
<img src="https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/ontology.svg" alt="The ontology of a CHAP workspace: nine node types and the edges between them" width="860">
</p>

When someone asks what happened, start from the lineage of one task, which is
everything that led to it, in time order, with a lane for each participant.
The collaboration graph sets out the people and agents of a workspace with the
work that passed between them, so it shows at a glance who carries the load
and whose work rests on one reviewer.

| | |
|---|---|
| ![Lineage of one task](https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/lineage.png) | ![Collaboration graph](https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/collaboration.png) |

```python
from chap_analytics import graph

g = graph.build(f)                       # the whole chain
task_id = f.tasks["task_id"].iloc[-1]
graph.lineage_table(f, task_id)          # one task's history, in order
graph.collaboration(f)                   # who worked with whom, weighted
graph.centrality(f)                      # betweenness per participant
graph.concentration(f)                   # each agent's top reviewer and Herfindahl index
graph.coverage(f)                        # shipped outcomes with a person on the path
graph.duties(f)                          # same-actor pairs that should be separate
graph.to_node_link(g)                    # also to_graphml(g) and to_networkx(g)
graph.ontology_svg()                     # the diagram above
```

## The report

`report.write(f, "workspace.html")` writes one HTML file with the Vega
runtime, the data and the page inside it, so it opens from a file share with
no network. The front page carries a headline card for every decision that has
a number, with the figure, the sample behind it and one line on what it means
for that workspace. Below the cards, each decision has a section with its
charts and its brief.

A filter bar sets the date range, task kind, agent, reviewer, mode and tag.
Every chart and every headline recomputes in the browser from the embedded
rows, using a JavaScript mirror of the library's statistics that the test
suite checks against the Python numbers. Brushing the time axis sets the date
range. A click on a cell of the correction heatmap lists the overrides behind
it with their rationales. The reviews still waiting are listed, and a selector
opens the lineage of any task.

Artefact content stays out of the file. Rationales go in by default, and
`rationales=False` leaves them out.

## Watching a live workspace

```python
from chap_analytics import watch

w = watch.Watcher("http://localhost:8080/chap", "wsp_support",
                  report_path="support.html",
                  on_alarm=lambda a: print(a.headline))
w.run(interval_s=300)
```

On each poll the watcher calls `audit.read`, the protocol method that returns
the log, for the entries since its last poll. It projects the chain again,
runs the drift chart and rewrites the report. When the CUSUM crosses its
decision interval, the watcher calls `on_alarm` once with the metric, the task
and time it moved at, and the changed tasks among the last twenty decided. The
source can be an HTTP endpoint, an in-process `Coordinator`, or any callable
that returns entries from a sequence number.

## Exports

```python
from chap_analytics import export

cases = export.evaluation_cases(f)               # one row per corrected task
export.to_jsonl(cases, "cases.jsonl")            # input, agent output, corrected output, rationale, tags
export.prompt_revision_candidates(f, top=10)     # the correction clusters most worth addressing, with examples
export.routing_calibration(f, target_acceptance=0.9)  # the confidence threshold that reaches the target, if any
```

The task input is available where the chain was read with state, from a SQLite
file, a snapshot or an in-process coordinator. From `audit.read` alone it is
null. The agent's output and the corrected output come from the envelopes.

## Ledgers

![Animation: the work in a CHAP workspace lands in one record, five ledgers come from that record, and the ledgers show patterns that point to changes in the work](https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/ledgers-story.gif)

*The animation is drawn from the synthetic sample of contributions to
[TheIntelligenceRadar.com](https://theintelligenceradar.com) that
`sample.intelligence_radar()` generates.*

People, agents and services work on shared tasks in a CHAP workspace, and
every decision, judgement and correction they make lands in one record, the
audit log. Five ledgers come from that record. They say what we decide and
why, what judgements foretell, what people change and where, which decisions
held up later, and what fails and what is held up. Read across months of work,
they show patterns that a single decision cannot show, and those patterns
point to what to change in how the people, agents and services work together.

```python
from chap_analytics import charts, ledgers

L = ledgers.extract(chain, ledgers.RADAR)        # the decision, judgement, override, outcome and failure ledgers
L.decision.groupby("choice").size()              # approve, changes, decline, edit and abstain
L.verify()                                       # checks every row against its entry and the record
L.write("ledgers/2026-12-03", format="jsonl")    # writes one file per ledger and a manifest of digests
ledgers.extract(chain, since=last_seq)           # reads what arrived since the last run
L.pseudonymised_copy(salt)                       # replaces participants with salted pseudonyms

ledgers.tag_shares(L, ["source-not-independent"])  # how often a reason recurs each week
ledgers.by_actor(L, "changes")                   # how often each decider asks for changes
ledgers.by_assistant(L, "source-misread")        # what an assistant's model does to the work
ledgers.overturns(L, "decision_task_kind")       # which decisions later outcomes overturn
charts.ledger_charts(L)                          # draws every ledger analysis
```

A ledger reads one kind of signal out of the record and holds one row for each
signal. Every row names its entry and carries that entry's chain link, so any
row can be checked against the record. Each row closes with eight properties
held as flags, which are attributable, timed, linked, reasoned, grounded,
consented, scoped and comparable. Decisions and overrides come from the review
profile's calls. A judgement, an outcome or a failure is a task recorded under
a convention the workspace adopts, which `LedgerSpec` names. A vote in a
deliberation is read as a judgement too, and a recorded refusal as a failure.

![Five ledgers read from one record with example rows and the question each ledger answers](https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/ledgers-map.png)

[`docs/ledgers.md`](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-analytics/docs/ledgers.md)
covers the columns, the conventions and the analyses. They show, for example,
whether a change to the work moved a reason that kept recurring, and which
judgements foretell the decisions after them.

## Models

```python
from chap_analytics import models

m = models.reviewer_severity(f)
m.attrs["fitted"], m.attrs.get("reason")
```

A reviewer who changes half of what they see may be strict, or may be seeing
weak work. Where several reviewers decide on the work of the same agents, the
two can be separated. `reviewer_severity` fits a Rasch-style logistic model in
numpy, with one number per agent for quality and one per reviewer for
severity, and gives each an approximate standard error and the count it rests
on. Below its minimum it declines to fit and says which minimum it fell short
of.

## What each statistic needs

A new adopter may have a dozen decisions after a month, and kappa, drift
detection and calibration curves need far more. So every estimate carries its
uncertainty. Rates carry Wilson intervals and their sample size, the survival
curve carries Greenwood bands, and the promotion question is answered with a
posterior, which is wide while the data is thin. An estimate with a minimum
carries a `sufficient` flag and the minimum it was judged against, and the
briefs say so where the flag is false.
[`docs/methods.md`](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-analytics/docs/methods.md)
states each method, what it assumes, and the minimum it asks for.

## The tables

Underneath the statistics are documented tables, which the package projects
from the chain by replaying its envelopes.

| Table | Grain |
|---|---|
| `events` | one row per accepted audit log entry |
| `tasks` | one row per task |
| `decisions` | one row per approve, reject, override or abstain |
| `overrides` | one row per correction, with its diff summarised |
| `patch_ops` | one row per RFC 6902 (JSON Patch) operation within an override |
| `participants` | one row per participant per workspace |
| `deliberations` | one row per group decision |
| `votes` | one row per vote |
| `whispers` | one row per deadline-bound question |
| `handoffs` | one row per proposed handoff |
| `routing` | one row per routing decision |
| `refusals` | one row per refused call the coordinator recorded |

[`schema.py`](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-analytics/chap_analytics/schema.py)
declares every column with its dtype and its provenance, and `describe()`
returns the whole contract as text. A column the source had no value for is
present and null, so code that names it reads a missing value and meets no
`KeyError`. `f.to_csv(directory)` writes every table.

```python
from chap_analytics import from_sqlite, from_url, from_json, from_coordinator

from_sqlite("./chap.db", workspace="wsp_support")     # the full snapshot
from_url("http://localhost:8080/chap", "wsp_support") # envelopes, via audit.read
from_json("export.json")                              # an audit.read result, a bare entry list, or a snapshot
from_coordinator(coord, workspace="wsp_support")      # a live coordinator, in-process
```

A SQLite file or a live coordinator carries the workspace snapshot with the
audit log beside it. `audit.read`, which is what an MCP client can call,
returns the audit log alone, and most of what is worth analysing is there. The
artefact under review arrives on `review.request`, or on the `task.complete`
that opened the review, and the patch arrives on `decide.override`, so the
before and the after of every correction come from the envelopes. The snapshot
alone gives three things:

- the outcomes of deliberations and routing decisions, which the server computes
- the assignee a `task.route` chose
- in a log from before `chap-coordinator` 0.3.7, which id the server gave to
  which creation, where the times and the order of the entries leave that open

Without the snapshot, `assignee_certain` and `id_certain` are false on the
rows this touches, so you can filter them out before drawing a conclusion.

The projection does the work that otherwise gets done in every notebook:

- `confidence` is parsed from its decimal-string wire form.
- Open work is censored, so `lifetime_s` is null while a task is unsettled and
  `settled` says which rows those are.
- A decision is marked as settling its review by that review's rule
  (`any_one_approves`, `all_approve` or `quorum:N`).
- Review passes are kept apart. A task sent back for revision is measured from
  each pass's opening, and `outcome` reads from the decision that settled the
  last pass.
- A decision that a person made in an interface outside CHAP, and that a
  framework bridge recorded in their name, has `decisions.via` set to
  `bridge-record`. The time-to-decision measures leave it out, since its time
  on the log measures no review.
- The corrected artefact is rebuilt from the patch with the coordinator's RFC
  6902 semantics.
- Tasks the server creates on escalation and supersession are counted, with
  what they inherit from the original.

## Redaction

An artefact holds whatever the agent was working on, such as customer
messages, contracts or source code. A redactor passed to the loader sees every
artefact before it reaches a table, so what it removes is missing from the
charts, briefs, report and exports too.

```python
from chap_analytics import from_sqlite, redact_artefacts, frames

f = frames(from_sqlite("./chap.db", redact=redact_artefacts))
```

`redact_artefacts` removes task inputs and outputs, the artefact under review
and the corrected one, the values a patch writes, free-text whisper answers,
lapse defaults, the inputs of a successor that an escalation or supersession
creates, and the copies a snapshot holds. It keeps what the analysis needs,
which is counts, rates, latencies, tags, policy references, patch paths and
operations, the option a whisper answer chose, and the words participants
wrote about the work, such as a rationale, a decline reason, a handoff summary
or a deliberation question. A whisper question stays too. A deployment that
needs it removed strips the `question` field before loading.

## Sample data

`sample.support_desk()` drives a real coordinator through a week at a support
desk. An agent drafts replies to tickets and three people review them,
approving most, correcting some and sending a few back. One reviewer declares
a conflict of interest, work changes hands at a shift change, the agent asks
two questions and gets one answer, a policy exception goes to a vote, and one
ticket is escalated to legal.

`sample.synthetic()` generates a workspace from the rates you give it. They
cover overrides and rejections, the refining share, how many tasks go to two
reviewers and how often the second agrees, the latency range, how many reviews
are left open, whispers and lapses, handoffs, a drift point, reviewer
strictness, agent quality, and how the agent's confidence relates to its
outcomes.

`sample.intelligence_radar()` generates six months of synthetic contributions
to The Intelligence Radar and drives their review against a real coordinator.
The sample holds about 2,600 contributions and some 15,000 entries. It records
ratings, the advice of a triage agent, outcomes in later editions, failures,
appeals and three proposed changes, and it plants events for the ledgers to
find. None of it records real contributions or real people. The
[ledgers notebook](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-analytics/examples/ledgers_walkthrough.ipynb)
builds the five ledgers from it, then reads and draws each one.

The [walkthrough notebook](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-analytics/examples/chap_analytics_walkthrough.ipynb)
follows the sample week from the envelopes to the tables and on to every
decision in the table above, with the charts drawn inline, and
[`examples/support_desk.py`](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-analytics/examples/support_desk.py)
prints the same analyses from the command line.

## Tests

```bash
pip install -e ".[dev]"
pytest
```

The fixtures drive a real coordinator, so the suite fails when the protocol
moves. Statistics are checked against generated chains whose truth is known.
Every chart is compiled and rendered by the Vega-Lite runtime the package
ships. The report is checked to be self-contained, and its JavaScript is run
under Node on the embedded tables and compared with the Python numbers. Both
notebooks are executed. A differential suite reads random workspaces with
their state and from the log alone, and checks the tables against what the
coordinator holds. Checks that render a chart or run the report's JavaScript
need `node` on the path and are skipped without it.

## Documentation

| Read | For |
|---|---|
| [`docs/methods.md`](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-analytics/docs/methods.md) | Every statistic, what it assumes, what it needs and how to read it |
| [`docs/graph.md`](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-analytics/docs/graph.md) | The ontology, the two views, the graph statistics and the exports |
| [`docs/ledgers.md`](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-analytics/docs/ledgers.md) | The five ledgers, the conventions a workspace records under, the analyses and the files |
| [`docs/report.md`](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-analytics/docs/report.md) | What is in the report and how it is built |
| [`ANALYTICS_ROADMAP.md`](https://github.com/BrightbeamAI/chap/blob/main/ANALYTICS_ROADMAP.md) | The plan this package follows, and what has shipped |
| [`CHANGELOG.md`](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-analytics/CHANGELOG.md) | What changed in each release |

## Licence

Apache 2.0. The report embeds Vega, Vega-Lite and vega-embed, which are
BSD-3-Clause, and their licences ship in `chap_analytics/_vendor`.
