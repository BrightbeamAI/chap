# @brightbeamai/chap-coordinator (TypeScript)

An agent drafts a reply, and a person has to approve it before it goes out.
`@brightbeamai/chap-coordinator` is the service between them. It checks each
call against the rules of the workspace they share, and keeps a log of what
was done and who decided.

It is the TypeScript reference implementation of
[CHAP](https://github.com/BrightbeamAI/chap), the Collaborative Human-Agent
Protocol, with Core and every profile. The [Python
coordinator](https://github.com/BrightbeamAI/chap/tree/main/packages/coordinator-py)
implements the same methods over the same JSON-RPC 2.0 messages.

## Install

```bash
npm install @brightbeamai/chap-coordinator
```

The package needs Node 22 or later and has no required runtime dependencies.
It uses Node's built-in `crypto` for Ed25519 and SHA-256. `SqliteStore` uses
`better-sqlite3`, an optional dependency, where it is installed, and Node's
built-in `node:sqlite` (Node 22.13 and later) where it is not.

## Companion packages

Three packages build on this one:

| Package | What it is |
|---|---|
| [`@brightbeamai/chap-server`](https://github.com/BrightbeamAI/chap/tree/main/packages/chap-server) | A server with a desk, the page where people decide. |
| [`@brightbeamai/chap-coordinator-mcp`](https://github.com/BrightbeamAI/chap/tree/main/packages/coordinator-mcp) | An MCP server, with every CHAP method as a tool named `chap.<method>`. It targets MCP 2026-07-28 and also serves 2025-11-25 clients. [`reference/mcp-server-ts/`](https://github.com/BrightbeamAI/chap/tree/main/reference/mcp-server-ts) runs it on stdio. |
| [`@brightbeamai/chap-coordinator-a2a`](https://github.com/BrightbeamAI/chap/tree/main/packages/coordinator-a2a) | An A2A agent, whose Agent Card lists the methods an agent needs, or those a `skillFilter` names, each as an `AgentSkill`. It targets A2A 1.0 and also serves 0.3 clients. [`reference/a2a-server-ts/`](https://github.com/BrightbeamAI/chap/tree/main/reference/a2a-server-ts) runs it on Express. |

This package also exports `wrapMcpToolCall` and `wrapA2aMessageExchange`,
which record work already done outside CHAP, with the hashes of its input
and output, and `contentHash`, which computes such a hash.

## Quick start

This gives an agent a task in a new workspace:

```typescript
import { Coordinator } from "@brightbeamai/chap-coordinator";

const coord = new Coordinator({
  defaultProfiles: ["core/1.0", "review/1.0", "whisper/1.0"],
});

coord.dispatch({
  jsonrpc: "2.0", id: "1",
  method: "workspace.create",
  params: { workspace: "wsp_demo" },
});

coord.dispatch({
  jsonrpc: "2.0", id: "2",
  method: "participant.join",
  params: { workspace: "wsp_demo",
            from: "human:me@local", type: "human", role: "reviewer" },
});

coord.dispatch({
  jsonrpc: "2.0", id: "3",
  method: "participant.join",
  params: { workspace: "wsp_demo",
            from: "agent:bot", type: "agent", role: "drafter" },
});

const resp = coord.dispatch({
  jsonrpc: "2.0", id: "4",
  method: "task.create",
  params: {
    workspace: "wsp_demo",
    from: "human:me@local",
    kind: "draft_response",
    input: { ticket_id: "INC-1" },
    assignee: "agent:bot",
  },
});

console.log(resp.result);  // { task_id: "tsk_...", state: "created" }
```

## What is implemented

A workspace advertises the profiles it uses, `core/1.0` and `review/1.0`
unless you name others, and the coordinator refuses a call that belongs to
any other.

| Profile | Methods and behaviour |
|---|---|
| `core/1.0` | `workspace.create`, `workspace.describe`, `workspace.set_profiles`, `workspace.invite`, `participant.join`, `participant.leave`, `participant.rotate_key`, `participant.revoke_key`, `task.create`, `task.update`, `task.complete`, `audit.read` |
| `review/1.0` | `review.request`, `review.acknowledge`, `decide.approve`, `decide.reject`, `decide.override`, `abstain.declare`, `escalate.raise` |
| `whisper/1.0` | `whisper.ask`, `whisper.answer`. Call `coord.checkWhisperLapses(workspaceId, now?)` to apply the default to questions past their deadline. |
| `deliberation/1.0` | `deliberate.open`, `deliberate.comment`, `deliberate.vote`, `deliberate.close` |
| `handoff/1.0` | `handoff.propose`, `handoff.accept`, `handoff.decline`. A handoff carries one or more tasks to a participant or a `group:` URI. |
| `control/1.0` | `control.pause`, `control.resume`, `control.cancel`, `control.snapshot`, `control.rollback`, `control.supersede`, `control.set_mode_ceiling`. Pause and resume take a `scope` of `task`, `participant` or `workspace`. |
| `routing/1.0` | `task.route`, `review.depth`, `escalate.auto` |
| `modes/1.0` | `task.create` checks a task's mode against the ceiling, which `control.set_mode_ceiling` from `control/1.0` moves. `trial` mode forces `review_required`. |
| `security-signed/1.0` | The top-level `sig` field of each call is verified at dispatch. |
| `audit-scitt/1.0` | `audit.submit_to_scitt`, `audit.verify_receipt`, `audit.verify_chain`. Each entry is linked to the one before it by `prev_hash`. |
| `identity-oidc/1.0` | `participant.join` checks a token with `verifyOidcToken` and pins its `cnf.jwk`. `enforceStepUp` adds step-up authentication. |
| `identity-vc/1.0` | `participant.join` checks a presentation with `verifyVc` and pins the holder's key. |

### The review gate

When a task carries `review_required`, `task.complete` opens a review of the
output it submits, and only a reviewer's `decide.*` takes the task to
`completed`. A `task.update` to `completed` is refused with `-32602`, in a
message that names `task.complete` as the way.

A review records its `authors`, the task's assignee and the member that
completed the work, and the coordinator refuses their decisions with
`-32011`, however the review is addressed. Where the task requires review,
only a person decides. The coordinator addresses the review to every person
in the workspace who is not an author, and refuses a completion that leaves
nobody to decide and a `review.request` that names an author or an agent. A
task taken back to `in_progress` during its review still completes only
through a decision, because its next `task.complete` opens a new round.

## Architecture

The coordinator has one entry point, and leaves the transport, the storage
and the interface to you:

```typescript
const response = coord.dispatch(envelope);
```

`envelope` is a JSON-RPC 2.0 request and `response` the JSON-RPC 2.0
response. When a handler throws, the caller gets `-32603` and no detail,
since an exception's text can name a path or another workspace's data. The
error goes to `onInternalError(err, { method, workspace })`, or to stderr
where that option is unset.

[`reference/core/`](https://github.com/BrightbeamAI/chap/tree/main/reference/core)
and
[`reference/core-plus-review/`](https://github.com/BrightbeamAI/chap/tree/main/reference/core-plus-review)
are standalone HTTP servers in TypeScript, and
[`reference/python/`](https://github.com/BrightbeamAI/chap/tree/main/reference/python)
is one on the Python coordinator.

### The store

Without a store, a coordinator loses its workspaces when the process exits.
The `store` option takes `SqliteStore`, from
`@brightbeamai/chap-coordinator/storage/sqlite`, or a store you write. Each
call's changes are written before `dispatch` returns, and listeners added
with `coord.onAudit(listener)` hear of an entry once it is written. If a
write fails, the call is answered with `-32603` and
`data: { reason: "store" }`, and the workspace goes back to what the store
holds. Before each call on a workspace the coordinator asks the store how
many entries it holds, through `version`, and reloads a workspace that
another instance has written, so instances that share a store take turns
([SPECIFICATION.md
§10.3](https://github.com/BrightbeamAI/chap/blob/main/SPECIFICATION.md#103-writers)).

From 0.3.6, a coordinator whose store cannot be read when it starts throws
`StoreLoadError`, which the package exports, and what the store holds is
untouched. A single workspace that cannot be read is left out, with a
warning on stderr, and the rest load.

A store you write may be asynchronous. `await coord.start()` then reads it,
and rejects with `StoreLoadError` when it cannot. `dispatch` returns before
such a write has finished, so one that fails goes to
`onStoreError(err, { id, version })`, and the next write carries its change.

## Determinism for tests

For demos that replay and tests that compare whole files, take ids from a
counter and move the clock by a fixed step:

```typescript
const coord = new Coordinator({
  deterministicIds: true,
  deterministicClock: true,
});
```

## Identity binding

The coordinator does not verify OIDC tokens or verifiable credentials
itself, so you supply the functions that do:

```typescript
const coord = new Coordinator({
  verifyOidcToken: (token) => {
    // Validate against your IdP; return claims dict or null.
    // Include "cnf": { "jwk": {...} } to bind a signing key.
    return { sub: "...", auth_time: 1234, cnf: { jwk: {...} } };
  },
  verifyVc: (vp) => {
    // Verify the VP; return subject claims or null.
    // Include "cnf_jwk": {...} to bind a holder key.
    return { holder: "did:example:alice", cnf_jwk: {...} };
  },
  enforceStepUp: true,  // require fresh auth_time for privileged methods
});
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

```typescript
const coord = new Coordinator({ requireSignatures: true });
```

A workspace also requires signatures when it advertises
`security-signed/1.0`, which it cannot then drop. Its `signature_policy`, a
`workspace.create` param that falls back to the `signaturePolicy` option, is
`"all"` by default, and everyone signs every call after their join. Under
`"humans"` people and services sign, and an agent may call unsigned.

A participant registers one or more JWKs when it joins, in
`jwks: { keys: [...] }`. To sign a call, it signs the JCS canonicalisation
of the envelope without the top-level `sig` field, and attaches the result
as `sig: "ed25519:<kid>:<base64>"`. The coordinator looks up the verifying
key by `(from, kid, ts)`, so a call on the log can still be checked after
its key has been rotated.

A browser's authenticator can hold the key, as a P-256 JWK with a `webauthn`
member that names its `rp_id` and `origins`. It signs with a WebAuthn
assertion whose challenge is the SHA-256 of the same bytes, tagged
`webauthn:<kid>:<authenticatorData>.<clientDataJSON>.<signature>`
([profiles/security-signed.md](https://github.com/BrightbeamAI/chap/blob/main/profiles/security-signed.md)
§3).

A signed call takes effect once. Sent again, with its `sig` re-encoded or
not, it is refused with `-32075` and `data.accepted_at_seq`, and a copy of a
call whose refusal is on the log is answered with that refusal. Neither is
evaluated again.

A participant changes keys with `participant.rotate_key`, signed with the
old key, and the coordinator marks `valid_until` on that key and
`valid_from` on the new one. With `participant.revoke_key` an admin revokes
any member's key, and a member can revoke one it holds. Later calls signed
with a revoked key are refused.

The package exports helpers for signing and checking:

```typescript
import {
  deriveKeypair,         // demo: deterministic keypair from a URI
  signEnvelope,          // sign canonical bytes -> ed25519:<kid>:<b64>
  verifyEnvelope,        // verify a sig tag against canonical + pubkey
  publicKeyFromJwk,      // JWK -> Node KeyObject
} from "@brightbeamai/chap-coordinator";
```

## Routing policies (routing/1.0)

Each routing method has a default policy, and a function replaces it:

```typescript
const coord = new Coordinator({
  routingPolicy: (task, candidates) => ({
    selected: candidates[0],
    rationale: {
      policy_id: "round-robin",
      summary: "first eligible",
    },
  }),
  reviewDepthPolicy: (task, hints) => ({
    depth: "spot_check",
    sampling_probability: 0.05,
    rationale: { policy_id: "v1", summary: "5% sample" },
  }),
  escalationPolicy: (task, hints) => ({
    escalate: hints.criticality === "critical",
    to: "group:senior-pool",
    triggered_rule: { rule_id: "esc-crit", summary: "criticality=critical" },
  }),
});
```

Each call to `task.route`, `review.depth` or `escalate.auto` writes a
`route_decision` artefact, and `task.route` also sets the task's `assignee`.
Only a member of the workspace may make the call. The default policy takes
the first candidate that is a member and is not paused. If your
`routingPolicy` selects someone who is not a member the call is refused with
`-32510`, and if it selects a paused member, with `-32063`.

## Audit and SCITT (audit-scitt/1.0)

Where the profile is active, `audit.verify_chain` replays the chain and
checks every `prev_hash`. In its answer `status` is `verified`, with
`ok: true`, only when every entry was checked. It is `not_evaluated`, with
`ok: false`, when part of the log lies outside the chain, which happens when
the profile is added to a workspace that already has entries. A broken chain
comes back as an error. Read `status`, or read `ok` and fail closed.

`audit.submit_to_scitt` builds a statement in SCITT's shape for each audit
entry in the requested range, and passes it to your submitter to sign and
send:

```typescript
const coord = new Coordinator({
  scittSubmitter: (statement) => {
    // Submit to your SCITT transparency service; return the receipt
    return { receipt_id: "...", log_root: "..." };
  },
});
```

With no submitter configured, the call returns the statements for its caller
to submit.

## Testing

In a clone of the repository, from `packages/coordinator`:

```bash
npm test
```

The suite covers Core, every profile, the JCS and Ed25519 conformance
vectors, signed envelopes, identity binding and the wrap helpers, and one
test takes a workspace through most of the profiles.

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
[LICENSE](https://github.com/BrightbeamAI/chap/blob/main/packages/coordinator/LICENSE)
file holds the text.
