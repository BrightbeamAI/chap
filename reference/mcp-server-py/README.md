# CHAP MCP reference server (Python)

This stdio MCP server wraps a CHAP coordinator, and is an example of embedding
[`chap_coordinator.transports.mcp_server`](../../packages/coordinator-py/chap_coordinator/transports/mcp_server.py).
It is the Python counterpart of
[`reference/mcp-server-ts/`](../mcp-server-ts/), with the same tools and the
same participant rule.

Every call is made as one participant, an agent, so an MCP client can drive a
workspace and cannot act in anyone else's name. Where a person decides on the
assistant's work at a desk, run the package's command.
`python -m chap_coordinator.transports.mcp_cli --url http://127.0.0.1:8792/chap --as agent:assistant`
forwards the assistant's calls to a desk server, such as the one a
create-chap-app mcp-gate project runs. It takes the options the npm
`chap-mcp-server` takes (`--as`, `--tools`, `--url`, `--db`, `--profiles`).

This server targets MCP 2026-07-28 and serves 2025-11-25 clients as well, with
CHAP 0.3.

## Install

```bash
pip install -e "../../packages/coordinator-py[mcp]"
```

## Run

From this directory:

```bash
python3 server.py
```

An MCP client starts it by its path, which works from anywhere:

```bash
python3 /absolute/path/to/chap/reference/mcp-server-py/server.py
```

`python -m reference.mcp_server_py.server` cannot work, because the directory
is named `mcp-server-py` and a hyphen cannot appear in a Python module name.
The package's command works from any directory once the package is installed.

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

```json
{
  "mcpServers": {
    "chap": {
      "command": "python3",
      "args": ["/absolute/path/to/chap/reference/mcp-server-py/server.py"]
    }
  }
}
```

Restart Claude Desktop, and "chap" should appear as a connected MCP server
with a tool for every CHAP method.

## What it exposes

Every method the coordinator implements is an MCP tool named `chap.<method>`.
Each call is made as the one participant, so `from` is filled in and a call
naming anyone else is refused. The assistant can create a workspace, join it
as itself and record its work, and nothing here can decide as a person.

New workspaces get the profiles listed above. `audit-scitt/1.0` is among them,
so the audit chain is on from a workspace's first entry. State is in memory
and lost on exit.

## See also

- Five-minute walkthrough:
  [`examples/drive-chap-from-claude-desktop.md`](../../examples/drive-chap-from-claude-desktop.md)
- Underlying adapter:
  [`chap_coordinator.transports.mcp_server`](../../packages/coordinator-py/chap_coordinator/transports/mcp_server.py)
- The package's command:
  [`chap_coordinator.transports.mcp_cli`](../../packages/coordinator-py/chap_coordinator/transports/mcp_cli.py)

## License

Apache 2.0. See the parent repository's [LICENSE](../../LICENSE).
