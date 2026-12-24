# Example 09: Pause, resume, snapshot and rollback

A new version of the triage bot, v3.3, has gone live in a support workspace.
Within half an hour, a service that counts overrides sees reviewers correcting
the bot's tone far more often than before. Jordan, the operator on call,
pauses the agent, takes a snapshot, looks into the problem and moves the work
back to v3.2.

The `control.*` calls are privileged. Where the coordinator enforces step-up
authentication, the caller needs a recent sign-in. Apart from that any member
may send them, and limiting them to operators is up to the deployment.

To send the calls on this page to a coordinator and see each answer, run this
from a clone:

```bash
python examples/run.py 09
```

<details>
<summary>The calls that set the workspace up, with one ticket under way</summary>

```json
[
  { "jsonrpc": "2.0", "id": "09-a", "method": "workspace.create",
    "params": { "workspace": "wsp_support_triage", "from": "human:jordan@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T15:40:00.000Z",
      "profiles": ["core/1.0", "review/1.0", "control/1.0"], "mode": "production" } },
  { "jsonrpc": "2.0", "id": "09-b", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "human:jordan@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T15:40:01.000Z",
      "type": "human", "role": "operator" } },
  { "jsonrpc": "2.0", "id": "09-c", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "human:alice@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T15:40:02.000Z",
      "type": "human", "role": "reviewer" } },
  { "jsonrpc": "2.0", "id": "09-d", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "agent:triage-bot#v3.2",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T15:40:03.000Z",
      "type": "agent", "role": "drafter" } },
  { "jsonrpc": "2.0", "id": "09-e", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "agent:triage-bot#v3.3",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T15:45:00.000Z",
      "type": "agent", "role": "drafter" } },
  { "jsonrpc": "2.0", "id": "09-f", "method": "task.create",
    "params": { "workspace": "wsp_support_triage", "from": "human:alice@example.org",
      "to": "agent:triage-bot#v3.3", "ts": "2026-05-17T16:15:20.000Z",
      "kind": "draft_response", "assignee": "agent:triage-bot#v3.3",
      "input": { "ticket_id": "INC-48377" }, "review_required": true } },
  { "jsonrpc": "2.0", "id": "09-g", "method": "task.update",
    "params": { "workspace": "wsp_support_triage", "from": "agent:triage-bot#v3.3",
      "to": "human:alice@example.org", "ts": "2026-05-17T16:15:21.000Z",
      "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N", "state": "in_progress" } }
]
```

</details>

---

## 9.1 Jordan pauses the agent

The alert reaches Jordan by phone. Overrides that soften the tone are at 67%
over the last half hour, where v3.2 had 18%. Jordan sends `control.pause`:

```json
{
  "jsonrpc": "2.0",
  "id": "09-1",
  "method": "control.pause",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:jordan@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T16:19:42.014Z",
    "scope": "participant",
    "participant_uri": "agent:triage-bot#v3.3",
    "reason": "Override rate has jumped. No new work until we know why."
  }
}
```

```json
{
  "result": {
    "scope": "participant",
    "participant_uri": "agent:triage-bot#v3.3",
    "paused": true,
    "in_flight_policy": "allow_to_complete"
  }
}
```

`scope` can be `task`, `participant` or `workspace`. Jordan pauses the agent
alone, so the people and the other agent carry on. The work v3.3 has under way
can finish, and the coordinator refuses to give it more:

```json
{
  "jsonrpc": "2.0",
  "id": "09-2",
  "method": "task.create",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "agent:triage-bot#v3.3",
    "ts": "2026-05-17T16:20:01.000Z",
    "kind": "draft_response",
    "assignee": "agent:triage-bot#v3.3",
    "input": { "ticket_id": "INC-48380" }
  }
}
```

```json
{
  "error": { "code": -32063, "message": "Assignee agent:triage-bot#v3.3 is paused" }
}
```

---

## 9.2 Jordan takes a snapshot

Before changing anything, Jordan records how the workspace stands:

```json
{
  "jsonrpc": "2.0",
  "id": "09-3",
  "method": "control.snapshot",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:jordan@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T16:20:10.000Z",
    "label": "before-the-investigation",
    "include": ["members", "open_tasks", "mode_ceiling"]
  }
}
```

The answer names the snapshot, which a later rollback can restore from, and
says what it holds. The list of members is left out here:

```json
{
  "result": {
    "snapshot_artefact_id": "art_01HF7YAT02000KRVQKEBZ99Y1A",
    "audit_seq": 9,
    "artefact": {
      "kind": "snapshot",
      "content_hash": "sha256:6e46a5768ecfd0dc60bfaf1f4f7752c8a9e7375016f4aad3d0138d6ab09998ef",
      "content": {
        "label": "before-the-investigation",
        "state": {
          "open_tasks": [
            { "id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N", "kind": "draft_response",
              "state": "in_progress", "assignee": "agent:triage-bot#v3.3" }
          ],
          "mode_ceiling": "production"
        }
      }
    }
  }
}
```

---

## 9.3 A ticket moves to the old version

Jordan replaces the ticket v3.3 is working on with a new task for v3.2:

```json
{
  "jsonrpc": "2.0",
  "id": "09-4",
  "method": "control.supersede",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:jordan@example.org",
    "to": "agent:triage-bot#v3.2",
    "ts": "2026-05-17T16:24:00.001Z",
    "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
    "successor_task": {
      "kind": "draft_response",
      "assignee": "agent:triage-bot#v3.2",
      "input": { "ticket_id": "INC-48377" }
    },
    "reason": "v3.3 gets the tone wrong. v3.2 will write this one."
  }
}
```

```json
{
  "result": {
    "superseded_task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
    "new_task_id": "tsk_01HF7YAT03000XN9KD5HYXYX1Z"
  }
}
```

The first task moves to `superseded`, where it stays, and the new one starts
as `created`. It requires a review because the first one did.

---

## 9.4 Jordan narrows what agents may do, then rolls back

While the team looks for the cause, Jordan lowers the highest mode a new task
may have:

```json
{
  "jsonrpc": "2.0",
  "id": "09-5",
  "method": "control.set_mode_ceiling",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:jordan@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T16:26:30.000Z",
    "new_ceiling": "trial",
    "reason": "Trial only while we look into v3.3."
  }
}
```

Fifteen minutes later the cause is clear, and it is in v3.3 alone. Jordan puts
the ceiling back as it was at the snapshot:

```json
{
  "jsonrpc": "2.0",
  "id": "09-6",
  "method": "control.rollback",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:jordan@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T16:38:00.001Z",
    "to_snapshot_artefact_id": "art_01HF7YAT02000KRVQKEBZ99Y1A",
    "what_to_restore": ["mode_ceiling"],
    "reason": "The fault is in v3.3 alone, which stays paused."
  }
}
```

```json
{
  "result": {
    "rolled_back_to": "art_01HF7YAT02000KRVQKEBZ99Y1A",
    "restored": ["mode_ceiling"]
  }
}
```

A rollback can restore the mode ceiling, and the roles and scopes of members
who are still there. It removes nobody, and v3.3 stays paused.

`control.rollback` never shortens the log. It adds one entry and changes the
state in place, so the trouble, the pause, the snapshot and the new task all
stay visible.

---

## 9.5 The agent comes back

Two days later v3.3 has a fix, and Jordan resumes it:

```json
{
  "jsonrpc": "2.0",
  "id": "09-7",
  "method": "control.resume",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:jordan@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-19T10:05:00.000Z",
    "scope": "participant",
    "participant_uri": "agent:triage-bot#v3.3",
    "reason": "The tone is fixed and tested."
  }
}
```

```json
{
  "result": {
    "scope": "participant",
    "participant_uri": "agent:triage-bot#v3.3",
    "paused": false
  }
}
```

Any member can lift the pause except the paused agent itself.

---

## 9.6 Reading the incident back

The person who writes the report asks for each kind of control call in turn:

```json
{
  "jsonrpc": "2.0",
  "id": "09-8",
  "method": "audit.read",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-20T09:00:00.000Z",
    "filter": { "method": "control.pause" }
  }
}
```

```json
{
  "result": {
    "entries": [
      {
        "seq": 7,
        "envelope": {
          "method": "control.pause",
          "params": {
            "from": "human:jordan@example.org",
            "participant_uri": "agent:triage-bot#v3.3",
            "reason": "Override rate has jumped. No new work until we know why."
          }
        }
      }
    ]
  }
}
```

`filter.method` takes one method. The refused `task.create` is on the log as
well, under `request` with its code, because Alice is a member. A filter on
`"outcome": "refused"` finds it.

---

## What this gives you

One agent stopped taking new work, and nobody else had to. The log shows what
went wrong and each step Jordan took, the rollback included.

Continue with [`10-end-to-end-workflow.md`](./10-end-to-end-workflow.md),
where one ticket runs through several of these profiles.
