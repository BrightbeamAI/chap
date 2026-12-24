"""
Build and execute examples/chap_analytics_walkthrough.ipynb.

The notebook is generated from this file so its prose and code live in one
reviewable place, and executed so the committed copy shows real output.

    python examples/build_notebook.py            # write and execute
    python examples/build_notebook.py --no-run   # write only
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

HERE = Path(__file__).resolve().parent
TARGET = HERE / "chap_analytics_walkthrough.ipynb"

CELLS: list[tuple[str, str]] = []


def md(text: str) -> None:
    CELLS.append(("markdown", text.strip("\n")))


def code(text: str) -> None:
    CELLS.append(("code", text.strip("\n")))


# --------------------------------------------------------------------------
md("""
# From CHAP envelopes to decisions

A CHAP coordinator keeps a log of what people and agents do together in a
workspace. Every task, draft, approval, correction, question, handoff and vote
is an entry on it. Each entry holds the JSON-RPC envelope as the caller sent
it and, where the coordinator chains its log, the hash of the entry before.

`chap-analytics` reads that log. This notebook follows one week at a support
desk from the raw envelopes to the tables, the statistics and the charts. It
then does the same with a quarter of work, which holds enough decisions for
the intervals to narrow. Along the way it shows what an MCP client can recover
with `audit.read` alone, how the tables mark a row they had to infer, and how
to keep the content of the work out of the analysis.

Everything runs against a real coordinator. `chap_analytics.sample` generates
the week, so the numbers reflect the coordinator that is installed and are the
same for the same seed. The people, the tickets and the replies are invented.
""")

md("""
## Setup

The package depends on `pandas` and `numpy`. Generating the sample week runs a
coordinator in this process, which needs `chap-coordinator` as well. The
charts carry an SVG picture where `vl-convert` is installed. This installs all
of them:

```bash
pip install 'chap-analytics[coordinator,viz]'
```
""")

code("""
import json
import pandas as pd

from chap_analytics import Chain, frames, from_coordinator, describe, redact_artefacts
from chap_analytics.sample import WORKSPACE, support_desk_coordinator

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 30)

coord = support_desk_coordinator(seed=7)
""")

md("""
## 1. The envelopes

Any client can ask a coordinator for its log with `audit.read`, and an MCP
client can too. Each entry has its position in the log (`seq`), the time the
coordinator accepted it (`arrived`), and the envelope, with its method and the
request parameters as the caller sent them. This coordinator chains its log,
so each entry also has the hash that links it to the one before (`prev_hash`).
The entry of a call that made something, such as a task, names its id (`made`).
When the coordinator records a refused call, the entry holds it under
`request`, with an `outcome` beside it. The code below reads the call from
either key.

The sample coordinator runs on a deterministic clock, so `arrived` is an
artificial timeline. The sender stamps a `ts` into every envelope, and the
week runs on those.
""")

code("""
result = coord.dispatch({
    "jsonrpc": "2.0", "id": "read", "method": "audit.read",
    "params": {"workspace": WORKSPACE, "from": "human:maya"},
})
entries = result["result"]["entries"]
print(f"{len(entries)} entries in the log")
calls = [e.get("envelope") or e["request"] for e in entries]
pd.Series([c["method"] for c in calls]).value_counts().rename("count").to_frame()
""")

md("""
Three entries show what the log holds. A `task.create` names the work, who is
to do it and the routing hints it arrived with. A `review.request` carries the
artefact under review. A `decide.override` carries the JSON Patch (RFC 6902)
the reviewer applied, with their reason, their tags and the policies they
cited.

The coordinator returns a new id, such as a task's, in the result of the call
that made it. The log records the call and leaves out the result, so a task's
id first appears in the log when a later envelope acts on it. Section 7 comes
back to this.
""")

code("""
def first(method):
    return next(e for e in entries if e.get("envelope", {}).get("method") == method)

for method in ("task.create", "review.request", "decide.override"):
    entry = first(method)
    print(f"seq {entry['seq']}  arrived {entry['arrived']}  prev_hash {entry.get('prev_hash')}")
    print(json.dumps(entry["envelope"]["params"], indent=1), "\\n")
""")

md("""
## 2. A `Chain`

A `Chain` is the history of one workspace. It holds the envelopes and, where
the source had it, the state the server kept. Four loaders return one:

```python
from chap_analytics import from_sqlite, from_url, from_json, from_coordinator

from_sqlite("./chap.db", workspace="wsp_support")     # the coordinator's SQLite file
from_url("http://localhost:8080/chap", "wsp_support") # a running coordinator, via audit.read
from_json("export.json")                              # an audit.read result, a bare entry list, or a snapshot
from_coordinator(coord, workspace="wsp_support")      # a Coordinator object in this process
```

A SQLite file or a live coordinator carries a snapshot of the workspace beside
the log, and `audit.read` carries the log. `chain.has_state` says which you
have, and the tables say what that changes. The next cell builds one of each,
and section 7 compares them. This notebook runs no HTTP server, so it builds
the second chain from the `audit.read` result.
`support_desk(envelopes_only=True)` does the same in one call.
""")

code("""
with_state = from_coordinator(coord, workspace=WORKSPACE)
envelopes_only = Chain(workspace=WORKSPACE, events=entries, state=None, source="audit.read")

print(with_state)
print(envelopes_only)
print()
print(with_state.summary())
""")

md("""
## 3. `frames()`

`frames(chain)` replays the envelopes once into an index of what happened, and
every table is a view of that index. Because the tables come from the
envelopes, `audit.read` alone is enough to build them. The artefact under
review arrives on `review.request` and the patch on `decide.override`, so the
log holds the work before and after every correction. The snapshot adds what
the server computed, which is the outcome of each deliberation and routing
decision.
""")

code("""
f = frames(with_state)
print(f.summary())
""")

md("""
## 4. What a column promises

`schema.py` declares every column, with its dtype and where its value comes
from, and `frames()` holds the tables to it. Each table has exactly the
declared columns, in that order and with those dtypes. A column with no value
in the source is present and null, so your code can name any column whatever
the chain came from.

A value comes from one of four places:

| Provenance | Meaning |
|---|---|
| `envelopes` | Read from a request parameter. |
| `state` | Computed by the server and carried in the snapshot. Null from `audit.read` alone. |
| `replay` | Derived by replaying the envelopes. Available from either source. |
| `derived` | Computed from other columns, such as a count, a duration, a flag or a label. |

`print(describe())` shows every table. The cell below prints the `tasks` block.
""")

code("""
blocks = describe().split("\\n\\n")
print(next(b for b in blocks if b.startswith("tasks")))
""")

md("""
## 5. The tables

`schema.py` says what one row of each table is. The sections below show the
first rows of each table, its dtypes, and the columns to know first.
""")

md("""
### `events`, one row per log entry

This is the log as a table. Every other table is built from these rows, so you
can check a count in another table against a count here. `ts` is the time the
sender gave and `arrived` is the coordinator's. `actor_kind` is the URI scheme
of whoever made the call.
""")

code("""
f.events.head(8)
""")

code("""
f.events.dtypes.to_frame("dtype")
""")

md("""
### `tasks`, one row per task

This table says what became of each task. The lifecycle columns come from
replaying the changes of state, so they hold from envelopes alone.

- `outcome` says how the task ended. Where a review settled it, the value is
  the decision that settled the last pass, which is `approved`, `overridden`,
  `rejected` or `abstained`. Otherwise it is the state the task reached, one
  of `escalated`, `cancelled`, `superseded`, `declined`,
  `completed_after_rejection`, `completed_bypassing_review`,
  `completed_without_review` and `open`.
- `settled` is false for a task that was still running when the chain was
  read, and its `lifetime_s` is null.
- `n_reviews` counts review passes. A task sent back for revision is reviewed
  again, and each pass judges its own artefact.
- `confidence` is the agent's confidence in its draft, read into a float from
  the decimal string on the wire.
- `id_certain` and `assignee_certain` say how sure the table is about the row.
  Section 7 explains them.
""")

code("""
f.tasks[["task_id", "kind", "assignee", "state", "outcome", "settled", "lifetime_s",
         "n_reviews", "n_decisions", "confidence", "criticality", "id_certain"]].head(10)
""")

code("""
f.tasks.dtypes.to_frame("dtype")
""")

md("""
### `decisions`, one row per approval, rejection, override or abstention

Questions about reviewers start here. `review_index` says which pass on the
task a decision belongs to, `is_final` says whether it settled that pass, and
`latency_s` runs from the opening of that pass. `is_final` follows the
coordinator's rule. Under `quorum:2` the second approval settles the review,
and under `all_approve` the approval of the last named reviewer does.
""")

code("""
f.decisions[["task_id", "reviewer", "kind", "rule", "review_index", "decision_index",
             "is_final", "latency_s", "request_revision", "tags"]].head(10)
""")

code("""
f.decisions.dtypes.to_frame("dtype")
""")

md("""
### `overrides`, one row per correction

Each row says what a person changed in the agent's draft and why. `based_on`
is the artefact the reviewer saw, taken from the review request. `result` is
that artefact with the patch applied, as the coordinator applies it. Both are
available from `audit.read` alone. `intent_preserved` is the reviewer's answer
to whether the edit kept the draft's decision.
""")

code("""
cols = ["task_id", "reviewer", "rationale", "tags", "policy_refs", "intent_preserved",
        "n_ops", "op_kinds", "paths", "top_path", "confidence"]
f.overrides[cols].head()
""")

code("""
first_override = f.overrides.iloc[0]
print("before:", json.dumps(first_override["based_on"]))
print("after: ", json.dumps(first_override["result"]))
""")

md("""
### `patch_ops`, one row per JSON Patch operation

An override can change several fields, and this table has a row for each
change. Group it by `top_path` to see which field reviewers correct most.
""")

code("""
f.patch_ops.head()
""")

md("""
### `participants`, one row per participant

This table lists who took part and counts what each of them did.
""")

code("""
f.participants
""")

md("""
### `deliberations` and `votes`

The first table has the group decisions and the second has each vote. The
server works out `outcome` when a deliberation closes, so it comes from the
snapshot and is null from `audit.read` alone. `turnout` is the votes cast over
the participants invited.
""")

code("""
f.deliberations[["question", "opener", "rule", "n_participants", "n_votes",
                 "n_yea", "n_nay", "turnout", "outcome", "id_certain"]]
""")

code("""
f.votes[["voter", "vote", "ts", "veto_invoked"]]
""")

md("""
### `whispers`, one row per question with a deadline

An agent can ask a person a question, with a deadline and the answer it will
use if none comes. `state` is what the coordinator holds, which is `pending`,
`answered` or `lapsed`. `lapsed` is true where the deadline passed before an
answer arrived, or where the coordinator announced the lapse and applied the
default. When many questions lapse, the agents are asking people who are away
or busy.
""")

code("""
f.whispers[["question", "asker", "deadline_ms", "answered", "answered_by", "answer",
            "state", "lapsed", "response_s", "id_certain"]]
""")

md("""
### `handoffs`, one row per proposed handoff

`resolution` is `accepted`, `declined` or `open`. A handoff offered to a group
stays open when one member declines, because another may still take it.
""")

code("""
f.handoffs[["proposer", "recipient", "n_tasks", "resolution", "resolved_by",
            "n_accepted", "response_s", "id_certain"]]
""")

md("""
### `routing`, one row per routing decision

This table records what the routing policy chose and why, in a workspace that
runs `routing/1.0`. The support desk does without that profile, so the table
is empty here and still has every declared column.
""")

code("""
print(len(f.routing), "rows")
f.routing.dtypes.to_frame("dtype")
""")

md("""
## 6. What the tables answer

Each answer in this section is a count or a median. One week is a small
sample, and section 10 adds the intervals.
""")

md("""
### How did the week end?

The overridden share says how often people corrected the agent.
""")

code("""
drafts = f.tasks[f.tasks["kind"] == "draft_reply"]
drafts["outcome"].value_counts().rename("tasks").to_frame()
""")

md("""
### What do reviewers keep correcting, and why?

The field corrected most is the first place to look in the output. The top tag
suggests what to change in the prompt.
""")

code("""
f.patch_ops["top_path"].value_counts().rename("corrections").to_frame()
""")

code("""
f.overrides.explode("tags").groupby("tags").size().rename("overrides").sort_values(ascending=False).to_frame()
""")

md("""
### Did the edit refine the draft or reverse it?

A refinement keeps the draft's decision and changes how it is expressed or
supported. A reversal replaces the decision. A reviewer may leave the flag
out, and the table counts those too.
""")

code("""
(f.overrides["intent_preserved"].map({True: "refined", False: "reversed"})
 .value_counts(dropna=False).rename("overrides").to_frame())
""")

md("""
### Does the agent's confidence mean anything?

If it does, the overridden drafts are the less confident ones. A week holds
enough for two medians, and section 11 draws the reliability diagram for a
quarter.
""")

code("""
judged = drafts[drafts["outcome"].isin(["approved", "overridden"])]
judged.groupby("outcome")["confidence"].agg(["count", "median", "min", "max"]).round(2)
""")

md("""
### What did each reviewer do?

The table gives each person's decisions, corrections and abstentions, with the
median time from a review opening to their decision.
""")

code("""
league = f.participants[f.participants["kind"] == "human"][
    ["participant", "n_decisions", "n_overrides", "n_abstentions"]].set_index("participant")
league["median_minutes"] = (f.decisions.groupby("reviewer")["latency_s"].median() / 60).round(0)
league
""")

md("""
### How long did a decision take?

The chain records the time from a review opening to its decision, which
includes the hours when nobody was looking. The tasks still open at the end of
the week are left out.
""")

code("""
final = f.decisions[f.decisions["is_final"]]["latency_s"] / 60
print(f"{len(final)} reviews settled, with a median of {final.median():.0f} min and a 90th percentile of {final.quantile(0.9):.0f} min")
print(f"{int((~f.tasks['settled']).sum())} tasks still open and left out of the figures above")
print(f"{int((f.tasks['n_reviews'] > 1).sum())} task(s) sent back and reviewed again")
print()
print("Every task, by how it ended:")
print(f.tasks["outcome"].value_counts().to_string())
print("(the three completed_without_review are the replies handed to Sam, who wrote them by hand)")
""")

md("""
## 7. The same tables from `audit.read` alone

An MCP client has the envelopes and no snapshot. Everything above works from
them, with two exceptions that the tables mark.

The server computes the outcome of a deliberation and of a routing decision.
Their provenance is `state`, and from envelopes alone they are null.

A `task.route` call names the assignee it chose in its result. From envelopes
alone the task keeps the assignee it had before, and `assignee_certain` is
false. The flag is also false where an acceptance moved a task and the offer
it belongs to had to be inferred.

The ids need no snapshot. From `chap-coordinator` 0.3.7 the entry of a call
that made something with an id names it, so the tables know which task each
`task.create` made.
""")

code("""
g = frames(envelopes_only)
print(g.summary())
""")

code("""
comparison = pd.DataFrame({
    "with state": f.tasks["outcome"].value_counts(),
    "from envelopes": g.tasks["outcome"].value_counts(),
}).fillna(0).astype(int)
comparison
""")

md("""
An older log holds the call and leaves out the id, which the coordinator
returned in its answer. The projection then works out which call made each id.
The times settle most of them, because an id begins with the millisecond it was
made in and the entries on either side of the call say when they arrived. The
protocol settles others. A lapse concerns a whisper whose deadline had passed,
an answer comes from someone the question was put to, a vote comes from an
invited participant, and the named recipient accepts a handoff. What is left
goes by the order of events, and `id_certain` is false wherever a second call
could have made the id.

The next cell reads this week as an older coordinator would have written it.
The sample's clock is artificial, so here the times say nothing about the ids
and the order of events settles about half of the tasks.
""")

code("""
older = [{k: v for k, v in entry.items() if k != "made"} for entry in entries]
h = frames(Chain(workspace=WORKSPACE, events=older, state=None, source="before 0.3.7"))

pd.DataFrame({
    name: {"rows": len(g[name]), "certain": int(g[name]["id_certain"].sum()),
           "certain in an older log": int(h[name]["id_certain"].sum())}
    for name in ("tasks", "whispers", "deliberations", "handoffs")
}).T
""")

md("""
When you study single tasks in an older log, filter to the rows that are
certain. The counts hold either way.
""")

code("""
sure = h.tasks[h.tasks["id_certain"]]
sure[["task_id", "kind", "outcome", "confidence", "criticality"]].head()
""")

md("""
## 8. Redaction

An artefact holds whatever the agent was working on. Pass a redactor, and it
sees every artefact before anything reaches a table. That covers the inputs
and outputs of tasks, the artefact under review and the corrected one, the
values a patch writes, the free-text answers and defaults of whispers, the
input of a task that replaces another, and the copies a snapshot holds.
Counts, tags, policy references, patch paths and the reviewers' reasons stay,
so the analyses above still run.
""")

code("""
redacted = frames(from_coordinator(coord, workspace=WORKSPACE, redact=redact_artefacts))

print("override count intact:", len(redacted.overrides) == len(f.overrides))
print("patch paths kept:     ", sorted(redacted.patch_ops["top_path"].unique()))
print("tags kept:            ", sorted(redacted.overrides.explode("tags")["tags"].unique()))
print("based_on redacted:    ", redacted.overrides.iloc[0]["based_on"])
print("rationale kept:       ", redacted.overrides.iloc[0]["rationale"])
""")

md("""
## 9. Export

`Frames` iterates as `(name, table)` pairs, `as_dict()` gives the tables by
name, and `to_csv(directory)` writes one file per table. CSV turns an artefact
or a list of tags into text. To keep them as structures, write each table with
`to_parquet` or `to_pickle`.
""")

code("""
import os
import tempfile

out = tempfile.mkdtemp()
paths = f.to_csv(out)
for path in paths:
    print(f"{os.path.getsize(path):>7} bytes  {os.path.basename(path)}")
""")

md("""
## 10. Statistics and briefs

`chap_analytics.stats` answers the questions a team asks about an agent under
review. Each answer is a table with the estimate, its interval, the count
behind it and a `sufficient` flag. `chap_analytics.briefs` puts each answer
into a sentence, with the decision it supports.

The counts in one week are small. Every rate below carries a Wilson interval,
and `sufficient` is false where the count is under the minimum the statistic
asks for.
""")

code("""
from chap_analytics import stats, briefs

stats.rates(f)[["n", "approve_rate", "override_rate", "override_low", "override_high", "reject_rate", "sufficient"]]
""")

code("""
stats.rates(f, by="reviewer")[["reviewer", "n", "override_rate", "override_low", "override_high", "sufficient"]]
""")

code("""
for b in briefs.everything(f):
    print(f"{b.title}\\n  {b.headline}\\n  -> {b.decision}\\n")
""")

md("""
A quarter of work gives more to go on. `chap_analytics.sample.synthetic`
generates a workspace from rates you state, so you can check a statistic
against the truth that produced it. In this one people correct about 15% of
the work for most of the period and more of it after task 340. A quarter of
the tasks go to a quorum, one reviewer is stricter than the others, and there
are questions and handoffs.
""")

code("""
from chap_analytics.sample import synthetic

q = frames(synthetic(7, tasks=420, days=70, override_rate=0.15, reject_rate=0.02, refine_share=0.55,
                     quorum_share=0.25, agreement=0.85, whisper_rate=0.15, handoffs=10, open_share=0.04,
                     drift=(340, 0.40), strictness=(0.08, 0.0, -0.06)))
print(q.summary())
""")

code("""
for b in briefs.everything(q):
    print(f"{b.headline}\\n  -> {b.decision}\\n")
""")

md("""
You can call each statistic by itself. The promotion table starts from a Beta
posterior over the share of the agent's work that people reverse or reject,
and gives the probability that the share is under the bar. You can read that
probability at any count. The sequential test below it says when you have seen
enough to stop.
""")

code("""
stats.promotion(q, threshold=0.10)[["assignee", "n", "against", "posterior_mean", "low", "high", "p_below_threshold", "sufficient"]]
""")

code("""
seq = stats.sequential(q, p0=0.10, p1=0.25)
seq[["i", "against", "llr", "verdict"]].tail(3)
""")

md("""
## 11. The charts

Every statistic has a chart. Each chart is a Vega-Lite specification, a plain
dictionary with its data inside. A notebook draws it, `Chart.save` writes it
to SVG or PNG, and the report embeds it. `charts.everything` builds them all
from one `Frames`.
""")

code("""
from chap_analytics import charts

pictures = charts.everything(q)
sorted(pictures)
""")

code("""
pictures["rate_over_time"]
""")

code("""
pictures["cusum"]
""")

code("""
pictures["patch_heatmap"]
""")

code("""
pictures["promotion"]
""")

md("""
A reliability diagram compares the confidence an agent reports with how often
people accept its work. The generator behind this one draws each acceptance
from the confidence the agent reported, so the curve should follow the
diagonal.
""")

code("""
calibrated = frames(synthetic(11, tasks=420, days=70, outcome_model="calibrated", quorum_share=0.25))
charts.everything(calibrated)["reliability"]
""")

md("""
## 12. The log as a graph

The same log reads as a graph. Its nodes are the participants, tasks, review
passes, artefacts, decisions, whispers, deliberations and handoffs, and its
edges are the envelopes that join them. The types are fixed, and the diagram
below is drawn from their declarations.
""")

code("""
from chap_analytics import graph

graph.ontology_svg()
""")

md("""
Two views use the graph. The lineage of a task shows everything that led to
it, in time order, with a lane for each participant. The collaboration graph
shows the people and agents of a workspace and the work that passed between
them.
""")

code("""
escalated = f.tasks[f.tasks["supersedes"].notna()]["task_id"].iloc[0]
graph.lineage_table(f, escalated)[["ts", "actor", "action", "node_type", "label"]]
""")

code("""
pictures["collaboration"]
""")

code("""
graph.concentration(q)
""")

code("""
cov = graph.coverage(q)
print(f"{cov.attrs['covered']} of {cov.attrs['shipped']} shipped outcomes had a person on the path")
graph.duties(q)
""")

md("""
## 13. The report

`report.write` puts all of it into one HTML file, with headline cards, filters
and a section per question that holds its charts and its brief. The file
carries the Vega runtime and the rows behind every chart, so it opens from a
file share with no network. When a reader filters it, the browser recomputes
each statistic with a JavaScript copy of the functions above, and a test
compares the two.
""")

code("""
from chap_analytics import report

path = report.write(q, os.path.join(out, "quarter.html"), title="Synthetic workspace, one quarter")
print(f"{os.path.getsize(path) / 1024:.0f} KB at {path}")
""")

md("""
## 14. Exports and models

`chap_analytics.export` writes the log in the shapes other tools take. It
gives an evaluation case for each corrected task, the groups of corrections
most worth a change to the prompt, and the confidence threshold that reaches
an acceptance rate you choose. `chap_analytics.models` separates how strict a
reviewer is from how good the work was, and declines to fit when it has too
few decisions.
""")

code("""
from chap_analytics import export, models

cases = export.evaluation_cases(f)
cases[["task_id", "kind", "reviewer", "intent_preserved", "rationale"]].head()
""")

code("""
export.prompt_revision_candidates(q, top=5)[["task_kind", "top_path", "tag", "n", "reversing_share", "priority"]]
""")

code("""
export.routing_calibration(calibrated, target_acceptance=0.85)["threshold"]
""")

code("""
m = models.reviewer_severity(q)
m[["unit", "role", "estimate", "se", "n", "accept_share"]] if m.attrs["fitted"] else m.attrs["reason"]
""")

md("""
## Where next

The [package README](https://github.com/BrightbeamAI/chap/tree/main/packages/chap-analytics)
covers the loaders, the schema and the question of identity in full. Its
`docs` folder states what each method assumes and the count it needs.

`chap_analytics.watch.Watcher` polls a live workspace, writes the report again
and raises an alarm when the correction rate moves. The
[roadmap](https://github.com/BrightbeamAI/chap/blob/main/ANALYTICS_ROADMAP.md)
says what comes next.
""")


def build() -> nbformat.NotebookNode:
    nb = new_notebook()
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    nb.metadata["language_info"] = {"name": "python"}
    for kind, text in CELLS:
        nb.cells.append(new_markdown_cell(text) if kind == "markdown" else new_code_cell(text))
    return nb


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--no-run", action="store_true", help="write the notebook and skip execution")
    args = parser.parse_args(argv)

    nb = build()
    if not args.no_run:
        from nbclient import NotebookClient
        NotebookClient(nb, timeout=300, kernel_name="python3", resources={"metadata": {"path": str(HERE)}}).execute()
    nbformat.write(nb, str(TARGET))
    print(f"wrote {TARGET.relative_to(HERE.parent)} ({len(nb.cells)} cells)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
