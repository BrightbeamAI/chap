# Scenario 3: the indie founder, the inbox, and the angry customer

> Narrative: [`IN_PRACTICE.md` §3](../../IN_PRACTICE.md#3-the-indie-founder-the-inbox-and-the-angry-customer)
> · Profiles: `core/1.0`, `review/1.0`, `audit-scitt/1.0` · No framework · good first issue

## The story

The founder of a small SaaS company puts a triage agent in front of the
support inbox. It drafts a reply to each ticket, and the founder approves,
edits or escalates it. Six weeks in, a customer files a chargeback and
claims that the bot quoted the wrong refund policy. The model provider's
logs have expired and the keys have been rotated. Without CHAP, the
founder's memory would be the only record.

Every ticket ran through a CHAP coordinator, so one `audit.read` brings
back everything that happened to the disputed ticket, in order. A scan of
the same chain then shows a bigger problem. The founder had let the same
wrong policy through on six earlier tickets. Once the agent's retrieval is
fixed, the next ticket is correct. Six months later a contractor learns the
job by reading the chain.

## Run it

```bash
python3 scenario.py
```

The script needs only the standard library, and calls no network or
service. It uses an installed `chap-coordinator` if it finds one, and
otherwise the `coordinator-py` in this repository, so a fresh clone needs
no install. Outside a clone, run `pip install chap-coordinator` first.

## What you will see

The script prints three things:

1. The first part checks whether the record can be trusted. It walks the
   hash chain as an auditor would, computing
   `sha256(JCS(record) || prev_hash)` for every entry, and confirms that
   the chain is intact. The record is the envelope, or the outcome and
   request of a refused call the coordinator recorded. Then it puts another
   name on one past approval in a copy, and the check fails at the next
   entry.
2. The second answers the chargeback. It prints the disputed ticket's
   history in order, from the ticket being opened to the draft, the review
   and the approval. It also shows the one ticket the founder escalated,
   which goes on as a new task for a specialist.
3. The third looks for the pattern. It counts the drafts that cite the
   wrong refund policy and finds seven, the disputed one among them. The
   fix belongs in the agent's retrieval, which every reply draws on.

### Output shape

```
2. The chargeback: reconstruct ticket 8821 from the chain
   task.create      ticket opened, drafted by the triage agent
   task.update      agent drafting
   task.complete    draft cites refund-30d
   review.request   sent to the founder
   decide.approve   approved by human:you@saas.com
   (separately, ticket 8822 was escalated -> new task tsk_... for human:specialist@saas.com)

3. Pattern scan: which tickets cited the wrong policy?
   Drafts citing 'refund-30d' (the wrong policy): 7
   Tickets: 8815, 8816, 8817, 8818, 8819, 8820, 8821
```

The sample is small, so the script finishes at once.

## A note on `policy_cited`

The wrong policy that the bot quoted is in the draft artefact as
`policy_cited`. The protocol has a field called `policy_refs`, which names
the policies behind a decision, so the draft does not use it.
`policy_cited` is content the agent wrote, and the pattern scan can count
it because it is part of the artefact.

## CHAP methods used

| Method | Role in the story |
|---|---|
| `workspace.create` | Open the workspace with `core/1.0`, `review/1.0` and `audit-scitt/1.0`, which turns on the hash chain. |
| `participant.join` | Join the founder (`human:you@saas.com`), the triage agent (`agent:triage@saas.com`), and the specialist (`human:specialist@saas.com`). |
| `task.create` | Open a `support_reply` task for a ticket, assigned to the triage agent. |
| `task.update` | The agent reports `in_progress`. |
| `task.complete` | The agent records its draft reply, with the policy it cites, as the task's output artefact. |
| `review.request` | The agent asks the founder to review, addressed `to` the founder. |
| `decide.approve` / `decide.override` | The founder approves or edits the draft. An override carries `diff` and `rationale`. |
| `escalate.raise` | The founder hands on a hard ticket. The original task becomes `escalated`, and a new task opens for the specialist. |
| `audit.read` | Reconstruct one ticket's history, and scan every draft for the wrong policy. |

Every scenario has to respect the authorisation rules. The founder joins
before they decide, and the review is addressed to them. A decision from a
non-member, or from a member who was not an addressed reviewer, is refused
(`-32011`).
