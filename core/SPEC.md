# CHAP Core specification

With CHAP Core a participant joins a workspace, creates and completes tasks,
and reads the log that a Coordinator keeps. This is the minimum specification
for a CHAP-compatible participant or Coordinator, written for implementers.
Its profile id is `core/1.0`, and it defines:

- 7 required methods
- a JSON-RPC 2.0 wire format with the fields that CHAP adds
- an audit log, held in memory or in a database

Core requires no cryptography, no identity provider and no external service,
and cryptographic audit is a separate, optional profile.

A Core-only implementation should fit in 300 to 500 lines of code in a
typical language, which is about the size of the reference implementation in
[`../reference/core/`](../reference/core/).

For everything else, such as message signing, OIDC binding, structured review
and multi-party deliberation, see the profile documents in
[`../profiles/`](../profiles/).

---

## 1. Conformance language

The keywords MUST, MUST NOT, SHOULD, SHOULD NOT and MAY in this document are
to be interpreted as in [RFC 2119](https://datatracker.ietf.org/doc/html/rfc2119)
and [RFC 8174](https://datatracker.ietf.org/doc/html/rfc8174).

A Core-conformant implementation MUST implement every section marked with
(MUST). Sections marked (SHOULD) describe strong recommendations whose absence
may impair interoperability. Sections marked (MAY) are optional.

---

## 2. The wire (MUST)

### 2.1 Envelope

Every CHAP message is a single JSON object that is also a valid
[JSON-RPC 2.0](https://www.jsonrpc.org/specification) message:

```json
{
  "jsonrpc": "2.0",
  "id": "01HZ9YWQ7K3X8M2V4N6P8R0T2A",
  "method": "task.create",
  "params": {
    "workspace": "wsp_demo",
    "from":      "human:alice@example.org",
    "to":        "agent:triage-bot",
    "ts":        "2026-05-17T09:14:22.184Z",
    "kind":      "draft_response",
    "input":     { "ticket_id": "INC-48219" }
  }
}
```

JSON-RPC's `id` field is also CHAP's message id. The `method` field is one of
the 7 Core methods listed in §4. All CHAP-specific fields go inside `params`.

A response has this shape:

```json
{
  "jsonrpc": "2.0",
  "id": "01HZ9YWQ7K3X8M2V4N6P8R0T2A",
  "result": {
    "task_id": "tsk_01HZ9YX7K3X8M2V4N6P8R0T3B",
    "state":   "created"
  }
}
```

An error has the standard JSON-RPC shape:

```json
{
  "jsonrpc": "2.0",
  "id": "01HZ9YWQ7K3X8M2V4N6P8R0T2A",
  "error": {
    "code":    -32602,
    "message": "Missing field: kind"
  }
}
```

A notification expects no response. As in JSON-RPC, it is a request without
the `id`.

### 2.2 Required CHAP fields inside `params`

Every CHAP method's `params` MUST include:

| Field        | Type                       | Description                                        |
|--------------|----------------------------|----------------------------------------------------|
| `workspace`  | string                     | The id of the workspace the message belongs to.    |
| `from`       | string                     | The sender's Participant URI.                      |
| `to`         | string or array of strings | The intended recipient(s).                         |
| `ts`         | string                     | The sender's timestamp in RFC 3339 with milliseconds. |

§4 documents the fields that each method adds.

### 2.3 Identifiers

- A message `id` is any string that is unique to the sender within a
  reasonable de-duplication window. ULIDs (Crockford base32, 26 characters)
  are RECOMMENDED but not required.
- A workspace id is `wsp_` and a task id is `tsk_`, each followed by URL-safe
  alphanumeric characters.
- A Participant URI is one of `human:`, `agent:`, `service:`, `group:` or
  `workspace:`, followed by a local identifier and an optional `@authority`
  (DNS-style) and `#version` suffix. Examples:

```
human:alice@example.org
agent:triage-bot#v3.2
service:coordinator@example.org
group:on-call@example.org
workspace:wsp_demo
```

### 2.4 Transport (MUST)

A Core implementation MUST accept CHAP envelopes over HTTP POST to a fixed
path (`/chap` is recommended). The request body is a single envelope, and the
response body is the corresponding response envelope.

Implementations MAY additionally support WebSocket, HTTP+SSE, NATS, Kafka or
any other transport. The wire format is identical across transports.

TLS is REQUIRED for production deployments, and plain HTTP is permitted for
local development only.

### 2.5 Authentication (SHOULD)

A Core implementation SHOULD authenticate requests via one of:

- a bearer token (`Authorization: Bearer <opaque>`), the simplest option,
  which suits trusted-network deployments
- mTLS, for an implementation inside a service mesh

With either option, each deployment decides which Participant URI a credential
stands for. Cryptographic signatures on each message are a separate profile
(`security-signed`).

A Core implementation MAY accept unauthenticated requests on loopback for
local development.

---

## 3. State model (MUST)

A Coordinator (or a peer participant acting as Coordinator for itself)
maintains the following state per workspace:

```
Workspace
├─ id, created, state
├─ members[]            (Participant URIs + roles)
├─ tasks[]
│  └─ Task { id, state, kind, assignee, input, output?, history }
├─ messages[]           (free-form chat / notifications)
└─ audit_log[]          (accepted envelopes and recorded refusals, in arrival order)
```

The state may live in memory for testing, or in any durable store, such as
SQLite or Postgres, for production.

### 3.1 Task states

A task is a finite-state machine over these states:

```
              ┌────────────┐                  ┌────────────┐
─task.create──> │ created  │──task.update────>│ in_progress│──┐
              └────────────┘                  └────────────┘  │
                                                              │
                                                  task.complete (terminal)
                                                              │
                                                              ▼
                                                       ┌────────────┐
                                                       │ completed  │
                                                       └────────────┘
              ┌────────────┐                  ┌────────────┐
              │ created    │──task.update────>│ declined   │
              └────────────┘                  └────────────┘
```

Core's states are `created`, `in_progress`, `completed` and `declined`. No
Core method moves a task out of `completed`, though `review.request`
(`review/1.0`) and `control.supersede` (`control/1.0`) can.

A task can reach `review_requested` on every workspace, because
`task.complete` opens a review on a task that requires one (§4.6).
`task.update` does not open a review, and refuses `review_requested` as a
target with `-32602`. Where `review/1.0` is not advertised the decision
methods are refused with `-32601`, and `task.update` back to `in_progress` is
the way out of the review.

The states `abstained`, `escalated`, `paused`, `cancelled` and `superseded`
exist only when the relevant profile is in use. The full transition table is
[`../SPECIFICATION.md`](../SPECIFICATION.md#81-lifecycle) §8.1.

### 3.2 Audit log

Every accepted state-changing envelope MUST be appended to the workspace's
audit log in arrival order, with the Coordinator's arrival timestamp.
Read-only methods, which among the Core seven are `workspace.describe` and
`audit.read`, MUST NOT be appended, because a log that grew when read would
change what the read reports. Each entry for an accepted call has at minimum:

```json
{
  "seq":      142,
  "envelope": { "...": "the full received envelope" },
  "arrived":  "2026-05-17T09:14:22.300Z"
}
```

A `task.create` was sent before its task had an id, so its envelope cannot say
which task it made. The Coordinator MAY name the task in the entry, as
`"made": { "task_id": "tsk_..." }`, and the reference coordinators do so from
0.3.7. [`../SPECIFICATION.md`](../SPECIFICATION.md) §10.1 says what the entries
of other methods name.

A refused call that is a governed attempt MUST be appended too, as a refusal
entry. [`../SPECIFICATION.md`](../SPECIFICATION.md) §10.1 says which refusals
are recorded. The entry holds the call under `request`, with an `outcome`
giving the refusal code. It has no `envelope`, so a reader that replays
`envelope` never treats it as a call that took effect:

```json
{
  "seq":      143,
  "request":  { "...": "the full received envelope" },
  "outcome":  { "status": "refused", "code": -32011 },
  "arrived":  "2026-05-17T09:14:23.100Z"
}
```

A signed request that is a copy of a recorded refusal, in what its sender
signed, MUST be answered with that refusal, and is not evaluated or recorded
again, so a retry is sent as a new request with a new `id`.
[`../SPECIFICATION.md`](../SPECIFICATION.md) §10.1 gives this rule in full, and
the order in which a Coordinator checks a call.

The Coordinator MUST be able to return ranges of the log via `audit.read`
(§4.7). Core does not require entries to be chained cryptographically. The
`audit-scitt` profile adds that.

---

## 4. The 7 Core methods (MUST)

Every Core-conformant implementation MUST implement all seven.

### 4.1 `workspace.describe`

This request returns the workspace descriptor, which gives the workspace's
current state.

```json
{
  "jsonrpc": "2.0",
  "id": "01HZ…2",
  "method": "workspace.describe",
  "params": {
    "workspace": "wsp_demo",
    "from": "human:alice@example.org",
    "to":   "service:coordinator@example.org",
    "ts":   "2026-05-17T09:00:00Z"
  }
}
```

Response:

```json
{
  "jsonrpc": "2.0",
  "id": "01HZ…2",
  "result": {
    "id":      "wsp_demo",
    "created": "2026-05-01T09:00:00Z",
    "state":   "active",
    "members": [
      { "uri": "human:alice@example.org",   "role": "reviewer", "joined": "2026-05-01T09:00:00Z" },
      { "uri": "agent:triage-bot",          "role": "drafter",  "joined": "2026-05-17T09:00:00Z" }
    ],
    "profiles": ["core/1.0"],
    "audit_count": 142
  }
}
```

The `profiles` field lists every profile this workspace supports, which is
`["core/1.0"]` in a Core-only deployment.

### 4.2 `participant.join`

A new participant announces itself with this request, and the response
confirms the join.

```json
{
  "method": "participant.join",
  "params": {
    "workspace":   "wsp_demo",
    "from":        "agent:triage-bot",
    "to":          "service:coordinator@example.org",
    "ts":          "2026-05-17T09:00:00Z",
    "type":        "agent",
    "display_name": "Triage Bot v3.2",
    "role":        "drafter",
    "capabilities": { "kinds": ["draft_response"] }
  }
}
```

Response:

```json
{
  "result": { "joined": true, "as": "agent:triage-bot" }
}
```

`workspace`, `from` and `type` are required, and a join missing one is refused
with `-32602`. `type` is `human`, `agent`, `service`, `group` or `workspace`,
and `from` starts with that type as its scheme (`agent:` for an agent). Any
other join is refused with `-32602`.

A join naming an existing member changes none of the member's type, role,
scopes or keys. One that brings only keys the member does not hold is refused
with `-32011`, because a member's keys change through
`participant.rotate_key` (SPECIFICATION.md §6.3.2).

Only the workspace's first member, or a participant an admin's invitation
names as admin, may name the `admin` role at a join. Anyone else naming it is
refused with `-32011`, "The admin role is granted by an admin". Only a
`human` or a `service` holds the role, and a join naming it with another
`type` is refused with `-32602` (SPECIFICATION.md §6.3).

A workspace whose `join_policy` is `"invite"` admits only its first member and
the participants an admin invited with `workspace.invite`. Anyone else is
refused with `-32011` (SPECIFICATION.md §6.3.3).

### 4.3 `participant.leave`

A participant signals, with a notification or a request, that it is leaving
the workspace. The Coordinator removes it from the members list, and its tasks
in flight stay assigned to it. `task.route` (`routing/1.0`) and
`handoff.accept` (`handoff/1.0`) reassign a task, and `control.supersede`
(`control/1.0`) replaces it with a new task.

```json
{
  "method": "participant.leave",
  "params": {
    "workspace": "wsp_demo",
    "from":      "agent:triage-bot",
    "to":        "service:coordinator@example.org",
    "ts":        "2026-05-17T17:00:00Z",
    "reason":    "shutdown_for_upgrade"
  }
}
```

### 4.4 `task.create`

This request creates a task, assigns it to a participant and returns the new
task's id and state.

```json
{
  "method": "task.create",
  "params": {
    "workspace": "wsp_demo",
    "from":      "human:alice@example.org",
    "to":        "agent:triage-bot",
    "ts":        "2026-05-17T09:14:22.184Z",
    "kind":      "draft_response",
    "assignee":  "agent:triage-bot",
    "input":     { "ticket_id": "INC-48219", "customer_message": "…" },
    "deadline":  "2026-05-17T09:30:00Z"
  }
}
```

Response:

```json
{
  "result": {
    "task_id": "tsk_01HZ9YX7K3X8M2V4N6P8R0T3B",
    "state":   "created"
  }
}
```

The Coordinator MUST validate that the assignee is a current workspace member.

### 4.5 `task.update`

This notification or request changes a task's state, and may carry a
`progress_note`. Every `task.update` MUST carry `state`, and without it the
call is refused with `-32602`. A progress report repeats
`state: "in_progress"`, and each accepted `task.update` is appended to the
audit log.

From `created` a task may move to `in_progress` or `declined`. From
`in_progress` it may move to `in_progress`, `completed` or `declined`, with
`completed` refused on a task that requires review. `review_requested` is
refused as a target (§3.1). The full set of moves is in the `task.update` rows
of [`../SPECIFICATION.md`](../SPECIFICATION.md#81-lifecycle) §8.1.

```json
{
  "method": "task.update",
  "params": {
    "workspace":     "wsp_demo",
    "from":          "agent:triage-bot",
    "to":            "human:alice@example.org",
    "ts":            "2026-05-17T09:14:23.000Z",
    "task_id":       "tsk_01HZ9YX7K3X8M2V4N6P8R0T3B",
    "state":         "in_progress",
    "progress_note": "Starting; calling order-lookup tool."
  }
}
```

A `task.update` with `state: "declined"` ends the assignment. The task is not
terminal, because with `review/1.0` loaded it can go back to a reviewer, or on
to `escalate.raise`.

### 4.6 `task.complete`

A participant that has done a task marks it as completed and delivers its
output with this request.

```json
{
  "method": "task.complete",
  "params": {
    "workspace": "wsp_demo",
    "from":      "agent:triage-bot",
    "to":        "human:alice@example.org",
    "ts":        "2026-05-17T09:14:27.012Z",
    "task_id":   "tsk_01HZ9YX7K3X8M2V4N6P8R0T3B",
    "output": {
      "subject": "Re: order ORD-91204 delivery delay",
      "body":    "Hi, I checked the carrier tracking…"
    },
    "confidence": "0.91"
  }
}
```

Response:

```json
{ "result": { "state": "completed" } }
```

This terminal transition closes the task. Any further `task.update` or
`task.complete` for the same task_id MUST be rejected with `-32602`
(`Invalid params`).

A task requires review when it was created with `review_required: true`, or
runs in `trial` mode on a workspace that advertises `modes/1.0`. On such a
task `task.complete` holds `output` as the artefact under review, moves the
task to `review_requested` and answers
`{ "state": "review_requested", "review_id": "<task_id>" }`, whatever the
workspace advertises. The review is addressed to the human members who are not
authors of the work. Its authors are the assignee, the completer and any the
task carries from a task it replaced. Where no other human member remains, the
call is refused with `-32011`. Only a reviewer decision under `review/1.0` then takes the task
to `completed`. See [`../profiles/review.md`](../profiles/review.md) §3.1.

### 4.7 `audit.read`

This request returns the entries in a range of the workspace's audit log.

```json
{
  "method": "audit.read",
  "params": {
    "workspace": "wsp_demo",
    "from":      "human:alice@example.org",
    "to":        "service:coordinator@example.org",
    "ts":        "2026-05-17T17:30:00Z",
    "range":     { "from_seq": 0, "to_seq": 100 },
    "filter":    { "method": "task.complete" }
  }
}
```

Response:

```json
{
  "result": {
    "entries": [
      { "seq": 7,  "envelope": { "...": "..." }, "arrived": "2026-05-17T09:14:27.300Z" },
      { "seq": 15, "envelope": { "...": "..." }, "arrived": "2026-05-17T10:02:11.812Z" },
      { "seq": 16, "request": { "...": "..." },
        "outcome": { "status": "refused", "code": -32011 }, "arrived": "2026-05-17T10:02:12.040Z" }
    ],
    "next_seq": 100
  }
}
```

`range.from_seq` is inclusive and `range.to_seq` is exclusive. `next_seq` is
the `to_seq` the call used, or the length of the log when `to_seq` is omitted
or runs past the end, so a reader that pages forward from `next_seq` meets
every entry written after its read.

Core supports these filters:

| Filter key  | Behaviour                                    |
|-------------|----------------------------------------------|
| `method`    | Only entries whose call has this method.     |
| `from`      | Only entries whose call has this `from`.     |
| `task_id`   | Only entries whose call carries this `task_id` in `params`, and `whisper.answer` entries for a whisper raised on the task. The `task.create` that made the task, and calls that name it under another field, such as `escalate.raise`, are not returned. A filter on `method` returns every `task.create`, and `made` (§3.2) says which task each one made. |
| `outcome`   | `accepted` for only accepted calls, or `refused` for only recorded refusals. When it is omitted or null, both are returned. Any other value is refused with `-32602`. |

The other filters read an accepted call from its entry's `envelope` and a
refused one from its `request`.

Implementations MAY support additional filters, and clients MUST gracefully
handle responses that ignore unknown filters.

---

## 5. Error codes (MUST)

Core uses the standard JSON-RPC 2.0 error code ranges:

| Code     | Meaning                                                |
|----------|--------------------------------------------------------|
| `-32700` | Parse error (malformed JSON).                          |
| `-32600` | Invalid request (not a JSON-RPC 2.0 call, nested deeper than 64 levels, or larger than `max_envelope_bytes`). |
| `-32601` | Method not found (an unknown method, or one whose owning profile the workspace does not advertise). |
| `-32602` | Invalid params (missing or wrongly typed fields, an unknown workspace or task, a number that is not a safe integer, or a refused transition). |
| `-32603` | Internal error (Coordinator failure).                  |

CHAP-specific codes start at `-32000` and go down, and the profile documents
define them. Core methods return some of them. The code is `-32011` when
`from` is not a member, or when a review-required `task.complete` finds no
eligible human reviewer. It is `-32063` when the workspace or the assignee is
paused, and `-32040` when `task.create` asks for a mode above `mode_ceiling`.
Where a deployment enforces signatures or an identity binding, Core methods
can return that profile's codes too.

---

## 6. Liveness and timeouts (SHOULD)

A deployment SHOULD time out idle HTTP connections at 30 seconds. During a
long-running task a participant SHOULD send `task.update` with
`state: "in_progress"` at least every 60 seconds, and each one is recorded. A
Coordinator MAY remove a participant silent for a configured period, typically
10 minutes, and the participant rejoins with `participant.join`. The reference
Coordinators do not track activity.

---

## 7. Profile discovery (MUST)

A Coordinator that supports profiles beyond Core MUST advertise them in
`workspace.describe`'s `profiles` field:

```json
{
  "profiles": [
    "core/1.0",
    "review/1.0",
    "security-signed/1.0",
    "audit-scitt/1.0"
  ]
}
```

Each profile string is `<name>/<version>`, and clients use the list to decide
which methods are available.

A profile MAY define additional fields, methods, error codes and
state-machine transitions. Profiles MUST NOT redefine Core methods in
incompatible ways. Profiles MAY tighten what Core leaves optional.

---

## 8. What Core does not include

These features sit outside Core:

| Feature                              | Where to find it                                    |
|--------------------------------------|-----------------------------------------------------|
| Cryptographic message signing        | [`../profiles/security-signed.md`](../profiles/security-signed.md) |
| Hash-chained audit log and SCITT     | [`../profiles/audit-scitt.md`](../profiles/audit-scitt.md)        |
| OIDC identity binding                | [`../profiles/identity-oidc.md`](../profiles/identity-oidc.md)    |
| W3C VC identity binding              | [`../profiles/identity-vc.md`](../profiles/identity-vc.md)        |
| Review, approval and override        | [`../profiles/review.md`](../profiles/review.md)                   |
| Whisper (questions with a deadline)  | [`../profiles/whisper.md`](../profiles/whisper.md)                 |
| Multi-party deliberation             | [`../profiles/deliberation.md`](../profiles/deliberation.md)       |
| Shadow, trial and production modes   | [`../profiles/modes.md`](../profiles/modes.md)                     |
| Handoff between participants         | [`../profiles/handoff.md`](../profiles/handoff.md)                 |
| Pause, resume, snapshot and rollback | [`../profiles/control.md`](../profiles/control.md)                 |
| MCP tool-call citations              | [`../integrations/CHAP-with-MCP.md`](../integrations/CHAP-with-MCP.md) |
| A2A delegation across organisations  | [`../integrations/CHAP-with-A2A.md`](../integrations/CHAP-with-A2A.md) |

A workspace that needs none of these can operate at Core level indefinitely.
Many deployments never need more, such as an internal team's chatbot, one
operator's agents or a queue of structured tasks.

---

## 9. Implementing Core in a weekend

Each of these steps takes about an hour:

1. Set up an HTTP server that accepts POST to `/chap`, parses JSON-RPC 2.0
   and dispatches by `method`.
2. Implement `workspace.describe` and an in-memory workspace state with
   members.
3. Implement `participant.join` and `participant.leave`.
4. Implement `task.create`, `task.update` and `task.complete` with the state
   machine.
5. Implement the in-memory audit log, and `audit.read` with filter and range
   support.
6. Implement the five JSON-RPC error codes, and handle malformed requests
   gracefully.
7. Write a small client that walks through the end-to-end demo. It calls
   `workspace.describe`, `participant.join` for the agent, `task.create`,
   `task.update`, `task.complete` and `audit.read`, in that order.
8. Run the Core vectors of the harness in
   [`../conformance/harness/`](../conformance/harness/) against your server
   with `--core-only`.

The reference implementation in [`../reference/core/`](../reference/core/)
covers these steps in two short TypeScript files, a server and a client, and
passes the Core vectors.

---

## 10. Going further

Once Core works:

1. Add the `review` profile if people approve what your agents produce. It
   records a reviewer's edits as structured overrides.
2. Add `security-signed` if you need non-repudiation or an audit that crosses
   trust boundaries.
3. Add `audit-scitt` if you need cryptographic audit and are willing to run a
   SCITT transparency service.
4. Add `identity-oidc` or `identity-vc` if you need verified identity beyond
   bearer tokens.
5. Compose with MCP if your agents call tools.
6. Add other profiles as your workflows require.

Each profile is independent, so a workspace bears the cost only of the ones it
uses.
