# Example 04: Abstain and escalate

Alice, a junior reviewer, is asked to approve a refund of £450, and may
approve up to £200. She abstains and gives her reason, and the refund goes to
her manager, Bob. Later the agent meets a message it cannot read and declines
the task.

To send the calls on this page to a coordinator and see each answer, run this
from a clone:

```bash
python examples/run.py 04
```

<details>
<summary>The calls that set the workspace up</summary>

```json
[
  { "jsonrpc": "2.0", "id": "04-a", "method": "workspace.create",
    "params": { "workspace": "wsp_support_triage", "from": "service:refund-policy@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:00.000Z",
      "profiles": ["core/1.0", "review/1.0"], "mode": "production" } },
  { "jsonrpc": "2.0", "id": "04-b", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "service:refund-policy@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:01.000Z",
      "type": "service", "role": "refund policy" } },
  { "jsonrpc": "2.0", "id": "04-c", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "human:alice@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:02.000Z",
      "type": "human", "role": "reviewer" } },
  { "jsonrpc": "2.0", "id": "04-d", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "human:bob@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:03.000Z",
      "type": "human", "role": "manager" } },
  { "jsonrpc": "2.0", "id": "04-e", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "human:jimin@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:04.000Z",
      "type": "human", "role": "multilingual support" } },
  { "jsonrpc": "2.0", "id": "04-f", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "agent:triage-bot#v3.2",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T09:00:00.012Z",
      "type": "agent", "role": "drafter" } }
]
```

</details>

---

## 4.1 The refund

A service that follows the company's refund policy has joined the workspace. It
gives the agent a refund to work out:

```json
{
  "jsonrpc": "2.0",
  "id": "04-1",
  "method": "task.create",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "service:refund-policy@example.org",
    "to": "agent:triage-bot#v3.2",
    "ts": "2026-05-17T10:58:30.000Z",
    "kind": "refund_decision",
    "assignee": "agent:triage-bot#v3.2",
    "input": {
      "ticket_id": "INC-48244",
      "customer_id": "CUST-7K2M9",
      "message": "The product arrived damaged, and I do not want a replacement."
    }
  }
}
```

The agent proposes the refund and asks Alice to review it:

```json
{
  "jsonrpc": "2.0",
  "id": "04-2",
  "method": "review.request",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "agent:triage-bot#v3.2",
    "to": ["human:alice@example.org"],
    "ts": "2026-05-17T10:59:02.000Z",
    "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
    "artefact": {
      "decision": "refund",
      "amount": "450.00",
      "currency": "GBP",
      "reason": "The product arrived damaged, and the customer has turned down a replacement."
    }
  }
}
```

A rejection would say that the refund is wrong. It is probably right, and it
needs someone with a higher limit than Alice's.

---

## 4.2 Alice abstains

```json
{
  "jsonrpc": "2.0",
  "id": "04-3",
  "method": "abstain.declare",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T11:02:14.301Z",
    "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
    "reason": "The refund is £450 and I may approve up to £200.",
    "category": "out_of_authority",
    "suggested_escalation_target": "human:bob@example.org"
  }
}
```

```json
{
  "result": { "state": "abstained" }
}
```

An abstention closes the review for everyone it was addressed to. The task
stays in `abstained` until someone hands it on.

---

## 4.3 The refund goes to Bob

The policy says who takes a refund above £200. The coordinator does not read
that policy, so the service follows it and sends `escalate.raise`:

```json
{
  "jsonrpc": "2.0",
  "id": "04-4",
  "method": "escalate.raise",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "service:refund-policy@example.org",
    "to": "human:bob@example.org",
    "ts": "2026-05-17T11:02:14.412Z",
    "original_task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
    "new_task": {
      "kind": "refund_decision",
      "assignee": "human:bob@example.org",
      "input": {
        "ticket_id": "INC-48244",
        "customer_id": "CUST-7K2M9",
        "proposed": { "decision": "refund", "amount": "450.00", "currency": "GBP" },
        "abstained": "human:alice@example.org",
        "abstention_reason": "The refund is £450 and I may approve up to £200."
      }
    }
  }
}
```

```json
{
  "result": {
    "new_task_id": "tsk_01HF7YAT02000KRVQKEBZ99Y1A",
    "escalated_from": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N"
  }
}
```

The first task moves to `escalated`, and each task names the other. The new
one starts with the `input` given here, so the service repeats what Bob needs.
It requires a review because the first task held one, which suits this company.
A refund above £200 takes two people.

Bob agrees with the refund and hands in his decision:

```json
{
  "jsonrpc": "2.0",
  "id": "04-5",
  "method": "task.complete",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:bob@example.org",
    "to": "service:refund-policy@example.org",
    "ts": "2026-05-17T11:20:45.000Z",
    "task_id": "tsk_01HF7YAT02000KRVQKEBZ99Y1A",
    "output": {
      "decision": "refund",
      "amount": "450.00",
      "currency": "GBP",
      "reason": "Damaged on arrival. The photos in the ticket show it."
    }
  }
}
```

```json
{
  "result": { "state": "review_requested" }
}
```

The review is open to the people who had no part in the work, which now means
Alice and Jimin. Alice's limit covers a second signature, so she confirms it:

```json
{
  "jsonrpc": "2.0",
  "id": "04-6",
  "method": "decide.approve",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T11:24:10.000Z",
    "task_id": "tsk_01HF7YAT02000KRVQKEBZ99Y1A",
    "comment": "Bob's decision matches the policy."
  }
}
```

```json
{
  "result": { "state": "completed" }
}
```

---

## 4.4 The agent declines a task

An agent can also be given work it cannot do. This time the customer writes in
Korean:

```json
{
  "jsonrpc": "2.0",
  "id": "04-7",
  "method": "task.create",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "agent:triage-bot#v3.2",
    "ts": "2026-05-17T11:29:58.000Z",
    "kind": "draft_response",
    "assignee": "agent:triage-bot#v3.2",
    "input": { "ticket_id": "INC-48251", "customer_message": "주문한 상품이 아직 도착하지 않았습니다." }
  }
}
```

`abstain.declare` answers an open review, and this task has none. The agent
declines the task with a `task.update`:

```json
{
  "jsonrpc": "2.0",
  "id": "04-8",
  "method": "task.update",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "agent:triage-bot#v3.2",
    "to": "human:alice@example.org",
    "ts": "2026-05-17T11:30:00.100Z",
    "task_id": "tsk_01HF7YAT03000XN9KD5HYXYX1Z",
    "state": "declined",
    "progress_note": "The message is in Korean. I am set up for English, French, German and Spanish."
  }
}
```

```json
{
  "result": { "state": "declined" }
}
```

Alice escalates it to Jimin, who reads Korean. A group cannot be an assignee,
so she names one person:

```json
{
  "jsonrpc": "2.0",
  "id": "04-9",
  "method": "escalate.raise",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "human:jimin@example.org",
    "ts": "2026-05-17T11:31:20.000Z",
    "original_task_id": "tsk_01HF7YAT03000XN9KD5HYXYX1Z",
    "new_task": {
      "assignee": "human:jimin@example.org",
      "input": { "ticket_id": "INC-48251", "customer_message": "주문한 상품이 아직 도착하지 않았습니다." }
    }
  }
}
```

An agent that cannot do something reliably should decline it. A guess looks
like any other draft, and people and programs can count and route a declined
task.

---

## 4.5 Counting abstentions

An auditor asks for the abstentions:

```json
{
  "jsonrpc": "2.0",
  "id": "04-10",
  "method": "audit.read",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:auditor@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-24T11:00:00.000Z",
    "filter": { "method": "abstain.declare" }
  }
}
```

```json
{
  "result": {
    "entries": [
      {
        "seq": 8,
        "envelope": {
          "method": "abstain.declare",
          "params": {
            "from": "human:alice@example.org",
            "ts": "2026-05-17T11:02:14.301Z",
            "category": "out_of_authority"
          }
        }
      }
    ]
  }
}
```

The filter takes a method, a sender, a task or an outcome. The auditor's
script does the rest, such as counting a month's abstentions by category.

---

## What this gives you

The log says who stood aside, why, and who took the work on. Abstention rates
by category tell you where to narrow an agent's work or raise a reviewer's
limit.

Continue with [`05-override-capture.md`](./05-override-capture.md), where the
reviewer edits the draft before approving it.
