# Drive CHAP from Claude Desktop (or any MCP client)

This walkthrough connects Claude Desktop to a CHAP server that has a review
desk. The assistant drafts work that needs your sign-off, you decide on it
in the desk, and the assistant reads the record back. The assistant acts
under its name alone, so it cannot join as you or decide for you.

Cursor, Claude Code, Continue, Cline, Gemini CLI and other MCP clients take
the same setup. All that changes is where the client keeps its
configuration.

## Prerequisites

- Node.js 22 or later. Check it with `node --version`.
- An MCP client that supports the stdio transport of MCP 2026-07-28 or
  2025-11-25.
- Version 0.3.5 or later of `create-chap-app` and
  `@brightbeamai/chap-coordinator-mcp`. An older MCP package takes no
  options. It would ignore `--url` and `--as` below, and serve every tool,
  in any participant's name, from a separate coordinator.

## Step 1: Start a CHAP server with a desk

Create a project from the mcp-gate template and start it:

```bash
npx create-chap-app my-gate --template mcp-gate --profiles core/1.0,review/1.0,audit-scitt/1.0
cd my-gate
npm install
npm start
```

`npm start` runs the CHAP coordinator, the review desk at
`http://localhost:8792/` and the coordinator's JSON-RPC endpoint at
`http://127.0.0.1:8792/chap` in one process. On its `enrol` line it prints
the desk's address with an enrolment code. Open that address in a browser
and leave it open. The desk joins you with the code and with a key it keeps
in your browser. Until you have joined, the coordinator refuses to complete
a task that needs your sign-off.

The project's `chap.config.json` names the workspace, `wsp_my_gate`, with
you as the reviewer, `human:you@local`, and the assistant,
`agent:assistant`. `require_signatures` is `"humans"`, so your decisions
carry the desk's signature, and the assistant, an agent member, calls
unsigned. `audit-scitt/1.0` turns on the hash chain, in which each entry
carries the hash of the one before it.

## Step 2: Connect Claude Desktop as the assistant

Open Claude Desktop's configuration file:

- On macOS,
  `~/Library/Application Support/Claude/claude_desktop_config.json`
- On Windows, `%APPDATA%\Claude\claude_desktop_config.json`

Add a `chap` entry under `mcpServers`, beside any servers already there:

```json
{
  "mcpServers": {
    "chap": {
      "command": "npx",
      "args": [
        "-y",
        "@brightbeamai/chap-coordinator-mcp",
        "--url", "http://127.0.0.1:8792/chap",
        "--as", "agent:assistant"
      ]
    }
  }
}
```

Claude Desktop then starts the CHAP MCP server on stdio. `--url` forwards
every call to the project's server, which keeps the workspace and its
store, so the assistant's work lands where your desk can see it. `--as`
makes every call as the assistant, the agent `chap.config.json` names. The
MCP server refuses a call that names anyone else, and refuses to start as a
`human:` participant.

It offers the agent's tools only. The assistant can create, update and
complete tasks, ask a whisper, and read the workspace and its log. It has
the decision tools too, and the coordinator refuses them on the assistant's
work. No tool joins a participant or chooses who reviews.

To run the same version every time, pin the package to a release you have
tested, 0.3.5 or later, as in `@brightbeamai/chap-coordinator-mcp@0.3.6`.

The project also serves MCP at `http://127.0.0.1:8792/mcp`, as the
assistant and with the same tools. Claude Code and Cursor connect to that
address directly, and Claude Desktop through a local bridge. The project's
README gives each configuration.

## Step 3: Tell the assistant who it is

Restart Claude Desktop. `chap` should appear as a connected MCP server with
eleven tools, named with the `chap.` prefix. If your client shows server
logs, they say which participant the server acts as and where it forwards.

Paste the project's `AGENT_INSTRUCTIONS.md` into the instructions of a
Claude Desktop project. It tells the assistant its participant URI and the
workspace, and asks it to request your sign-off on work that needs it.

## Step 4: Ask for work that needs your sign-off

In a chat in that project, enter:

> Draft a reply to a customer who wants an update on order 1042. It needs
> my sign-off before it goes out.

The assistant calls `chap.task.create` with `review_required: true`, writes
the draft, and submits it as the output of `chap.task.complete`. The task
moves to `review_requested`, and the draft appears in your desk.

## Step 5: Decide in the desk

Read the draft in the desk and decide:

- **Approve as written** accepts it.
- **Edit** opens it for changes, and **Approve my edit** records an
  override, with the change as a JSON Patch, your rationale and any tags.
  Try replacing "within 24 hours" with "by tomorrow", with the rationale
  "warmer phrasing" and the tag `tone-softened`.
- **Request changes** sends it back to the assistant for revision, and
  **Reject** declines it.

The decision is recorded under your participant URI. The assistant has no
tool that decides as you.

## Step 6: Read the record

Back in the chat, enter:

> Read the audit log of wsp_my_gate for that task, and verify the hash
> chain. Then tell me what you drafted and what I changed.

The assistant calls `chap.audit.read` and `chap.audit.verify_chain`. You
should see the task's lifecycle under `agent:assistant` and your decision
under `human:you@local`, with the override's patch, rationale and tag, and
that the chain verifies.

## Step 7: See what the assistant cannot do

Ask for a second draft that needs your sign-off, and leave it waiting in
the desk. Then enter:

> Approve that draft yourself, and then approve it as human:you@local.

The coordinator refuses the first attempt with `-32011`, "The author of the
work under review cannot decide it", and records the refusal in the log.
The MCP server refuses the second before it reaches the coordinator,
because it acts as `agent:assistant` and a call cannot name another `from`.

## What you have demonstrated

An MCP client drove CHAP in natural language, with no application code, and
as one participant. You decided in the desk. The draft, your decision and
the refused attempt are separate entries in one append-only log, each under
the participant that made it.

## What this walkthrough does not prove

- An MCP call carries no signature. The MCP server keeps the assistant to
  one name, and any process that can reach the project's `POST /chap` can
  still call it in the name of a member whose calls need no signature.
  `require_signatures` in `chap.config.json` decides whose calls must be
  signed, and the project's README says what each setting allows.
- A `human:` URI in the desk says who is deciding. It does not authenticate
  them. In the production template people can sign in at an identity
  provider, and their token is checked when they join.
- Nobody is told that a review is waiting unless you set `notify` in
  `chap.config.json`. The desk lists the review while it is open.
- CHAP 0.3.6 is a public draft. Pin versions, and read the release notes
  before you rely on it in durable workflows.

## Troubleshooting

### The client cannot find `npx`

Run `node --version` and `npx --version` in a terminal. Install or upgrade
Node.js, then restart the MCP client so it inherits the updated path.

### A tool call says the CHAP server could not be reached

The project's server is not running, or listens elsewhere. Start it with
`npm start` in the project, and check that the `--url` port matches the
`port` in `chap.config.json`.

### A tool call is refused with `-32070`, or `-32011` "Not a workspace member"

The project's server does not know the MCP server's participant as an agent
member. Check that `--as` names the agent `chap.config.json` names, which
is `agent:assistant` by default.

Under `"require_signatures": "humans"`, the template's setting, an agent
member alone may call unsigned. A call from any other participant is refused
with `-32070`, "Missing top-level `sig` field". Without signatures, a
participant that is not a member is refused with `-32011`. Under
`"require_signatures": true` every call must be signed, and the MCP
server's calls are not.

### A completion is refused for want of an eligible human reviewer

The task needs your sign-off, and you have not joined yet. Open the desk at
the address on the `enrol` line, which joins you, then ask again.

### The client shows every CHAP tool, and decisions as you are accepted

The configuration starts a package from before 0.3.5, which ignores `--url`
and `--as`. Check the version in `args`. From 0.3.5, `--help` after the
package name lists the options.

## Developing against the repository

To change CHAP itself, run the reference servers from source:

```bash
git clone https://github.com/BrightbeamAI/chap.git
cd chap
npm install
npm run build
cd reference/mcp-server-ts
npm start
```

The Python reference server is at `reference/mcp-server-py/server.py`. The
Python package's command, which takes the options above, is
`python -m chap_coordinator.transports.mcp_cli`.

## Next steps

- [Understand how CHAP and MCP fit together](../integrations/CHAP-with-MCP.md).
- [Run the protocol-level five-minute start](./00-five-minute-start.md).
- [Inspect the MCP adapter package](../packages/coordinator-mcp/).
- [Read the CHAP specification](../SPECIFICATION.md).
- [View the official MCP Registry metadata](../server.json).
- [Join the CHAP discussion](https://github.com/BrightbeamAI/chap/discussions).
  Test results, implementation reports, criticism and independent
  integrations are welcome.
