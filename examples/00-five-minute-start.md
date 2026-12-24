# Five-minute start

Send your first CHAP envelopes with plain `curl`, and read them back
from the audit log. They go to the Core reference server in
[`../reference/core/`](../reference/core/), and you need no SDK or
client library.

To make a first decision in a browser, with nothing to install, start at
[`../START_HERE.md`](../START_HERE.md). To watch the same calls made by a
script, see [`../reference/core/client.ts`](../reference/core/client.ts).

## What you need

- A clone of this repository. Run
  `git clone https://github.com/BrightbeamAI/chap.git`, then `cd chap`.
  The commands below start from there.
- Node.js 22 or later, which runs the reference server. Check it with
  `node --version`.
- `curl`, and `jq` to print the responses and to read the task's id out of
  one. Without `jq`, leave off `| jq` and what follows it, and in step 4
  set `TASK` by hand to the `task_id` in the answer.

---

## Step 0: start the server

```bash
cd reference/core
npm install
npm run start:demo
```

The server prints:

```
CHAP Core reference listening on http://localhost:8080/chap
Try: curl -X POST http://localhost:8080/chap -H 'Content-Type: application/json' \
     -d '{"jsonrpc":"2.0","id":"1","method":"workspace.describe","params":{"workspace":"wsp_demo"}}'
```

Leave it running and open another terminal.

---

## Step 1: Alice joins

```bash
curl -s -X POST http://localhost:8080/chap \
  -H 'Content-Type: application/json' \
  -d '{
    "jsonrpc": "2.0",
    "id": "1",
    "method": "participant.join",
    "params": {
      "workspace":    "wsp_demo",
      "from":         "human:alice@example.org",
      "to":           "service:coordinator@example.org",
      "ts":           "2026-05-17T09:00:00Z",
      "type":         "human",
      "display_name": "Alice",
      "role":         "reviewer"
    }
  }' | jq
```

Response:

```json
{
  "jsonrpc": "2.0",
  "id": "1",
  "result": { "joined": true, "as": "human:alice@example.org" }
}
```

---

## Step 2: the agent joins

```bash
curl -s -X POST http://localhost:8080/chap \
  -H 'Content-Type: application/json' \
  -d '{
    "jsonrpc": "2.0",
    "id": "2",
    "method": "participant.join",
    "params": {
      "workspace":    "wsp_demo",
      "from":         "agent:triage-bot",
      "to":           "service:coordinator@example.org",
      "ts":           "2026-05-17T09:00:00Z",
      "type":         "agent",
      "display_name": "Triage Bot v0.1",
      "role":         "drafter",
      "capabilities": { "kinds": ["draft_response"] }
    }
  }' | jq
```

---

## Step 3: see who is in the room

```bash
curl -s -X POST http://localhost:8080/chap \
  -H 'Content-Type: application/json' \
  -d '{
    "jsonrpc": "2.0",
    "id": "3",
    "method": "workspace.describe",
    "params": {
      "workspace": "wsp_demo",
      "from":      "human:alice@example.org",
      "to":        "service:coordinator@example.org",
      "ts":        "2026-05-17T09:00:00Z"
    }
  }' | jq
```

The answer lists both members, the workspace's state and
`profiles: ["core/1.0"]`.

---

## Step 4: Alice delegates a task to the bot

The response is `{ "task_id": "tsk_…", "state": "created" }`. This command
keeps the `task_id` for the next steps:

```bash
TASK=$(curl -s -X POST http://localhost:8080/chap \
  -H 'Content-Type: application/json' \
  -d '{
    "jsonrpc": "2.0",
    "id": "4",
    "method": "task.create",
    "params": {
      "workspace": "wsp_demo",
      "from":      "human:alice@example.org",
      "to":        "agent:triage-bot",
      "ts":        "2026-05-17T09:01:00Z",
      "kind":      "draft_response",
      "assignee":  "agent:triage-bot",
      "input":     { "ticket_id": "INC-48219", "customer_message": "Where is my order?" }
    }
  }' | jq -r '.result.task_id')
echo $TASK
# tsk_…
```

---

## Step 5: the bot starts work

```bash
curl -s -X POST http://localhost:8080/chap \
  -H 'Content-Type: application/json' \
  -d "{
    \"jsonrpc\": \"2.0\",
    \"id\": \"5\",
    \"method\": \"task.update\",
    \"params\": {
      \"workspace\":     \"wsp_demo\",
      \"from\":          \"agent:triage-bot\",
      \"to\":            \"human:alice@example.org\",
      \"ts\":            \"2026-05-17T09:01:05Z\",
      \"task_id\":       \"$TASK\",
      \"state\":         \"in_progress\",
      \"progress_note\": \"Looking up the order.\"
    }
  }" | jq
```

---

## Step 6: the bot delivers

```bash
curl -s -X POST http://localhost:8080/chap \
  -H 'Content-Type: application/json' \
  -d "{
    \"jsonrpc\": \"2.0\",
    \"id\": \"6\",
    \"method\": \"task.complete\",
    \"params\": {
      \"workspace\": \"wsp_demo\",
      \"from\":      \"agent:triage-bot\",
      \"to\":        \"human:alice@example.org\",
      \"ts\":        \"2026-05-17T09:01:10Z\",
      \"task_id\":   \"$TASK\",
      \"output\": {
        \"subject\": \"Re: order status\",
        \"body\":    \"Order ORD-91204 is delayed by the carrier; new ETA Wed.\"
      },
      \"confidence\": \"0.91\"
    }
  }" | jq
```

---

## Step 7: read the audit log

```bash
curl -s -X POST http://localhost:8080/chap \
  -H 'Content-Type: application/json' \
  -d '{
    "jsonrpc": "2.0",
    "id": "7",
    "method": "audit.read",
    "params": {
      "workspace": "wsp_demo",
      "from":      "human:alice@example.org",
      "to":        "service:coordinator@example.org",
      "ts":        "2026-05-17T09:02:00Z",
      "range":     { "from_seq": 0, "to_seq": 100 }
    }
  }' | jq '.result.entries | length, map((.envelope // .request).method)'
```

The command prints the number of entries, then the method of each. There
are five, because reads such as step 3 are not logged. In the full answer
each entry holds the whole envelope, progress note included. The filter
also reads `request`, where the server keeps a member's refused call with
an `outcome` beside it.

---

## The methods you called

You called six of CHAP Core's seven methods:

| Method                | What it did                                |
|-----------------------|--------------------------------------------|
| `participant.join`    | Alice and the bot entered the workspace.   |
| `workspace.describe`  | The workspace returned its state.          |
| `task.create`         | Alice created a task and assigned it.      |
| `task.update`         | The bot reported progress.                 |
| `task.complete`       | The bot delivered its output.              |
| `audit.read`          | The log came back as a list.               |
| `participant.leave`   | Skipped here. The demo client calls it.    |

None of this needed cryptography, an identity provider or an external
service. Core alone is enough for an internal team's chatbot, one person's
agents or a queue of structured tasks.

---

## Where to go next

| You want…                                          | Read                                              |
|----------------------------------------------------|---------------------------------------------------|
| People to approve or override agent output         | [`../profiles/review.md`](../profiles/review.md) |
| Quick questions during a task                      | [`../profiles/whisper.md`](../profiles/whisper.md) |
| A vote among participants                          | [`../profiles/deliberation.md`](../profiles/deliberation.md) |
| Safe rollout of new agents (shadow → trial → prod) | [`../profiles/modes.md`](../profiles/modes.md) |
| Handoffs between shifts or time zones              | [`../profiles/handoff.md`](../profiles/handoff.md) |
| Pause, supersede, snapshot and rollback            | [`../profiles/control.md`](../profiles/control.md) |
| Non-repudiation and signed messages                | [`../profiles/security-signed.md`](../profiles/security-signed.md) |
| A cryptographic transparency log                   | [`../profiles/audit-scitt.md`](../profiles/audit-scitt.md) |
| Verified identity for people                       | [`../profiles/identity-oidc.md`](../profiles/identity-oidc.md) · [`identity-vc.md`](../profiles/identity-vc.md) |
| MCP tool calls cited inside artefacts              | [`../integrations/CHAP-with-MCP.md`](../integrations/CHAP-with-MCP.md) |
| Peers in other organisations (A2A bridge)          | [`../integrations/CHAP-with-A2A.md`](../integrations/CHAP-with-A2A.md) |
| To build Core in another language                  | [`../core/SPEC.md`](../core/SPEC.md) |
