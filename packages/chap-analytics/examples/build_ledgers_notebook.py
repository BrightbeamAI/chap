"""
Build and execute examples/ledgers_walkthrough.ipynb.

The notebook is generated from this file so its prose and code live in one
reviewable place, and executed so the committed copy shows real output. With
``vl-convert-python`` installed, the ``viz`` extra, each chart is saved as SVG
beside its specification, so the notebook shows its charts on GitHub too.

    python examples/build_ledgers_notebook.py            # write and execute
    python examples/build_ledgers_notebook.py --no-run   # write only
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

HERE = Path(__file__).resolve().parent
TARGET = HERE / "ledgers_walkthrough.ipynb"

CELLS: list[tuple[str, str]] = []

#: The pictures docs/build_ledger_story.py draws, as the repository serves them.
PICTURES = "https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images"


def md(text: str) -> None:
    CELLS.append(("markdown", text.strip("\n")))


def code(text: str) -> None:
    CELLS.append(("code", text.strip("\n")))


# --------------------------------------------------------------------------
md(f"""
# Ledgers from a CHAP record

![Animation: the work in a CHAP workspace lands in one record, five ledgers come from that record, and the ledgers show patterns that point to changes in the work]({PICTURES}/ledgers-story.gif)

*The animation is drawn from the synthetic sample of contributions to
[TheIntelligenceRadar.com](https://theintelligenceradar.com) that
`sample.intelligence_radar()` generates.*

People, agents and services work on shared tasks in a CHAP workspace. The CHAP
record holds every decision, judgement and correction they make together with
its reason, and it keeps them in order and hash-linked.
`chap_analytics.ledgers` reads that record into five ledgers. Each ledger holds
one kind of signal with one row for each signal, and every row links back to
its entry in the hash chain. A ledger holds only what the record holds. It
makes many cases readable at once, so patterns that a single decision cannot
show become visible across hundreds of decisions. Those patterns point to what
to change in how the people, agents and services work together.

Each ledger answers one question:

| Ledger | One row for each | The question it answers |
|---|---|---|
| Decision | approval, request for changes, decline, edit or abstention | What do we decide and why? |
| Judgement | rating, piece of advice or vote | What do judgements foretell? |
| Override | edit to the work | What do people change and where? |
| Outcome | later finding about a decision | Which decisions held up later? |
| Failure | failure or call the coordinator refused | What fails and what is held up? |

> The data here is synthetic. `sample.intelligence_radar` generates the CHAP
> record this notebook reads, which represents contributions to The
> Intelligence Radar and their review. The contributors, reviewers, decisions
> and outcomes are all made up, to show what the ledgers read. None of it
> records real contributions or real people.

The notebook tells the story in order:

1. The workspace and its record
2. Five ledgers from one record
3. What each ledger looks like
4. One contribution through the ledgers
5. One row traced back to its entry
6. What the rows carry
7. The decision ledger
8. The override ledger
9. The judgement ledger
10. The outcome ledger
11. The failure ledger
12. Files, a manifest and a daily run
13. A pseudonymised copy

It closes with the five patterns side by side and the change that each pattern
points to.

Everything below runs against a real coordinator. Generating the workspace
needs `chap-coordinator`, and the charts render as pictures with `vl-convert`.
Reading the ledgers needs pandas alone. This command installs both extras:

```bash
pip install 'chap-analytics[coordinator,viz]'
```
""")

code("""
import json
import shutil
import tempfile
from pathlib import Path

import pandas as pd

from chap_analytics import charts, frames, from_sqlite, ledgers, sample, schema

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 20)
pd.set_option("display.max_colwidth", 60)
pd.set_option("display.max_rows", 80)

work = Path(tempfile.mkdtemp(prefix="radar-"))
T = sample.RADAR_TIMELINE
MARKERS = {"guidance v2 released": T["guidance_release"], "model-b in": T["model_change"],
           "model-b withdrawn": T["model_withdrawn"]}
""")

# --------------------------------------------------------------------------
md("""
## 1. The workspace and its record

`sample.intelligence_radar` generates six months of synthetic contributions to
The Intelligence Radar and drives their review against a real coordinator. It
records the workspace into a SqliteStore file, as a desk server keeps it, and
the log into JSON Lines. In the generated review:

- The review desk opens a task for each contribution, and the contributor
  completes it.
- A reviewer or an editor approves it, asks for changes, declines it, or edits
  it and approves the result.
- Specialist reviewers rate the evidence, and a triage agent advises from
  August.
- A monthly edition publishes what was approved, and later editions show which
  labels held.
- The desk and the publisher record what failed.

Some events are planted, so the ledgers have something to find:

- Until review guidance version 2 is released at the end of July, many label
  changes rest on a vendor's benchmark alone.
- A new model goes behind contributors' assistants on 1 September and is
  withdrawn on 12 October.
- One reviewer asks for changes more often than the rest.
""")

code("""
db = work / "radar.db"
sample.intelligence_radar(db=str(db), jsonl=str(work / "radar.jsonl"))
chain = from_sqlite(str(db), workspace=sample.RADAR_WORKSPACE)
print(f"{len(chain)} entries in {chain.workspace}, read back from the store")
print(f"chain head {chain.state['chain_head'][:23]}...")
pd.Series({k: v.strftime("%Y-%m-%d") if hasattr(v, "strftime") else v for k, v in T.items()},
          name="planted").to_frame()
""")

# --------------------------------------------------------------------------
md(f"""
## 2. Five ledgers from one record

![Five ledgers read from one record with example rows and the question each ledger answers]({PICTURES}/ledgers-map.png)

`ledgers.extract` reads the record once and returns the five ledgers. Each
ledger is declared in `schema.py` in the same way as the tables.
`ledgers.RADAR` holds the Radar's conventions. It names the tasks that record
a rating, an outcome, a failure or a proposed change, and the tags and
assessments the Radar uses.
""")

code("""
L = ledgers.extract(chain, ledgers.RADAR)
print(L.summary())
pd.DataFrame({t.name: {"grain": t.grain, "columns": len(t.columns)} for t in schema.LEDGERS}).T
""")

code("""
charts.ledger_volume(ledgers.volume(L, "W"))
""")

# --------------------------------------------------------------------------
md("""
## 3. What each ledger looks like

Each ledger opens with the same columns:

- the row's id
- the entry it reads and that entry's chain link
- when it happened
- who acted and in which role

The columns for each ledger's kind of signal come next. Each ledger closes
with `id_certain` and then eight properties held as flags. The cells below show
the first rows of each ledger with every column, transposed so that each row
reads down a column. `schema.describe(schema.LEDGERS)` says what every column
holds.

### The decision ledger

This ledger has a row for each decision that settles what happens to a piece
of work. The row holds the choice, the version decided, the reason, any answer
to a follow-up question, the tags, the evidence, and who produced the work.
""")

code("""
L.decision.head(3).T
""")

md("""
### The judgement ledger

This ledger has a row for each assessment that informs a decision, such as a
reviewer's rating of the evidence, a triage agent's advice or a vote. The row
names the work it judged and the exact version, its criterion, its assessment,
the reason and the sources.
""")

code("""
L.judgement.head(3).T
""")

md("""
### The override ledger

This ledger has a row for each edit. The row holds who proposed the version
that was replaced and with which assistant, the digests before and after, the
difference as RFC 6902 operations, the reason, and whether the intent
survived.
""")

code("""
L.override.head(3).T
""")

md("""
### The outcome ledger

This ledger has a row for each finding after a decision, such as a label that
held or moved in a later edition, a reader's report or an appeal. The row names
the decision it tests and the days between them.
""")

code("""
L.outcome.head(3).T
""")

md("""
### The failure ledger

This ledger has a row for each failure, such as a contribution the desk found
incomplete, an approved edit that would not apply when the publisher reached
it, or a call the coordinator refused and recorded. The row names the change
it held up.
""")

code("""
L.failure.head(3).T
""")

# --------------------------------------------------------------------------
md("""
## 4. One contribution through the ledgers

The ledgers are read one kind of signal at a time, and together they follow
each piece of work through its life. The table below follows one synthetic
label change, which was picked because it has rows in four of the five ledgers.
The rows appear in the order the record holds them:

1. The triage agent advised on the change, and a specialist rated its evidence.
2. The editor sent it back and answered the follow-up question.
3. Once it was revised, the editor edited it and approved the result.
4. A later edition tested the label.
""")

code("""
d = L.decision
J, O, U = set(L.judgement["object_task"]), set(L.override["task_id"]), set(L.outcome["tests_task"])
told = [tid for tid, rows in d.sort_values("seq").groupby("task_id")
        if tid in J and tid in O and tid in U
        and rows["choice"].iloc[0] == "changes" and rows["answer"].notna().iloc[0]]
story = told[0]
print(f"Contributions with a row in four ledgers and a round of changes: {len(told)}. Following the first.")

def told_as(ledger, rows, what, detail):
    return rows.assign(ledger=ledger, what=what, detail=detail)[["seq", "ts", "ledger", "actor", "what", "detail"]]

j = L.judgement[L.judgement["object_task"] == story]
dd = d[d["task_id"] == story]
o = L.override[L.override["task_id"] == story]
u = L.outcome[L.outcome["tests_task"] == story]
pd.concat([
    told_as("judgement", j, j["actor_kind"].map({"agent": "advice", "human": "rating"}) + ": " + j["assessment"],
            j["reason"]),
    told_as("decision", dd, dd["choice"], dd["reason"].fillna("") + dd["answer"].map(lambda a: f" Answer: {a}" if isinstance(a, str) else "")),
    told_as("override", o, "edited " + o["paths"].map(", ".join), o["reason"]),
    told_as("outcome", u, u["kind"] + ", " + u["verdict"], u["reason"]),
]).sort_values("seq").reset_index(drop=True)
""")

md("""
Each row comes from its ledger and carries every column that the earlier section
shows. Every row names its entry, so the whole story can be checked against the
record, and each row sits in its ledger beside every other case of its kind.
""")

# --------------------------------------------------------------------------
md("""
## 5. One row traced back to its entry

Every row names its entry by `seq` and carries the chain link the record holds
for it. The cell below prints the request for changes from that story, the
entry it reads and the link. The next entry's `prev_hash` carries the same
value.
""")

code("""
row = dd.iloc[0]
entries = {e["seq"]: e for e in chain.events}
print(json.dumps(entries[int(row["seq"])]["envelope"], indent=1))
print()
print("the row's entry_hash:      ", row["entry_hash"])
print("the next entry's prev_hash:", entries[int(row["seq"]) + 1]["prev_hash"])
""")

md("""
`verify()` checks every row against the record. It recomputes each row's link
from its entry in the coordinator's canonical form. It checks every link in
the chain, since a row also reads other entries, such as the version it
decided. It reads every row again from the record and compares every column.
An entry changed after the fact fails, and so does a row edited after it was
read.
""")

code("""
checked = L.verify()
print(f"{int(checked['ok'].sum())} of {len(checked)} rows verify against the record")
""")

# --------------------------------------------------------------------------
md("""
## 6. What the rows carry

Each row carries eight properties as flags. Each flag says whether the record
supplies that property for that row.

| Property | What the record says about the row |
|---|---|
| attributable | who made it and in which role |
| timed | when it happened and where it sits in the chain |
| linked | the exact version it concerns |
| reasoned | the reason given |
| grounded | the evidence it rests on |
| consented | the basis on which it is kept |
| scoped | where it applies |
| comparable | a choice, tag or assessment from a known set |

`ledgers.coverage` gives the share of each ledger's rows that hold each
property. A pale cell marks a property that the record lacks for that kind of
signal.
""")

code("""
charts.ledger_coverage(ledgers.coverage(L))
""")

md("""
The sample can record more about the same work. With `detailed=True` it adds:

- a reason on every decision
- review notes as the evidence a decision rests on
- a scope on every edit
- a consent basis for every person who joins
- a follow-up question after most requests for changes

The work and every decision in it stay the same. The record holds more about
that work.
""")

code("""
detailed = ledgers.extract(sample.intelligence_radar(detailed=True), ledgers.RADAR)

def recorded(ledger_set):
    dec, ovr = ledger_set.decision, ledger_set.override
    asked = dec[dec["choice"] == "changes"]
    return {
        "decisions with a reason": dec["reasoned"].mean(),
        "decisions naming evidence beyond the contribution":
            dec["evidence"].apply(lambda ev: any(str(e).startswith("review-notes:") for e in ev)).mean(),
        "edits with an explicit scope": ovr["scope"].notna().mean(),
        "requests for changes with an answer": asked["answer"].notna().mean(),
        "failures recorded by a person with consent": ledger_set.failure.loc[
            ledger_set.failure["actor_kind"] == "human", "consent"].notna().mean(),
    }

pd.DataFrame({"default": recorded(L), "detailed": recorded(detailed)}).round(2)
""")

# --------------------------------------------------------------------------
md("""
## 7. The decision ledger

> What do we decide and why? A reason
> that keeps recurring points to guidance to change. A decider whose practice
> differs from the rest points to reviewers to calibrate together.

The chart below shows what decisions choose week by week. A decision on a
proposed change to how the work is done has `on_change` set, so it is read
apart from the decisions in the work. Here the proposed changes are to the
review guidance and to the assistants' model.
""")

code("""
charts.decision_mix(ledgers.choices(L, "W"))
""")

code("""
d.loc[d["on_change"], ["ts", "actor", "role", "choice", "reason", "digest_bound"]]
""")

md("""
### A reason that recurs

Until the review guidance's second version is released, label changes resting
on a vendor's benchmark alone keep being sent back for the same reason. From
the release the reason all but disappears.
""")

code("""
charts.tag_trend(ledgers.tag_shares(L, ["source-not-independent"], "W"), MARKERS,
                 title="Sent back for resting on the vendor's own benchmark")
""")

md("""
Editors and reviewers catch more of these after the release too. The table
below gives the share of first-pass label changes resting on a vendor benchmark
alone that were sent back.
""")

code("""
work_d = d[~d["on_change"]]
first_pass = work_d[(work_d["review_index"] == 0) & (work_d["task_kind"] == "label_change")]
vendor_only = first_pass["evidence"].apply(lambda ev: bool(ev) and all("vendor-" in str(e) for e in ev))
period = (first_pass["ts"] >= T["guidance_release"]).map({False: "1. before the release", True: "2. after the release"})
caught = first_pass[vendor_only].groupby(period[vendor_only])["choice"].apply(lambda c: (c == "changes").mean())
pd.DataFrame({"vendor-only label changes": first_pass[vendor_only].groupby(period[vendor_only]).size(),
              "sent back": caught.round(2)}).rename_axis("period")
""")

md("""
### Rounds and days

`frames()` gives each decision's wait since its review was requested, and the
decision ledger gives each contribution's rounds of review. The tables sit
beside the ledgers, so one notebook reads both.
""")

code("""
f = frames(chain)
waits = f.decisions[f.decisions["task_kind"] != "change_proposal"].dropna(subset=["latency_s"])
when = lambda ts: (ts >= T["guidance_release"]).map({False: "1. before the release", True: "2. after the release"})
rounds = work_d.groupby("task_id").agg(first=("ts", "min"), rounds=("review_index", "max"))
pd.DataFrame({
    "median days to a decision": (waits["latency_s"] / 86400).groupby(when(waits["ts"])).median(),
    "rounds per contribution": (rounds["rounds"] + 1).groupby(when(rounds["first"])).mean(),
}).round(2)
""")

md("""
### Practice that differs

One reviewer asks for changes more often than the rest. Their interval sits
apart from everyone else's.
""")

code("""
charts.choice_by_actor(ledgers.by_actor(L, "changes", role="reviewer"), "changes")
""")

md("""
### The reason behind a decision

After a request for changes the desk sometimes asks the reviewer what in the
evidence decided it. The answer stays with the decision it explains.
""")

code("""
changes = work_d[work_d["choice"] == "changes"]
print(f"{changes['answer'].notna().mean():.0%} of requests for changes carry the reviewer's answer")
changes.loc[changes["answer"].notna(), ["reason", "answer"]].drop_duplicates().head(5)
""")

# --------------------------------------------------------------------------
md("""
## 8. The override ledger

> What do people change and where? Edits
> that gather on one model, one field or one kind of work point to the tool or
> the step to change.

The override ledger holds one row for each edit. `assisted_by` names the model
behind the contributor's assistant. A new model goes in on 1 September and is
withdrawn on 12 October. The share of decisions on its drafts that are edits
for a misread source shows why.
""")

code("""
charts.assistant_trend(ledgers.by_assistant(L, "source-misread", freq="W"), "source-misread", MARKERS)
""")

code("""
o = L.override.copy()
o["model"] = o["assisted_by"].apply(lambda a: a["model"] if isinstance(a, dict) else None)
o.loc[o["tags"].apply(lambda tags: "source-misread" in tags),
      ["ts", "actor", "proposed_by", "model", "paths", "reason", "intent_preserved"]].head(5)
""")

# --------------------------------------------------------------------------
md("""
## 9. The judgement ledger

> What do judgements foretell? Advice
> that foretells the decision can reach the contributor before a reviewer
> spends time on the work.

The judgement ledger holds reviewers' ratings of the evidence, a triage agent's
advice from August, and the Board's votes on appeals.
`judgements_against_decisions` sets each judgement beside the decision that
followed it on the same work. A vote on an appeal comes after the decision it
concerns, so it has none to stand beside.
""")

code("""
print(L.judgement.groupby(["source", "actor_kind"]).size().to_string())
charts.judgement_decisions(ledgers.judgements_against_decisions(L))
""")

# --------------------------------------------------------------------------
md("""
## 10. The outcome ledger

> Which decisions held up later? What
> the overturned decisions rested on says which evidence to ask for before
> deciding.

The outcome ledger holds what later editions, readers and appeals show. Each
outcome names the task it tests, and the ledger finds the decision it tests and
the days between them.
`overturns` gives how often outcomes overturn the decisions they test for any
grouping. Grouped by what the decision rested on, a decision resting on a
vendor's benchmark alone was overturned far more often than one resting on
other evidence.
""")

code("""
joined = ledgers.outcomes_against_decisions(L)
rested_on = joined["decision_evidence"].apply(
    lambda ev: "a vendor benchmark alone" if ev and all("vendor-" in str(e) for e in ev) else "other evidence")
charts.overturn_rates(ledgers.overturns(L, rested_on), "the decision rested on",
                      title="Decisions later outcomes overturned")
""")

code("""
L.outcome.groupby(["kind", "verdict"]).agg(outcomes=("row_id", "size"),
                                           median_days=("lag_days", "median")).round(1)
""")

# --------------------------------------------------------------------------
md("""
## 11. The failure ledger

> What fails and what is held up? A
> failure that recurs at one step points to a check to add before that step.

The failure ledger holds the contributions the desk found incomplete, the
approved edits that would not apply when the publisher reached them, and the
calls the coordinator refused and recorded. Each failure names the change it
held up.
""")

code("""
charts.failure_mix(ledgers.failures(L, "M"))
""")

code("""
ledgers.failures(L, "M").groupby(["category", "held_up_kind"])["n"].sum().rename("held up").to_frame()
""")

# --------------------------------------------------------------------------
md("""
## 12. Files, a manifest and a daily run

`write()` saves each ledger as CSV, JSON Lines or Parquet and adds a
`manifest.json`. The manifest:

- names the record by its last entry and chain head
- gives each ledger's rows and SHA-256
- gives each written file's SHA-256

A daily run passes the previous run's last entry as `since`, and reads what
arrived after it. The whole record stays in view, so an outcome recorded today
still finds the decision it tests from months before.
""")

code("""
L.write(str(work / "ledgers"), format="jsonl")
manifest = json.loads((work / "ledgers" / "manifest.json").read_text())
print(json.dumps({k: manifest[k] for k in ("workspace", "spec", "since", "log")}, indent=1))
pd.DataFrame(manifest["ledgers"]).T
""")

code("""
monday = pd.Timestamp("2026-11-30", tz="UTC")
last_run = max(e["seq"] for e in chain.events if pd.Timestamp(e["arrived"]) < monday)
print(ledgers.extract(chain, ledgers.RADAR, since=last_run).summary())
""")

# --------------------------------------------------------------------------
md("""
## 13. A pseudonymised copy

A ledger read across many rows shows a person's record, so who may read it is
for the workspace's rules to say. The written ledgers keep the opaque ids
the record holds. For sharing beyond the people who may read the record, a
pseudonymised copy replaces every participant with a salted pseudonym. The
keepers of the record hold the salt, and the entry hashes stay, so they can
trace any row back to its entry.
""")

code("""
shared = L.pseudonymised_copy("a salt the records workflow keeps",
                              keep={"service:review-desk", "service:publisher"})
print(f"{int(shared.verify()['ok'].sum())} rows still verify")
shared.decision[["row_id", "ts", "actor", "role", "choice", "entry_hash"]].head(3)
""")

md("""
The temporary folder holds the store, the log and the ledgers written above.
""")

code("""
shutil.rmtree(work)
""")

# --------------------------------------------------------------------------
md(f"""
## What the ledgers showed

![Five patterns that the ledgers of the synthetic sample show]({PICTURES}/ledgers-patterns.png)

Each pattern points to a change in how the people, agents and services work
together:

- The recurring reason in the decision ledger points to the review guidance.
  Its second version answered that reason.
- The advice in the judgement ledger points to sending advised changes back to
  the contributor before review.
- The misread sources in the override ledger point to the model behind the
  assistants. That model was withdrawn.
- The overturned decisions in the outcome ledger point to asking for a second
  source before a label moves.
- The contributions with no source in the failure ledger point to asking for a
  source when a contribution arrives.

The same ledgers then show whether a change worked. Sections 7 and 8 show this
for the guidance and for the model.
""")

# --------------------------------------------------------------------------
md("""
## Where next

`docs/ledgers.md` covers the columns, the eight properties, the conventions a
workspace records under, and the analyses. The walkthrough notebook covers the
tables the ledgers sit beside. `charts` draws every analysis above for any
workspace's ledgers.
""")


# --------------------------------------------------------------------------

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
        NotebookClient(nb, timeout=600, kernel_name="python3",
                       resources={"metadata": {"path": str(HERE)}}).execute()
    nbformat.write(nb, str(TARGET))
    print(f"wrote {TARGET.relative_to(HERE.parent)} ({len(nb.cells)} cells)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
