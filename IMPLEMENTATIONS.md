# CHAP implementations

This page lists the known implementations of CHAP. A coordinator runs
workspaces, a transport adapter lets MCP or A2A clients reach a coordinator,
and a framework bridge connects an agent framework to one.

Brightbeam AI wrote every implementation listed. An implementation by another
team is welcome, and [Wanted](#wanted) says which would help most.

> To add an entry, open a pull request against this file with a row in the
> "Implementations" table and a short note under "Notes by implementation".
> Say how the implementation is tested. If you ran the conformance harness,
> link to its output or to the attestation it writes with `--attest` (see
> [`conformance/harness/README.md`](./conformance/harness/README.md)). The
> [`chap-conformance` Action](./.github/actions/chap-conformance/) runs the
> harness in a GitHub workflow.

## Implementations

| Name | Language | Specification | Package | Surface | Tested with | Status | Licence | Authors |
|---|---|---|---|---|---|---|---|---|
| `@brightbeamai/chap-coordinator` | TypeScript | 0.3.6 | 0.3.6 | Core and every profile. Identity profiles as verifier hooks. Methods marked spec-only or reserved are not built. | Package tests and the differential fuzzer. Harness (Core and review) through the playground's server, passing at v0.3.6. | Beta | Apache-2.0 | Brightbeam AI |
| `chap-coordinator` | Python 3.10+ | 0.3.6 | 0.3.6 | As the TypeScript coordinator, with MCP and A2A transports as modules, and `chap_coordinator.bridge`, the CHAP half that the framework bridges share. | Package tests and the differential fuzzer. Harness (Core and review) through `reference/python/server.py`, passing at v0.3.6. | Beta | Apache-2.0 | Brightbeam AI |
| `@brightbeamai/chap-coordinator-mcp` | TypeScript | 0.3.6 | 0.3.6 | Every method the coordinator implements, as MCP tools. | Package tests. No harness run over MCP. | Beta | Apache-2.0 | Brightbeam AI |
| `@brightbeamai/chap-coordinator-a2a` | TypeScript | 0.3.6 | 0.3.6 | Every method the coordinator implements, as skills on an A2A 1.0 Agent Card that A2A 0.3 clients can read too. | Package tests. No harness run over A2A. | Beta | Apache-2.0 | Brightbeam AI |
| `chap-langgraph` | Python 3.10+ | 0.3.6 | 0.3.6 | Puts a LangGraph draft in front of a person as a review, and carries the graph on with their decision. Records a decision made elsewhere, marked as recorded. | Bridge tests, also run with langgraph 1.2.25 through `scripts/test-bridges.sh` | Beta | Apache-2.0 | Brightbeam AI |
| `chap-pydantic-ai` | Python 3.10+ | 0.3.6 | 0.3.6 | Puts a Pydantic AI tool call that needs approval in front of a person, and carries out their decision. Records a decision made elsewhere, marked as recorded. | Bridge tests, also run with pydantic-ai 2.54.0 through `scripts/test-bridges.sh` | Beta | Apache-2.0 | Brightbeam AI |
| `chap-ag2` | Python 3.10+ | 0.3.6 | 0.3.6 | Puts an AG2 (AutoGen) message, or a tool call, in front of a person, and carries out their decision. Records a decision made elsewhere, marked as recorded. | Bridge tests, also run with ag2 0.14.0 and 1.2.2 through `scripts/test-bridges.sh` | Beta | Apache-2.0 | Brightbeam AI |
| `chap-llama-index` | Python 3.10+ | 0.3.6 | 0.3.6 | Puts a LlamaIndex Workflow's proposed output in front of a person, and answers the workflow with their decision. Records a decision made elsewhere, marked as recorded. | Bridge tests, also run with llama-index-workflows 2.26.1 through `scripts/test-bridges.sh` | Beta | Apache-2.0 | Brightbeam AI |
| `chap-google-adk` | Python 3.10+ | 0.3.6 | 0.3.6 | Puts a Google ADK tool call that needs confirmation in front of a person, and resumes the run with their decision. Records a decision made elsewhere, marked as recorded. | Bridge tests, also run with google-adk 2.11.0 through `scripts/test-bridges.sh` | Beta | Apache-2.0 | Brightbeam AI |

"Specification" is the CHAP version an entry implements, and "Package" is the
release of the package. Every package in the table is Beta, because CHAP is a
draft and a minor release may break things before 1.0
([ROADMAP.md, section "Version numbers"](./ROADMAP.md#version-numbers)).

The method catalogue,
[`schemas/profiles/chap-methods.schema.json`](./schemas/profiles/chap-methods.schema.json),
marks each method implemented, spec-only or reserved. Both coordinators build
every method marked implemented, and the MCP and A2A adapters expose those
methods.

The differential fuzzer,
[`conformance/differential/fuzz.py`](./conformance/differential/fuzz.py),
drives the Python coordinator with generated calls, replays them into the
TypeScript coordinator, and fails if a response or the chain head differs. It
covers Core, review, control, handoff, whisper, deliberation and routing. CI
runs it on every pull request.

A framework bridge can also record, in the reviewer's name, a decision made in
the application itself. It does so only where signatures are not required, as
`decide.approve`, `decide.override` with the diff, or `decide.reject`, marked
`via: "bridge-record"`. Each framework is an optional dependency of its
bridge.

## Notes by implementation

### `@brightbeamai/chap-coordinator` (TypeScript)

This package is the protocol as a library. Embed it in a Node service, drive
it directly from a script, or put one of the transport adapters in front of
it. It covers Core and the `review/1.0`, `modes/1.0`, `routing/1.0`,
`whisper/1.0`, `deliberation/1.0`, `handoff/1.0`, `control/1.0`,
`security-signed/1.0` and `audit-scitt/1.0` profiles. For `identity-oidc/1.0`
and `identity-vc/1.0` it binds a participant's key at `participant.join`
through verifier functions that the deployment supplies. The package has no
runtime dependencies. It keeps a log in SQLite through `better-sqlite3` where
that is installed, and through Node's built-in SQLite where it is not.

The package tests, which include the shared conformance vectors, and the
differential fuzzer cover this package. CI also runs the conformance harness
for Core and review against it, behind the server of
[`reference/playground/`](./reference/playground/), and the harness passes at
v0.3.6. Two servers in `reference/` share no code with this package.
[`core-plus-review`](./reference/core-plus-review/) passes the same harness, and
[`core`](./reference/core/), which covers Core alone, passes the Core vectors.

Package: [`packages/coordinator/`](./packages/coordinator/)

### `chap-coordinator` (Python)

The same team wrote this second implementation of the same surface. It speaks
the same JSON-RPC 2.0 messages as the TypeScript coordinator, covers the same
profiles and includes the same wrap helpers. MCP and A2A server transports
come with it as Python modules, and its A2A transport declares A2A 1.0.

The package tests and the differential fuzzer cover this package too, and so
does the conformance harness for Core and review, which CI runs against
`reference/python/server.py`, a server built on it. The harness passes at
v0.3.6.

Package: [`packages/coordinator-py/`](./packages/coordinator-py/)

### `@brightbeamai/chap-coordinator-mcp` (MCP transport adapter)

This adapter wraps a coordinator as an MCP server. Every method the
coordinator implements becomes an MCP tool named `chap.<method>`. The adapter
targets MCP 2026-07-28 and also serves 2025-11-25 clients. It holds no state
and passes each call to the coordinator. Its tests drive a coordinator through
an MCP client and cover the tool list, annotations, argument coercion and
discovery.

Package: [`packages/coordinator-mcp/`](./packages/coordinator-mcp/) ·
Walkthrough:
[`examples/drive-chap-from-claude-desktop.md`](./examples/drive-chap-from-claude-desktop.md)

### `@brightbeamai/chap-coordinator-a2a` (A2A transport adapter)

This adapter wraps a coordinator as an A2A agent. Every method the coordinator
implements becomes an `AgentSkill` on the Agent Card. The adapter targets A2A
1.0 through the A2A JavaScript SDK 1.x, as the A2A transport in the Python
coordinator does through the Python SDK, and both also serve A2A 0.3 clients.

Package: [`packages/coordinator-a2a/`](./packages/coordinator-a2a/) ·
Walkthrough:
[`examples/drive-chap-from-an-a2a-orchestrator.md`](./examples/drive-chap-from-an-a2a-orchestrator.md)

### `chap-langgraph` (LangGraph bridge)

This bridge connects LangGraph workflows to a CHAP coordinator. A node that
makes a draft opens its review on a task that requires one, with `task.create`
and then `task.complete`. The next node waits for the person's decision, made
at a CHAP desk, and the graph carries on with what CHAP holds as decided. A
decision made in the application's interface arrives as the graph's resume
value, and is recorded where signatures are not required.

By default the bridge opens a workspace with `core/1.0` and `review/1.0`. Its
entries are hash-linked only when the coordinator has the chain switched on,
for example with `enable_chain=True`.

Package: [`packages/chap-langgraph/`](./packages/chap-langgraph/) · Examples:
[`packages/chap-langgraph/examples/`](./packages/chap-langgraph/examples/)

### `chap-pydantic-ai` (Pydantic AI bridge)

This bridge connects CHAP to the deferred-tool approval flow of
[Pydantic AI](https://ai.pydantic.dev) (`ToolApproved` / `ToolDenied`). Each
pending call is reviewed at a CHAP desk, and the person's approval, edit of
the arguments or denial comes back as the `DeferredToolResults` that carry it
out. Where signatures are not required, a resolution made by the application's
code is recorded too.

Package: [`packages/chap-pydantic-ai/`](./packages/chap-pydantic-ai/) ·
Examples:
[`packages/chap-pydantic-ai/examples/`](./packages/chap-pydantic-ai/examples/)

### `chap-ag2` (AG2 / AutoGen bridge)

This bridge connects [AG2](https://github.com/ag2ai/ag2) (AutoGen) to CHAP.
When an AG2 0.x conversation asks for a person's input, the agent's message,
with the tool calls it would make, is reviewed at a CHAP desk and the reply
carries the decision out. With AG2 1.x, a tool middleware puts each call in
front of a person the same way. Where signatures are not required, a turn
taken by the application's code is recorded as the matching `decide.*` entry.

Package: [`packages/chap-ag2/`](./packages/chap-ag2/) · Examples:
[`packages/chap-ag2/examples/`](./packages/chap-ag2/examples/)

### `chap-llama-index` (LlamaIndex Workflows bridge)

This bridge connects CHAP to the events through which
[LlamaIndex Workflows](https://developers.llamaindex.ai/python/framework/understanding/workflows/)
waits for a person. The output that an `InputRequiredEvent` proposes is
reviewed at a CHAP desk, and the `HumanResponseEvent` that answers the pause
carries the decision. Where signatures are not required, a reply made by the
application's code is recorded as the matching `decide.*` entry.

Package: [`packages/chap-llama-index/`](./packages/chap-llama-index/) ·
Examples:
[`packages/chap-llama-index/examples/`](./packages/chap-llama-index/examples/)

### `chap-google-adk` (Google ADK bridge)

This bridge connects CHAP to the tool confirmations that
[Google ADK](https://adk.dev/) asks a person for. A paused call is reviewed at
a CHAP desk, and the `ToolConfirmation` that resumes the run carries the
decision. The call is confirmed, confirmed with the person's arguments or with
their answer to the tool's question, or not confirmed. Where signatures are
not required, a confirmation made by the application's code is recorded, and
only as ADK will carry it out.

Package: [`packages/chap-google-adk/`](./packages/chap-google-adk/) ·
Examples:
[`packages/chap-google-adk/examples/`](./packages/chap-google-adk/examples/)

## Wanted

The list is open to any implementation of the CHAP wire format. These would be
especially welcome:

- A coordinator written by another team, in any language
- Rust and Go implementations
- Production deployments behind authenticated transports (mTLS, OIDC step-up,
  DPoP), with a published architecture write-up
- Domain-specific profile contributions, such as a healthcare profile or a
  financial-services profile
