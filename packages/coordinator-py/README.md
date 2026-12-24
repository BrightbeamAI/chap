# chap-coordinator (Python)

An agent drafts a reply, and a person has to approve it before it goes out.
`chap-coordinator` is the service between them. It checks each call against
the rules of the workspace they share, and keeps a log of what was done and
who decided.

It is the Python reference implementation of
[CHAP](https://github.com/BrightbeamAI/chap), the Collaborative Human-Agent
Protocol, with Core and every profile. Use it as a library, or run it as a
server with a desk, the page where people decide.

## Install

```bash
pip install chap-coordinator
```

The base install needs only the standard library. To sign calls and check
signatures (`security-signed/1.0`):

```bash
pip install "chap-coordinator[crypto]"
```

To drive a coordinator from any MCP client:

```bash
pip install "chap-coordinator[mcp]"
```

To expose one as an A2A agent:

```bash
pip install "chap-coordinator[a2a]"
```

## Companion modules

The package also holds these modules:

| Module | What it is |
|---|---|
| `chap_coordinator.server` | The desk server, and the same routes as an ASGI app for FastAPI or Starlette. |
| `chap_coordinator.client` | The HTTP client that other processes use to reach the desk server. |
| `chap_coordinator.transports.mcp_server` | A coordinator as an MCP server, with every CHAP method as a tool named `chap.<method>`. It targets MCP 2026-07-28 and also serves 2025-11-25 clients. |
| `chap_coordinator.transports.a2a_server` | A coordinator as an A2A agent, whose Agent Card lists the methods an agent needs, or those a `skill_filter` names, each as an `AgentSkill`. It targets A2A 1.0 and also serves 0.3 clients. |
| `chap_coordinator.transports.wrap` | Helpers that record work already done outside CHAP. `wrap_mcp_tool_call` and `wrap_a2a_message_exchange` write its audit entries, with the hashes of its input and output, and `content_hash` computes such a hash. |

The repository has a reference server for each transport,
[`reference/mcp-server-py/`](https://github.com/BrightbeamAI/chap/tree/main/reference/mcp-server-py)
on stdio and
[`reference/a2a-server-py/`](https://github.com/BrightbeamAI/chap/tree/main/reference/a2a-server-py)
over HTTP.

## Quick start

This gives an agent a task in a new workspace:

```python
from chap_coordinator import Coordinator, CoordinatorOptions

coord = Coordinator(CoordinatorOptions(default_profiles=[
    "core/1.0", "review/1.0", "whisper/1.0",
]))

coord.dispatch({"jsonrpc": "2.0", "id": "1",
    "method": "workspace.create",
    "params": {"workspace": "wsp_demo"}})

coord.dispatch({"jsonrpc": "2.0", "id": "2",
    "method": "participant.join",
    "params": {"workspace": "wsp_demo",
               "from": "human:me@local",
               "type": "human", "role": "reviewer"}})

coord.dispatch({"jsonrpc": "2.0", "id": "3",
    "method": "participant.join",
    "params": {"workspace": "wsp_demo",
               "from": "agent:bot",
               "type": "agent", "role": "drafter"}})

resp = coord.dispatch({"jsonrpc": "2.0", "id": "4",
    "method": "task.create",
    "params": {"workspace": "wsp_demo",
               "from": "human:me@local",
               "kind": "draft_response",
               "input": {"ticket_id": "INC-1"},
               "assignee": "agent:bot"}})

print(resp["result"])  # {"task_id": "tsk_...", "state": "created"}
```

## The server, the client and the command

A coordinator runs in one process, which owns its store, and the people and
agents it serves reach it from others. `chap_coordinator.server` is that
process. It serves the desk, takes CHAP calls as JSON-RPC at `POST /chap`,
and answers reads under `/api/`. A `chap.config.json` describes it:

```json
{
  "workspace": "wsp_support",
  "profiles": ["core/1.0", "review/1.0"],
  "store": "./data/chap.db",
  "port": 8792,
  "humans": [{ "uri": "human:ana@example.org", "display_name": "Ana", "role": "reviewer" }],
  "agent": { "uri": "agent:drafter", "display_name": "The drafter" },
  "require_signatures": "humans",
  "chain": true
}
```

```bash
pip install "chap-coordinator[crypto]"
chap-coordinator serve --config chap.config.json
```

The desk is then at http://localhost:8792/. The server prints the address
with `localhost`, since the desk may sign with WebAuthn, which needs a
domain name. By default it listens on the loopback address, on IPv4 and IPv6
alike.

A person's first join ties their name to the key it carries, for good. Where
signatures are required, that join therefore needs the enrolment code the
server prints when it starts:

```
  enrol    7KQ2M-X9D4T: the code human:ana@example.org joins with the first time, or open http://localhost:8792/#enrol=7KQ2M-X9D4T
```

Open that address, or give the desk the code when it asks. Without the code,
an agent that started first could join under a person's name, with a key it
holds, and approve the work it submits. Later joins need no code and neither
does the agent's, and the server refuses a join under any name the config
does not give.

`CHAP_ENROLMENT_CODE` sets the code, of 8 letters or digits at least, and
`"enrolment": false` in the config turns it off, for a deployment that
authenticates joins another way. A `ChapDesk` mounted in your app prints the
code when it is made, and a script that joins a person passes it as
`Participant(desk, workspace, uri, signer=signer, enrolment=code)`. The code
does not stop a program that runs under the person's user account, such as a
coding agent with a shell, so run the agent under another account.

The other settings are these:

- `store` is read against the config file's directory, wherever the server
  starts. A leading `~` is the home directory, and `":memory:"` keeps
  everything in the process.
- `require_signatures` is `true`, `"humans"` or `false`. Under `true`
  everyone signs every call after their join. Under `"humans"` people and
  services sign and an agent may call unsigned, so the server joins the
  `agent` when it starts. Under `false` nobody signs, and whoever reaches
  the server can decide as a person. A workspace keeps the policy it was
  created with, which the server prints when it starts and `/api/config`
  gives as `signature_policy`, `"all"`, `"humans"` or `null`. Signing needs
  the `crypto` extra.
- `desk_signing` says how the desk signs for a person. `"browser-key"`, the
  default, is a key the desk makes and keeps in the browser. `"webauthn"` is
  a passkey, which asks the person to verify each signature and needs the
  desk opened at a name, which on this machine is `localhost`. `"auto"` is a
  passkey where the browser has one that verifies its user, and the browser
  key otherwise.
- `chain` links each entry on the log to the one before it by its hash.
- `notify` tells people that a review or a question waits for them.
  `{"console": true}` prints a line where the server runs.
  `{"webhook": {"url": "https://...", "secret": "..."}}` POSTs a JSON notice
  to the URL, with `X-Chap-Signature: sha256=<hex>`, the HMAC-SHA256 of the
  body under the secret, for the receiver to check. The notice links to the
  task in the desk and grants nothing, since whoever follows the link
  decides only as the desk lets them. If a webhook fails the server logs it,
  and no call waits on it. Anyone who can read the config file can read the
  secret.

The webhook receives a notice like this one:

```json
{
  "event": "review.requested",
  "workspace": "wsp_support",
  "task_id": "tsk_01M6S3RGTEHGM0RX307P50NXT6",
  "kind": "draft_reply",
  "from": "agent:drafter",
  "to": ["human:ana@example.org"],
  "summary": "agent:drafter asks human:ana@example.org to review draft_reply tsk_01M6S3RGTEHGM0RX307P50NXT6",
  "link": "http://localhost:8792/#task=tsk_01M6S3RGTEHGM0RX307P50NXT6",
  "seq": 7,
  "at": "2026-11-06T19:00:56.270Z"
}
```

A question arrives as `"event": "whisper.asked"`, with its `whisper_id`.
`seq` is the entry's place on the log.

`PORT`, `CHAP_HOST`, `CHAP_DB_PATH`, `CHAP_REQUIRE_SIGNATURES`,
`CHAP_DESK_SIGNING` and `CHAP_CHAIN` override the file, and
`CHAP_ALLOWED_HOSTS` adds to its `allowed_hosts`.

The server answers only under its host names, so a proxy's name goes in
`allowed_hosts`. It refuses a browser request from another origin, takes
only JSON at `POST /chap`, and lets no other page frame the desk. The pages
chap-analytics writes to `analytics/` beside the config are served under
`/analytics/`, in a sandbox that keeps them out of the desk's origin. There
is no login, so put one in front of a server that other machines can reach.

Every other process reaches the server with `chap_coordinator.client`:

```python
from chap_coordinator.client import HttpCoordinator, Participant

desk = HttpCoordinator("http://localhost:8792/chap")
agent = Participant(desk, "wsp_support", "agent:drafter")
task = agent.call("task.create", kind="draft_reply", assignee=agent.uri,
                  input={"ticket": "T-1"}, review_required=True)
agent.call("task.complete", task_id=task["task_id"], output={"body": "Hello"})
decided = agent.wait_for_decision(task["task_id"], timeout=3600)
print(decided["state"], decided["output"])
```

A refused call raises `ChapError` with the coordinator's code, and one that
gets no JSON-RPC answer at all raises `ChapEndpointError`. A person joins
when they first open the desk. Until somebody has, no one could decide a
review, so the coordinator refuses a completion that needs one with
`-32011`. `agent.reviewer_present()` says whether anyone has joined, and the
agents that `create-chap-app` generates check it before they submit.

Under `"humans"` this agent calls unsigned. Where every call is signed, the
agent signs with a key and joins once, which registers the key:

```python
from chap_coordinator.client import Signer

agent = Participant(desk, "wsp_support", "agent:drafter",
                    Signer.load_or_create("agent:drafter", "keys"))
agent.join("agent", "drafter")
```

With a `Signer`, the participant signs every call after the join.
`load_or_create` keeps the key in `keys/`, readable by its owner alone, and
names it by its RFC 7638 thumbprint. `HttpCoordinator.dispatch(envelope)`
answers as `Coordinator.dispatch` does. A `Participant` stands in for a
coordinator too and signs what it sends, so a framework bridge, such as
`chap-langgraph`, runs against the server unchanged.

The `chap-coordinator` command, which `python -m chap_coordinator` also
runs, has three subcommands, each with `--help`:

| Command | What it runs |
|---|---|
| `serve` | The desk server, from a `chap.config.json`. It takes `--config`, `--host` and `--port`. |
| `mcp` | An MCP server on stdio that acts as one agent, `agent:assistant` unless `--as` names another. With `--url http://localhost:8792/chap` it forwards every call to a running desk server, so the assistant's work waits for the person at that desk. It needs the `mcp` extra. |
| `a2a` | An A2A server that acts as one agent. It needs the `a2a` extra. |

## Running it for real

### The store

Without a store, a coordinator loses its workspaces when the process exits.
`CoordinatorOptions(store=SqliteStore(path))`, with `SqliteStore` from
`chap_coordinator.storage.sqlite`, keeps them in a SQLite file. The
coordinator reads the file when it starts, and writes each call that adds to
a workspace's log before the call returns.

From 0.3.6, a coordinator whose store cannot be read when it starts raises
`StoreLoadError`, from `chap_coordinator.storage.store`, and what the store
holds is untouched. A single workspace that cannot be read is left out, with
a warning on the `chap_coordinator` logger, and the rest load.

### When a write fails

`store_errors` decides what happens to a call whose write fails, on a full
disk for example.

Under `"raise"`, the default, the call is answered with `-32603` and
`data: {"reason": "store"}`, and the workspace goes back to what the store
holds. The call took no effect, as the desk server's message says, so its
caller can make it again, and the agents that `create-chap-app` generates do
so on their next pass. While the store cannot be read, calls on the
workspace are refused the same way.

Under `"log"` the coordinator answers the call as if it had been written,
and the next write carries its change. Releases up to 0.3.4 worked this way,
and a caller could be told of a decision the store never kept.

Each failure goes to `on_store_error(err, {"id": ..., "version": ...})`, or
where that is unset to the same logger, which writes the desk server's log.

### Several processes on one store

A server and a queue worker can share one SQLite file, and neither can
contradict the other's decisions. Before a call on a workspace, a
coordinator asks the store whether another process has written there since,
and reloads the workspace if one has. When another process gets its write in
first, the workspace is reloaded and the call answered with `-32603` and
`data: {"reason": "store"}`, and the caller may send it again. The desk
server makes the same check before each read of its API, so its pages show
what other processes wrote. A store you write that has only `save` makes no
such check, and still needs one process ([SPECIFICATION.md
§10.3](https://github.com/BrightbeamAI/chap/blob/main/SPECIFICATION.md#103-writers)).

### FastAPI

Mount the desk in your app after your other routes, and run one worker:

```python
from contextlib import asynccontextmanager

from fastapi import FastAPI

from chap_coordinator.server import ChapDesk, load_config, make_coordinator

config = load_config("chap.config.json")
coord = make_coordinator(config)
desk = ChapDesk(config, coord)


@asynccontextmanager
async def lifespan(app):
    yield
    coord.options.store.close()


app = FastAPI(lifespan=lifespan)


@app.get("/healthz")
def healthz():
    with desk.lock:
        return {"tasks": len(coord.get_workspace(config["workspace"]).tasks)}


app.mount("/", desk)
```

```bash
uvicorn app:app --workers 1
```

With several workers, each would print an enrolment code that the others
refuse, and a route that reads the coordinator's memory, as `/healthz` does,
would miss what another worker wrote. An app that needs several runs
`chap-coordinator serve` beside them, and each worker calls it through
`HttpCoordinator`.

You can mount the desk at any path. `app.mount("/review", desk)` serves it
at `/review/`, with `POST /review/chap` and the read API beside it.

### A job queue

Queue workers (Celery, RQ, arq) are separate processes, so each reaches the
server over HTTP. One job opens the review and ends, and a later one reads
the decision, so no worker waits on a person:

```python
from chap_coordinator.client import HttpCoordinator, Participant

desk = HttpCoordinator("http://localhost:8792/chap")
agent = Participant(desk, "wsp_support", "agent:drafter")


def write_draft(ticket):  # the agent's model call
    return {"to": ticket["customer"], "body": "Thank you for writing to us."}


def send(reply):  # what happens to an approved reply
    print("sending", reply)


def draft_reply(ticket):  # enqueued for each new ticket
    task = agent.call("task.create", kind="draft_reply", assignee=agent.uri, input=ticket,
                      review_required=True, idempotency_key=f"ticket-{ticket['id']}")
    if task["state"] in ("created", "in_progress"):
        agent.call("task.complete", task_id=task["task_id"], output=write_draft(ticket))
    return task["task_id"]


def send_when_decided(task_id):  # run on a schedule; None while the review is open
    view = agent.task(task_id)
    if view["state"] == "review_requested":
        return None
    if view["state"] == "completed":
        send(view["output"])
    return view["state"]
```

Where every call is signed, give every worker the same key file and have the
agent join once with it. The idempotency key lets a retried job find the
task it opened before, and a job that finds its draft already submitted
leaves it alone. A job that runs before any person has opened the desk fails
at `task.complete` with `-32011`, and the queue runs it again. When a
reviewer asks for a revision, the task goes back to `in_progress`, and
running `draft_reply` again submits a new draft.

### Backups and chain heads

With WAL, the SQLite store's default, a plain copy of the file can miss
recent writes while the server runs. Use SQLite's online backup,
`sqlite3 data/chap.db ".backup backup.db"` or `sqlite3.Connection.backup`.

The chain head stays in that file, where whoever runs the server can rewrite
it. To show later that an entry existed, keep the head where they cannot
change it. Publish the `chain_head` that `audit.verify_chain` returns, or
hand the entries to a transparency service with `audit.submit_to_scitt` and
keep its receipts.

## What is implemented

A workspace advertises the profiles it uses, `core/1.0` and `review/1.0`
unless you name others, and the coordinator refuses a call that belongs to
any other.

| Profile | Methods and behaviour |
|---|---|
| `core/1.0` | `workspace.create`, `workspace.describe`, `workspace.set_profiles`, `workspace.invite`, `participant.join`, `participant.leave`, `participant.rotate_key`, `participant.revoke_key`, `task.create`, `task.update`, `task.complete`, `audit.read` |
| `review/1.0` | `review.request`, `review.acknowledge`, `decide.approve`, `decide.reject`, `decide.override`, `abstain.declare`, `escalate.raise` |
| `whisper/1.0` | `whisper.ask`, `whisper.answer`. Call `coord.check_whisper_lapses(workspace_id, now)` to apply the default to questions past their deadline. |
| `deliberation/1.0` | `deliberate.open`, `deliberate.comment`, `deliberate.vote`, `deliberate.close` |
| `handoff/1.0` | `handoff.propose`, `handoff.accept`, `handoff.decline`. A handoff carries one or more tasks to a participant or a `group:` URI. |
| `control/1.0` | `control.pause`, `control.resume`, `control.cancel`, `control.snapshot`, `control.rollback`, `control.supersede`, `control.set_mode_ceiling`. Pause and resume take a `scope` of `task`, `participant` or `workspace`. |
| `routing/1.0` | `task.route`, `review.depth`, `escalate.auto` |
| `modes/1.0` | `task.create` checks a task's mode against the ceiling, which `control.set_mode_ceiling` from `control/1.0` moves. `trial` mode forces `review_required`. |
| `security-signed/1.0` | The top-level `sig` field of each call is verified at dispatch. |
| `audit-scitt/1.0` | `audit.submit_to_scitt`, `audit.verify_receipt`, `audit.verify_chain`. Each entry is linked to the one before it by `prev_hash`. |
| `identity-oidc/1.0` | `participant.join` checks a token with `options.verify_oidc_token` and pins its `cnf.jwk`. `enforce_step_up=True` adds step-up authentication. |
| `identity-vc/1.0` | `participant.join` checks a presentation with `options.verify_vc` and pins the holder's key. |

### The review gate

When a task carries `review_required`, `task.complete` opens a review of the
output it submits, and only a reviewer's `decide.*` takes the task to
`completed`. A `task.update` to `completed` is refused with `-32602`, in a
message that names `task.complete` as the way.

The review records its `authors`, the task's assignee and the member that
completed the work. Only a person who is neither can decide it, and the
coordinator refuses anyone else with `-32011`. It addresses the review to
every such person in the workspace, and refuses the completion with `-32011`
where there is none.

## Architecture

The coordinator has one entry point, and leaves the transport, the storage
and the interface to you:

```python
response = coord.dispatch(envelope)
```

`envelope` is a JSON-RPC 2.0 request and `response` the JSON-RPC 2.0
response, so any HTTP, WebSocket or in-process transport can carry them.
`dispatch` holds a lock and handles calls from several threads one at a
time. Listeners set with `on_audit` hear of an entry once it is written, and
[Running it for real](#running-it-for-real) covers the store.

`chap_coordinator.server` binds HTTP with the desk included.
[`reference/python/server.py`](https://github.com/BrightbeamAI/chap/tree/main/reference/python)
is a minimal HTTP server on the standard library.

## Determinism for tests

For demos that replay and tests that compare whole files, set
`deterministic_ids=True` and `deterministic_clock=True` on
`CoordinatorOptions`:

```python
coord = Coordinator(CoordinatorOptions(
    deterministic_ids=True,
    deterministic_clock=True,
))
```

## Identity binding (identity-oidc/1.0, identity-vc/1.0)

These profiles tie the name a participant joins under to an authority
outside CHAP, such as your identity provider. The coordinator does not
verify OIDC tokens or verifiable credentials itself, so you supply the
functions that do:

```python
def verify_oidc(token: str) -> dict | None:
    # Validate the token against your IdP; return claims dict or None
    # Include "cnf": {"jwk": {...}} to bind a signing key
    ...

def verify_vc(presentation: dict) -> dict | None:
    # Verify the VP; return subject claims dict or None
    # Include "cnf_jwk": {...} to bind a holder key
    ...

coord = Coordinator(CoordinatorOptions(
    verify_oidc_token=verify_oidc,
    verify_vc=verify_vc,
    enforce_step_up=True,  # require fresh auth_time for privileged methods
))
```

When a `participant.join` carries `oidc_token` or `vc_presentation`, the
coordinator calls the matching function and adds the key it binds to the
participant's key history. A token with no `cnf.jwk` binds the key in the
join's `jwks` whose RFC 7638 thumbprint is the token's `nonce`. Where a
function is configured and the workspace advertises its profile, a `human`
joins with a credential the function accepts or is refused (`-32403`,
`-32410`). The log holds only the SHA-256 digest of the credential.

## Signed envelopes (security-signed/1.0)

To require signatures in every workspace:

```python
coord = Coordinator(CoordinatorOptions(require_signatures=True))
```

A workspace also requires signatures when it advertises
`security-signed/1.0`, which it cannot then drop. Its `signature_policy`, a
`workspace.create` param that falls back to the `signature_policy` option,
is `"all"` by default, and everyone signs every call after their join. Under
`"humans"` people and services sign, and an agent may call unsigned.

A participant registers one or more JWKs when it joins, in
`jwks: {keys: [...]}`. To sign a call, it signs the JCS canonicalisation of
the envelope without the top-level `sig` field, and attaches the result as
`sig: "ed25519:<kid>:<base64>"`. The coordinator looks up the verifying key
by `(from, kid, ts)`, so a call on the log can still be checked after its
key has been rotated.

A browser's authenticator can hold the key, as a P-256 JWK with a `webauthn`
member that names its `rp_id` and `origins`. It signs with a WebAuthn
assertion whose challenge is the SHA-256 of the same bytes, tagged
`webauthn:<kid>:<authenticatorData>.<clientDataJSON>.<signature>`
([profiles/security-signed.md](https://github.com/BrightbeamAI/chap/blob/main/profiles/security-signed.md)
§3). The `cryptography` package, from the `crypto` extra, verifies both
kinds. Without it, a signed call is refused with `-32070` and a message that
names the extra.

A signed call takes effect once. Sent again, with its `sig` re-encoded or
not, it is refused with `-32075` and `data.accepted_at_seq`, and a copy of a
call whose refusal is on the log is answered with that refusal. Neither is
evaluated again.

A participant changes keys with `participant.rotate_key`, signed with the
old key, and the coordinator marks `valid_until` on that key and
`valid_from` on the new one. With `participant.revoke_key` an admin revokes
any member's key, and a member can revoke one it holds. Later calls signed
with a revoked key are refused.

## Routing policies (routing/1.0)

Each routing method has a default policy. To replace one, pass
`routing_policy`, `review_depth_policy` or `escalation_policy`:

```python
def route(task, candidates):
    # Return {"selected": "...", "rationale": {...}}
    return {"selected": candidates[0], "rationale": {
        "policy_id": "round-robin",
        "summary": "first eligible",
    }}

coord = Coordinator(CoordinatorOptions(routing_policy=route))
```

Each call to `task.route`, `review.depth` or `escalate.auto` writes a
`route_decision` artefact with the inputs, the policy's id and its
rationale, and `task.route` also sets the task's `assignee` to the URI the
policy selected. Only a member of the workspace may make the call. The
default policy takes the first candidate that is a member and is not paused.
If your `routing_policy` selects someone who is not a member the call is
refused with `-32510`, and if it selects a paused member, with `-32063`.

## Audit and SCITT submission (audit-scitt/1.0)

Where the profile is active, `audit.verify_chain` replays the chain and
checks every `prev_hash`. In its answer `status` is `verified`, with
`ok: true`, only when every entry was checked. It is `not_evaluated`, with
`ok: false`, when part of the log lies outside the chain, which happens when
the profile is added to a workspace that already has entries. A broken chain
comes back as an error. Read `status`, or read `ok` and fail closed.

`audit.submit_to_scitt` builds a statement in SCITT's shape for each audit
entry in the requested range, and passes it to your submitter to sign and
send:

```python
def submitter(statement):
    # Submit to your SCITT transparency service; return the receipt
    ...

coord = Coordinator(CoordinatorOptions(scitt_submitter=submitter))
```

With no submitter configured, the call returns the statements for its caller
to submit.

## Testing

In a clone of the repository, from `packages/coordinator-py`:

```bash
pip install -e ".[dev]"
pytest
```

The suite covers the library, the desk server, the client, the command, both
transports and the wrap helpers.

## Specification

The coordinator takes its field names, error codes and response shapes from
the [CHAP
specification](https://github.com/BrightbeamAI/chap/blob/main/SPECIFICATION.md)
and its
[`profiles/`](https://github.com/BrightbeamAI/chap/tree/main/profiles). The
[changelog](https://github.com/BrightbeamAI/chap/blob/main/CHANGELOG.md)
describes each release.

## Licence

The package is under the Apache 2.0 licence, and its
[LICENSE](https://github.com/BrightbeamAI/chap/blob/main/packages/coordinator-py/LICENSE)
file holds the text.
