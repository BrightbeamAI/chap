# Outbound approval

The agent drafts outbound messages from a CSV of briefs. Each draft is held
until the named approver decides in the desk, and only an approved message, as
decided, reaches `outbox/`. The approver can pause the agent, and while it is
paused the coordinator assigns it nothing.

## Run it

```bash
python -m pip install -r requirements.txt
python desk.py                   # owns the store, serves the desk and POST /chap
python agent.py messages.csv     # in a second terminal: drafts, then waits for you
python pause.py                  # hold the agent; python resume.py lets it go on
```

Then decide in the desk. Open the address on the `enrol` line `desk.py`
prints, which is http://localhost:8789/ with the enrolment code after
`#enrol=`. Your first join needs the code, and the desk asks for it where the
address lacks it, so a process that cannot read `desk.py`'s console cannot
join under your name before you do.

`desk.py` creates the workspace in trial mode and keeps the SQLite store under
`data/` beside `chap.config.json`, wherever you start it from. Opening the
desk joins you to the workspace with a key it makes in your browser. `desk.py`
joins the agent, whose calls need no signature (see
[Signatures and the chain](#signatures-and-the-chain)).

`agent.py` opens a task for each of the three sample messages and drafts each
without asking for review. Each draft waits in the desk anyway, because the
workspace is in trial mode under `modes/1.0`. The agent keeps watching the
file for new rows, or with `--once` exits when every row in it is decided. An
approved message lands in `outbox/<id>.json` with the task id and who decided,
and a rejected one is written nowhere. When you request changes, the agent
drafts again with your note and submits the new draft.

A message's id is `m-` and twelve hex characters hashed from its `to`,
`subject` and `brief`, and it is also the task's idempotency key. A restarted
agent therefore finds the tasks it opened before and opens no duplicates, and
a row whose text changed is a new message. Until an approver has joined the
workspace, the agent holds each draft and says so once.

While the agent is paused, its console shows the first `task.create` refused
with `-32063`. The agent then waits on `workspace.describe`, and carries on
when `resume.py` has run. `pause.py` and `resume.py` act as the operator's
console, `service:operator@local`, which is a separate member. Your key is in
the desk's browser, so a call from the command line cannot carry your
signature, and the log records the pause as the console's.

The tests need no model and no network, and `requirements-dev.txt` adds
pytest:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest tests -q
```

One test runs the desk's client in Node, as the browser runs it, and is
skipped where Node 22 or later is not installed.

## Attach your agent and data

To use your messages, point `agent.py` at your export with
`python agent.py export.csv`. The file needs the columns `to`, `subject` and
`brief`, and other columns are ignored. If yours are named differently,
`read_messages` in `agent.py` is the one place to change.

To draft with a model, set `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or
`OLLAMA_URL`, and `CHAP_MODEL_PROVIDER` to choose when more than one is set.
With none of them set, a scripted drafter writes the body from the brief and
the console says so. `providers.py` makes one HTTP call per draft and installs
no vendor SDK. To draft with your code, replace `draft` in `agent.py`, which
returns the JSON object the approver sees.

Anything that can POST JSON can take the agent's place. Send JSON-RPC
envelopes to `http://127.0.0.1:8789/chap` with `task.create`, then
`task.complete`, and poll `GET /api/tasks/<id>` until the state changes.
`desk.py` joins the agent `chap.config.json` names. Where every call is
signed, the agent joins itself once with `participant.join`, which registers
its key, and signs each call as `security-signed/1.0` describes.
`chap_coordinator.client` does this for Python, as `connect` in `agent.py`
shows.

A `Participant` answers `dispatch(envelope)` the way a `Coordinator` does, and
reads a task with `task(task_id)`, so a framework bridge written against an
in-process coordinator runs over HTTP unchanged. With `chap-langgraph` the
review opens in the desk, and the bridge waits for your decision:

```python
from chap_coordinator.client import HttpCoordinator, Participant
from chap_langgraph import ChapBridge, ReviewRejected, hil_review

agent = Participant(HttpCoordinator("http://127.0.0.1:8789/chap"), "__WORKSPACE__", "__AGENT_URI__")
bridge = ChapBridge(agent, workspace="__WORKSPACE__", agent="__AGENT_URI__", reviewer="__HUMAN_URI__")
state = hil_review(bridge, {"to": "kim.lau@example.com", "body": "Invoice 77 is paid."}, kind="outbound_message")
decision = bridge.wait_for_decision(state["chap_task_id"])
try:
    print("decided:", bridge.apply_decision(state["chap_task_id"], decision, state["chap_artefact"]))
except ReviewRejected as rejected:
    print("not approved:", rejected.rationale)
```

The bridge joins only the agent, so `hil_review` waits until you have opened
the desk and joined, and then opens the review. `wait_for_decision` reads the
task every two seconds until you decide, and `apply_decision` returns the
message as you approved or edited it, or raises `ReviewRejected`. In a graph,
call `hil_review` in the node that makes the draft and wait in the next one,
as the chap-langgraph README shows.

The other bridges take the same `Participant` as their coordinator, and each
opens a review and waits for the desk in the same way, with `request_results`
in `chap-pydantic-ai`, `request_response` in `chap-llama-index`,
`request_reply` in `chap-ag2` and `request_confirmation` in `chap-google-adk`.
Each has a `wait_for_decision`. A bridge can also record in your name a
decision made in another interface, and refuses to where people sign, as here,
since that decision would carry no signature of yours.

## Signatures and the chain

`"require_signatures": "humans"` in `chap.config.json` means a person's calls
are signed. When you first open the desk, it makes a key in your browser,
registers it as it joins you to the workspace, and signs each decision with
it. The coordinator refuses a call in your name that your key did not sign, so
another program on this machine cannot decide as you through `POST /chap`. The
agent is a member that is not a person, and the coordinator takes its calls
unsigned.

The key stays in this browser's storage for the desk's address, where a
program running under your account can still reach it. With
`"desk_signing": "auto"` in `chap.config.json`, or `CHAP_DESK_SIGNING`, the
desk signs with a passkey where the browser has one. A passkey asks you to
verify each signature, so such a program cannot sign for you. `"webauthn"`
asks for a passkey always. A passkey needs the desk opened at a name,
`localhost`, as `desk.py` prints it.

The operator's console is a service, which signs wherever signatures are
required, with a key `pause.py` makes in `keys/`. Whoever can read `keys/` can
sign as the console, an agent running as your user among them, and lift the
agent's pause that way. Where that matters, run the agent as a user that
cannot read the console's key.

With `require_signatures` at `true` every caller signs, and `agent.py` makes
its key in `keys/` too. `.gitignore` keeps `keys/` out of git. At `false`
nobody signs, so any program on this machine can decide in your name.
`CHAP_REQUIRE_SIGNATURES` (`humans`, `1` or `0`) overrides the file. While
signatures are required the server adds `security-signed/1.0` to the profiles,
and says so when it starts. A workspace keeps the signature settings it was
created with, and the server says so when it starts with others asked of it.
To change them, move `data/` aside, and the server starts a new store.

`"chain": true` links each entry on the log to the one before it by its hash.
The desk checks the links, as any member can with `audit.verify_chain`, so an
entry changed or taken out afterwards shows, unless whoever did it rewrote the
links after it too
([What the deployment supplies](#what-the-deployment-supplies) says how to
rule that out).

## The desk, insights and analytics

The desk has three views. Review shows each draft as a letter, with Approve,
Request changes, Reject, and Edit, which approves your version and records it
as an override with your rationale. Activity reads the log with what each call
did. Insights counts how often you accepted the agent's work as written,
edited it, sent it back and rejected it, gives the time to a first decision,
and lists your notes and rationales, each linked to its task. `j` and `k` move
through the queue, `a` approves once you confirm, `r` takes you to the note to
request changes, `x` rejects, and `?` lists the keys.

`python analytics.py` goes further with `chap-analytics`, which reads a CHAP
log into documented tables. It reads the store under `data/` and writes three
pages to `analytics/`, which the desk links from Insights. They are an
interactive report, the evaluation cases (each corrected draft with the
agent's version and yours, and each one you approved) and a refinement page
with the corrections ranked. Run `pip install "chap-analytics>=0.2.6"` first,
and add `--watch 300` to keep the pages current. When a correction recurs, add
it as a rule to the agent's prompt in `agent.py`.

## What each profile changes in this project

`desk.py` creates the workspace with the profiles `chap.config.json` lists. A
method a profile owns is refused with `-32601` when the workspace does not
advertise the profile, except for the reads `audit.verify_chain` and
`audit.verify_receipt`.

- `core/1.0` gives the workspace, its participants, the tasks and the log,
  with `audit.read` to read it back. It has no decision call, so on Core alone
  a task the agent completes is completed with nobody asked.
- With `review/1.0` a draft waits in the desk. The agent's approval of its
  draft is refused with `-32011` and recorded. The coordinator applies an
  override's patch, and the patched result is what reaches `outbox/`.
- With `modes/1.0` the workspace is in trial mode, so every task the agent
  opens requires review whatever it passes. The mode ceiling is `trial` as
  well, so a task that asks for `production` is refused with `-32040`. The
  ceiling is enforced on every workspace, and the profile adds the trial rule.
- With `control/1.0`, `pause.py` pauses the agent. Its next `task.create` is
  refused with `-32063` and recorded, and `resume.py` lets it go on.

You can add others. With `audit-scitt/1.0` the chain stays on whatever
`"chain"` says, and the workspace can hand its entries to a transparency
service. A workspace keeps the profiles it was created with, so after you edit
the list, move `data/` aside and start on a new store.

## diff-profiles

```bash
python diff-profiles.py --against core/1.0,review/1.0
```

This runs one set of calls under the configured profiles and under `core/1.0`
with `review/1.0`, and prints each call with its outcome under both:

```
A task is assigned to the paused agent                        refused -32063          accepted, created   <- differs
```

`--profiles` sets the first list, `--against` the second, and `--json` prints
the rows as a document for `docs/profile-explorer.md` in the CHAP repository.
The decisions here are scripted, as in `tests/`, because nobody is at the desk
when these run. In the project you make them all.

## What the deployment supplies

The desk lists the open reviews addressed to the approver chosen in it. To be
told when one waits, set `notify` in `chap.config.json`. `{"console": true}`
prints a line in the terminal where `desk.py` runs, and
`{"webhook": {"url": "https://...", "secret": "..."}}` POSTs a JSON notice to
the URL, signed with the secret in `X-Chap-Signature: sha256=<hex>`, the
HMAC-SHA256 of the body. Each notice is a summary and a link to the task in
the desk, and grants nothing. A webhook that fails is logged, and no call
waits on it. The secret sits in `chap.config.json`, so keep that file private.
Delivering a review further, by mail or chat, is the deployment's job
(SPECIFICATION 15.1), from the webhook.

The project runs one coordinator process over one SQLite file. If a second
process opens the same file, the two take turns, and a call that meets a newer
write is answered with `-32603`, for its caller to send again (SPECIFICATION
10.3). Whoever operates the process can rewrite the chain head, which stays in
that file. A receipt from a transparency service, or a head published
somewhere the operator cannot change, shows that an entry existed
independently of the coordinator (SECURITY.md).

There is no login on the desk, `POST /chap` or the read API under `/api/`. A
`human:` URI in the desk is a label that says who is deciding, and the key the
desk signs with is what ties a decision to its holder. The server listens on
the loopback address, refuses a request from another origin or under a host
name it was not given, and takes JSON only on `POST /chap`. It also tells the
browser that no other page may frame the desk, so a page open elsewhere cannot
decide as the approver. The deployment puts TLS and a login in front, and
names the host the proxy passes in `allowed_hosts` in `chap.config.json` or in
`CHAP_ALLOWED_HOSTS`.
