# @brightbeamai/chap-coordinator-mcp

An assistant in Claude Desktop, Cursor or Claude Code drafts a reply, and a
person should decide on it before it goes out. This package gives the
assistant [CHAP](https://github.com/BrightbeamAI/chap), the Collaborative
Human-Agent Protocol, as a set of tools. It wraps a coordinator, the service
that runs a CHAP workspace and keeps its log, as an
[MCP](https://modelcontextprotocol.io) server.

It targets MCP 2026-07-28, also serves MCP 2025-11-25 clients, and
implements CHAP 0.3.

## Run it as a server

The package includes a stdio server, `chap-mcp-server`, so an MCP client can
use CHAP without any code. It makes every call as one participant, by
default `agent:assistant`, the agent of a create-chap-app mcp-gate project,
and offers the tools an agent's work needs. A person decides at a desk, the
page where their work waits. The assistant cannot decide for them, because
the server refuses to act as a `human:` participant and refuses a call that
names anyone else.

The usual setup has a CHAP server with a desk, such as a project made with
`npx create-chap-app my-gate --template mcp-gate`, and points the stdio
server at the CHAP server's JSON-RPC endpoint. The assistant's work then
waits for the person at the desk:

```json
{
  "mcpServers": {
    "chap": {
      "command": "npx",
      "args": ["-y", "@brightbeamai/chap-coordinator-mcp",
               "--url", "http://127.0.0.1:8792/chap", "--as", "agent:assistant"]
    }
  }
}
```

| Option | Environment | Effect |
|--------|-------------|--------|
| `--as <uri>` | `CHAP_PARTICIPANT` | The participant every call is made as. Default `agent:assistant`. The server fills in `from`, and refuses a `human:` URI at start. |
| `--tools agent\|all` | | `agent`, the default, offers `AGENT_MCP_TOOLS` (below). `all` offers every method, still as the one participant. |
| `--url <endpoint>` | | Forward every call to a running CHAP server's JSON-RPC endpoint, such as a desk server's `http://127.0.0.1:8792/chap`. That server keeps the workspaces, its store and its profiles. A call waits 30 seconds for its answer. |
| `--db <path>` | `CHAP_DB_PATH` | Keep the workspaces in this SQLite file. A leading `~` is the home directory. |
| `--profiles <list>` | `CHAP_PROFILES` | Comma-separated profiles for new workspaces. Defaults to Core plus review, whisper, deliberation, handoff, control, routing, modes and audit-scitt, so the audit chain is on from the first entry. |
| `--help` | | Print the options and exit. |

An option takes its value as `--as agent:x` or `--as=agent:x` and wins over
its environment variable. An empty variable counts as unset.

Without `--url` the server runs a coordinator in its process, and without
`--db` as well it keeps everything in memory, says so on stderr, and loses
every workspace when the client restarts. The agent tools create no
workspace and join no one, so run it this way on a store that already holds
the workspace, or with `--tools all`, where the assistant creates a
workspace and joins it.

The store uses `better-sqlite3`, an optional native dependency of the
coordinator, where it is installed, and Node's built-in `node:sqlite` (Node
22.13 and later) where it is not. If the file that `--db` or `CHAP_DB_PATH`
names cannot be opened or read, the server says so and exits, so it never
starts in memory and discards the decisions it was asked to keep.

The [MCP registry](https://registry.modelcontextprotocol.io) lists the
server as `io.github.BrightbeamAI/chap`.

## Install

```bash
npm install @brightbeamai/chap-coordinator-mcp
```

The package needs Node 22 or later. Its runtime dependencies are
`@brightbeamai/chap-coordinator`, `@modelcontextprotocol/sdk` and `zod`.

## Quick start

To embed the server, wrap a coordinator and connect a transport:

```typescript
import { Coordinator } from "@brightbeamai/chap-coordinator";
import { AGENT_MCP_TOOLS, makeChapMcpServer } from "@brightbeamai/chap-coordinator-mcp";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";

const coord = new Coordinator({
  defaultProfiles: ["core/1.0", "review/1.0", "audit-scitt/1.0"],
});

// The assistant's own connection: every call as the agent, with its tools.
const server = makeChapMcpServer(coord, {
  participant: "agent:assistant",
  toolFilter: (name) => AGENT_MCP_TOOLS.has(name),
});
await server.connect(new StdioServerTransport());
```

`makeChapMcpServer(coord, options)` returns the official MCP SDK's `Server`
with its `tools/list` and `tools/call` handlers registered, so any MCP
transport can carry it, such as stdio or Streamable HTTP. `coord` is a
`Coordinator`, or any object whose `dispatch(envelope)` returns the response
or a promise of it. These are the options:

| Option | Effect |
|--------|--------|
| `participant` | Make every call as this participant. `from` is filled in, and a call that names another `from` is refused. The tools list `from` as optional, with this URI in its description. A `human:` URI is refused, as `chap-mcp-server` refuses it. |
| `toolFilter` | `(toolName) => boolean`. A tool the filter excludes is left out of the list and refused when called by name. |
| `name`, `version` | What the server reports to its client. |
| `envelopeIdFactory` | The id of each envelope a tool call sends. |

Without `participant` or `toolFilter`,
`makeChapMcpServer(coord, { name: "chap", version: "0.3.6" })` serves every
tool, and each call names its sender in `from`. That suits a connection that
stands for no one member, such as a service that authenticates its callers
and checks the `from` they send.

`AGENT_MCP_TOOLS` is the set an agent's work needs. It holds
`chap.task.create`, `chap.task.update`, `chap.task.complete`,
`chap.whisper.ask`, `chap.decide.approve`, `chap.decide.reject`,
`chap.decide.override`, `chap.review.acknowledge`,
`chap.workspace.describe`, `chap.audit.read` and `chap.audit.verify_chain`.

The decision tools and `chap.review.acknowledge` are for work the agent is
asked to review. On work the agent made, the coordinator refuses them with
`-32011` and records the attempt. The set leaves out the tools that choose
who reviews the agent's work or pass its review on, which are
`chap.review.request`, whose `to` can name the agent itself,
`chap.escalate.raise`, which passes the open review on to a successor task,
and every workspace, membership and control method.

With `chap.task.update` the agent can take a task under review back to
`in_progress`, which withdraws its draft. Its next completion opens the
review again, so a task that holds a review completes only through a
decision. A task with no review open completes when the agent completes it,
so set `review_required` on any task the agent must not finish alone.

A runnable reference server is at
[`reference/mcp-server-ts/`](https://github.com/BrightbeamAI/chap/tree/main/reference/mcp-server-ts).

## Serve it over HTTP

`chapMcpHttpHandler` answers MCP at an endpoint such as `/mcp`, for a Node
`http` request and response, under MCP 2026-07-28 and the earlier revisions
that open with a handshake:

```typescript
function chapMcpHttpHandler(
  coord: ChapDispatcher,
  options?: ChapMcpHttpOptions,
): (req: IncomingMessage, res: ServerResponse, parsedBody?: unknown) => Promise<void>;

interface ChapMcpHttpOptions extends ChapMcpOptions {
  maxBodyBytes?: number;      // default 1,114,112: 1 MiB, and 64 KiB of MCP around it
  allowedHosts?: string[];    // Host values served besides the loopback names, such as "mcp.internal:8792"
  allowedOrigins?: string[];  // origins a browser page may call from, such as "http://localhost:6274"
  timeoutMs?: number;         // default 45,000
}
```

The handler takes the options of `makeChapMcpServer` too, so `participant`
and `toolFilter` hold over HTTP as on stdio. Pass `parsedBody` when your
server has already read and parsed the body. Otherwise the handler reads it,
up to `maxBodyBytes`.

```typescript
import { createServer } from "node:http";
import { AGENT_MCP_TOOLS, chapMcpHttpHandler } from "@brightbeamai/chap-coordinator-mcp";

const mcp = chapMcpHttpHandler(coord, {
  participant: "agent:assistant",
  toolFilter: (name) => AGENT_MCP_TOOLS.has(name),
});
createServer((req, res) => {
  if (new URL(req.url ?? "/", "http://localhost").pathname === "/mcp") return mcp(req, res);
  res.writeHead(404).end();
}).listen(8792, "127.0.0.1");
```

A page in the user's browser can send requests to a server on their machine,
so the handler checks each one, as the MCP specification requires against
DNS rebinding. It refuses with 421 a `Host` other than 127.0.0.1, localhost
or [::1] on the port the request came in on, and with 403 a browser's
request from another origin. Name the host a proxy passes in `allowedHosts`,
and the origin of a page that calls the server, such as the MCP Inspector's,
in `allowedOrigins`. Such a page also needs CORS headers, which your server
sends. Anything but POST is refused with 405.

A request with no `MCP-Protocol-Version` header, or one that names
2025-11-25 or earlier, goes to the SDK's Streamable HTTP transport, with a
server and a transport for each request and no session. A batch is refused
with 400, as every revision since 2025-06-18 refuses one, and so is a body
whose envelope declares a protocol version the header does not name
(`-32020`).

Any other version takes the 2026-07-28 binding, in which one POST carries
one JSON-RPC request and is answered with one JSON object. The handler
checks the headers against the body. A malformed request, a mismatched
header (`-32020`) or an unsupported version (`-32022`) gets status 400, and
a method it does not serve gets 404. Left to itself, the SDK's transport
refuses every 2026-07-28 request with 400.

A request with no answer within `timeoutMs` is answered with an internal
error, `-32603`, and one whose client has gone stops waiting at once.

## What an unsigned local server trusts

MCP calls carry no signature, and `participant` only keeps a connection to
one name. The stdio server trusts the process that started it, and makes
every call that process sends as the participant. Each call goes on the log
unsigned, so the log does not show that the participant sent it. Anything
that can start the command, or reach a server's MCP endpoint, acts as that
participant.

With `--url`, the server at the other end applies its rules to each call. If
it requires a signature on every call, it refuses these with `-32070`. If it
requires signatures from people and services, it accepts an agent's unsigned
calls. A CHAP server without signatures accepts a call in any member's name
from any local process, so the record of a person's decision holds only
where the server requires the desk's signature on it.

## What gets exposed

Every CHAP method becomes an MCP tool named `chap.<method>`, and the prefix
keeps it apart from other servers' tools. Its `inputSchema` is the JSON
Schema of the method's params, and its description is written for a language
model. A call that names no CHAP tool is a protocol error, `-32602` with
`Unknown tool: <name>`, as the MCP tools specification has it. A call to a
CHAP tool the server leaves out is refused in a tool result, as the
coordinator's refusals are.

## Architecture

One server wraps one coordinator, which can run many workspaces and finds
each by its id. The adapter holds no state. It passes each call to
`coord.dispatch()` with its params unchecked, and the coordinator checks
them and returns the error codes that the adapter passes on as MCP tool
errors.

The adapter does not authenticate its callers. MCP's OAuth 2.1 model
attaches at the Streamable HTTP transport, so add it there.

## Tests

```bash
npm test
```

The integration tests drive a wrapped coordinator from an MCP client, over
the SDK's `InMemoryTransport.createLinkedPair()`, through every major
profile. `cli.test.ts` starts `chap-mcp-server` the way an MCP client does,
with and without `--url`, and `http.test.ts` serves old and new protocol
revisions over HTTP.

## See also

- [`integrations/CHAP-with-MCP.md`](https://github.com/BrightbeamAI/chap/blob/main/integrations/CHAP-with-MCP.md)
  explains how CHAP and MCP fit together.
- [`examples/drive-chap-from-claude-desktop.md`](https://github.com/BrightbeamAI/chap/blob/main/examples/drive-chap-from-claude-desktop.md)
  is a five-minute walkthrough.
- [`chap_coordinator.transports.mcp_server`](https://github.com/BrightbeamAI/chap/blob/main/packages/coordinator-py/chap_coordinator/transports/mcp_server.py)
  is the Python counterpart.

## Licence

The package is under the Apache 2.0 licence, and its
[LICENSE](https://github.com/BrightbeamAI/chap/blob/main/packages/coordinator-mcp/LICENSE)
file holds the text.
