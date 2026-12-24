# Example 06: Whisper prompt

In the middle of a task an agent gets a customer message that could mean two
things. It asks Alice, who is on duty, with a whisper, which is a short
question with a deadline. She answers in seconds and the agent finishes the
task.

A whisper suits a decision the agent needs within seconds, usually from a
fixed set of answers. A decision on finished work, with an artefact to approve
or edit, is a review (see 6.5).

To send the calls on this page to a coordinator and see each answer, run this
from a clone:

```bash
python examples/run.py 06
```

<details>
<summary>The calls that set the workspace up</summary>

```json
[
  { "jsonrpc": "2.0", "id": "06-a", "method": "workspace.create",
    "params": { "workspace": "wsp_support_triage", "from": "human:alice@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:00.000Z",
      "profiles": ["core/1.0", "review/1.0", "whisper/1.0"], "mode": "production" } },
  { "jsonrpc": "2.0", "id": "06-b", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "human:alice@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:01.000Z",
      "type": "human", "role": "reviewer" } },
  { "jsonrpc": "2.0", "id": "06-c", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "agent:triage-bot#v3.2",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T09:00:00.012Z",
      "type": "agent", "role": "drafter" } }
]
```

</details>

---

## 6.1 The agent's situation

The agent is working on this task:

```json
{
  "jsonrpc": "2.0",
  "id": "06-1",
  "method": "task.create",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "agent:triage-bot#v3.2",
    "ts": "2026-05-17T14:21:40.000Z",
    "kind": "draft_response",
    "assignee": "agent:triage-bot#v3.2",
    "input": { "ticket_id": "INC-48302", "customer_message": "Cancel order #ORD-91331." }
  }
}
```

The customer has two active orders, and the message names one of them. The
agent can:

1. Cancel the named order and reply.
2. Reply, and ask the customer about both orders.
3. Send a whisper to the person on duty.

It picks the third. The first may leave an order in place that the customer
wanted cancelled, and the second adds a round trip with the customer. A
whisper costs the person on duty a few seconds.

---

## 6.2 The whisper

```json
{
  "jsonrpc": "2.0",
  "id": "06-2",
  "method": "whisper.ask",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "agent:triage-bot#v3.2",
    "to": ["human:alice@example.org"],
    "ts": "2026-05-17T14:22:01.014Z",
    "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
    "question": "The customer asks to cancel #ORD-91331 (£87) and also has #ORD-91402 (£212) open. Cancel only the one named, or ask about both?",
    "options": [
      { "id": "cancel_named_only", "label": "Cancel only ORD-91331" },
      { "id": "confirm_with_customer", "label": "Ask the customer about both orders" }
    ],
    "deadline_ms": 60000,
    "default_if_lapsed": "confirm_with_customer",
    "urgency": "medium"
  }
}
```

The coordinator records the question and returns an id for it. The 60 seconds
run from this call:

```json
{
  "result": { "whisper_id": "art_01HF7YAT02000KRVQKEBZ99Y1A" }
}
```

Getting the question in front of Alice, as a notification in her client for
example, is up to the deployment. A coordinator delivers nothing
([SPECIFICATION.md §15.1](../SPECIFICATION.md#151-mandatory-protections)).

---

## 6.3 Alice answers

Alice taps the first option 12 seconds later, and her client sends
`whisper.answer`:

```json
{
  "jsonrpc": "2.0",
  "id": "06-3",
  "method": "whisper.answer",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "agent:triage-bot#v3.2",
    "ts": "2026-05-17T14:22:13.224Z",
    "whisper_id": "art_01HF7YAT02000KRVQKEBZ99Y1A",
    "answer_option": "cancel_named_only",
    "comment": "The message is clear. If the second order matters, they will tell us."
  }
}
```

The agent cancels ORD-91331 and hands in its reply:

```json
{
  "jsonrpc": "2.0",
  "id": "06-4",
  "method": "task.complete",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "agent:triage-bot#v3.2",
    "to": "human:alice@example.org",
    "ts": "2026-05-17T14:22:20.500Z",
    "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
    "output": { "body": "Your order #ORD-91331 is cancelled, and £87 will go back to your card within five working days. Your other order, #ORD-91402, is unchanged." }
  }
}
```

The question, the answer and the reply are all in the log.

---

## 6.4 What if nobody answers?

Suppose the 60 seconds pass with no answer. When the coordinator next checks
for lapsed whispers it adds this entry to the log:

```jsonc
{
  "method": "notify.message",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "service:coordinator",
    "to": ["agent:triage-bot#v3.2", "human:alice@example.org"],
    "kind": "whisper_lapsed",
    "whisper_id": "art_…",
    "task_id": "tsk_…",
    "default_applied": "confirm_with_customer"
  }
}
```

The agent goes on with the default it gave in `default_if_lapsed`, and asks
the customer about both orders. The deployment decides how often the check
runs, so it sets how long the agent can wait.

An auditor can see from this entry that no answer came before the check, and
which default was applied. The entry gives no reason. A person who saw the
question and let it pass leaves the same record as a person who was never told
of it, because delivery is left to the deployment
([`profiles/whisper.md`](../profiles/whisper.md) §4).

---

## 6.5 When to use a whisper and when a review

| Use a whisper when | Use a review when |
|---|---|
| one person's answer is enough | several people must weigh in |
| the answer is one of a few options | the output needs editing or approval |
| the agent needs the answer in seconds | the decision can take minutes or hours |
| the agent will carry on working afterwards | the work is essentially done |
| there is no artefact | the artefact is what people approve |

An agent can use both on one task. It settles an ambiguity with a whisper,
completes the task and has the result reviewed.

---

## What this gives you

Every whisper leaves its question in the log with what became of it, either an
answer or a lapse with the default that applied. Matching each `whisper.ask`
to its task answers questions such as "How many cancellations needed a
person's answer?"

Continue with [`07-handoff-shift-change.md`](./07-handoff-shift-change.md),
where one person hands open tasks to another.
