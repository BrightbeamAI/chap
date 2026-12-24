# Example 07: Shift-change handoff

An incident-response workspace is staffed around the clock. Daniel, a senior
responder, finishes his shift at 17:00 with three incidents still open. He
passes them to Priya with a handoff that says where each one stands, so she
does not have to search the chat to find out.

The same calls suit an escalation between specialist teams, cover that follows
the sun from one region to the next, and a person who has to go offline.

To send the calls on this page to a coordinator and see each answer, run this
from a clone:

```bash
python examples/run.py 07
```

<details>
<summary>The calls that set the workspace up, with Daniel's three tasks</summary>

```json
[
  { "jsonrpc": "2.0", "id": "07-a", "method": "workspace.create",
    "params": { "workspace": "wsp_incident_response", "from": "human:daniel@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T09:00:00.000Z",
      "profiles": ["core/1.0", "handoff/1.0"], "mode": "production" } },
  { "jsonrpc": "2.0", "id": "07-b", "method": "participant.join",
    "params": { "workspace": "wsp_incident_response", "from": "human:daniel@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T09:00:01.000Z",
      "type": "human", "role": "responder" } },
  { "jsonrpc": "2.0", "id": "07-c", "method": "participant.join",
    "params": { "workspace": "wsp_incident_response", "from": "human:priya@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T09:00:02.000Z",
      "type": "human", "role": "responder" } },
  { "jsonrpc": "2.0", "id": "07-d", "method": "participant.join",
    "params": { "workspace": "wsp_incident_response", "from": "human:sam@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T09:00:03.000Z",
      "type": "human", "role": "responder" } },
  { "jsonrpc": "2.0", "id": "07-e", "method": "participant.join",
    "params": { "workspace": "wsp_incident_response", "from": "service:pager@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T09:00:04.000Z",
      "type": "service", "role": "alerting" } },
  { "jsonrpc": "2.0", "id": "07-f", "method": "task.create",
    "params": { "workspace": "wsp_incident_response", "from": "service:pager@example.org",
      "to": "human:daniel@example.org", "ts": "2026-05-17T15:50:00.000Z",
      "kind": "incident", "assignee": "human:daniel@example.org",
      "input": { "title": "Third-party API outage" } } },
  { "jsonrpc": "2.0", "id": "07-g", "method": "task.create",
    "params": { "workspace": "wsp_incident_response", "from": "service:pager@example.org",
      "to": "human:daniel@example.org", "ts": "2026-05-17T16:05:00.000Z",
      "kind": "incident", "assignee": "human:daniel@example.org",
      "input": { "title": "Raised error rate in checkout" } } },
  { "jsonrpc": "2.0", "id": "07-h", "method": "task.create",
    "params": { "workspace": "wsp_incident_response", "from": "human:daniel@example.org",
      "to": "human:daniel@example.org", "ts": "2026-05-17T16:40:00.000Z",
      "kind": "status_page_update", "assignee": "human:daniel@example.org",
      "input": { "title": "Status page for the checkout incident" } } }
]
```

</details>

---

## 7.1 Daniel proposes a handoff

One `handoff.propose` covers all three tasks, and says for each one where the
work stands and what to do next:

```json
{
  "jsonrpc": "2.0",
  "id": "07-1",
  "method": "handoff.propose",
  "params": {
    "workspace": "wsp_incident_response",
    "from": "human:daniel@example.org",
    "to": "human:priya@example.org",
    "ts": "2026-05-17T16:50:14.001Z",
    "summary": "End of my shift, with three open incidents. The checkout error rate is falling. The vendor outage may still surprise us.",
    "tasks": [
      {
        "task_id": "tsk_01HF7YAT02000KRVQKEBZ99Y1A",
        "title": "Raised error rate in checkout",
        "status_summary": "It began at 16:05, peaked at 4.2% at 16:18 and is now 1.1%. The likely cause is the cache-warm step in the order-history service.",
        "next_action": "Check that the cache-warm fix goes out at 17:30, and that the rate stays below 0.5% for 30 minutes.",
        "blockers": []
      },
      {
        "task_id": "tsk_01HF7YAT03000XN9KD5HYXYX1Z",
        "title": "Status page for the checkout incident",
        "status_summary": "The draft went to legal at 16:40.",
        "next_action": "Publish it when legal approves, or revise it when they do not.",
        "blockers": ["Legal has until 17:15 to answer"]
      },
      {
        "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
        "title": "Third-party API outage",
        "status_summary": "The vendor expects to be back at 18:00. Exports are off, and customers see no alarms.",
        "next_action": "If the vendor misses 18:00, send customers the prepared message.",
        "blockers": ["The vendor's repair"]
      }
    ],
    "context_links": ["https://status.example.org/incidents/4412"]
  }
}
```

```json
{
  "result": { "handoff_id": "hnd_01HF7YAT040017HQF6WQYJKW2M" }
}
```

The coordinator refuses the proposal with `-32050` if any of the tasks is not
Daniel's to give. Until Priya accepts, all three stay with him. Telling her
about the proposal is up to the deployment, because the coordinator sends no
notifications.

---

## 7.2 Priya accepts

```json
{
  "jsonrpc": "2.0",
  "id": "07-2",
  "method": "handoff.accept",
  "params": {
    "workspace": "wsp_incident_response",
    "from": "human:priya@example.org",
    "to": "human:daniel@example.org",
    "ts": "2026-05-17T16:54:02.221Z",
    "handoff_id": "hnd_01HF7YAT040017HQF6WQYJKW2M",
    "accepted_task_ids": ["tsk_01HF7YAT02000KRVQKEBZ99Y1A", "tsk_01HF7YAT03000XN9KD5HYXYX1Z", "tsk_01HF7YAT010009WDVSQ5ZMMZ0N"],
    "comment": "I have them. I will call you if the vendor slips."
  }
}
```

In one step the coordinator makes Priya the assignee of all three:

```json
{
  "result": {
    "accepted": true,
    "task_ids": ["tsk_01HF7YAT02000KRVQKEBZ99Y1A", "tsk_01HF7YAT03000XN9KD5HYXYX1Z", "tsk_01HF7YAT010009WDVSQ5ZMMZ0N"],
    "assignee": "human:priya@example.org"
  }
}
```

The log gains two entries, Daniel's proposal with its summaries and Priya's
acceptance. Until she accepts, Daniel is still responsible for the tasks, and
anything he does to them appears between the two.

---

## 7.3 What if the other person declines?

The next morning the vendor's outage is still open. Priya offers it back to
Daniel:

```json
{
  "jsonrpc": "2.0",
  "id": "07-3",
  "method": "handoff.propose",
  "params": {
    "workspace": "wsp_incident_response",
    "from": "human:priya@example.org",
    "to": "human:daniel@example.org",
    "ts": "2026-05-18T07:55:00.000Z",
    "summary": "The vendor is still down.",
    "tasks": [
      { "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N", "status_summary": "The customer message went out at 18:10. The vendor now says noon." }
    ]
  }
}
```

Daniel cannot take it, and says who might:

```json
{
  "jsonrpc": "2.0",
  "id": "07-4",
  "method": "handoff.decline",
  "params": {
    "workspace": "wsp_incident_response",
    "from": "human:daniel@example.org",
    "to": "human:priya@example.org",
    "ts": "2026-05-18T07:58:30.000Z",
    "handoff_id": "hnd_01HF7YAT05001HE5B0KXY78V39",
    "reason": "I have just taken on the database migration incident.",
    "suggested_target": "human:sam@example.org"
  }
}
```

```json
{
  "result": { "recorded": true, "state": "declined" }
}
```

The task stays with Priya. The decline and its reason are in the log, so the
people who run operations can see who declines and why.

---

## 7.4 A handoff to a group

Priya offers the task to the group on call, and the first to accept takes it:

```json
{
  "jsonrpc": "2.0",
  "id": "07-5",
  "method": "handoff.propose",
  "params": {
    "workspace": "wsp_incident_response",
    "from": "human:priya@example.org",
    "to": "group:incident-on-call@example.org",
    "ts": "2026-05-18T08:00:00.000Z",
    "summary": "The vendor is still down. I finish at 08:15.",
    "tasks": [
      { "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N", "next_action": "Call the vendor at noon." }
    ]
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": "07-6",
  "method": "handoff.accept",
  "params": {
    "workspace": "wsp_incident_response",
    "from": "human:sam@example.org",
    "to": "human:priya@example.org",
    "ts": "2026-05-18T08:02:41.000Z",
    "handoff_id": "hnd_01HF7YAT06001VAK6TB3XVXT3Y"
  }
}
```

The coordinator does not know who belongs to a group, so any member of the
workspace can accept. It refuses a second acceptance:

```json
{
  "jsonrpc": "2.0",
  "id": "07-7",
  "method": "handoff.accept",
  "params": {
    "workspace": "wsp_incident_response",
    "from": "human:daniel@example.org",
    "to": "human:priya@example.org",
    "ts": "2026-05-18T08:02:55.000Z",
    "handoff_id": "hnd_01HF7YAT06001VAK6TB3XVXT3Y"
  }
}
```

```json
{
  "error": { "code": -32051, "message": "Handoff already accepted" }
}
```

---

## What this gives you

Priya starts from the status, the blockers and the next action of each task,
in fields a program can read too. An auditor can see when responsibility moved
and by whose action. A handoff that nobody accepts stays open in the log,
where a gap in cover can be seen.

Continue with
[`08-multi-human-deliberation.md`](./08-multi-human-deliberation.md), where
three people decide something together.
