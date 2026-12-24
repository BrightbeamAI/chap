# Example 03: Review and approve

In [`02-task-delegation.md`](./02-task-delegation.md) the agent drafted a
reply to ticket INC-48219. Alice reads it, finds it good and approves it. A
week later an auditor asks what produced the reply, and the log has the
answer.

To send the calls on this page to a coordinator and see each answer, run this
from a clone. It sends the calls of example 02 first:

```bash
python examples/run.py 03
```

---

## 3.1 Alice takes the review up

Alice's task carries `review_required: true`, so the agent's `task.complete`
in §2.4 opened a review. It is addressed to every person in the workspace who
is not an author of the work, which here means Alice and Carol. The
coordinator sends no notifications, so the deployment has to tell them that a
review is waiting.

Alice's client shows her the draft, the agent's confidence and the tool calls
the draft rests on. When she begins, the client sends `review.acknowledge`:

```json
{
  "jsonrpc": "2.0",
  "id": "03-1",
  "method": "review.acknowledge",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "workspace:wsp_support_triage",
    "ts": "2026-05-17T09:14:39.221Z",
    "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N"
  }
}
```

```json
{
  "result": {
    "acknowledged": true,
    "requested_at": "2026-05-17T09:14:27.019Z"
  }
}
```

The call is optional and decides nothing. It puts on record when Alice took
the review up. `requested_at` is when this round of the review opened
([`profiles/review.md`](../profiles/review.md) §3.6).

---

## 3.2 Alice approves

Alice reads the draft, checks what the carrier's tracking said and approves
the reply as written:

```json
{
  "jsonrpc": "2.0",
  "id": "03-2",
  "method": "decide.approve",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T09:15:11.014Z",
    "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
    "approved_artefact_digest": "sha256:89413ad74e6f51aae1eb14ffd1592ee645b5a9568b3e5379bbcd39c9997ce30b",
    "comment": "The wording suits us and the tracking supports it.",
    "tags": ["routine-approval"]
  }
}
```

```json
{
  "result": { "state": "completed" }
}
```

Under the workspace's rule, `any_one_approves`, one approval is enough. The
digest is the SHA-256 of the draft Alice read, and her client computes it. If
another version were under review by then, the coordinator would refuse the
call with `-32074`.

---

## 3.3 Asking for a review

A task that does not require a review can still have one. Alice asks the agent
for a help page and sets no requirement:

```json
{
  "jsonrpc": "2.0",
  "id": "03-3",
  "method": "task.create",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "agent:triage-bot#v3.2",
    "ts": "2026-05-17T11:40:00.000Z",
    "kind": "help_page",
    "assignee": "agent:triage-bot#v3.2",
    "input": { "topic": "What 'in transit' means" }
  }
}
```

The agent writes it and asks Carol to look it over. A `review.request` names
the reviewers and carries the draft:

```json
{
  "jsonrpc": "2.0",
  "id": "03-4",
  "method": "review.request",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "agent:triage-bot#v3.2",
    "to": ["human:carol@example.org"],
    "ts": "2026-05-17T11:41:12.000Z",
    "task_id": "tsk_01HF7YAT03000XN9KD5HYXYX1Z",
    "artefact": {
      "title": "What does \"in transit\" mean?",
      "body": "Your parcel has left us and is on its way. The carrier updates the tracking when the parcel reaches its next depot, so the page may not change for a day or two."
    },
    "rule": "any_one_approves"
  }
}
```

```json
{
  "result": { "state": "review_requested", "review_id": "tsk_01HF7YAT03000XN9KD5HYXYX1Z" }
}
```

On the first task the coordinator would refuse this call from the agent with
`-32011`. Where a review is required, the authors of the work do not choose
who reviews it.

---

## 3.4 An auditor reads the log

A week later an auditor asks for what the log holds about the first task:

```json
{
  "jsonrpc": "2.0",
  "id": "03-5",
  "method": "audit.read",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:auditor@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-24T11:00:00.000Z",
    "filter": { "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N" }
  }
}
```

Each entry in the answer holds the call as it was sent. These are the parts
that say who did what:

```json
{
  "result": {
    "entries": [
      { "seq": 5, "envelope": { "method": "task.update", "params": { "from": "agent:triage-bot#v3.2" } } },
      { "seq": 6, "envelope": { "method": "task.update", "params": { "from": "agent:triage-bot#v3.2" } } },
      { "seq": 7, "envelope": { "method": "task.complete", "params": { "from": "agent:triage-bot#v3.2" } } },
      { "seq": 10, "envelope": { "method": "review.acknowledge", "params": { "from": "human:alice@example.org" } } },
      { "seq": 11, "envelope": { "method": "decide.approve", "params": { "from": "human:alice@example.org" } } }
    ]
  }
}
```

Alice's `task.create` is entry 4 and is not in this answer. The filter finds
the calls that name the task, and the task had no id until the coordinator
answered that one. The two tool calls and their hashes are inside entry 7, and
the auditor checks them against the MCP servers' logs.

---

## What this gives you

The log says who approved the reply, when, with what comment and which exact
draft. It also names every tool call behind the draft, with its hashes.

Continue with [`04-abstain-and-escalate.md`](./04-abstain-and-escalate.md),
where a reviewer may not decide.
