# CHAP analytics roadmap

When a person corrects an agent's work in a CHAP workspace, the audit log keeps
the correction, the reason and the time of each step. `chap-analytics` reads
those logs back and puts a number and a chart beside each decision a team has to
make about its agents, so the team can see who changed what, who decided, how
long it took, where the work moved, and whether the record holds up.

This page is the plan for that package. All six stages have shipped, and so have
the ledgers, which came after them. The
[changelog](./packages/chap-analytics/CHANGELOG.md) describes each release. What
is left is [parts of some charts](#what-the-chain-makes-decidable) and
[what the analyses need from the protocol](#protocol-gaps-the-analytics-expose).

| Part | What it gives | Shipped in |
|---|---|---|
| [Stage 1](#stage-1-the-dataframe-layer) | The log as documented tables | 0.1.0 |
| [Stage 2](#stage-2-the-decision-layer) | A statistic, a chart and a brief for each decision | 0.2.0 |
| [Stage 3](#stage-3-the-report) | One HTML report that recomputes as the reader filters | 0.2.0 |
| [Stage 4](#stage-4-watching-a-live-workspace) | A live workspace watched for a change in the correction rate | 0.2.0 |
| [Stage 5](#stage-5-exports) | Evaluation cases, prompt-revision candidates and routing thresholds | 0.2.0 |
| [Stage 6](#stage-6-models) | A model that tells a strict reviewer from weak work | 0.2.0 |
| [Ledgers](#ledgers) | Decisions, judgements, overrides, outcomes and failures, each read across many cases | 0.3.0 |

## The data

Every override on a CHAP chain carries the RFC 6902 patch that changed the draft
and a rationale in the reviewer's words. It may carry policy references,
workspace-defined tags, and a flag saying whether the reviewer refined the
agent's decision or reversed it. The chain around it carries the artefact it
started from. For each decision there is a reviewer, a kind, a timestamp and the
rule its review ran under, and for each task an assignee, a mode, a state
history and the routing hints it was given. Whispers, handoffs, deliberations
and control operations are envelopes in the same log.

Together these are an evaluation set that people have labelled in the course of
ordinary review, already joined, with its provenance and with each draft beside
its correction. Any other route to the same dataset instruments each application
separately and reconciles logs kept for other purposes.

### Two ways to read a chain

| Source | Carries |
|---|---|
| `audit.read`, over MCP or HTTP | Every envelope with all its request parameters, in order, and hash-linked where the coordinator chains its log. The audit log is what an MCP client can obtain. |
| A `SqliteStore` file or workspace snapshot | The full state of the workspace, and the audit log beside it. |

The tables are replayed from the envelopes, which are enough for most analyses.
`review.request` carries the artefact under review and `decide.override` the
patch, so the before and the after of every correction come from the log. The
snapshot adds the outcomes of deliberations and routing decisions, which the
server computed, and settles which server-minted id belongs to which creation.
Where both are available the tables use the stored values, and the differential
suite checks the replayed ones against them.

## What the chain makes decidable

The package is organised around decisions a team makes about its agents. Each
row is one question the chain answers, the statistic that answers it, the chart
planned for it, and the tables it reads.

| Decision | Question | Statistic | Chart | Tables |
|---|---|---|---|---|
| Revise the prompt or revise the policy | How often do reviewers change the agent's output, and do they refine it or reverse it? | Override, rejection and approval rates with Wilson intervals, and the refining share from `intent_preserved` | Rate over time with its interval band, and the refine and reverse split by task kind and tag | `tasks`, `overrides`, `decisions` |
| Which part of the prompt to fix | Where do the corrections land in the artefact? | Patch path frequency by task kind, weighted by override count | Heatmap of `top_path` against kind, with the rationales behind each cell one click away | `patch_ops`, `overrides` |
| Retune the routing thresholds | Does the agent's reported confidence track its outcomes? | Reliability curve, expected calibration error and Brier score | Reliability diagram with per-bin counts | `tasks`, `decisions` |
| Promote an agent from trial to production | Is the substantive correction rate below the bar, given how many tasks have been seen? | Beta posterior probability that the true rate is under the threshold, and a sequential test that says when enough has been seen | Posterior against the threshold as tasks accumulate, with trial and production side by side | `tasks`, `overrides` |
| Add reviewers or reroute | Where do decisions wait, and for whom? | Time to decision as a survival curve with open reviews censored, latency by reviewer and kind, and the age of the open queue | Survival curve, latency distribution per reviewer, and the open queue as a list | `decisions`, `tasks` |
| Rewrite an ambiguous policy | Do reviewers agree with each other on the same artefact? | Fleiss' kappa across `quorum:N` and `all_approve` reviews, and abstention by category | Agreement matrix, and abstentions by policy reference | `decisions`, `deliberations`, `votes` |
| Clarify the task inputs | How often do agents have to ask, and does anyone answer in time? | Whispers per task, lapse rate and response time | Lapse rate by asker and kind, and the response time distribution | `whispers` |
| Cover the shift | Are handoffs accepted, and how fast? | Acceptance rate, response time and declines by recipient | Handoff timeline with acceptances and declines | `handoffs` |
| Trust the record | Is the chain verifiable end to end? | Hash-linked fraction, signed fraction and transparency-log submission coverage | Coverage over time | `events`, `refusals` |
| Notice a change early | Has the correction rate moved since the last prompt or model change? | CUSUM on the correction rate with a stated false-alarm rate | Control chart with the alarm marked | `tasks`, `overrides` |
| Trace one outcome to its origin | What led to this action, and who was involved at each step? | The lineage of one artefact, through draft, review, decisions, override, supersession, escalation and execution in order | A swimlane with a lane per participant, events as nodes and relations as edges | all tables, through the graph |
| Find the bottleneck | Who does most of the reviewing, and does one reviewer decide most of one agent's work? | Degree and betweenness on the collaboration graph, and the share of each agent's decisions taken by its top reviewer | Collaboration graph of people and agents, with edges weighted by decisions and sizes set by latency | `decisions`, `handoffs`, `participants` |
| Confirm there is a person in the loop | Which executed outcomes have a person's decision somewhere on their path? | Fraction of executed outcomes whose lineage includes a person's decision, with the agent-only paths listed | Lineage graph with people's decisions marked, and the uncovered paths as a list | `tasks`, `decisions`, `overrides`, `handoffs` |
| Separate duties | Does the same actor draft and approve, propose and accept, or review work it did? | Count of same-actor pairs across roles, per workspace | Self-loops and two-node cycles highlighted on the collaboration graph | `tasks`, `decisions`, `handoffs`, `votes` |

Every row shipped in 0.2.0, and the
[package README](./packages/chap-analytics/README.md#what-the-chain-makes-decidable)
says what each chart draws today. These parts of the charts above are not drawn
yet:

- the promotion posterior as tasks accumulate
- latency as a distribution for each reviewer, beyond the median and the 90th
  percentile
- abstentions by policy reference
- the lapse rate by task kind, and the distribution of response times
- the timeline of handoffs
- sizes set by latency on the collaboration graph, and its self-loops and
  two-node cycles highlighted

### The chain as a graph

The last four rows read the chain as a graph. It is a second projection of the
same data as the tables, and it carries the same `id_certain` marks. Two views
come out of it, the lineage of one outcome and the collaboration graph across a
workspace. Its nine types of node and twenty-five types of edge are fixed, and
each edge is an envelope or a field on one.
[The graph guide](./packages/chap-analytics/docs/graph.md) lists them and draws
them as a diagram, which is the ontology of a CHAP workspace. The node-link
export follows it, so a graph tool or a knowledge graph can take the export
without a mapping step.

## Principles

A new adopter may have twelve decisions after a month, and kappa, drift
detection and calibration curves need far more. So every statistic carries its
uncertainty. Rates carry Wilson intervals, the promotion question is answered
with a posterior, and a function that lacks the data to answer says so and names
the minimum it was judged against.

Every analysis names the change it points to. Corrections by tag and by patch
path point at the part of a prompt to revise. Low agreement between reviewers on
a policy means the policy is ambiguous. Miscalibrated confidence retunes the
routing thresholds, and a cluster of abstentions exposes a gap in reviewer
coverage. Every chart that ships has its decision attached.

One Vega-Lite specification serves every place a chart appears. It is a plain
dictionary with no library between it and the data. A notebook renders it
inline, and Altair takes it where it is installed. The report inlines it in one
HTML file with the runtime embedded, so the file opens from a file share with no
network, and `vl-convert` turns it into SVG or PNG for papers and slides. Graph
layouts are computed in Python and drawn with the same renderer, as nodes and
edges, so the report needs one runtime.

The report is interactive where that changes the decision. One filter bar
re-scopes every chart and every headline number, hovering shows the numbers
behind a mark, and a click on a cell of the correction heatmap shows the
overrides behind it with their rationales. All of it runs in the browser from
data embedded in the file.

The library serves data scientists first. It returns DataFrames and chart
specifications, and the report and the briefs are assembled from them, so
anything the report shows can be reproduced in a notebook from the same call.

Artefacts can hold customer messages, contracts and source code, so redaction has
been there from the first release. The hook in the loaders applies to the report
and the briefs as well, and artefact content stays out of a report in every
case.

The package reads the wire format and its audience works in pandas, so it is
written in Python. The protocol packages hold TypeScript and Python at
behavioural parity, because two implementations of a specification are what make
it a specification. For a TypeScript consumer the tables come through a Parquet
or CSV export, from `Frames.to_csv` or pandas' writers, and the charts as
Vega-Lite JSON.

## Stages

Each stage ships something a team can use without the ones after it.

### Stage 1: the dataframe layer

[`chap-analytics`](https://github.com/BrightbeamAI/chap/tree/main/packages/chap-analytics)
projects a chain to tables, loaded from a live coordinator, a SQLite file, a
JSON export or an HTTP endpoint, with every column declared with its dtype and
provenance. It does the work that otherwise gets done in every notebook, such as
parsing `confidence` from its decimal-string wire form, keeping review passes
apart, reconstructing the corrected artefact from the patch, and marking the
rows whose id had to be inferred from the order of events.

The tables shipped in 0.1.0. Version 0.2.0 added two columns for the assurance
row of the table above, `events.signed` (the envelope carried a signature) and
`events.scitt_submitted` (the entry fell within a range submitted with
`audit.submit_to_scitt`). A coordinator from 0.3.0 keeps no submission on the
log, so on its logs the second is false for every entry. Version 0.2.1 added the
`refusals` table, for the refused calls a coordinator records, and 0.2.2 reads
the TypeScript coordinator's store as well.

### Stage 2: the decision layer

`chap_analytics.stats` returns tidy frames, one row per group, with the
estimate, its interval, its sample size and a `sufficient` flag.
`chap_analytics.charts` turns each into a Vega-Lite specification, and
`chap_analytics.briefs` turns each into a short text with the numbers filled in
and the decision it informs stated.

It shipped in 0.2.0 as ten slices. In order they were the rates with the refine
and reverse split, patch paths, calibration, time to decision, promotion
readiness, reviewer agreement, whispers and handoffs, chain assurance, the
graph, and drift. Each was complete by itself, with the statistic, its chart,
its brief, a worked example on the sample week, and tests against generated
chains whose truth is known.
[The methods](./packages/chap-analytics/docs/methods.md) define every statistic.

Statistics use numpy and pandas only. Altair and `vl-convert` are an optional
extra, `chap-analytics[viz]`, and networkx is another, `chap-analytics[graph]`,
so the tables and statistics install without either.

Version 0.2.6 split the wait for a decision into the time before a reviewer
opened the review and the time they took after that, on logs from
chap-coordinator 0.3.5.

### Stage 3: the report

`chap_analytics.report` assembles the slices into one standalone HTML file, with
a headline for each decision that has a number, a section for each decision, and
a selector that opens the lineage of any task. It is built from the same
`Frames` object a notebook uses, so it can be built again from the chain at any
time. The rows behind every chart are embedded without artefact content, and the
page recomputes each statistic in the browser with the same arithmetic the
library uses. It shipped in 0.2.0, and
[the report guide](./packages/chap-analytics/docs/report.md) describes the page.

### Stage 4: watching a live workspace

`chap_analytics.watch` reads `audit.read` incrementally from a sequence cursor,
projects the chain again, and regenerates the report on a schedule, with the
briefs available on demand. The CUSUM in the decision table runs here with a
declared false-alarm rate, so a prompt or model change can be judged within
days, well before the quarter ends. An alarm names the metric, the window and
the tasks that moved it, and a callback hook lets a deployment route it to
wherever its alerts go.

It shipped in 0.2.0 as `Watcher`, over HTTP, an in-process coordinator, or any
callable that returns entries from a sequence number.

### Stage 5: exports

These shipped in 0.2.0 as `chap_analytics.export`:

- Evaluation cases in the shape harnesses expect, with the input, the agent's
  output, the output a person corrected, and the rationale
- Prompt-revision candidates, which are the override clusters most worth
  addressing, ranked by frequency and by refine or reverse
- Routing-policy calibration, with thresholds fitted to observed outcomes and
  the reliability table that justifies them

### Stage 6: models

A Rasch-style item-response model separates how strict a reviewer is from how
good the work was. It needs more data than most workspaces hold in their first
months, so it declines to fit below its minimum and says which minimum it fell
short of.

It shipped in 0.2.0 as `chap_analytics.models`, in numpy, with the fit checked
against generated workspaces whose strictness and quality are known.

### Ledgers

`chap_analytics.ledgers` reads the record into five ledgers, of decisions,
judgements, overrides, outcomes and failures, with one row for each signal. Each
row names its entry and can be checked against the record. Read across months,
they show which reasons recur, which judgements foretell the decisions after
them, and which decisions later outcomes overturn. They shipped in 0.3.0, and
[the ledgers guide](./packages/chap-analytics/docs/ledgers.md) describes them.

## Testing the layer

Statistics are checked against synthetic chains with known truth. A generated
week with a fixed override rate has to produce an interval that covers it, a
generated set of confidence values with a known miscalibration has to produce
the matching reliability curve, and a censored latency set has to reproduce its
survival function. Graph statistics are checked the same way. A generated
workspace with one reviewer deciding everything for one agent has to report that
concentration, and a generated path with no person's decision on it has to be
listed as uncovered. Every chart specification is compiled and rendered by the
Vega-Lite runtime the package ships. The report is checked to be self-contained,
every resource inlined, and its in-browser arithmetic is checked against the
library's. Both notebooks are executed in the suite.

## Protocol gaps the analytics expose

Building the projection is the cheapest way to discover what CHAP records
lightly. Each gap below becomes a specification proposal once the analytics show
it matters.

Separating a hard task from a weak agent rests on the model in stage 6. A
`difficulty` routing hint would make it a direct measurement.

A decision's `ts` minus the review's `requested_at` is elapsed time, and a
reviewer who answers after three days may have spent ninety seconds. Part of
this gap has closed. From chap-coordinator 0.3.5 a desk records
`review.acknowledge` when a reviewer opens a review, and chap-analytics 0.2.6
measures the time before that and the time after it. Claims about reviewer
diligence still need more, because a review can stay open on a screen nobody is
reading.

Every analysis attributes a decision to an artefact, and that attribution
assumes the decider saw what the chain says they saw. A decision can carry the
digest of the artefact it settles ([CEP-001](./ceps/CEP-001.md)), which binds it
to the content. Nothing on the chain says how that content was shown.

The server returns the id of a task, whisper, deliberation or handoff in the
result, and the audit log records envelopes. Anything acted on later is
recoverable, because the acting envelope names it, and the protocol's
constraints settle more. A lapse concerns a whisper whose deadline had passed, a
vote comes from an invited participant, and an acceptance from the named
recipient. Read from envelopes alone, a share of task, whisper, handoff and
deliberation rows can only be identified by the order of events, and those rows
are marked. Recording the minted id in the audit entry beside the envelope would
make identification exact for all of them. The
[CHAP roadmap](./ROADMAP.md#04-one-message-format-and-one-audit-chain) plans it
for 0.4.
