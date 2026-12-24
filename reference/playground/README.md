# CHAP playground

Maya and Sam work through a customer-support queue with an agent that drafts
every reply. The playground runs this illustrative scene on your machine, with
the unmodified `@brightbeamai/chap-coordinator` library from
`packages/coordinator/`. Every message is a CHAP envelope, in the wire format
a production deployment would use. Overrides are RFC 6902 JSON Patches, and
each routing decision is a `route_decision` artefact that the coordinator
keeps in the workspace.

---

## What it shows

- Maya works on the front line and reviews every draft. Sam is senior, and
  sees the tickets the routing policy escalates.
- Each decision on the page is a JSON-RPC envelope sent to `POST /rpc`. Click
  **Open protocol view** to watch the audit log grow as calls arrive.
- When a reviewer edits a draft, the browser computes the change as a JSON
  Patch. The coordinator stores it as an override artefact with the
  `rationale`, the `tags` and the full diff.
- Every task carries `routing_hints`, such as its criticality and risk tier.
  The bot's drafts carry hints too (confidence, model_id, latency_ms). A
  policy reads both, and decides how deep the review goes and whether to
  escalate.
- Maya and Sam can each have a tab open. The playground server sends every new
  log entry to both as a Server-Sent Event, so each sees what the other does.
- Each of them gets a chart of the tags on their overrides, which shows where
  the drafts go wrong.

---

## Requirements

You need Node 22 or later. A model is optional. With nothing configured a
scripted agent drafts every ticket, so the playground runs on a fresh machine.
To draft with a model, set one of these before `npm start`:

| Variable | Provider | Model |
|---|---|---|
| `ANTHROPIC_API_KEY` | Anthropic Messages API | `ANTHROPIC_MODEL`, default `claude-haiku-5-5` |
| `OPENAI_API_KEY` | OpenAI Responses API | `OPENAI_MODEL`, default `gpt-5.5` |
| `OLLAMA_URL` | A local Ollama server | `OLLAMA_MODEL`, default `gemma3:4b` |

`CHAP_MODEL_PROVIDER` (`anthropic`, `openai`, `ollama` or `scripted`) picks
one when more than one is set. No vendor SDK is installed, since each provider
is one HTTP call in `src/providers.ts`.

If the model cannot be reached, the playground still serves the page and the
JSON-RPC wire, and no drafts arrive. Bring the provider up and click
**Reset**. To use the scripted agent, unset the variable, restart the
playground and then click **Reset**.

---

## Install and run

From the repository root, install the workspaces, build the packages and start
the playground:

```bash
npm install
npm run build
cd reference/playground
npm start
```

It serves <http://localhost:7777>. Choose a role there, or open a tab for each
person:

- <http://localhost:7777/#maya> for Maya
- <http://localhost:7777/#sam> for Sam

The bot drafts all six tickets in the background, and each draft appears in
Maya's queue when it is ready. A ticket goes to Sam as well when its
criticality is `critical`, or when it is `high` and the bot's confidence is
below 0.6.

---

## What to try

1. Click **Take the guided tour →** on the role picker, or **↻ Guided tour**
   in the status bar. In 90 seconds it takes one ticket through its full cycle
   and then sends a critical one that goes to Sam. It sends real envelopes to
   `/rpc`, which you can watch in the browser's developer tools.
2. Edit a draft in Maya's tab, and watch the diff update under the text. Add
   tags and a rationale, then click **Override & send**.
3. In Sam's tab, click an escalated ticket. Its lineage lists the bot, anyone
   who overrode the draft, and Sam.
4. Click **Open protocol view** in the status bar, or the strip at the bottom.
   It lists each call recorded since the page opened, with its sequence
   number, its method and a one-line summary where there is one. Calls to
   `task.route` and `review.depth` have an amber border, and decisions and
   escalations an ember one. Click an entry to expand its JSON.
5. Override a second draft, and the chart of your tags appears.
6. Click **Reset** at the top right to wipe the state and draft every ticket
   again.

---

## What is real and what is simplified

The coordinator library, the envelopes on `/rpc`, the hash chain on the log,
the JSON Patch on each override and the live updates are real, and so is the
model where you configure one. Restart the playground and its audit log is
still there. A production deployment replaces these simplifications:

| In the playground | In production |
|---|---|
| No authentication | `identity-oidc/1.0` |
| A routing policy written into `src/policies.ts` | Your policy, through the same `routing/1.0` hooks |
| State in a local JSON file | A database |
| No signatures on the calls | `security-signed/1.0` |
| One workspace of four members, the fourth a service that creates the tasks | The workspaces and members the work needs |

---

## Files

```
reference/playground/
├── README.md                    ← you are here
├── package.json
├── tsconfig.json
├── data/state.json              ← created on first run; survives restarts
├── src/
│   ├── server.ts                ← HTTP + JSON-RPC + SSE
│   ├── ollama-agent.ts          ← bot participant; drafts through a provider
│   ├── providers.ts             ← Anthropic, OpenAI, Ollama or scripted
│   ├── policies.ts              ← routing, review-depth and escalation policy
│   ├── state-store.ts           ← persistent JSON backend
│   ├── tickets.ts               ← six hand-crafted tickets
│   └── public/
│       ├── index.html
│       ├── playground.js        ← the page
│       ├── calls.js             ← the calls the page sends
│       └── playground.css
└── tests/
    ├── smoke.test.ts            ← tickets from end to end, with a scripted drafter
    └── server.test.ts           ← the server, what the page reads and a reset
```

---

## Running the tests

The smoke tests script the drafter, so they need no model. They take tickets
through the coordinator and the routing policy from end to end:

```bash
npm test
```

They cover routing at low, high and critical criticality, override capture,
the order of the audit log and the integrity of the ticket catalogue.

---

## Configuration

| Variable | Effect |
|---|---|
| `PORT` | The HTTP port, `7777` by default |
| `CHAP_HOST` | The interface to bind, `127.0.0.1` by default |
| `CHAP_DATA_DIR` | Where the log is kept between runs, `data/` by default |
| `CHAP_ALLOWED_HOSTS` | Further `host:port` names to answer under, separated by commas, for a proxy in front |
| `CHAP_NO_LLM` | `1` selects the scripted agent |

The model variables are under [Requirements](#requirements).

The playground has no authentication, so only expose it on a trusted network.
It warns when bound to a non-loopback host. The Docker image binds `0.0.0.0`,
and `docker-compose.yml` publishes the container's port on the host's
`127.0.0.1`.

It answers under `127.0.0.1`, `localhost` and `[::1]` on its port and under
`CHAP_HOST`. A request under any other name is refused with 421, one from a
page on another origin with 403, and a POST that is not `application/json`
with 415.

---

## Talking to the wire directly

`/rpc` takes CHAP calls from any client, `curl` included:

```bash
# Describe the workspace
curl -s -X POST http://localhost:7777/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":"1","method":"workspace.describe",
       "params":{"workspace":"wsp_techcorp_support"}}' | jq .

# Read the audit log
curl -s -X POST http://localhost:7777/rpc \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":"2","method":"audit.read",
       "params":{"workspace":"wsp_techcorp_support","range":{"from_seq":0,"to_seq":50}}}' | jq .
```
