# Ledgers

![Animation: the work in a CHAP workspace lands in one record, five ledgers come from that record, and the ledgers show patterns that point to changes in the work](https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/ledgers-story.gif)

*The animation is drawn from the synthetic sample of contributions to
[TheIntelligenceRadar.com](https://theintelligenceradar.com) that
`sample.intelligence_radar()` generates.*

People, agents and services work on shared tasks in a CHAP workspace. The
workspace's audit log is their record. It holds every decision, judgement and
correction they make, with any reason they gave, in order and hash-linked where
the chain is on. `chap_analytics.ledgers` reads that record into one ledger for
each kind of signal, with one row for each signal. A ledger holds only what the
record holds, and every row links back to its entry. It makes many cases
readable at once, so it shows patterns that a single decision cannot, and those
patterns point to what to change in how the people, agents and services work
together.

```python
from chap_analytics import charts, from_sqlite, ledgers

chain = from_sqlite("./chap.db", workspace="wsp_radar")
L = ledgers.extract(chain, ledgers.RADAR)

L.decision.groupby("choice").size()
assert L.verify()["ok"].all()
L.write("ledgers/2026-12-03")
charts.ledger_charts(L)
```

## The five ledgers

![Five ledgers read from one record with example rows and the question each ledger answers](https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/ledgers-map.png)

Each ledger answers one question about the work:

| Ledger | The question it answers |
|---|---|
| `decision` | What do we decide and why? |
| `judgement` | What do judgements foretell? |
| `override` | What do people change and where? |
| `outcome` | Which decisions held up later? |
| `failure` | What fails and what is held up? |

| Ledger | Read from | One row holds |
|---|---|---|
| `decision` | `decide.approve`, `decide.reject`, `decide.override` and `abstain.declare` | Who decided, when, on which version, the choice and the reason |
| `judgement` | The output of a judgement task, and a vote in a deliberation | The assessment, the reason, the sources and the version judged |
| `override` | `decide.override` | What was replaced and by whom, the difference, the reason, the tags and whether the intent survived |
| `outcome` | A task of an outcome kind | What was seen, when, and the decision it confirms or overturns |
| `failure` | A task of a failure kind, and a refused call the coordinator recorded | What failed, where, and the change it held up |

A decision's `choice` is one of five:

- `approve`
- `changes`, for work sent back for revision
- `decline`
- `edit`, for an override that corrects the work and approves it
- `abstain`

An edit has a row in both the decision ledger and the override ledger, so every
decision can be counted in one place and every edit read in detail in the
other.

A decision on a proposed change to how the work is done, such as new review
guidance, has `on_change` set, so it can be read apart from the decisions in
the work.

`schema.describe(schema.LEDGERS)` returns every ledger's columns as text, with
their types, their provenance and what each holds.

## What every row carries

Each ledger opens with the same eight columns.

| Column | Holds |
|---|---|
| `row_id` | The ledger's name and the seq of the entry the row reads, as `decision:41`. Unique within a workspace |
| `workspace` | The workspace id |
| `seq` | The position in the log of the entry the row reads |
| `entry_hash` | The chain link the record holds for that entry |
| `ts` | When the signal was made, as its sender stamped the call |
| `actor` | Who made it |
| `actor_kind` | `human`, `agent`, `service`, `group` or `workspace` |
| `role` | The role the actor held when the entry was made |

Every row also carries `id_certain`, which says whether its task-level values
rest on a pairing of a task's creation and its id that is beyond doubt (see
[From audit.read alone](#from-auditread-alone)).

Each ledger closes with eight properties that are held as flags. A flag says
whether the record supplies that property for the row.

| Property | Decision | Override | Judgement | Outcome and failure |
|---|---|---|---|---|
| `attributable` | Who decided and in which role | Who corrected and in which role, who proposed the version replaced, and the `assisted_by` of an agent's version | Who judged and in which role, and an agent's `assisted_by` | Who recorded it and in which role |
| `timed` | A time and a known chain link | The same | The same | The same |
| `linked` | The task and the digest of the version decided | The digests of the version replaced and of its replacement | The task judged and the version judged | The decision tested or the change held up is found |
| `reasoned` | A comment, a rationale, an abstention's stated reason or category, or the decider's answer to a follow-up question | A rationale and whether the intent survived | A reason | A reason |
| `grounded` | The decision names its evidence, or the artefact decided cites it | The correction names what it rests on, or the replacement cites it | The judgement names its sources | Where it was seen is named |
| `consented` | The decider acted in a recorded role under the review rule in force, or has a consent basis | The same for the corrector | A person who judged has a consent basis. An agent or a service records under its operator | The same for whoever recorded it |
| `scoped` | The task's kind and the version decided | The scope the correction proposes, or the one item it corrects | The criterion and the version judged | The kind of the work concerned |
| `comparable` | The choice is one of the five | Tags from the spec's vocabulary where one is set | An assessment from the spec's scale where one is set | A kind and a verdict, or a category |

## The conventions a workspace records under

The decision and override ledgers read the review profile's calls. CHAP has no
call for a judgement, an outcome or a failure, so a workspace records each as a
task under
[conventions that any workspace can use](https://github.com/BrightbeamAI/chap/blob/main/workspaces/README.md),
and `LedgerSpec` names the ones it uses.

A judgement is the output of a task of a judgement kind (`review_rating` and
`judgement` by default). The task's input or its output names the task it
judges under `judges`, and the output carries the assessment:

```json
{"kind": "review_rating", "input": {"judges": "tsk_01...", "criterion": "evidence-sufficiency"}}
{"output": {"assessment": "partly-sufficient", "reason": "One source is the vendor's own.",
            "sources": ["https://eval.example/1"], "confidence": "0.7", "tags": ["source-not-independent"]}}
```

A vote in a deliberation is also a judgement. It judges the deliberation's
task, and its criterion is the deliberation's question.

An outcome is a task of an outcome kind (`outcome` by default), created when
the outcome is seen. It names the task it tests, and the ledger finds the last
decision that settled a pass on that task before the outcome was recorded.
Where none had settled, the outcome is not linked.

```json
{"kind": "outcome", "input": {"tests": "tsk_01...", "verdict": "overturns", "kind": "label-moved",
                              "seen_at": "2027-01-15T09:00:00Z", "reason": "The label moved back.",
                              "source": "edition 2027-01"}}
```

A failure is a task of a failure kind (`failure` by default). A refused call
that the coordinator recorded is also a failure, and its category is
`refused:<code>`.

```json
{"kind": "failure", "input": {"what": "edit no longer applies", "where": "publisher",
                              "category": "stale-edit", "held_up": "tsk_01...",
                              "sources": ["actions/run/77"]}}
```

An outcome or a failure task made by `escalate.raise` or `control.supersede` is
read from the successor the call describes. A superseded one keeps its row, as
the record holds it.

`assisted_by` names the assistant behind a piece of work. It goes in the
artefact or in the task's input, as
`{"app": "...", "model": "...", "harness": "..."}`.

To ask for the reason behind a decision after it is made, send `whisper.ask` on
the decided task and have the decider answer. The answer joins the decision in
`answer` when the question was asked after the decision and before the
decider's next decision on the task, in the order of the log. An answer given
as an option reads as the option's label.

Three more conventions travel as params on the calls themselves, and both
coordinators record them in the entry:

- `consent` on `participant.join`
- `evidence` on a decision
- `scope` on a decision

```json
{"method": "participant.join", "params": {"type": "human", "role": "reviewer",
                                          "consent": {"basis": "Bylaws 3.4"}}}
{"method": "decide.override", "params": {"evidence": ["https://eval.example/2"],
                                         "scope": {"who": "this entry", "when": "next edition", "what": "IR-041"}}}
```

A `LedgerSpec` has a name, which the manifest records, and these fields:

| Field | Default | Says |
|---|---|---|
| `judgement_kinds` | `("review_rating", "judgement")` | The task kinds that record a judgement |
| `outcome_kinds` | `("outcome",)` | The task kinds that record an outcome |
| `failure_kinds` | `("failure",)` | The task kinds that record a failure |
| `change_kinds` | `()` | The task kinds that propose a change to how the work is done |
| `votes` | `True` | Whether a deliberation's votes are judgements |
| `refusals` | `True` | Whether a recorded refusal is a failure |
| `evidence_fields` | `("sources", "evidence")` | The fields of an artefact, output or input that cite evidence |
| `consent_basis` | `None` | A basis that covers every member, such as a charter |
| `vocabulary` | `None` | The tags a comparable correction draws on |
| `scale` | `None` | The assessments a comparable judgement draws on |

`ledgers.DEFAULT` reads any CHAP workspace. `ledgers.RADAR` holds the
conventions of The Intelligence Radar, and differs from `DEFAULT` in four ways:

- It reads `review_rating` and `triage_advice` as judgements.
- It names `change_proposal` as a change kind.
- It reads evidence from `sources` alone.
- It sets the Radar's tags and its scale of assessments.

## Reading the ledgers

Each function below takes a `Ledgers` and returns a frame, which the chart
beside it draws.

| Function | Gives | Chart |
|---|---|---|
| `coverage(L)` | How far each property holds, ledger by ledger | `charts.ledger_coverage` |
| `volume(L, freq)` | Rows each ledger gains per period | `charts.ledger_volume` |
| `choices(L, freq)` | The choices decisions in the work make, per period | `charts.decision_mix` |
| `tag_shares(L, tags, freq)` | How often each tag recurs in each period and its interval | `charts.tag_trend` |
| `by_actor(L, choice, role=)` | The share of one choice for each decider and its interval | `charts.choice_by_actor` |
| `by_assistant(L, tag, field=)` | A tag's share on work each assistant helped produce, per period | `charts.assistant_trend` |
| `judgements_against_decisions(L)` | Each judgement beside the decision that followed it | `charts.judgement_decisions` |
| `outcomes_against_decisions(L)` | Each outcome beside the decision it tests | |
| `overturns(L, by)` | How often outcomes overturn the decisions they test in each group and its interval | `charts.overturn_rates` |
| `failures(L, freq)` | Failures per period, category and kind of work held up | `charts.failure_mix` |

`charts.ledger_charts(L, markers=..., tags=..., assistant_tag=...)` draws them
all, and needs `assistant_tag` for the chart by assistant. `markers` labels
dates to read the trend lines against, such as a change to the guidance, and a
marker outside the data's time range is left off. `freq` is `D` for a day, `W`
for a week from Monday or `M` for a month. Intervals are 95% Wilson intervals.

`outcomes_against_decisions` looks the tested decision up in the same ledgers,
so for ledgers read with `since`, an outcome testing an earlier decision has
the decision's columns null.

## Checking a row against the record

`entry_hash` is the chain link the record holds for the row's entry, which is
SHA-256 over the entry's canonical form and the link before it. The next entry
carries it as its `prev_hash`, and the workspace's chain head carries it for
the last entry.

`Ledgers.verify()` returns one row per ledger row with `ok` and, where it
fails, the `problem`. It makes three checks:

- It recomputes the link from the row's entry, in the coordinator's canonical
  form, and checks it against the row and against the record.
- It checks every link in the chain, since a row also reads other entries, such
  as the version it decided and the role its actor joined with. A row also
  fails when it, or the answer it carries, sits at or after the first link that
  fails.
- It reads the row again from the record and compares every column.

To check ledgers read earlier, pass a later copy of the log. Entries after the
last one the ledgers read are left out of the comparison.

A signal the record holds and the ledger lacks is reported too. These fail:

- a changed entry, the rows after it, or a row edited after it was read
- the last entry of a log read without its chain head, which has no later link
  to be checked against and fails as unanchored
- the entry before a gap in a log, for the same reason
- every row of a log that is not hash-linked
- a chain read with redaction, which changes the content the links were made
  over, and also empties the judgement, outcome and failure fields that come
  from task inputs and outputs

## Files, the manifest and a daily run

`Ledgers.write(folder, format)` writes each ledger as CSV, JSON Lines or
Parquet and puts a `manifest.json` beside them.

- Parquet needs pyarrow from the `parquet` extra.
- In CSV and Parquet, list and object cells are JSON text.
- Lines end in `\n` on every platform.

The manifest names the record by its last seq and chain head. For each ledger
it gives the row count, the seq range and the SHA-256 of its JSON Lines form,
which holds one row on each line with the keys sorted. Under `files` it gives
the SHA-256 of each file written.

A daily run reads what arrived since the last one:

```python
last = json.load(open("ledgers/2026-12-02/manifest.json"))["log"]["last_seq"]
ledgers.extract(chain, ledgers.RADAR, since=last).write("ledgers/2026-12-03")
```

The rows are read with the whole record in view, so an outcome today still
finds the decision it tests from last month. A decision whose follow-up answer
arrives after the last run is read again, with the answer, under the same
`row_id`, so a reader keeps the latest copy of each row.

## Pseudonymised copies

A ledger read across many rows shows a person's record, so who may read it is
for the workspace's rules to say. The ledgers name participants as the record
does.

To share one beyond the people who may read the record,
`Ledgers.pseudonymised_copy(salt, keep=...)` replaces every participant with a
pseudonym, apart from those named in `keep`. A pseudonym is the URI's scheme
and twelve hex digits of SHA-256 over the salt and the URI.

- The same salt gives the same pseudonyms across ledgers and runs.
- The entry hashes stay, so whoever holds the record can trace a row back to
  its entry.
- Roles and free text, such as reasons, are left as recorded. A copy for a
  wider audience may need those removed too.

## From `audit.read` alone

From `chap-coordinator` 0.3.7 the entry of a call that made a task, a question,
a handoff or a deliberation names its id. The tables read the id from there,
and every pairing is certain.

In an older log the entry holds the call alone, because the coordinator
returned the id in its answer. The tables then work out which call made each
id. An id begins with the millisecond it was made in, and that millisecond
falls between the `arrived` of the entry before the call and the `arrived` of
the entry after it. Where the times leave more than one call open, the tables
take the nearest and mark the row as a guess. `id_certain` in `tasks` says which
rows those are, and the rows that depend on the pairing carry it too:

- a decision's or a judgement's task kind
- which tasks are judgements, outcomes and failures
- an outcome's or a failure's task id

A follow-up answer names its question's id. Where that question is known for
certain, the answer goes to the decision it is about. Otherwise it is attached
to a decision only where one question to the person answering was open when they
answered.

For an older log whose calls came close together, read the ledgers from a store
or an in-process coordinator, where what each task holds settles the pairing.
`from_url` reads the log alone, and so does `from_json` unless the file is a
workspace snapshot. Every row's link to its entry holds either way.

## The sample workspace

`sample.intelligence_radar()` generates six months of synthetic contributions
to The Intelligence Radar and drives their review against a real coordinator.
The sample holds about 2,600 contributions and some 15,000 entries recorded
under `ledgers.RADAR`. None of it records real contributions or real people.

- `db=` writes it to a new SqliteStore file.
- `jsonl=` writes the log as JSON Lines.
- `detailed=True` records more about the same work, with a reason on every
  decision, review notes as the evidence a decision rests on, a scope on every
  edit, a consent basis for every person, and a follow-up question after most
  requests for changes.

`RADAR_TIMELINE` names its planted events:

- label changes resting on a vendor's benchmark until review guidance version 2
  is released at the end of July
- a new model behind contributors' assistants from 1 September until it is
  withdrawn on 12 October
- one reviewer stricter than the rest

Read across the six months, each ledger shows a different pattern:

![Five patterns that the ledgers of the synthetic sample show](https://raw.githubusercontent.com/BrightbeamAI/chap/main/packages/chap-analytics/docs/images/ledgers-patterns.png)

The [ledgers notebook](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-analytics/examples/ledgers_walkthrough.ipynb)
builds the five ledgers from the sample, prints each one, follows one
contribution through four of them, and reads and draws each ledger.
`docs/build_ledger_story.py` draws the pictures on this page from the same
sample.
