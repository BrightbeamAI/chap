# Profile: `handoff`

**Profile id:** `handoff/1.0` · **Depends on:** Core

A shift ends with incidents still open, and someone has to take them on.
This profile transfers in-progress work between participants, for shift
changes, escalations, follow-the-sun coverage and graceful re-routing when
a person goes offline.

---

## 1. New methods

| Method            | Type    | Summary                                          |
|-------------------|---------|--------------------------------------------------|
| `handoff.propose` | request | Propose transferring one or more tasks.          |
| `handoff.accept`  | request | Accept a handoff, which reassigns its tasks atomically. |
| `handoff.decline` | request | Decline a handoff and suggest an alternative target. |

---

## 2. `handoff.propose`

Daniel's shift is ending, and he offers his open tasks to Priya:

```json
{
  "method": "handoff.propose",
  "params": {
    "workspace":   "wsp_incident_response",
    "from":        "human:daniel@example.org",
    "to":          "human:priya@example.org",
    "ts":          "2026-05-17T16:50:14Z",
    "handoff_id":  "01HZ…",
    "summary":     "End-of-shift handoff. Three open incidents.",
    "tasks": [
      {
        "task_id": "tsk_…A1",
        "title":   "Elevated checkout error rate",
        "status_summary": "Rate down to 1.1%; cache-warm fix queued for 17:30 deploy.",
        "next_action":    "Confirm fix lands; verify <0.5% for 30 minutes.",
        "blockers": []
      },
      { "task_id": "tsk_…A2", "title": "Status-page incident comms", "status_summary": "Awaiting legal review.", "next_action": "Publish on approval." }
    ],
    "context_links": ["art_…1", "art_…2"]
  }
}
```

`handoff_id` is optional. One already in use, one that is not a string, or
`__proto__`, `constructor` or `prototype` is refused with `-32602`. Without
it, the Coordinator generates one.

A proposal transfers no ownership, and the proposer remains the assignee
until the recipient accepts.

The target MAY be a `group:` URI, and the first member to accept wins (§5).
No notification is delivered yet, so the proposal is not fanned out to the
group.

---

## 3. `handoff.accept`

Priya accepts both tasks:

```json
{
  "method": "handoff.accept",
  "params": {
    "workspace":         "wsp_incident_response",
    "from":              "human:priya@example.org",
    "to":                "human:daniel@example.org",
    "ts":                "2026-05-17T16:54:02Z",
    "handoff_id":        "01HZ…",
    "accepted_task_ids": ["tsk_…A1", "tsk_…A2"],
    "comment":           "Have it. Will ping if vendor slips."
  }
}
```

`accepted_task_ids: []` MUST be refused with `-32602`. Omitting
`accepted_task_ids` accepts all proposed tasks, and a non-empty list selects
a subset.

On accept, the Coordinator atomically:

1. Updates each accepted task's `assignee` to the acceptor, and adds the
   proposer to the task's `prior_authors`, so that the proposer stays among
   the authors of the work ([`review.md`](./review.md) §3.1).
2. Records the assignee change in the audit log.

Each accepted task MUST still be assigned to the proposer when the accept
arrives, and the accept is refused with `-32050` otherwise, changing
nothing. The proposer cannot give away a task that has been routed,
superseded or handed to someone else since the proposal, and accepting it
would take the task from whoever holds it now.

Accepting makes the acceptor the assignee, so an acceptor paused under
`control/1.0` is refused with `-32063` ([`control.md`](./control.md) §2).
The handoff stays open, and the acceptor can take it once resumed.

The profile also specifies a notification to interested participants, which
is not built yet, so none is delivered.

---

## 4. `handoff.decline`

Priya could also have declined, and suggested someone else:

```json
{
  "method": "handoff.decline",
  "params": {
    "workspace":        "wsp_incident_response",
    "from":             "human:priya@example.org",
    "to":               "human:daniel@example.org",
    "ts":               "2026-05-17T16:53:30Z",
    "handoff_id":       "01HZ…",
    "reason":           "Covering for Jamie; took on the database-migration incident.",
    "suggested_target": "group:on-call-backup@example.org"
  }
}
```

Only the named recipient's decline resolves a handoff. A decline from
anyone else is recorded and returns `state: "proposed"`, and the handoff
stays open. The original assignee stays the assignee, and can propose a
fresh handoff to the suggested target.

---

## 5. Group handoffs

A handoff can be addressed to a group:

```json
{
  "to": "group:incident-on-call@example.org"
}
```

Any workspace member may accept it, because the Coordinator does not model
group membership. The first accept reassigns the tasks, and a later accept
is refused with `-32051`. A decline by one member leaves the handoff open
for the others. Follow-the-sun coverage can therefore work without a person
to dispatch it. No notification is delivered yet, so the Coordinator
neither routes the proposal to the group nor tells the others when one
member accepts.

---

## 6. Error codes

| Code      | Meaning                                          |
|-----------|--------------------------------------------------|
| `-32050`  | One or more task ids are not currently assigned to the proposer, at `handoff.propose` or at `handoff.accept`. |
| `-32051`  | The handoff has already been accepted or declined. |
| `-32052`  | The recipient is not a workspace member, or the acceptor is not the named recipient. |
| `-32063`  | The acceptor is a paused participant.            |

---

## 7. Worked example

[`../examples/07-handoff-shift-change.md`](../examples/07-handoff-shift-change.md)
walks through a shift change in full.
