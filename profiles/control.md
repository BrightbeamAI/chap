# Profile: `control`

**Profile id:** `control/1.0` · **Depends on:** Core

When an agent goes wrong, someone has to stop it, replace its work and
sometimes put the workspace back as it was. This profile is the operational
control plane for that. Every operation is privileged, and is appended to
the audit log as a full entry.

---

## 1. New methods

| Method                       | Type    | Privileged | Summary                                       |
|------------------------------|---------|------------|-----------------------------------------------|
| `control.pause`              | request | yes        | Halt task acceptance for a task, a participant or the workspace. |
| `control.resume`             | request | yes        | Reverse a pause.                              |
| `control.cancel`             | request | yes        | Cancel a task, moving it to a terminal state. |
| `control.supersede`          | request | yes        | Replace one task with another.                |
| `control.snapshot`           | request | yes        | Produce a point-in-time workspace artefact.   |
| `control.rollback`           | request | yes        | Restore workspace state from a snapshot, by appending to the log and never truncating it. |
| `control.set_mode_ceiling`   | request | yes        | Change the workspace's mode ceiling to `new_ceiling`. It works without `modes`, and `task.create`, `control.supersede` and `escalate.raise` enforce the ceiling either way. |

---

## 2. Scope

`control.pause` and `control.resume` take a `scope`:

| Scope         | Effect                                                          |
|---------------|-----------------------------------------------------------------|
| `task`        | A specific task stops accepting updates.                        |
| `participant` | A specific participant stops being assigned new tasks, and its in-flight tasks complete by default. `task.create`, `control.supersede` and `escalate.raise` refuse a paused assignee with `-32063`, and `handoff.accept` refuses a paused acceptor with `-32063`. `task.route` passes over a paused candidate, and refuses with `-32063` when an operator policy picks one. Any other member can resume the participant. A `control.resume` that the paused participant sends for itself is refused with `-32011`, and so is its `participant.leave` while it is paused, since a participant that left could come back unpaused. |
| `workspace`   | The workspace refuses every call with `-32063` except `workspace.create`, `workspace.describe`, `audit.read`, `participant.join`, `participant.leave` and `control.resume`. |

At task scope, `control.resume` returns the task to the state it held at
the `control.pause`. Reviewers can therefore act again on a review paused
halfway, which a return to `in_progress` would leave stranded. A second
pause on an already paused task captures nothing, so one resume clears
both. Where no state was captured, because the task was restored from a
store written before the state was recorded, the task resumes to
`in_progress`. SPECIFICATION §8.1 carries the table of transitions.

This call pauses one agent:

```json
{
  "method": "control.pause",
  "params": {
    "workspace":       "wsp_support_triage",
    "from":            "human:jordan-ops@example.org",
    "to":              "service:coordinator@example.org",
    "ts":              "2026-05-17T16:19:42Z",
    "scope":           "participant",
    "participant_uri": "agent:triage-bot#v3.3",
    "reason":          "Override-rate spike alert.",
    "in_flight_policy": "allow_to_complete"
  }
}
```

`in_flight_policy` is `allow_to_complete` or `cancel`, and defaults to
`allow_to_complete`. The result echoes it, and the Coordinator does not act
on it yet.

---

## 3. Snapshot and rollback

A snapshot MUST use the `Artefact` shape defined in
[`chap-task.schema.json`](../schemas/core/chap-task.schema.json), with
`id`, `kind: "snapshot"`, `produced_by`, `produced_at`, `content_hash` and
inline `content`. `content_hash` MUST be the `sha256:<hex>` digest of the
JCS canonical bytes of `content`. It covers all of `content`, of which
`state` is a part, and nothing else in the artefact.

The result contains `snapshot_artefact_id`, `audit_seq` and `artefact`.
`content` contains `workspace`, `audit_seq`, `include`, `state` and an
optional non-empty `label`. The two `audit_seq` values give the number of
entries captured before the snapshot operation itself is appended, which
are entries `[0, audit_seq)`. The result's `snapshot_artefact_id` equals
`artefact.id`.

Each `include` slice has exactly this projection in `content.state`:

| Slice | Captured fields | Rollback behaviour |
|-------|-----------------|-------------------|
| `members` | `members`, a list of `uri`, `type`, `role` and optional non-empty `scopes`. | Restores role and scopes for members still present, and does not recreate departed members. The `admin` role is neither granted nor taken away, since it is an admin who grants it (SPECIFICATION §6.3). |
| `mode_ceiling` | `mode_ceiling`, the workspace value. | Restores the captured ceiling. |
| `open_tasks` | `open_tasks`, a list of `id`, `kind`, `state` and `assignee` for tasks not in `completed`, `declined`, `cancelled` or `superseded`. | Informational only. Tasks are not restored. |
| `policy` | `routing_policy_uri`, when present and non-empty. | Informational only. |
| `audit` | `audit_seq`. | Informational only. History is never truncated. |

Optional absent or empty fields and empty `members`/`open_tasks`
collections MUST be omitted. Numeric zero is not empty. The structural
`state` object remains present even when the selected slices have no values
to expose. Member capabilities, keys and joined timestamps, and task
inputs, outputs, histories and review bodies, are not part of this
projection. Full tasks remain in their audit entries, and the snapshot
artefact does not duplicate them.

The `include` list retains the caller's selection order. `include: []` and
`what_to_restore: []` MUST be refused with `-32602`. Omitting `include`
selects `members`, `open_tasks` and `mode_ceiling`, and omitting
`what_to_restore` selects the slices the snapshot captured. A non-empty
list selects only the slices it names.

Rollback MUST read the captured `artefact.content.state`. There is no
separate internal wire representation. Restoring mutable fields must not
alias them back into the saved snapshot. The snapshot's content and hash
remain stable after the live state changes or a library caller modifies a
returned response.

`control.snapshot` captures workspace state at a point in time:

```json
{
  "method": "control.snapshot",
  "params": {
    "workspace": "wsp_support_triage",
    "from":      "human:jordan-ops@example.org",
    "to":        "service:coordinator@example.org",
    "ts":        "2026-05-17T16:20:10Z",
    "label":     "pre-rollback-investigation",
    "include":   ["members", "open_tasks", "policy", "mode_ceiling"]
  }
}
```

The call returns a snapshot artefact id, which the caller can pass to
`control.rollback`. A capture that selects only `mode_ceiling` returns this
canonical response, with the identifiers and timestamp of a deterministic
fixture:

```json
{
  "snapshot_artefact_id": "art_01HF7YAT010009WDVSQ5ZMMZ0N",
  "audit_seq": 3,
  "artefact": {
    "id": "art_01HF7YAT010009WDVSQ5ZMMZ0N",
    "kind": "snapshot",
    "produced_by": "human:reviewer@example.org",
    "produced_at": "2023-11-14T22:13:24.000Z",
    "content_hash": "sha256:03c0428e5b84736c4fbcb4274d10da851dfb1f57d87dfc927694b037c284d4a0",
    "content": {
      "workspace": "wsp_snapshot_conformance",
      "audit_seq": 3,
      "include": [
        "mode_ceiling"
      ],
      "state": {
        "mode_ceiling": "production"
      }
    }
  }
}
```

Shared [conformance vectors](../conformance/control-snapshot-vectors.md) fix
the exact responses and hashes for each slice and for the default
projection.

`control.rollback` does not truncate the audit log. The call is appended as
one entry, and the slices it names are restored in place from the snapshot,
so the interim history remains visible. The result carries
`rolled_back_to`, `audit_seq`, `restored` and any `reason`.

```json
{
  "method": "control.rollback",
  "params": {
    "workspace":              "wsp_support_triage",
    "from":                   "human:jordan-ops@example.org",
    "to":                     "service:coordinator@example.org",
    "ts":                     "2026-05-17T16:38:00Z",
    "to_snapshot_artefact_id": "art_…",
    "what_to_restore":         ["members", "mode_ceiling"],
    "reason":                  "Reverting active-agents list to exclude v3.3."
  }
}
```

---

## 4. Supersede

`control.supersede` replaces a task with a successor. It accepts a task in
any state, terminal states included (SPECIFICATION §8.1):

```json
{
  "method": "control.supersede",
  "params": {
    "workspace": "wsp_support_triage",
    "from":      "human:jordan-ops@example.org",
    "to":        "service:coordinator@example.org",
    "ts":        "2026-05-17T16:24:00Z",
    "task_id":   "tsk_OLD",
    "successor_task": {
      "kind": "draft_response",
      "assignee": "agent:triage-bot#v3.2",
      "input": { "...": "..." }
    },
    "reason": "v3.3 produced inappropriate tone; redoing on v3.2."
  }
}
```

The old task moves to `superseded`, which is terminal, and the successor is
created with a `supersedes` link to it. The successor requires review when
the old task did, or when the successor is a `trial` task on a workspace
that advertises `modes/1.0`, whatever `successor_task.review_required`
says, so superseding never removes a required review. Otherwise the
successor's `review_required` applies. The successor carries the old task's
authors as `prior_authors`, and any review of the successor counts them
among its authors ([review profile §3.1](./review.md#31-reviewrequest)).

---

## 5. Privilege

Every `control.*` method is privileged. Where step-up is enforced through
the `identity-oidc` profile, a human member, or one bound to a token, needs
a recent `auth_time`. Beyond that any member may call these methods, and
restricting them to a role is left to the deployment.

One limit holds whatever the deployment adds. The authors of the work may
not end its required review with no decision
([review profile §3.1](./review.md#31-reviewrequest)). From the moment a
review that a task requires opens until the task ends, unless a reviewer
has rejected the round under review, `control.cancel` and
`control.supersede` from one of the review's authors MUST be refused with
`-32011`, whether the task is under review, paused, or taken back by its
authors. From the same authors, a `task.update` taking the paused task to
`cancelled` is refused in the same way, and so are `control.cancel` and
`control.supersede` on a successor that an escalation or a supersede makes,
until a review has opened on that successor.

---

## 6. Error codes

| Code      | Meaning                                                  |
|-----------|----------------------------------------------------------|
| `-32060`  | Allocated for a stale step-up. The Coordinator answers that condition with `-32402` from `identity-oidc`, so this code is not returned. |
| `-32061`  | `control.pause` or `control.cancel` on a `completed`, `declined`, `cancelled` or `superseded` task, or `control.resume` on a task that is not paused. A caller who is not a workspace member is refused with `-32011`, and so is an author of an open required review who cancels or supersedes its task (§5). |
| `-32062`  | The snapshot artefact was not found.                     |
| `-32063`  | The workspace is paused, or the participant a call would assign a task to is paused. That participant is the assignee of `task.create`, `control.supersede` or `escalate.raise`, the acceptor of `handoff.accept`, or the one a `task.route` policy picks. |

---

## 7. Composition notes

- With `modes`, `control.set_mode_ceiling` is the protocol-level way to
  promote or demote modes.
- With `audit-scitt`, control operations sit on the hash-linked chain like
  any other accepted call. `audit.submit_to_scitt` assembles a SCITT
  statement for each entry in a range, and once the deployment signs and
  registers those statements, operational changes gain cryptographic
  non-repudiation.
- With `identity-oidc`, step-up authentication is the recommended gate for
  privileged operations.

---

## 8. Worked example

[`../examples/09-pause-resume-rollback.md`](../examples/09-pause-resume-rollback.md)
walks through these operations in full.
