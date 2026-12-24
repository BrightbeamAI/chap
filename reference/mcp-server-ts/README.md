# CHAP MCP reference server (TypeScript)

This stdio MCP server wraps a CHAP coordinator, and is an example of embedding
[`@brightbeamai/chap-coordinator-mcp`](../../packages/coordinator-mcp/). Every
call is made as one participant, an agent, so an MCP client can drive a
workspace and cannot act in anyone else's name.

Where a person decides on the assistant's work at a desk, run the published
server.
`npx @brightbeamai/chap-coordinator-mcp --url http://127.0.0.1:8792/chap --as agent:assistant`
forwards the assistant's calls to a desk server, such as the one a
create-chap-app mcp-gate project runs. See
[`examples/drive-chap-from-claude-desktop.md`](../../examples/drive-chap-from-claude-desktop.md).

This server targets MCP 2026-07-28 and serves 2025-11-25 clients as well, with
CHAP 0.3.

## Install

From the repository root, install the workspaces and build the packages this
server imports:

```bash
npm install
npm run build
```

Then run it from this directory.

## Run

```bash
npm start
```

You should see, on stderr:

```
CHAP MCP reference server starting on stdio, acting as agent:assistant.
Profiles enabled: core/1.0, review/1.0, whisper/1.0, deliberation/1.0, handoff/1.0, control/1.0, routing/1.0, modes/1.0, audit-scitt/1.0.
```

The server then waits for MCP messages on stdin and writes responses to
stdout. Stop it with Ctrl+C.

`CHAP_PARTICIPANT` names the participant every call is made as, which is
`agent:assistant` when it is unset. A `human:` URI is refused at start,
because a person decides at a desk, never through the assistant.

## Wire into Claude Desktop

Edit `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS)
or the equivalent on your OS. Add the `chap` entry under `mcpServers`:

```json
{
  "mcpServers": {
    "chap": {
      "command": "tsx",
      "args": ["/absolute/path/to/chap/reference/mcp-server-ts/server.ts"]
    }
  }
}
```

If Claude Desktop cannot find `tsx`, give the full path of the one in the
clone's `node_modules/.bin`. Restart Claude Desktop, and "chap" should appear
as a connected MCP server with a tool for every CHAP method.

## What it exposes

Every method the coordinator implements is an MCP tool named `chap.<method>`.
Each call is made as the one participant, so `from` is filled in and a call
naming anyone else is refused. The assistant can create a workspace, join it
as itself and record its work, and nothing here can decide as a person. New
workspaces get the profiles listed above. State is in memory and lost on exit.

## Architecture

This server uses the
[`@brightbeamai/chap-coordinator-mcp`](../../packages/coordinator-mcp/)
package unchanged. For production, persist state with the coordinator's
`store` option and apply authentication at the transport layer. MCP's OAuth
2.1 model attaches to Streamable HTTP, and stdio has none.

## License

Apache 2.0. See the parent repository's [LICENSE](../../LICENSE).
