# The report

`chap_analytics.report` puts every decision in the README's
[decision table](../README.md#what-the-chain-makes-decidable) into one HTML
file. It opens from disk or a file share with no network, and its cards and
charts recompute in the browser as the reader filters.

```python
from chap_analytics import from_sqlite, frames, report

f = frames(from_sqlite("./chap.db", workspace="wsp_support"))
report.write(f, "support.html", title="Support desk, Q2")
```

`write` takes the keyword arguments of `build`, which are `title`, `threshold`
(the promotion bar, 10% by default), `freq` (the period for the rate over time,
weekly by default) and `rationales` (whether reviewers' rationales are
embedded, true by default).

[`example_report.html`](example_report.html) is the report on a synthetic
workspace of 430 tasks, and the picture shows the top of it. Download it and
open it in a browser to try the filters.

<p align="center">
<img src="images/report.png" alt="The report on a synthetic workspace. The filters run along the top. Below them are thirteen cards, each with a figure, the sample behind it and what to do about it, and then the first chart, which shows how often reviewers changed the agent's work over the quarter." width="900">
</p>

## What is on the page

The header carries the title (which names the workspace unless you give one),
the counts of accepted entries, tasks and decisions, the period the tasks
cover, and where the chain was read from.

The filter bar carries a date range, task kind, agent, reviewer, mode and tag.
Every chart, every headline card and the open queue answer to it, and a line
under the bar states the scope in words. The date range filters on when a task
settled, or on when it was created where it has not settled. The reviewer
filter keeps the tasks that reviewer settled, and the tag filter keeps the
tasks whose settling decision carried that tag.

Each decision in the table that has a number gets a headline card, which shows
the figure and the sample behind it, with an interval for corrections and for
promotion. On the unfiltered page the card also shows the decision line from
its section's brief, so the two agree. A figure is green where the finding is
reassuring, amber where it asks for attention and red where it asks for action,
and it is drawn faint where it rests on too few rows to read. Clicking a card
scrolls to its section.

Each decision then has a section with its question, its charts and the brief in
full, which is the headline, a paragraph of context, and the decision the
numbers support. The sections come in this order:

1. how often the agent's work is changed
2. where the corrections land
3. whether confidence can be trusted
4. whether an agent is ready to promote
5. how long decisions take
6. whether reviewers agree
7. whether agents get answers
8. whether handoffs are accepted
9. whether the record holds up
10. whether the correction rate has moved
11. who carries the reviewing, with the coverage and separation-of-duties
    findings beside the collaboration graph

A click on a cell of the correction heatmap lists the overrides behind it, with
who corrected what, when, and the rationale they gave. Under the latency
section, the open queue lists the oldest 25 reviews still waiting. At the end
of the page, the lineage selector opens the history of any task as a swimlane.
The lineage and the layout of the collaboration graph are drawn from the whole
chain and do not change with the filter.

Brushing the time axis of the rate-over-time chart sets the date range.

## How it is built

The file is one template with five parts inlined:

- the Vega, Vega-Lite and vega-embed runtimes the package ships in
  `chap_analytics/_vendor`
- `stats.js`, a JavaScript mirror of the library's statistics
- `report.js`, the page logic
- the stylesheet
- a JSON payload

The payload holds the row-level tables the statistics need, which are tasks,
decisions, overrides, patch operations, review passes, whispers, handoffs, the
events and recorded refusals reduced to what the assurance chart reads, the
collaboration edges with their layout and centrality, and the lineage rows of
every task. It also holds the chart specifications as `charts.everything`
produced them, the briefs as `briefs.everything` produced them, and a lookup
table of CUSUM decision intervals, simulated in Python at 0.02 steps of
baseline rate. The browser takes the nearest entry to re-tune the drift chart
for a filtered baseline.

On a filter change the page selects the rows in scope, recomputes each
statistic with `stats.js`, replaces the data in the chart's specification, and
embeds the chart again. `stats.js` mirrors the functions the page recomputes,
which are Wilson intervals, the incomplete beta function for the promotion
posterior, the period bucketing, the Kaplan-Meier estimator with Greenwood
bounds, Fleiss' and Cohen's kappa on review passes, the sequential test, the
CUSUM, and the graph statistics for coverage, concentration and duties. A test
runs `stats.js` under Node on the tables the report embeds and compares its
numbers with the Python functions, so a filtered view in the browser gives the
answer a notebook would. The briefs are the Python text for the whole chain.
They stay as written under a filter, and a line under each section's brief says
so.

`report.embedded_data(f)` returns the payload's tables, which is also what that
test feeds to the browser statistics.

## What stays out

Artefact content never enters the file. Task inputs and outputs, the artefact
under review, the corrected artefact and the values a patch writes are left out
of the embedded rows, whatever the loader's redaction setting. Patch paths and
operation types are kept, since they are the analysis, and so are tags and
policy references. Rationales are kept by default, and `rationales=False`
leaves them out of a report that will travel further than the reviewers' words
should. The question a whisper or a deliberation asked is kept as the label of
its node in the lineage view, and a deployment that needs it removed strips the
field before loading.

## Size

A report for the sample week is around a megabyte, most of it the runtime. The
payload grows with the chain at a few kilobytes per task, and the largest part
of it is each task's lineage rows. Three months of a busy workspace, with a few
hundred tasks, come to a file of two or three megabytes.

## Regenerating it

To change a report, build it again from its `Frames` object.
`chap_analytics.watch.Watcher` regenerates one on a schedule from a live
workspace:

```python
from chap_analytics import watch

w = watch.Watcher("http://localhost:8080/chap", "wsp_support", report_path="support.html")
w.run(interval_s=300)
```

Each poll reads what is new from `audit.read`, projects the chain again, checks
the drift chart, and rewrites the file.
