# CHAP + A2A

A translation team works in a CHAP workspace, and sends the languages it does
not cover to a partner in another organisation. The partner's agent speaks the
[Agent-to-Agent (A2A) protocol](https://a2a.dev). Each protocol has its part:

| Concern                                                     | Protocol |
|-------------------------------------------------------------|----------|
| Two agents talking across organisational boundaries         | A2A      |
| People and agents working together inside one organisation  | CHAP     |

A bridge joins the two. It is a participant of type `service` that stands for
the partner in the team's workspace, and speaks CHAP on one side and A2A on
the other. Each workspace's evidence chain remains authoritative within its
organisation, and the bridge's citations join the evidence across
organisations. A coordinator can also act as an A2A agent itself (§8).

---

## 1. The boundary

```
┌─── CHAP Workspace A (org A) ────┐         ┌─── CHAP Workspace B (org B) ────┐
│                                │         │                                │
│  human ─── CHAP ──> coordinator │         │  coordinator <── CHAP ─── human │
│                       │        │         │      │                         │
│                       ▼        │         │      ▼                         │
│              bridge:partner    │ ─ A2A ─ │  bridge:partner                │
│              (service)         │         │  (service)                     │
│                                │         │                                │
└────────────────────────────────┘         └────────────────────────────────┘
```

A task goes to a peer at another organisation and comes back in four steps:

1. A person or an agent in the local workspace sends a normal `task.create`,
   assigned to `service:bridge@example.org`.
2. The bridge moves the task to `in_progress`, translates it into an A2A
   request and sends that to the peer.
3. The peer does the work in its usual way. Where it runs CHAP too, its
   workspace handles the request as a task.
4. The peer returns an A2A response. From it the bridge makes a CHAP artefact
   that cites the exchange, and sends `task.complete`.

To every other participant in the local workspace, the bridge is a service
that takes longer than most to answer.

---

## 2. The bridge participant

The bridge's descriptor names the kind of work it takes and the peer it speaks
to:

```json
{
  "uri": "service:bridge-to-partner-a@example.org",
  "type": "service",
  "display_name": "A2A bridge to Partner A",
  "jwks": { "keys": [ /* … */ ] },
  "capabilities": {
    "kinds": ["a2a_delegation"],
    "modes": ["trial", "production"],
    "max_concurrent": 16,
    "avg_latency_ms": 2400
  },
  "scopes": ["task.update", "task.complete", "review.request"],
  "metadata": {
    "a2a": {
      "peer_endpoint":   "https://a2a.partner-a.example.com/v1",
      "peer_identity":   "agent:partner-a-ops@partner-a.example.com",
      "auth_method":     "mtls",
      "permitted_kinds": ["data_lookup", "content_review", "translation"]
    }
  }
}
```

The workspace's policy says what the bridge may do, and the workspace's
`permitted_a2a_peers` list says which remote endpoints it may contact (§5).
Neither coordinator keeps a join's `metadata` on the member, so the bridge
holds the peer's details in its configuration.

---

## 3. Worked example

In this illustrative example Liam, on the translation team, delegates a report
to the bridge. The calls below have the shape that SPECIFICATION.md §4
describes, which neither coordinator takes. Send them as JSON-RPC 2.0, with
`workspace` and `from` inside `params` ([`core/SPEC.md`](../core/SPEC.md) §2),
and give `task.complete` the work as `output` where the example has
`artefact`.

### 3.1 Local task.create

```json
{
  "chap": "0.2",
  "id": "01HZBF1R0K3X8M2V4N6P8R0TCA",
  "ts": "2026-05-17T16:45:00.000Z",
  "workspace": "wsp_translation_intake",
  "from": "human:liam@example.org",
  "to":   "service:bridge-to-partner-a@example.org",
  "type": "request",
  "method": "task.create",
  "params": {
    "workspace": "wsp_translation_intake",
    "from": "human:liam@example.org",
    "kind": "a2a_delegation",
    "mode": "production",
    "assignee": "service:bridge-to-partner-a@example.org",
    "input": {
      "remote_kind": "translation",
      "source_lang": "en",
      "target_lang": "ko",
      "document_uri": "https://example.org/docs/quarterly-report.pdf",
      "purpose": "internal-circulation",
      "deadline": "2026-05-19T17:00:00Z",
      "max_a2a_calls": 1
    },
    "deadline": "2026-05-19T17:00:00Z",
    "review_required": true
  },
  "evidence": { "prev_hash": "sha256:…", "sig": "ed25519:liam-2026-05-17:…" }
}
```

The coordinator answers with the `task_id` it gave the task,
`tsk_01HZBF1R0K3X8M2V4N6P8R0TCB`, in state `created`.

### 3.2 Bridge takes the task (locally) and sends (remotely)

```json
{
  "chap": "0.2",
  "id": "01HZBF1R0K3X8M2V4N6P8R0TCC",
  "ts": "2026-05-17T16:45:00.412Z",
  "workspace": "wsp_translation_intake",
  "from": "service:bridge-to-partner-a@example.org",
  "to":   "human:liam@example.org",
  "type": "request",
  "method": "task.update",
  "params": {
    "workspace": "wsp_translation_intake",
    "from": "service:bridge-to-partner-a@example.org",
    "task_id": "tsk_01HZBF1R0K3X8M2V4N6P8R0TCB",
    "state": "in_progress",
    "progress_note": "Queued for the partner; round trip expected within two hours."
  },
  "evidence": { "prev_hash": "sha256:…", "sig": "ed25519:bridge-…:…" }
}
```

At once the bridge makes an A2A request to the partner, with a correlation id
that links the two protocols:

```
A2A request:
  X-A2A-Correlation-Id: a2a_01HZBF1R0K3X8M2V4N6P8R0TCD
  body: { task: 'translation', source: 'en', target: 'ko', doc_uri: '…', deadline: '…' }
```

It may send another `task.update` with the correlation id, so that people
watching the workspace see that the request is on its way:

```json
{
  "method": "task.update",
  "params": {
    "workspace": "wsp_translation_intake",
    "from": "service:bridge-to-partner-a@example.org",
    "task_id": "tsk_01HZBF1R0K3X8M2V4N6P8R0TCB",
    "state": "in_progress",
    "progress_note": "a2a_request_sent; correlation_id=a2a_01HZBF1R0K3X8M2V4N6P8R0TCD; peer=agent:partner-a-ops@partner-a.example.com"
  }
}
```

### 3.3 Bridge receives the A2A response and completes locally

```json
{
  "chap": "0.2",
  "id": "01HZBG2S1K3X8M2V4N6P8R0TCE",
  "ts": "2026-05-17T18:32:14.001Z",
  "workspace": "wsp_translation_intake",
  "from": "service:bridge-to-partner-a@example.org",
  "to":   "human:liam@example.org",
  "type": "request",
  "method": "task.complete",
  "params": {
    "task_id": "tsk_01HZBF1R0K3X8M2V4N6P8R0TCB",
    "artefact": {
      "id": "art_01HZBG2S1K3X8M2V4N6P8R0TCF",
      "kind": "draft",
      "produced_by": "service:bridge-to-partner-a@example.org",
      "produced_at": "2026-05-17T18:32:13.512Z",
      "task": "tsk_01HZBF1R0K3X8M2V4N6P8R0TCB",
      "content": {
        "translation_uri": "https://example.org/docs/quarterly-report.ko.pdf",
        "translator_attestation": "Partner A   translation team",
        "quality_score": "4.6"
      },
      "citations": [
        {
          "kind": "a2a_correlation",
          "peer": "agent:partner-a-ops@partner-a.example.com",
          "correlation_id": "a2a_01HZBF1R0K3X8M2V4N6P8R0TCD",
          "input_hash":  "sha256:c4d5e607182930415263748596071829304152637485960718293041526374a4",
          "output_hash": "sha256:d5e607182930415263748596071829304152637485960718293041526374a4b5"
        }
      ],
      "content_hash": "sha256:e607182930415263748596071829304152637485960718293041526374a4b5c6"
    }
  },
  "evidence": { "prev_hash": "sha256:…", "sig": "ed25519:bridge-…:…" }
}
```

Liam reviews and approves the translation as he would any other work, and the
artefact's `citations` show that it crossed an organisational boundary.

---

## 4. Trust and identity

The bridge is the trust anchor. In the local workspace it signs its CHAP
messages with a key registered there, and the other participants trust it as
far as they would trust any service in the workspace. Towards the peer it
authenticates in the way the peer requires, such as mTLS or OIDC client
credentials, and the logs on the A2A side cover what crossed the boundary.

The bridge does not relay the peer's signature into the local chain, so what
the chain attests is that the bridge says the work came from the peer.
Non-repudiation across organisations needs the bridge's attestation together
with the peer's log.

This is the most common trust model in practice. A stronger guarantee, such as
relaying the peer's signature, needs the peer's key to be addressable inside
the local workspace, which couples the organisations more tightly than most
deployments want.

---

## 5. Validation

A conformant Coordinator that hosts a bridge SHOULD:

1. Reject a `task.create` to the bridge whose `params.input` refers to a
   remote endpoint outside the workspace's `permitted_a2a_peers` list, with
   error `-32500` (`policy_denied`).
2. Enforce the bridge's `max_a2a_calls` budget for each task, if one is
   declared.
3. Record an A2A failure as a `task.update` whose progress note carries the
   `a2a_request_failed` stage, followed by a retry, by a completion that cites
   the failure, or by a `task.update` that declines the task.

Neither reference coordinator stores that list, enforces the budget or defines
`-32500`, so today the bridge has to do the first two itself.

---

## 6. Failure modes

| Scenario                                          | Recommended handling                                            |
|---------------------------------------------------|-----------------------------------------------------------------|
| A2A peer unreachable                              | Retry as the policy allows, then decline the task with a `task.update` whose progress note says `peer_unreachable`. |
| A2A peer responds with an error                   | Send a `task.update` with a summary of the error. Then complete the task and cite the error's hash, or decline it, as the policy says. |
| A2A response does not match the expected schema   | Treat it as a failure, and do not produce an artefact with bad data. |
| Local workspace closes while an A2A call is in flight | Complete the A2A exchange and keep the result for an admin to replay if needed, because a closed workspace accepts no calls. (Closing one is not built yet.) |

---

## 7. Recap

| Question                                                            | Answer                                |
|---------------------------------------------------------------------|---------------------------------------|
| Do A2A messages cross the CHAP wire?                                | No.                                   |
| What represents the remote peer locally?                            | A `service:bridge…` participant.      |
| Where does cross-organisation evidence go?                          | Into CHAP citations and the logs on the A2A side. |
| Can a local-only auditor see what happened across the boundary?     | They see that it happened, with hashes. The bodies are in the A2A logs, and on the local log too if the wrap helper wrote the task (§8). |
| Do both workspaces share an evidence chain?                         | No. Each workspace's chain is local.  |
| What does the local chain commit about the remote work?             | The correlation id, the input and output hashes, and the bridge's signature where calls are signed. |

[`SPECIFICATION.md`](../SPECIFICATION.md) §16.2 gives the details on the wire.

---

## 8. Code

CHAP also ships a connection that runs the other way. A coordinator can
present itself as an A2A agent. Any orchestrator that speaks A2A, such as
Azure AI Foundry, Amazon Bedrock AgentCore, Google ADK or a multi-agent system
you built, can then register it by URL, discover its skills and delegate work
to it.

### What ships

- `packages/coordinator-a2a/` is the TypeScript adapter,
  `@brightbeamai/chap-coordinator-a2a`, on the official `@a2a-js/sdk` 1.x. It
  includes `chapA2aGuard`, the checks a server on the user's machine makes
  before its routes.
- `chap_coordinator.transports.a2a_server` is the Python adapter, on the
  official `a2a-sdk` 1.x, which `pip install chap-coordinator[a2a]` installs.
  `chap_coordinator.transports.a2a_app` builds the server as an ASGI app
  behind the same checks, and `python -m chap_coordinator.transports.a2a_cli`
  serves it.
- `reference/a2a-server-ts/` and `reference/a2a-server-py/` are HTTP servers
  you can run, on Express and Starlette.
- `wrapA2aMessageExchange` in TypeScript and `wrap_a2a_message_exchange` in
  Python record a finished exchange as a task that the bridge creates and
  completes. The citation is of kind `a2a_exchange`, with `remote_agent`,
  `sent_hash` and `received_hash` and no correlation id, and both messages go
  on the log.

### A2A 1.0 and 0.3 clients

Both adapters implement A2A 1.0, with JSON-RPC methods in PascalCase
(`SendMessage`, `GetTask`), parts as `{data, mediaType}` and task states named
`TASK_STATE_*`. A client still on A2A 0.3 can use them too. Both cards list
the JSON-RPC endpoint twice, at protocol version 1.0 and at 0.3, and both
servers turn on their SDK's v0.3 compatibility (`legacyCompat` in TypeScript,
`enable_v0_3_compat` in Python). The older client then reads the card in its
0.3 shape and calls `message/send` at the same URL. A server that leaves the
compatibility off builds its card with `legacyCompat: false`
(`legacy_compat=False`), so the card lists the 1.0 interface alone. Every
input and output mode is `application/json`.

Numbers need care in a Python client. Both 1.x SDKs carry a data part as a
protobuf `Value`, which holds every number as a double. The servers send whole
numbers as JSON integers, such as `"seq": 0` and `"chap_error": -32602`, as
CHAP writes them, but a client built on the Python `a2a-sdk` parses them into
doubles again and reads `0.0` and `-32602.0`. Compare them as numbers, or take
`int()` of a field that holds a count or a code.

### What gets exposed

Each CHAP method the server offers appears as an `AgentSkill` on the Agent
Card, with the id `chap.<method>`. The ids match the MCP adapter's tool names,
and [`CHAP-with-MCP.md`](./CHAP-with-MCP.md#what-gets-exposed) §10 lists them
all:

```
chap.workspace.create        chap.review.request
chap.workspace.describe      chap.decide.approve
chap.participant.join        chap.decide.reject
chap.task.create             chap.decide.override
...
```

By default the card lists the agent's skills and the executor runs them. They
are the `AGENT_MCP_TOOLS` set that the MCP commands offer an assistant, which
covers the agent's work and leaves out the workspace, membership and control
methods and the choice of who reviews. To offer every method, set
`skillFilter: () => true` (`skill_filter=lambda _name: True`) on the card and
the executor, or start a reference server or the Python command with
`--skills all`.

An A2A message carries the CHAP params in a data part. Its skill id, which
says which method to call, goes in `message.metadata.skill`, where
orchestrators usually put it, or in `skill` in the first data part. The server
looks in the metadata first.

An answer is an agent message whose data part is the call's result. When CHAP
refuses a call, the answer is a task in `TASK_STATE_REJECTED`, or in
`TASK_STATE_FAILED` when the coordinator could not complete the call. The
task's status message carries the CHAP error as
`{chap_error, message, data?}`, so an orchestrator that reads only A2A states
sees the failure, and one that reads CHAP codes has them. Both servers keep
the 1,000 most recent refusals in a `ChapTaskStore`, each without the request
it refused, so GetTask can still answer for them and memory stays bounded.

### Who the server acts as

An A2A message carries no signature. When each call names its `from`, as it
does by default in the libraries, any caller can act as anyone, a person
included. Both executors take `participant`, as the MCP servers do. They then
fill in `from` on every call and refuse a call that names anyone else with
`-32011`. The reference servers and the Python command act as
`agent:orchestrator@local`, unless `CHAP_PARTICIPANT` names another or, for
the TypeScript server and the Python command, `--as` does. They offer the
agent's skills, so by default the orchestrator cannot open workspaces, change
who is in them or request reviews.

A person decides at a desk, so the servers and the libraries refuse a `human:`
participant. A2A itself is trying an [experimental
extension](https://github.com/a2aproject/experimental-ext-elicitation) for
requests to people. CHAP's reviews and questions are requests of that kind
with a recorded decision, and [milestone 0.7](../ROADMAP.md#where-chap-fits)
maps them to it.

### What a local server checks

Any page in a browser can send a request to a loopback address, so an A2A
server on the user's machine checks each request before its routes, as the
create-chap-app servers do. It refuses a `Host` that is not one of its names
with 421, which defeats DNS rebinding, and an `Origin` that names another site
with 403. A POST that is not `application/json` gets 415, which stops a page's
cross-site `fetch` with a `text/plain` body. A body over 1,114,112 bytes gets
413 before the rest is read, and a body that nests deeper than 32 levels gets
400 before a parser deeper in runs out of stack. Each refusal is a short JSON
body.

After a fault inside the coordinator or the server, the client learns that the
call failed and the detail stays in the server's log, so no stack trace, path
or exception text crosses the wire. A malformed A2A request is answered with
the SDK's account of what is wrong with it.

None of this authenticates a caller, so any local process can call the server
as its one participant. A deployment names its callers through A2A's security
schemes, which the card declares and the transport enforces.

### Quickstart

Start either reference server or the Python command:

```bash
# TypeScript, from reference/a2a-server-ts in a clone, after npm install and npm run build at its root
npm start -- --port 9090
# Python
python3 reference/a2a-server-py/server.py --port 9090
python -m chap_coordinator.transports.a2a_cli --port 9090 --db ~/chap-a2a.db
```

Each offers the agent's skills, and `--skills all` offers every method. Then
point an A2A client at the agent card:

```bash
curl http://localhost:9090/.well-known/agent-card.json
```

[`examples/drive-chap-from-an-a2a-orchestrator.md`](../examples/drive-chap-from-an-a2a-orchestrator.md)
is a worked walkthrough.

### Composition

The adapter and the bridge can be used together. While an orchestrator drives
a workspace through the adapter, that workspace can cite the exchanges its
bridge has with other peers, as §3 shows.
