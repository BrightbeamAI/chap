# Example 02: Task delegation

Alice works in customer support, and she has a stack of tickets. She hands
one that is not urgent, from a customer whose order is late, to the triage
bot. The bot drafts the reply and reports back. Later it meets a case it may
not decide, and hands that one to a person.

To send the calls on this page to a coordinator and see each answer, run this
from a clone:

```bash
python examples/run.py 02
```

<details>
<summary>The calls that set the workspace up</summary>

```json
[
  { "jsonrpc": "2.0", "id": "02-a", "method": "workspace.create",
    "params": { "workspace": "wsp_support_triage", "from": "human:alice@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:00.000Z",
      "profiles": ["core/1.0", "review/1.0"], "mode": "production" } },
  { "jsonrpc": "2.0", "id": "02-b", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "human:alice@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:01.000Z",
      "type": "human", "role": "reviewer" } },
  { "jsonrpc": "2.0", "id": "02-c", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "human:carol@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:02.000Z",
      "type": "human", "role": "warranty specialist" } },
  { "jsonrpc": "2.0", "id": "02-d", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "agent:triage-bot#v3.2",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T09:00:00.012Z",
      "type": "agent", "role": "drafter" } }
]
```

</details>

---

## 2.1 A person delegates to an agent

Alice's client sends a `task.create`:

```json
{
  "jsonrpc": "2.0",
  "id": "02-1",
  "method": "task.create",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "agent:triage-bot#v3.2",
    "ts": "2026-05-17T09:14:22.184Z",
    "kind": "draft_response",
    "assignee": "agent:triage-bot#v3.2",
    "input": {
      "ticket_id": "INC-48219",
      "customer_message": "Hi, my order #ORD-91204 hasn't arrived after 10 days. Tracking just shows 'in transit'. Please advise.",
      "language": "en",
      "intent_hint": "delivery_delay"
    },
    "deadline": "2026-05-17T09:30:00Z",
    "review_required": true,
    "idempotency_key": "alice-INC-48219-draft"
  }
}
```

The coordinator checks that Alice and the agent are members, that the agent is
not paused, and that the task's mode is within the workspace's ceiling. It then
creates the task and answers with its id:

```json
{
  "result": { "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N", "state": "created" }
}
```

A second `task.create` with the same `idempotency_key` gets the same `task_id`
and makes no second task, so Alice's client can retry safely. The coordinator
sends the agent nothing. The agent learns of the task from the deployment, or
by reading the log.

---

## 2.2 The agent takes the task

```json
{
  "jsonrpc": "2.0",
  "id": "02-2",
  "method": "task.update",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "agent:triage-bot#v3.2",
    "to": "human:alice@example.org",
    "ts": "2026-05-17T09:14:22.612Z",
    "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
    "state": "in_progress",
    "progress_note": "Picked up. A draft should take about five seconds."
  }
}
```

```json
{
  "result": { "state": "in_progress" }
}
```

An agent that will not take the work sends the same call with `declined` as
the state.

---

## 2.3 The agent reports progress

As it works the agent calls two MCP tools. It reports each one with another
`task.update`, which leaves the state as it is:

```json
{
  "jsonrpc": "2.0",
  "id": "02-3",
  "method": "task.update",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "agent:triage-bot#v3.2",
    "to": "human:alice@example.org",
    "ts": "2026-05-17T09:14:24.103Z",
    "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
    "state": "in_progress",
    "progress_note": "Looked up the order. Checking the shipping status."
  }
}
```

Every note stays in the log, so anyone can see later how the draft came
together.

---

## 2.4 The agent hands in its draft

```json
{
  "jsonrpc": "2.0",
  "id": "02-4",
  "method": "task.complete",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "agent:triage-bot#v3.2",
    "to": "human:alice@example.org",
    "ts": "2026-05-17T09:14:27.012Z",
    "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
    "output": {
      "subject": "Re: order ORD-91204",
      "body": "Hi, thank you for writing to us about order #ORD-91204. The parcel left our regional sorting facility on 12 May and is with the local carrier in your area, who will try to deliver it tomorrow, 18 May. If it does not arrive by the end of the day, please reply to this email and I will open a missing-parcel investigation. I am sorry for the delay.",
      "tone": "apologetic",
      "citations": [
        {
          "kind": "mcp_tool_invocation",
          "server": "https://tools.example.org/orders",
          "tool": "lookup_order",
          "call_id": "call_01HZ9YX7K3X8M2V4N6P8R0T3H",
          "input_hash": "sha256:b2c3d4e5f6071829304152637485960718293041526374859607182930415263",
          "output_hash": "sha256:d4e5f607182930415263748596071829304152637485960718293041526374a4"
        },
        {
          "kind": "mcp_tool_invocation",
          "server": "https://tools.example.org/shipping",
          "tool": "carrier_tracking",
          "call_id": "call_01HZ9YX7K3X8M2V4N6P8R0T3J",
          "input_hash": "sha256:e5f607182930415263748596071829304152637485960718293041526374a4b5",
          "output_hash": "sha256:f6071829304152637485960718293041526374859607182930415263748596c6"
        }
      ]
    },
    "confidence": "0.91"
  }
}
```

```json
{
  "result": { "state": "review_requested" }
}
```

Alice asked for a review, so the task does not complete yet. The draft waits
for a person to decide on it, which is where
[example 03](./03-review-and-approve.md) begins.

The output is any JSON the two sides agree on, and here it names the tool
calls the draft rests on. CHAP hashes whole numbers only, so the confidence is
a string.

---

## 2.5 An agent delegates to a person

Some cases are beyond what an agent may decide, such as an exception to a
product's warranty. The agent opens a task for Carol, who is a member of the
workspace:

```json
{
  "jsonrpc": "2.0",
  "id": "02-5",
  "method": "task.create",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "agent:triage-bot#v3.2",
    "to": "human:carol@example.org",
    "ts": "2026-05-17T10:02:11.510Z",
    "kind": "warranty_review",
    "assignee": "human:carol@example.org",
    "input": {
      "ticket_id": "INC-48227",
      "product_id": "PROD-WX-220",
      "purchase_date": "2024-09-04",
      "issue": "The backlight failed after the standard 12-month warranty. The customer cites an 18-month statutory protection in their region.",
      "note": "I am not authorised to grant exceptions."
    },
    "deadline": "2026-05-17T18:00:00Z"
  }
}
```

Carol starts it with a `task.update`, as the agent did:

```json
{
  "jsonrpc": "2.0",
  "id": "02-6",
  "method": "task.update",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:carol@example.org",
    "to": "agent:triage-bot#v3.2",
    "ts": "2026-05-17T10:20:40.000Z",
    "task_id": "tsk_01HF7YAT02000KRVQKEBZ99Y1A",
    "state": "in_progress"
  }
}
```

A task has the same shape whoever opens it, and the URIs show who is doing
what.

---

## What this gives you

Alice's task has four entries in the log, for its creation, its start, the
progress note and the draft. The hashes travel with the draft, so anyone who
can read the MCP servers' logs can check later that the draft rests on what
the tools returned. The deadline is recorded, and the coordinator does not act
on it.

Continue with [`03-review-and-approve.md`](./03-review-and-approve.md), where
Alice reviews the draft.
