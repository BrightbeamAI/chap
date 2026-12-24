# MCP gate

One process runs the CHAP coordinator, the review desk and an MCP server over
streamable HTTP. Claude Desktop, Cursor or Claude Code connects to it, and
every call the assistant makes that changes state is recorded in the audit
log. A task the assistant completes with `review_required` opens a review that
waits for you in the desk.

The assistant cannot approve its work through MCP, because its connection acts
only as the assistant, and the coordinator refuses a decision from whoever did
the work. A decision in your name counts only with the signature the desk
makes in your browser. No API key is needed, since the assistant you already
use is the agent.

## Run it

```bash
npm install
npm start                       # the desk, POST /chap and /mcp on port 8792
```

Open the desk at the address on the `enrol` line `npm start` prints, which is
<http://localhost:8792/> with the enrolment code after `#enrol=`. Your first
join needs the code, and the desk asks for it where the address lacks it, so a
program that cannot read the server's console or `data/` cannot join under
your name before you do. An assistant connected through `/mcp` has no tool to
join with at all.

Then connect your MCP client to `http://127.0.0.1:8792/mcp`:

- For Claude Code, run
  `claude mcp add --transport http chap http://127.0.0.1:8792/mcp`.
- For Cursor, add
  `{ "mcpServers": { "chap": { "url": "http://127.0.0.1:8792/mcp" } } }` to
  `.cursor/mcp.json`.
- For Claude Desktop, add
  `{ "mcpServers": { "chap": { "command": "npx", "args": ["-y", "mcp-remote", "http://127.0.0.1:8792/mcp"] } } }`
  to `claude_desktop_config.json`. Its custom connectors are reached from
  Anthropic's servers, so a server on your machine needs this local bridge.

The port is 8792, clear of 8787, where Cursor's desktop app takes the sign-in
callback for an MCP server that uses OAuth. `PORT`, or `"port"` in
`chap.config.json`, moves it.

Paste `AGENT_INSTRUCTIONS.md` into the assistant's project instructions, or
`CLAUDE.md` for Claude Code, so it knows its participant URI and the
workspace, and asks for review on the work that needs it. The tests need no
client and no model:

```bash
npm test
```

## What you will see

Ask the assistant to draft something that needs your sign-off. It calls
`chap.task.create` with `review_required: true`, does the work, and calls
`chap.task.complete` with the draft as the output. The task moves to
`review_requested` and appears in the desk. Approve it as written, edit it and
approve your version, request changes, or reject it. The assistant can read
the decision with `chap.audit.read` and carry on from it. If it tries
`chap.decide.approve` on its task, the coordinator refuses with `-32011` and
records the attempt.

The MCP connection makes every call as `__AGENT_URI__`, and a call that names
another `from` is refused. It offers the tools the assistant's work needs,
`AGENT_MCP_TOOLS` in `@brightbeamai/chap-server`, and leaves out the ones that
choose who reviews that work, such as `chap.review.request`, which can name
its author as the reviewer.

## Attach your agent and data

Any MCP client works, and so does anything that can POST JSON-RPC envelopes to
`POST /chap`. `@brightbeamai/chap-server/client` is the client the desk uses,
and runs under Node too:

```js
import { makeClient } from "@brightbeamai/chap-server/client";
const agent = makeClient({ url: "http://127.0.0.1:8792/chap", workspace: "__WORKSPACE__", from: "__AGENT_URI__" });
const { task_id } = await agent.call("task.create", { kind: "draft", assignee: "__AGENT_URI__", input: { ticket: "T-1" }, review_required: true });
await agent.call("task.complete", { task_id, output: { body: "..." } });
```

The decided output is at `GET /api/tasks/<task_id>` once the task has left
`review_requested`. The participants are in `chap.config.json`. Add a second
person there, and once they have joined, reviews are addressed to both of you.

## The desk, insights and analytics

The desk has three views. Review shows each artefact by its shape, with
Approve, Request changes, Reject, and Edit, which approves your version and
records it as an override with your rationale. The first time a review is
opened for you in a round, the desk records that you have taken it up
(`review.acknowledge`), and the review shows who has. Activity reads the log
with what each call did. Insights counts how often you accepted the agent's
work as written, edited it, sent it back and rejected it, gives the time to a
first decision, and lists your notes and rationales, each linked to its task.
`j` and `k` move through the queue, `a` approves once you confirm, `r` takes
you to the note to request changes, `x` rejects, and `?` lists the keys.

`npm run analytics` goes further with `chap-analytics`, the package that reads
a CHAP log into documented tables. It reads the store under `data/` and writes
the package's interactive report, the evaluation cases and a refinement page
with the corrections ranked to `analytics/`, which the desk links from
Insights. It needs Python 3.10 or later and
`pip install "chap-analytics>=0.2.6"`. `npm run analytics -- --watch 300`
keeps the pages current.

## What each profile changes in this project

The server creates the workspace with the profiles `chap.config.json` lists,
and adds `security-signed/1.0` because signatures are required. A method a
profile owns is refused with `-32601` when the workspace does not advertise
the profile, except for the reads `audit.verify_chain` and
`audit.verify_receipt`.

`core/1.0` gives the workspace, its participants, the tasks and the log, with
`audit.read` to read it back. It has no decision call, so on Core alone a
draft that asked for review waits, and `decide.approve` is refused with
`-32601`.

With `review/1.0` the draft waits in the desk for a person who can decide it.
The assistant's approval of its draft is refused with `-32011` and recorded.
The coordinator applies an override's patch, and the patched result is the
task's output.

You can add others. With `modes/1.0` a trial task requires review whatever the
assistant passes, and with `control/1.0` a paused assistant is assigned
nothing (`-32063`). With `audit-scitt/1.0` the chain stays on whatever
`"chain"` says, and the workspace can hand its entries to a transparency
service. A workspace keeps the profiles it was created with, so after you edit
the list, move `data/` aside and start on a new store.

## diff-profiles

```bash
npm run diff-profiles -- --against core/1.0
```

This runs one set of calls under the configured profiles and under `core/1.0`
alone, and prints each call with its outcome under both:

```
The agent approves its work                                   refused -32011          refused -32601   <- differs
```

`--profiles` sets the first list, `--against` the second, and `--json` prints
the rows as a document for `docs/profile-explorer.md` in the CHAP repository.
The decisions here are scripted, as in `tests/`, because nobody is at the desk
when these run. In the project you make them all.

## Upgrading

`npx create-chap-app@latest upgrade` in this directory brings the project up
to the latest release. The CHAP packages move forward, and a file or a script
the template ships is replaced only where it is still as a release wrote it.
Every file kept because it differs is named, `--diff` shows how, and
`--dry-run` changes nothing.

A project made before 0.3.5 keeps `"require_signatures": false` in
`chap.config.json`, and with it any process that reaches the server can decide
as you. Set it to `"humans"`, move `data/` aside and start on a new store, or
run the upgrade with `--adopt-settings`, which does both. A workspace keeps
the signature policy it was made with, and one made unsigned runs with every
call signed once signatures are on, which refuses the calls `/mcp` makes. The
server says so at start.

## What the deployment supplies

`"notify": {"console": true}` in `chap.config.json` prints a line when a
review waits for you, with a link to it in the desk, and a webhook takes a
notice signed with HMAC-SHA256, as chap-server's README shows. Taking the
notice on to the people named on a review is the deployment's job
(SPECIFICATION 15.1).

The MCP endpoint, the desk, `POST /chap` and the read API under `/api/` have
no login. A `human:` URI in the desk names who is deciding, and the key behind
it is what makes a decision theirs. Under `"require_signatures": "humans"`,
the setting here, the desk makes a key in your browser, joins you with it and
signs each decision, and a call in your name without that signature is refused
(`-32070`). So an assistant that can send HTTP requests itself, such as Claude
Code with a shell, cannot decide as you through `POST /chap`. Whoever joins
first under your URI holds it, with a key or with none, and the desk then says
so and signs nothing.

The assistant's calls need no signature, so `/mcp` works as it is, and the
server joins the assistant at its first call. With `require_signatures` at
`true` every call has to be signed, so the ones `/mcp` makes are refused. At
`false` none has to be, and any process that reaches the server can decide as
you.

No script can read the key out of the browser. A program running as you on
this machine can still have the browser sign with it, or copy it from the
browser's files. With `"desk_signing": "webauthn"`, or `"auto"` where the
browser has one, the desk signs with a passkey, which asks for your
fingerprint, face or PIN for each decision, so such a program cannot sign
without you (chap-server's README says how). If you keep the browser key and
that matters, run an assistant with a shell as another user, in a container or
in a sandbox.

The server listens on the loopback address, refuses a request from another
origin or under a host name it was not given, and takes JSON only on
`POST /chap`, so a page open elsewhere cannot call it as the reviewer. No
other page may frame the desk, so none can lay it under a decoy and take your
click. The desk runs only its scripts, and the analytics pages run in a
sandbox with a separate origin, so a page dropped in `analytics/` cannot reach
the desk. A deployment puts TLS and a login in front, and names the host the
proxy passes in `allowed_hosts` in `chap.config.json` or in
`CHAP_ALLOWED_HOSTS`.

The project runs one coordinator process over one SQLite file. Whoever
operates the process can rewrite the chain head, which stays in that file. A
head published somewhere the operator cannot change shows that an entry
existed independently of the coordinator (SECURITY.md).
