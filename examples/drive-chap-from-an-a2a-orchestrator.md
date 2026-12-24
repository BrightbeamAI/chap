# Drive CHAP from an A2A orchestrator

In five minutes you will have a local CHAP coordinator running as an A2A
1.0 agent, which clients on A2A 0.3 can call as well. Any orchestrator that
can register an A2A agent by URL can use it, and works in the coordinator
as one participant.

[`drive-chap-from-claude-desktop.md`](./drive-chap-from-claude-desktop.md)
does the same over MCP, with the same coordinator underneath.

## Prerequisites

- Python 3.10+, for the package's command with no clone, or Node.js 22+ and
  a clone of the repository, for the TypeScript reference server. Both
  offer the same skills from CHAP 0.3.5 on.
- An A2A client. The walkthrough uses `curl`. In a real setup the client is
  Azure AI Foundry, Amazon Bedrock AgentCore, Google ADK or an orchestrator
  you have written.

## Step 1: Start a server

With Python:

```bash
pip install "chap-coordinator[a2a]"
python -m chap_coordinator.transports.a2a_cli --port 9090 --skills all
```

With TypeScript, from a clone:

```bash
git clone https://github.com/BrightbeamAI/chap.git
cd chap
npm install
npm run build
cd reference/a2a-server-ts
npm start -- --port 9090 --skills all
```

Either server says on stderr where it listens, which participant it acts
as and which skills it offers, and that its state is in memory only:

```
... on http://localhost:9090/, acting as agent:orchestrator@local with every CHAP skill
Agent Card: http://localhost:9090/.well-known/agent-card.json
```

Every call is made as that participant, `agent:orchestrator@local`, and
`--as` names another. The server refuses a call that names anyone else, and
will not start as a `human:` participant, because a person decides in a
desk and never through an orchestrator.

`--skills all` offers every CHAP method, since the orchestrator here sets
up the workspace too. Without it the server offers the agent's skills only.
"What this does not include" below says what they are, and why a deployment
gives an orchestrator those.

## Step 2: Discover capabilities

```bash
curl -s http://localhost:9090/.well-known/agent-card.json -H "A2A-Version: 1.0" | head -c 600
```

The card lists the JSON-RPC endpoint at protocol versions 1.0 and 0.3,
names `application/json` as every input and output mode, and has a skill
for each CHAP method, named `chap.<method>`. Without the `A2A-Version`
header the server answers in the card's 0.3 shape, with the `url` that an
A2A 0.3 client reads.

## Step 3: Drive the coordinator

The skill id and its params go in a data part of the message. The server
fills in `from` as its participant, so the calls leave it out:

```bash
curl -s -X POST http://localhost:9090/ \
  -H "Content-Type: application/json" -H "A2A-Version: 1.0" \
  -d '{
    "jsonrpc": "2.0", "id": "1",
    "method": "SendMessage",
    "params": {
      "message": {
        "messageId": "m1", "role": "ROLE_USER",
        "parts": [{
          "data": {"skill": "chap.workspace.create", "params": {"workspace": "wsp_a2a_demo"}},
          "mediaType": "application/json"
        }]
      }
    }
  }'
```

The answer is an agent message whose data part is the result:

```json
{
  "jsonrpc": "2.0", "id": "1",
  "result": {
    "message": {
      "role": "ROLE_AGENT",
      "parts": [{
        "data": {"workspace": "wsp_a2a_demo", "created": "..."},
        "mediaType": "application/json"
      }]
    }
  }
}
```

Join the workspace as the orchestrator, and open a task:

```bash
send() {
  curl -s -X POST http://localhost:9090/ \
    -H "Content-Type: application/json" -H "A2A-Version: 1.0" \
    -d "{\"jsonrpc\":\"2.0\",\"id\":\"$1\",\"method\":\"SendMessage\",\"params\":{\"message\":{\"messageId\":\"m$1\",\"role\":\"ROLE_USER\",\"parts\":[{\"data\":$2,\"mediaType\":\"application/json\"}]}}}"
  echo
}
send 2 '{"skill":"chap.participant.join","params":{"workspace":"wsp_a2a_demo","type":"agent","role":"drafter"}}'
send 3 '{"skill":"chap.task.create","params":{"workspace":"wsp_a2a_demo","kind":"summary","assignee":"agent:orchestrator@local","input":{"source":"Q3 report"}}}'
```

Then read the log back and verify its chain:

```bash
send 4 '{"skill":"chap.audit.read","params":{"workspace":"wsp_a2a_demo"}}'
send 5 '{"skill":"chap.audit.verify_chain","params":{"workspace":"wsp_a2a_demo"}}'
```

Each entry names its sender, `agent:orchestrator@local`, and the chain
verifies.

## Step 4: See what the orchestrator cannot do

Complete the task, with the `task_id` from step 3:

```bash
send 6 '{"skill":"chap.task.complete","params":{"workspace":"wsp_a2a_demo","task_id":"tsk_...","output":{"summary":"Revenue up 4%."}}}'
```

When CHAP refuses a call, A2A's terms make it a failure. The answer is a
task in state `TASK_STATE_REJECTED`, whose status message carries the CHAP
error. Here that is `-32011`, because the workspace runs in trial mode
(`modes/1.0`), where a person has to review the work before it completes,
and it has nobody who could. The refused attempt is in the log.

The orchestrator cannot act in a person's name either:

```bash
send 7 '{"skill":"chap.participant.join","params":{"workspace":"wsp_a2a_demo","from":"human:alice@example.org","type":"human"}}'
```

The server refuses this with `-32011` too, before it reaches the
coordinator, because it acts as the orchestrator only. A call that the
coordinator could not complete at all comes back as a task in
`TASK_STATE_FAILED`, so an orchestrator that reads only task states sees
each failure.

## Clients on A2A 0.3

A client still on A2A 0.3 sends `message/send` with `kind`-tagged parts,
and no `A2A-Version` header, to the same URL:

```bash
curl -s -X POST http://localhost:9090/ \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0", "id": "8",
    "method": "message/send",
    "params": {
      "message": {
        "messageId": "m8", "role": "user", "kind": "message",
        "parts": [{
          "kind": "data",
          "data": {"skill": "chap.workspace.describe", "params": {"workspace": "wsp_a2a_demo"}}
        }]
      }
    }
  }'
```

The answer comes in 0.3 shapes, with `"kind": "message"`, or for a refusal
`"kind": "task"` with a `status.state` of `rejected`.

## What you have demonstrated

An external A2A orchestrator can call every CHAP method through the skills
on the agent's card, as one participant and with no CHAP library. It can
tell a refusal from an answer without reading CHAP's error codes.

Every call that changes something lands in the workspace's log as a CHAP
envelope. The server's workspaces advertise `audit-scitt/1.0`, so each
entry carries the hash of the one before it, and
`chap.audit.verify_chain` checks them. The calls are not signed. For
signatures a workspace needs `security-signed/1.0` and a client that signs.

The skill names match the MCP transport's tool names, so documentation,
client code and what an operator knows carry over from one to the other.

## What this does not include

- The server does not identify its callers, so any local process can call
  it, as its one participant. It answers only under its names, refuses a
  browser request from another origin, takes JSON only and caps the body,
  which keeps a web page the user visits from calling it. In a deployment,
  add A2A's security schemes, declared on the card, and your auth model
  (OAuth, mTLS or an API key) at the HTTP transport.
- State is in memory. `--db <path>` keeps the workspaces in a SQLite file,
  in the Python command and the TypeScript reference server alike.
- Nobody decides as a person here. A review waits for someone who decides
  in a desk, such as the one a `create-chap-app` project runs.
- Started without `--skills all`, the server offers the agent's skills,
  which are the set the MCP server offers an assistant. The orchestrator
  creates, updates and completes tasks, asks whispers, reads the workspace
  and its log, and decides work it is asked to review. It cannot pause the
  workspace, change its members or profiles, or choose who reviews. In a
  deployment a person or a service sets up the workspace, and the
  orchestrator needs no more than that set.

[`integrations/CHAP-with-A2A.md`](../integrations/CHAP-with-A2A.md) has the
rest. Its §8 covers this server, and the sections before it cover the other
direction, in which a CHAP workspace works with an outside agent through a
bridge participant and cites the A2A exchange in its log, with
`wrap_a2a_message_exchange` as the library helper.
