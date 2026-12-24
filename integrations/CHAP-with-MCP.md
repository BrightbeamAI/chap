# CHAP + MCP

An agent looks up a customer's order through a tool on an MCP server, then
drafts a reply that rests on what it found. CHAP and the [Model Context
Protocol (MCP)](https://modelcontextprotocol.io) divide this work between
them:

| Concern                                | Protocol |
|----------------------------------------|----------|
| An agent calling a tool                | MCP      |
| The workspace around the agent         | CHAP     |

CHAP carries no MCP messages. The draft cites each tool call behind it, with
the server, the tool, an identifier for the call and hashes of what went in
and what came out. One audit log then accounts for the work done over both
protocols. A coordinator can also act as an MCP server itself (§10).

---

## 1. The boundary

An agent in a workspace may call MCP tools to gather information or to change
something in another system. That traffic goes straight from the agent to the
MCP server, which authenticates and logs it, and none of it crosses the CHAP
wire.

The agent brings CHAP the artefact, with whatever the tool's result
contributed to it, and a cryptographic reference that lets an auditor check
exactly which call produced that result.

```
┌──────────────────────────── CHAP workspace ─────────────────────────────┐
│                                                                         │
│   human ───CHAP───> coordinator ───CHAP───> agent ─┐                      │
│                                                  │ MCP                  │
│                                                  ▼                      │
│                                            ┌─────────────┐              │
│                                            │ MCP server  │              │
│                                            │ + audit log │              │
│                                            └─────────────┘              │
│                                                                         │
│   The agent's CHAP artefact carries CITATIONS of the MCP calls:          │
│      kind          = "mcp_tool_invocation"                              │
│      server, tool, call_id                                              │
│      input_hash, output_hash  (sha256 of canonical bytes)               │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Citation schema

Every artefact that depended on an MCP call MUST cite that call. The citation
is an entry in the artefact's `citations[]` array, which `$defs.Citation` in
[`schemas/core/chap-task.schema.json`](../schemas/core/chap-task.schema.json)
describes.

```json
{
  "kind": "mcp_tool_invocation",
  "server": "mcp+https://tools.example.org/orders",
  "tool": "lookup_order",
  "call_id": "call_01HZ9YX7K3X8M2V4N6P8R0T3H",
  "input_hash":  "sha256:b2c3d4e5f6071829304152637485960718293041526374859607182930415263",
  "output_hash": "sha256:d4e5f607182930415263748596071829304152637485960718293041526374a4",
  "summary": "Returned order ORD-91204: status in_transit, carrier ACME, ETA 2026-05-18."
}
```

| Field         | Source                                                    |
|---------------|-----------------------------------------------------------|
| `server`      | The MCP server's URL, with the `mcp+https://` scheme.     |
| `tool`        | The tool's name, as the server's `tools/list` gives it.   |
| `call_id`     | An identifier the agent generates for this call, unique locally. |
| `input_hash`  | SHA-256 of the JCS canonicalisation of the call's `arguments`. |
| `output_hash` | SHA-256 of the JCS canonicalisation of the call's `result`. |
| `summary`     | An optional summary, in free text, for people.            |

The citation holds the hashes and leaves out the bodies, so CHAP does not have
to store a tool's sensitive inputs and outputs (§7).

---

## 3. Worked example

The agent in
[`examples/02-task-delegation.md`](../examples/02-task-delegation.md) calls
two MCP tools, `lookup_order` and `carrier_tracking`, while it drafts a reply:

```mermaid
%%{init: {
  "theme": "base",
  "themeVariables": {
    "fontSize": "18px",
    "fontFamily": "Arial, Helvetica",
    "primaryColor": "#FFFFFF",
    "primaryTextColor": "#1A1A1C",
    "primaryBorderColor": "#1A1A1C",
    "lineColor": "#8A8580",
    "edgeLabelBackground": "#FFF8F2",
    "actorBkg": "#1A1A1C",
    "actorTextColor": "#FFFFFF",
    "actorBorder": "#1A1A1C",
    "actorLineColor": "#8A8580",
    "signalColor": "#1A1A1C",
    "signalTextColor": "#1A1A1C",
    "sequenceNumberColor": "#FFFFFF",
    "labelTextColor": "#1A1A1C",
    "noteBkgColor": "#FFE3D5",
    "noteTextColor": "#1A1A1C",
    "noteBorderColor": "#EA4700"
  }
}}%%
sequenceDiagram
    autonumber
    participant H as Human (Alice)
    participant C as CHAP Coordinator
    participant A as Agent
    participant M1 as MCP: orders
    participant M2 as MCP: shipping

    rect rgb(255, 248, 242)
      H->>C: task.create (CHAP)
      C->>A: dispatch (CHAP)
      A->>M1: tools/call lookup_order (MCP)
      M1-->>A: order data (MCP)
      A->>M2: tools/call carrier_tracking (MCP)
      M2-->>A: tracking data (MCP)
      A->>C: task.complete with artefact<br/>citing both MCP calls (CHAP)
      Note over C: chain entry stores<br/>input_hash + output_hash<br/>for each cited call
    end
```

---

## 4. Generating the hashes

Each hash is SHA-256 over the JCS canonicalisation of the call's arguments or
result. JCS is required because it gives the same bytes whatever the order of
the fields and the whitespace. In pseudocode:

```
input_hash  = sha256( JCS( tool_call.arguments ) )
output_hash = sha256( JCS( tool_call.result    ) )
```

When a tool returns binary content, canonicalise the JSON that wraps it, which
holds the binary in base64, and do not hash the raw bytes. MCP sends the
wrapping JSON, and the MCP server's log keeps it.

When a tool call fails, the citation MAY still be included, with `output_hash`
set to the SHA-256 of the JCS-canonicalised error object. Recording failures
is recommended, because a reader can then tell a tool that was tried and
failed from one that was never called.

---

## 5. MCP authorisation gated by CHAP

Some tool calls, such as one that moves money, need a person's approval before
they run. CHAP carries the approval and MCP carries the call:

1. The agent identifies a call that needs approval. CHAP does not prescribe
   which calls do. The agent decides, or a policy in your application, the
   workspace or the MCP server.
2. The agent sends `review.request` with the proposed call as the artefact
   under review, giving the tool's name, the arguments and a summary of the
   expected outcome.
3. The reviewer answers with `decide.approve`, with `decide.override` to
   correct the call, or with `decide.reject`. When they approve or override,
   the task completes and its output is the call as decided.
4. The agent makes the call as decided and records it in a second task. That
   task holds the result, an MCP citation of the call, and `fulfils`, which
   names the task whose decision the call carries out.
5. After a rejection, the agent does not make the call.

In this example the agent has a task, `tsk_…`, and proposes a credit for
review:

```json
{
  "jsonrpc": "2.0", "id": "7",
  "method": "review.request",
  "params": {
    "workspace": "wsp_support_eu",
    "from": "agent:drafter",
    "task_id": "tsk_…",
    "to": ["human:approver@example.org"],
    "rule": "any_one_approves",
    "artefact": {
      "summary": "Proposing to issue customer credit £75 via customer-credits/issue.",
      "intended_mcp_call": {
        "server": "mcp+https://tools.example.org/customer-credits",
        "tool": "issue",
        "arguments": { "customer_id": "CUST-7K2M9", "amount_gbp": "75.00", "reason": "goodwill" }
      }
    }
  }
}
```

`to` names the reviewers, and `artefact` is the proposal, so the approver
decides on the exact call. The amount is a string because a CHAP envelope
carries no fractional numbers (SPECIFICATION §5.2). With this call the task
moves to `review_requested`. If the approver sends `decide.approve`, the task
completes with the proposal as its output. A `decide.override` patches the
proposal first, and the patched call is the output the agent carries out.

After the decision the agent makes the call and records it. The wrap helper
(§10) writes that second task in one call, with the arguments and the result
hashed in a citation and `fulfils` naming the decided task:

```python
wrap_mcp_tool_call(
    coord, "wsp_support_eu",
    caller="agent:drafter",
    server="mcp+https://tools.example.org/customer-credits",
    tool="issue",
    args={"customer_id": "CUST-7K2M9", "amount_gbp": "75.00", "reason": "goodwill"},
    result={"credit_id": "CR-5582", "amount_gbp": "75.00"},
    fulfils="tsk_…",
)
```

Anyone who reads the log can follow the proposed call to the person's
approval, and from there to the call that ran. `fulfils` is the agent's claim,
which the coordinator does not check (SPECIFICATION §9.4). The MCP server's
log can confirm that the call happened with the recorded hashes.

---

## 6. Validation at acceptance time

A conformant Coordinator that validates MCP citations when an artefact arrives
MAY:

1. Confirm that the cited `server` is in the workspace's
   `permitted_mcp_servers` list, and otherwise refuse the call with `-32500`
   (`policy_denied`).
2. Confirm that the cited tool exists on that server, from a cached
   `tools/list` or a live query.
3. Look up the `call_id` in the MCP server's log and check that the hashes
   match, which is optional and expensive.

Steps 1 and 2 are recommended, and step 3 usually waits for an audit.

If the Coordinator cannot reach the cited MCP server, it MUST still accept the
artefact, because the chain's integrity does not depend on an outside service.
The validation then waits for the audit too.

Neither reference coordinator makes these checks, keeps a
`permitted_mcp_servers` list or defines `-32500`.

---

## 7. Privacy and the hash boundary

A citation written as §2 shows puts only the hashes of a tool's inputs and
outputs on the CHAP log, which is a deliberate privacy boundary:

- Someone who can read only the CHAP log sees which tool the agent cited and,
  with the hash chain on, can confirm that the recorded hashes have not
  changed. They cannot read what the call contained, so personal data the
  agent fetched, from a `customer-history` tool for example, is not copied
  into CHAP.
- Someone who also has the MCP server's log can read the bodies there and
  confirm that the hashes match.

The workspace's log can therefore be open to many readers and always
available, and the tool's log can stay under stricter access controls.

The wrap helper (§10) crosses this boundary. It records the arguments and the
result in the task, so both bodies go on the log beside the hashes. Where a
body is sensitive, send the task's calls yourself and leave the body out.

Where the workspace and the MCP server share an access boundary, an
application that wants the bodies on the log MAY put the call's arguments and
result in the citation, as `raw_input` and `raw_output`. Implementations
should not do this for sensitive content.

---

## 8. Failure handling

When an MCP call fails, in the network, on the server or in the tool, the
agent has three options:

1. Retry, and cite only the call that succeeds.
2. Cite the failure, with `output_hash` set to the hash of the
   JCS-canonicalised error, and use that information in the artefact.
3. When the failure is material, decline the task with `task.update` or hand
   it up with `escalate.raise`.

The protocol does not prescribe which to pick, because the right answer
depends on whether the tool can safely be called twice, on how the call failed
and on the workspace's policy.

---

## 9. Recap

| Question                                            | Answer                              |
|-----------------------------------------------------|-------------------------------------|
| Do MCP messages cross the CHAP wire?                | No.                                 |
| Where does CHAP record the MCP call?                | In the artefact's `citations[]`.    |
| What does CHAP commit to the chain?                 | The hashes. The wrap helper adds the bodies. |
| Can a CHAP-only auditor verify the chain?           | Yes, with the chain on, and the signatures where calls are signed. |
| Can a CHAP-only auditor read MCP inputs/outputs?    | Only if they are on the log.        |
| What if an MCP server requires approval per call?   | Send `review.request`, wait for the `decide.*` call, then make the call (§5). |
| What about cross-organisation tool calls?           | Wrap them in an A2A bridge (see [CHAP-with-A2A.md](./CHAP-with-A2A.md)). |

[`SPECIFICATION.md`](../SPECIFICATION.md) §16.1 gives the details on the wire.

---

## 10. Code

CHAP also ships a connection that runs the other way. A coordinator can
present itself as an MCP server, so any MCP client, such as Claude Desktop,
Cursor or Claude Code, can drive a workspace from natural language.

### What ships

- `packages/coordinator-mcp/` is the TypeScript adapter.
  `makeChapMcpServer(coord, options)` wraps a `Coordinator` as an MCP server
  for any transport, and `chapMcpHttpHandler(coord, options)` serves it on an
  HTTP endpoint. The handler answers MCP 2026-07-28 and the earlier revisions
  that open with a handshake. It answers only under the server's names, as the
  MCP specification requires against DNS rebinding. A request for any other
  `Host` is refused with 421 and a browser's request from another origin with
  403, and `allowedHosts` and `allowedOrigins` add names. On stdio, the
  package's command, `chap-mcp-server`, runs the server.
- `chap_coordinator.transports.mcp_server` is the Python adapter, which
  `pip install chap-coordinator[mcp]` installs.
  `make_chap_mcp_server(coord, name=..., version=..., participant=..., tool_filter=...)`
  takes the options `makeChapMcpServer` takes. The Python command,
  `python -m chap_coordinator.transports.mcp_cli`, takes the options
  `chap-mcp-server` takes.
- `reference/mcp-server-ts/` and `reference/mcp-server-py/` are stdio servers
  you can run, each an example of embedding the adapter.

All of them target MCP 2026-07-28 and serve MCP 2025-11-25 clients as well.

### Who the server acts as

An MCP call carries no signature. When each call names its `from`, as it does
by default in the libraries, one client can join as a person and approve in
that person's name, and the log credits the person. A server that is one
participant's connection is therefore pinned to that participant, with two
options:

- `participant` (`participant=` in Python) fills in `from` on every call and
  refuses a call that names anyone else. The tools then list `from` as
  optional, with the participant's URI in its description.
- `toolFilter` (`tool_filter=`) says which tools the connection offers. A tool
  it excludes is refused when called by name. For an agent's connection, pass
  `AGENT_MCP_TOOLS`.

`AGENT_MCP_TOOLS` holds `task.create`, `task.update`, `task.complete`,
`whisper.ask`, `workspace.describe`, `audit.read` and `audit.verify_chain`,
and, for work the agent is asked to review, the three decisions and
`review.acknowledge`. It leaves out the tools that choose who reviews the
agent's work or pass its review on, such as `review.request`, whose `to` could
name the agent.

`task.update` can take a task under review back to `in_progress`, which
withdraws the draft. The next completion opens the review again, so a task
that holds a review completes only through a decision. With no review open, a
task completes when the agent completes it, so set `review_required` on any
task the agent must not finish alone.

Both commands are pinned by default. They act as `agent:assistant`, the agent
that a `create-chap-app` mcp-gate project names, unless `--as` or
`CHAP_PARTICIPANT` names another, and they offer the agent's tools.
`--tools all` offers every method, still as the one participant. A person
decides at a desk, so the commands and the libraries refuse a `human:`
participant.

With `--url`, a command forwards every call to the JSON-RPC endpoint of a
running CHAP server, such as the desk server that an mcp-gate project runs.
The assistant on stdio then works in a workspace whose person decides at that
desk:

```bash
npx -y @brightbeamai/chap-coordinator-mcp --url http://127.0.0.1:8792/chap --as agent:assistant
```

The pin covers the connection only. It shows that a call came through this
server and does not show who sent it, because any process that can start the
command or reach an MCP endpoint acts as its participant. The record of a
person's decision holds only where the server requires the desk's signature on
it, and the [package README](../packages/coordinator-mcp/README.md) says what
an unsigned local server trusts.

### What gets exposed

Every method the coordinator implements becomes an MCP tool, named with a
`chap.` prefix so that it does not collide with another server's tools:

```
chap.workspace.create
chap.participant.join
chap.task.create
chap.task.update
chap.task.complete
chap.review.request
chap.review.acknowledge
chap.decide.approve
chap.decide.reject
chap.decide.override
chap.abstain.declare
chap.escalate.raise
chap.whisper.ask
chap.whisper.answer
chap.deliberate.open
chap.deliberate.comment
chap.deliberate.vote
chap.deliberate.close
chap.handoff.propose
chap.handoff.accept
chap.handoff.decline
chap.control.pause
chap.control.resume
chap.control.cancel
chap.control.snapshot
chap.control.rollback
chap.control.supersede
chap.control.set_mode_ceiling
chap.task.route
chap.review.depth
chap.escalate.auto
chap.participant.rotate_key
chap.participant.revoke_key
chap.audit.read
chap.audit.submit_to_scitt
chap.audit.verify_receipt
chap.audit.verify_chain
chap.workspace.describe
chap.workspace.set_profiles
chap.workspace.invite
chap.participant.leave
```

Each tool's `inputSchema` is the JSON Schema for the params of its method.
When the coordinator refuses a call, the client gets an MCP tool error with
the JSON-RPC error code in its body. A call that names no CHAP tool is a
protocol error, `-32602` with the message `Unknown tool: <name>`, as the MCP
tools specification has it.

### Quickstart: drive a CHAP Coordinator from Claude Desktop

See
[`examples/drive-chap-from-claude-desktop.md`](../examples/drive-chap-from-claude-desktop.md).

### Composition

Both directions can be used together. While an MCP client drives a workspace
through `coordinator-mcp`, the agents in that workspace can cite the calls
they make to other MCP tools, as §2 describes.

### Wrap helper for citations

Both coordinator packages have a helper that records a finished MCP call with
its citation, and keeps the citation's shape and hash format the same
everywhere:

- In TypeScript it is `wrapMcpToolCall(coord, workspace, options)`, from
  `@brightbeamai/chap-coordinator`.
- In Python it is
  `wrap_mcp_tool_call(coord, workspace, caller=..., tool=..., args=..., result=...)`,
  from `chap_coordinator.transports.wrap`.

Neither needs the MCP SDK. The helper sends `task.create`, with the arguments
as the task's input, then `task.update` and `task.complete`. In the output it
puts the result and a `citations[]` entry of kind `mcp_tool_call`, with the
server, the tool and the SHA-256 hashes of the canonicalised arguments and
result, and no `call_id`. It returns the new task's id and both hashes, so
later work can cite the call. CHAP's canonical form refuses fractional
numbers, so pass a decimal as a string.

With `review_required=True` (`reviewRequired: true` in TypeScript) the task
requires review, and the call's result waits for a person in the workspace to
decide on it. Where the workspace has no such person, the helper raises an
error before it records anything. Without the option the task completes at
once. `fulfils` takes the id of the decision the call carries out, as §5
shows.

```typescript
import { Coordinator, wrapMcpToolCall } from "@brightbeamai/chap-coordinator";

const { task_id, input_hash, output_hash } = wrapMcpToolCall(
  coord, "wsp_support_eu",
  {
    caller: "agent:drafter",
    server: "github",
    tool: "github.create_issue",
    args: { title: "bug", body: "..." },
    result: { issue_url: "https://github.com/example/repo/issues/42" },
    confidence: "0.95",
  },
);
```

```python
from chap_coordinator.transports.wrap import wrap_mcp_tool_call

res = wrap_mcp_tool_call(
    coord, "wsp_support_eu",
    caller="agent:drafter",
    server="github",
    tool="github.create_issue",
    args={"title": "bug", "body": "..."},
    result={"issue_url": "https://github.com/example/repo/issues/42"},
    confidence="0.95",
)
```
