# CHAP Core reference: weekend build

You can implement [CHAP Core](../../core/SPEC.md) in a weekend in any
language, and this TypeScript server is the worked example. It has all 7 Core
methods, the two calls that say who may join (`workspace.create` and
`workspace.invite`), an in-memory state model and the JSON-RPC 2.0 wire format.
There is no cryptography, there are no profiles and it needs no external
dependencies at runtime. It is written to be read first and used second, and it
passes every Core vector of the conformance harness.

| File              | What it is                                           |
|-------------------|------------------------------------------------------|
| `server.ts`       | The full Core server, in one file shaped like a tutorial to read from top to bottom |
| `client.ts`       | A demo client that walks every Core method           |
| `package.json`    | The scripts `start:demo` and `demo:client`           |
| `tsconfig.json`   | Strict TypeScript, ES2022 target, Node 22+ built-ins only |

[`../core-plus-review/`](../core-plus-review/) adds the review profile to
this, with override capture, JSON Patch application and a tool that analyses
overrides.

---

## Quickstart

```bash
npm install
npm run start:demo   # server on http://localhost:8080/chap
# in another terminal:
npm run demo:client
```

To run the Core vectors against it, call this from the repository root:

```bash
bash scripts/run-conformance.sh core
```

The server binds `127.0.0.1` by default, and `CHAP_HOST` and `PORT` bind it
elsewhere. Nothing authenticates its callers, so it warns at startup when the
host is not a loopback one. Only expose it on a trusted network.

It answers under `127.0.0.1`, `localhost` and `[::1]` on its port, and under
`CHAP_HOST`. If a proxy in front forwards another name, add that to
`CHAP_ALLOWED_HOSTS`, a comma-separated list of `host:port` names. A request
under any other name is refused with 421, one from a page on another origin
with 403, and a POST that is not `application/json` with 415 (SPECIFICATION.md
§14.3).

You should see output like this:

```
CHAP Core demo against http://localhost:8080/chap
============================================================

→ participant.join
  params: {"workspace":"wsp_demo","from":"human:alice@example.org",…
  ✓ result: {"joined":true,"as":"human:alice@example.org"}

→ participant.join
  ✓ result: {"joined":true,"as":"agent:triage-bot"}

→ workspace.describe
  ✓ result: {"id":"wsp_demo","created":"2026-05-17T…","state":"active",…

→ task.create
  ✓ result: {"task_id":"tsk_…","state":"created"}

→ task.update
  ✓ result: {"state":"in_progress"}

→ task.complete
  ✓ result: {"state":"completed"}

→ audit.read
  ✓ result: {"entries":[…],"next_seq":5}

→ participant.leave
  ✓ result: {"left":true}
```

---

## How this maps to the spec

| Spec section ([core/SPEC.md](../../core/SPEC.md)) | Code in `server.ts`              |
|---------------------------------------------------|----------------------------------|
| §2 Envelope                                       | `Envelope` interface and `dispatch()` |
| §3 State model                                    | `Workspace`, `Member` and `Task` types, and the `workspaces` map |
| §3.1 Task states                                  | `legal` table inside `task.update` |
| §3.2 Audit log                                    | `AuditEntry`, `recordAudit()` and `recordRefusal()` |
| §4.1 `workspace.describe`                         | Handler in `handlers`            |
| §4.2 `participant.join`                           | Handler in `handlers`, with `participantError()`. `workspace.create` and `workspace.invite` are beside it |
| §4.3 `participant.leave`                          | Handler in `handlers`            |
| §4.4 `task.create`                                | Handler in `handlers`            |
| §4.5 `task.update`                                | Handler in `handlers`, with the state-machine check |
| §4.6 `task.complete`                              | Handler in `handlers`            |
| §4.7 `audit.read`                                 | Handler in `handlers`, with the filters |
| §5 Error codes                                    | `E` constants and `err()` helper |
| §2.4 Transport                                    | `createServer()`, `POST /chap`   |

---

## What this reference does not do

The server stays small by leaving these out:

| Left out | Where to look, or what follows |
|---|---|
| Signatures | See [`profiles/security-signed`](../../profiles/security-signed.md). A signed copy of a call already on the log is treated as a new call |
| Identity binding | See [`profiles/identity-oidc`](../../profiles/identity-oidc.md) or [`identity-vc`](../../profiles/identity-vc.md) |
| Review and override workflow | See [`profiles/review`](../../profiles/review.md), the most valuable extension and the one to add next |
| SCITT audit | See [`profiles/audit-scitt`](../../profiles/audit-scitt.md) |
| Persistence | A restart loses all state, which lives in memory |
| Authentication | It takes the word of each call for who sent it, so keep it on a trusted network |
| Transport beyond HTTP and JSON | WebSocket, SSE and Kafka all map cleanly, so pick whichever your operational stack supports |

---

## The 8-hour build sequence

To implement CHAP Core in another language, follow the sequence in
[`core/SPEC.md §9`](../../core/SPEC.md#9-implementing-core-in-a-weekend), with
an hour for each step:

1. HTTP POST `/chap`, with JSON-RPC 2.0 parsing and dispatch.
2. `workspace.describe`, and workspace state in memory.
3. `participant.join` and `participant.leave`.
4. `task.create`, `task.update` and `task.complete`, with the state machine.
5. `audit.read` with filters.
6. The JSON-RPC error codes (-32700, -32600, -32601, -32602, -32603).
7. A demo client that runs from end to end.
8. The conformance vectors
   ([../../conformance/test-vectors.md](../../conformance/test-vectors.md)),
   which every Core implementation shares.

This reference covers all eight.

---

## Going to production

Change three things before you deploy this code:

1. Swap the in-memory store for a database such as SQLite or Postgres. The
   audit log is the most important table, and needs an index on
   `(workspace, seq)`.
2. Add authentication. Bearer tokens are the simplest option (Core's §2.5).
   For deployments that cross trust boundaries, add the
   [`security-signed`](../../profiles/security-signed.md) profile.
3. Pick your profiles. A workspace can stay at Core for as long as it needs
   only task delegation and an audit log. Add `review` once people approve
   agents' output.

[`../core-plus-review/`](../core-plus-review/) shows what adding one profile
looks like, and is the next step after Core.
