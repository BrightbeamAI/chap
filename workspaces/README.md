# Designing a workspace

On a packing line, sensors raise an alarm, an agent says what it thinks has
happened and a shift lead decides whether to slow the line. An engineer may
have to come and repair something. All of them need one place where they can
see what is waiting, who decides it and what has been agreed so far. In CHAP
that place is a workspace.

This page shows how to design a workspace for a job, and gives a design for
each kind of workspace it describes. Every design runs on both reference
coordinators and leaves the same log on each.

![The kinds of workspace. In a studio people and agents make something together. In a control room they run a live process. In a council they decide where people may disagree. In an exchange they share out work. In an arena candidates are compared on the same task. In a commons several organisations keep an asset together. In a guild people and agents learn a job. In a rehearsal hall a change is tried on past work before it is released.](../docs/img/workspace-kinds.svg)

## Give each job one workspace

A job is a continuing piece of work, such as running a packing line or
releasing batches of a medicine. Give each job one workspace, and use each
workspace for one job. Every entry in the log then belongs to the job it
describes, and a pattern found in the log can be traced back to the work it
came from.

Five questions settle most of a design.

| Question | Where the answer goes |
|---|---|
| What is the job, and who answers for it? | The [charter](#write-the-charter) |
| Which people, agents and services take part? | `participant.join`, with a role for each |
| Which kinds of call does the job need? | The profiles named in `workspace.create` |
| How far may an agent's work go before a person has checked it? | The `mode` of each task, under the workspace's `mode_ceiling` |
| Who reviews what, and how many of them have to agree? | `review_required` on a task, and `rule` on `review.request` |

## Choose the kind of workspace

Jobs differ in what people mostly do in them, and that decides which profiles
a workspace needs. Someone drafting a contract needs versions and comments.
Someone running a line needs to pause an agent at once.

| Kind | Jobs it suits | Profiles beside Core | What its record adds |
|---|---|---|---|
| [Studio](studio.json) | Making something together, such as a contract, a design or software | `review`, `handoff` | Each version, each edit, who made it and why |
| [Control room](control-room.json) | Running a live process, such as a production line, a clinical ward or a network | `review`, `control`, `routing`, `modes`, `whisper` | Alarms, interventions, pauses and the questions an agent could not answer |
| [Council](council.json) | Deciding where people may disagree, such as releasing a batch or approving a loan | `review`, `deliberation` | Arguments, votes, dissent and the reasons given |
| [Exchange](exchange.json) | Allocating work, time or attention, such as dispatch and triage | `routing`, `handoff` | Requests, assignments, handoffs and the work people turned down |
| [Arena](arena.json) | Choosing between candidate workers or solutions on a common task | `review`, `modes` | Each submission and its score on tests the candidates never saw |
| [Commons](commons.json) | Keeping an asset that many organisations share, such as safety reports | `review`, `audit-scitt` | Contributions, reviews and reversions, in a log that every member can check |
| [Guild](guild.json) | Developing people and agents, such as onboarding a colleague or qualifying an agent | `review`, `whisper`, `modes` | Demonstrations, attempts and feedback |
| [Rehearsal hall](rehearsal-hall.json) | Trying a change to how other work is done before it is released | `modes`, `control` | Simulated runs and how far they differ from the live record |

Switch on `security-signed` when each call has to carry its sender's
signature, and `identity-oidc` or `identity-vc` when a decision has to be tied
to a verified person. A council that releases medicines will want both, and so
will a commons that several organisations share.

A job can change for an hour. When quality and production disagree about a
held pallet, the packing line needs a vote. An admin adds `deliberation/1.0`
with `workspace.set_profiles`, the vote is held in the same workspace, and its
arguments sit beside the alarms they were about.

## Run a design

```bash
python workspaces/run.py            # lists the designs
python workspaces/run.py council    # runs one
```

The council decides whether to release a batch. An agent has summarised the
batch record, and three leads vote on whether the evidence is enough.

```text
 12  deliberate.vote        The production lead votes yes.
 13  deliberate.vote        The regulatory lead votes no and says why.
 14  deliberate.vote        The quality lead votes yes.
 15  deliberate.close       She closes the vote.
 16  task.complete          The agent submits its summary for the decision.
 17  decide.approve         The quality lead releases the batch, and the approval names the exact summary she read.
```

Add `--log` to print the entries the run leaves. The people, batches and
readings in the designs are illustrative.

A design is a JSON file with the workspace's settings, its participants, the
charter and the steps of a short run. To make one, copy the nearest design,
change it and run it. The
[schema](../schemas/workspaces/chap-workspace-design.schema.json) describes
every field, and `expected` holds the log the run should leave, so a test can
tell when a change to a coordinator changes your workspace.

## Write the charter

Someone who corrects an agent's answer may have no authority to change the
agent's instructions. The charter says who can do each. It names the person
who answers for the job, who decides what, what each agent may do and how much
of its work is checked, and what is recorded.

The owner records the charter before the work starts, as the output of a task
of kind `charter`.

```json
{
  "job": "Decide whether to release a batch",
  "owner": "human:quality-lead@example.org",
  "decides": [
    {"what": "the release of a batch", "who": "human:quality-lead@example.org"},
    {"what": "whether the evidence is enough", "who": "a vote of the three leads"}
  ],
  "agents": [
    {"uri": "agent:batch-reader", "may": "summarise the batch record", "checked": "every summary"}
  ],
  "recorded": "The summary, every argument, every vote, the decision and what the warehouse did."
}
```

When something in it changes, the owner records it again, and the latest one
applies. The coordinator enforces the roles, the profiles, the mode ceiling
and the review rules. It keeps the charter and leaves the rest of it to people
and to the programs that read it.

## Record what CHAP has no call for

CHAP has no method for some of what a job needs to remember. A task carries
it, with an agreed `kind` and a few agreed fields, so any coordinator accepts
it and any reader can find it. `chap-analytics` reads the first three into
[ledgers](../packages/chap-analytics/docs/ledgers.md).

| Kind | What it says | Fields in its input or output | In use in |
|---|---|---|---|
| `judgement` | What someone made of a piece of work | `judges`, `criterion`, `assessment`, `reason` | [Arena](arena.json) |
| `outcome` | What happened later, and the decision it bears out or overturns | `tests`, `verdict`, `seen_at`, `reason`, `source` | [Commons](commons.json) |
| `failure` | What went wrong, and the work it held up | `what`, `where`, `category`, `held_up` | The ledgers guide |
| `effect` | A decision carried out in another system | `carries_out`, `system`, `operation`, `read_back` | [Council](council.json) |
| `licence` | What an agent may do with fewer checks, and what that rests on | `for`, `version`, `may`, `checked`, `ends_when`, `rests_on` | [Guild](guild.json) |
| any | Past work given to a new version to see what it would have done | `replays`, with the workspace and the `seq` of the entry | [Rehearsal hall](rehearsal-hall.json) |

Decimal numbers travel as strings, such as `"184.2"`, because CHAP's canonical
JSON holds whole numbers only.

An effect needs care, since a message sent twice could release a batch twice.
In the council's design the warehouse system opens a task under an
`idempotency_key` that names the decision. When the network drops and it sends
the call again, it gets the same task back. It then reads the stock record and
reports what that shows, so the log says what the other system holds.

A licence is a statement that people have agreed. The coordinator records it,
and the program that hands out the work has to read it and act on it.

## What each kind leaves to you

CHAP carries the calls and keeps the record. An arena needs a program that
scores the submissions. A rehearsal hall needs one that replays past work. An
exchange that routes by skill or by price needs a routing policy, which the
coordinator takes as a [hook](../profiles/routing.md). A control room has to be
connected to the equipment, and the coordinator should have no way to reach
the equipment except through a service that has joined as a participant.

## Share a design

These kinds cover the jobs met so far, and there will be others. If you run a
workspace that none of them describes, open an issue with the job it is for,
or a pull request with its design. The
[roadmap](../ROADMAP.md#workspaces) lists what the protocol may still need for
designs like these, and every item there is open for comment.
