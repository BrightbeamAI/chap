# CHAP's relationship to other standards

A CHAP call is a JSON-RPC message, and a reviewer's correction is a JSON
Patch. This page maps each CHAP concept to its nearest existing standard, and
says whether CHAP reuses that standard, profiles it or diverges from it, and
why.

If you are reviewing CHAP's design, start here. Many questions of the form
"why not use X?" are answered below.

---

## 1. Summary table

| CHAP concept                  | Existing standard                                | Relationship |
|------------------------------|--------------------------------------------------|--------------|
| Envelope format              | JSON-RPC 2.0                                     | Reused verbatim. |
| Canonical bytes for hashing  | RFC 8785 (JCS)                                   | Reused verbatim. |
| Override diff                | RFC 6902 (JSON Patch)                            | Reused verbatim. |
| Identity for people          | OIDC + DPoP (RFC 9449) or cnf.jwk (RFC 7800)     | Reused through the `identity-oidc` profile. |
| Richer identity claims       | W3C Verifiable Credentials 2.0                   | Reused through the `identity-vc` profile. |
| Identity for services        | SPIFFE / SPIRE                                   | Recommended deployment pattern. |
| Audit / transparency log     | SCITT architecture (RFC 9943)                    | An outside witness, through the `audit-scitt` profile. The log and the chain are CHAP's. |
| Audit statement format       | COSE (RFC 9052) + SCITT receipts                 | `audit-scitt` builds COSE_Sign1-shaped statements, and the deployment's submitter signs them. |
| Tool calls inside artefacts  | MCP                                              | Composed (§7). Cited outward, and exposed inward through the `coordinator-mcp` adapter. |
| Cross-organisation peer delegation | A2A                                        | Composed (§7). A bridge participant outward, and exposed inward through the `coordinator-a2a` adapter. |
| Federation between workspaces | ActivityPub (Actors, Inbox/Outbox)              | A possible mapping, which no profile defines. |
| Participant lifecycle (provision/deprovision) | SCIM 2.0                        | A possible mapping, which no profile defines. |
| Transport                    | HTTP                                             | HTTP POST, which Core requires. MCP and A2A come through the adapters. Others are specified and unbuilt. |
| URIs                         | RFC 3986                                         | Plain URIs. CHAP defines the scheme grammar. |
| Versioning                   | Semantic Versioning 2.0                          | From 1.0. Before 1.0 a minor release may break things. |
| Conformance attestations     | in-toto attestation framework                    | The harness writes an in-toto Statement (`--attest`). |

Three things in CHAP come from none of these standards. The first is the
methods, such as `task.create`, `review.request`, `decide.override`,
`abstain.declare` and `whisper.ask`. The second is the override with a
rationale, which turns a person's edit into structured data to learn from. The
third is the audit log, with its optional hash chain.

---

## 2. Envelopes: JSON-RPC 2.0

A CHAP envelope is a valid
[JSON-RPC 2.0](https://www.jsonrpc.org/specification) message:

| CHAP field        | JSON-RPC equivalent             |
|------------------|---------------------------------|
| `id`             | `id`                            |
| `method`         | `method`                        |
| `params`         | `params`                        |
| `result`         | `result`                        |
| `error`          | `error` (with code, message and data) |

The fields that CHAP adds (`workspace`, `from`, `to`, `ts`) travel inside
`params`, and `security-signed/1.0` adds a top-level `sig`
([`core/SPEC.md`](./core/SPEC.md) §2). SPECIFICATION.md §4 describes another
shape, and milestone 0.4 reconciles the two.

JSON-RPC was chosen over gRPC or a custom format because it is easy to
implement in any language, terse on the wire, well known to operators and
already what MCP uses. Since a CHAP envelope has the same shape as MCP's,
debuggers, proxies and gateways can be shared.

An envelope from any conformant implementation passes a generic JSON-RPC 2.0
validator, with the CHAP fields present under their CHAP names.

---

## 3. Canonical bytes: RFC 8785 (JCS)

A message that has to be hashed or signed is first canonicalised with the
[JSON Canonicalization Scheme (RFC 8785)](https://datatracker.ietf.org/doc/html/rfc8785).
Both coordinators canonicalise every request, to measure it against the size
limit and to refuse one that has no canonical form. Signing, the chain and
artefact digests hash the same canonical bytes.

JCS is published as an RFC, produces deterministic bytes from any conformant
JSON parser and has reference implementations in every common language. CHAP
defines no canonicalisation rules itself.

---

## 4. Override diffs: RFC 6902 (JSON Patch)

The `decide.override` method carries a `diff` field whose value is an
[RFC 6902 JSON Patch](https://datatracker.ietf.org/doc/html/rfc6902) document.
[`examples/05-override-capture.md`](./examples/05-override-capture.md) is a
worked example.

JSON Patch was chosen over a custom diff format because every language has a
library for it, and every implementation can apply or invert a patch
deterministically.

What CHAP adds travels beside the diff. The rationale, the tags and the
`policy_refs` turn an opaque edit into structured data to learn from.

---

## 5. Identity: OIDC, DPoP, W3C VC, SPIFFE

CHAP has no native identity layer. It defines two profiles, and each of them
delegates fully to an existing standard.

### 5.1 `identity-oidc` (recommended for people)

An [OIDC](https://openid.net/specs/openid-connect-core-1_0.html) ID token
asserts who a person is, and its `cnf.jwk` claim
([RFC 7800](https://datatracker.ietf.org/doc/html/rfc7800)) binds the CHAP
signing key. Step-up authentication uses the standard OIDC `auth_time` with
`prompt=login`, and refresh uses standard OIDC refresh tokens.

An implementation of this profile invents no identity flow. It calls out to
the organisation's identity provider, such as Okta, Auth0, Keycloak, Azure AD
or Google Identity, the same way every other web application does.

Where the identity provider does not support `cnf.jwk` natively, DPoP
([RFC 9449](https://datatracker.ietf.org/doc/html/rfc9449)) is the recommended
way to bind a token to a signing key.

### 5.2 `identity-vc` (recommended for richer claims)

Some work needs a stronger or richer identity, such as an attested clinical
credentialing role, a regulatory licence number or a credential from another
organisation. The person then presents a
[W3C Verifiable Credential 2.0](https://www.w3.org/TR/vc-data-model-2.0/) (VC)
when they join.

An issuer the workspace trusts, such as a regulator, an employer or a
professional body, signs the VC, which can carry arbitrary structured claims.
A verifier that the deployment supplies checks the VC at `participant.join`,
and the coordinator records the holder that the verifier returns in the
participant descriptor.

A VC is strictly more expressive than OIDC `cnf.jwk`, and more complex. Pick
OIDC for a typical SaaS deployment, and a VC where the richer claims matter.

### 5.3 SPIFFE for services

Agents and services in a service mesh authenticate with
[SPIFFE](https://spiffe.io) SVIDs. The mesh's workload identity infrastructure
binds the CHAP signing key to the SPIFFE ID.

---

## 6. Audit / transparency log: SCITT

CHAP keeps the audit log itself and, with the chain on, a hash chain over it
([SPECIFICATION.md §10.1](./SPECIFICATION.md#101-evidence-chain)), which
`audit.verify_chain` checks. `audit-scitt/1.0` adds an outside witness under
the SCITT architecture ([RFC 9943](https://www.rfc-editor.org/rfc/rfc9943)).
`audit.submit_to_scitt` builds a statement for each entry and hands it to a
submitter that the deployment supplies, which signs and registers it.
`audit.verify_receipt` calls a verifier that the deployment supplies. Neither
coordinator runs a transparency service. SCITT signs COSE
([RFC 9052](https://datatracker.ietf.org/doc/html/rfc9052)) structures, which
are CBOR.

[SCRAPI](https://datatracker.ietf.org/doc/draft-ietf-scitt-scrapi/), the SCITT
API for a transparency service, is approved and in the RFC Editor's queue as
of December 2026. The `audit-scitt` profile adopts it once it is published.

The profile is optional. Where a deployment runs Core alone and needs no
cryptographic audit, the log can be a plain database table, with no SCITT and
no cryptography. [`profiles/audit-scitt.md`](./profiles/audit-scitt.md)
describes the profile.

---

## 7. Composition with MCP and A2A

CHAP composes with MCP and A2A in two directions. Work in a workspace can cite
what happened over either protocol (outward), and a client of either can drive
a workspace through a transport adapter (inward).

### 7.1 By citation (outward)

An MCP tool call or an A2A exchange that happens during CHAP work is recorded
inside the workspace as structured evidence. The external traffic stays off
the CHAP wire:

- An MCP tool call that an agent makes becomes a `citation` of kind
  `mcp_tool_call` inside the agent's artefact, with the hashes of its input
  and its output in `input_hash` and `output_hash`. See
  [`integrations/CHAP-with-MCP.md`](./integrations/CHAP-with-MCP.md).
- An A2A peer is represented inside a workspace by a `service:bridge…`
  participant. Work for another organisation goes through that participant.
  See [`integrations/CHAP-with-A2A.md`](./integrations/CHAP-with-A2A.md).

The library helpers `wrapMcpToolCall` / `wrap_mcp_tool_call` and
`wrapA2aMessageExchange` / `wrap_a2a_message_exchange` make the citation in
one line from either reference implementation.

### 7.2 By transport adapter (inward)

A coordinator can also present itself as an MCP server or an A2A agent, with
every CHAP method exposed as a tool or a skill. Existing MCP clients and A2A
orchestrators then drive a workspace without any CHAP-specific code:

- `@brightbeamai/chap-coordinator-mcp` (TypeScript) and
  `chap_coordinator.transports.mcp_server` (Python) target MCP 2026-07-28 and
  serve MCP 2025-11-25 clients as well. Every method the coordinators
  implement becomes an MCP tool named `chap.<method>`. Reference stdio servers
  ship in `reference/mcp-server-{ts,py}/`.
- `@brightbeamai/chap-coordinator-a2a` (TypeScript) and
  `chap_coordinator.transports.a2a_server` (Python) expose the coordinator as
  an A2A agent, and the same methods become discrete `AgentSkill` entries.
  Reference HTTP servers ship in `reference/a2a-server-{ts,py}/`.

### 7.3 Composition stacks

The two directions stack. A workspace can be driven over MCP from Claude
Desktop while its agents call other MCP servers for tools and cite those
calls. The same workspace can be exposed as an A2A agent to an Azure
orchestrator while it bridges to A2A peers outside. Each protocol keeps its
wire format in both directions, and only the role changes.

MCP and A2A evolve on separate timelines, and each adapter pins the revision
it speaks. Both A2A adapters speak A2A 1.0 and still answer A2A 0.3 clients.

A2A is also trying an
[experimental extension](https://github.com/a2aproject/experimental-ext-elicitation)
through which an agent asks a person for input. CHAP's reviews and questions
are requests of that kind with a recorded decision, and milestone 0.7 maps
them to it.

---

## 8. Federation: ActivityPub

Work across organisations runs through the A2A bridge pattern (§7). Workspaces
could also federate as peers, so that one organisation's workspace subscribes
to the events of another's. ActivityPub offers a possible mapping, which no
profile defines and no milestone schedules:

| CHAP concept       | ActivityPub concept |
|-------------------|---------------------|
| Workspace         | Actor                |
| Participant       | Actor                |
| `task.create`     | `Create` Activity    |
| `decide.approve`  | `Accept` Activity    |
| `decide.reject`   | `Reject` Activity    |
| Workspace member list | `following` collection |

Nothing CHAP does today requires federation.

---

## 9. Provisioning: SCIM 2.0

Where an external identity-management system provisions and deprovisions
people, its [SCIM 2.0](https://datatracker.ietf.org/doc/html/rfc7644) user
events could map to `participant.join` and `participant.leave`. No profile
defines that mapping. `participant.leave` removes only its caller, and
removing another member needs `workspace.evict`, which is not built.

---

## 10. Transport

The wire format is a JSON-RPC 2.0 call with the CHAP fields in `params`, and
it is the same on every transport. Core requires HTTP POST, which both
reference servers speak. MCP and A2A come through the adapter packages (§7.2).
WebSocket, HTTP + SSE and message brokers are specified in SPECIFICATION.md
§14 and built in neither coordinator.

Neither coordinator pushes, so a client polls `audit.read`. Milestone 0.5
decides on notifications.

---

## 11. URIs

Participant URIs use the generic syntax of
[RFC 3986](https://datatracker.ietf.org/doc/html/rfc3986), with the prefixes
`human:`, `agent:`, `service:`, `group:` and `workspace:`. CHAP has registered
none of the prefixes. [`SPECIFICATION.md`](./SPECIFICATION.md) §18 proposes
registering each at Last Call, and milestone 0.4 settles the format of
participant names.

Where a workspace identifier has to be cryptographically verifiable across the
network, a [W3C DID](https://www.w3.org/TR/did-core/) can serve as the URI's
authority component. This is optional, and a typical deployment uses a plain
DNS authority.

---

## 12. Versioning

Before 1.0 a minor release may break things, and its changelog lists each
break with a migration. From 1.0 the specification follows
[Semantic Versioning 2.0](https://semver.org)
([`ROADMAP.md`, Version numbers](./ROADMAP.md#version-numbers)).

Profiles version independently from Core. A workspace advertises the profiles
it serves with their versions, such as `review/1.0`.

---

## 13. Conformance attestation: in-toto

The conformance harness's `--attest` option writes an
[in-toto Statement](https://github.com/in-toto/attestation) with predicate
type `https://chap.dev/conformance/v1`, which names the endpoint tested and
gives each test's result. Standard supply-chain tooling can sign the Statement
and check it later. The self-assessment checklist is in
[`conformance/conformance-checklist.md`](./conformance/conformance-checklist.md).

---

## 14. What CHAP introduces that does not exist elsewhere

Stripped of the reused standards, CHAP introduces five things:

1. A specific set of verbs for work between people and agents. They are
   `task.create`, `task.update`, `task.complete`, `review.request`,
   `decide.approve`, `decide.reject`, `decide.override`, `abstain.declare`,
   `escalate.raise`, `whisper.ask`, `whisper.answer`, `handoff.propose`,
   `handoff.accept` and `deliberate.open/comment/vote/close`. None of these
   exist anywhere as standardised methods.
2. The structured override, in which a diff, a rationale, tags and
   `policy_refs` are attached to a base artefact and can be queried as data.
   This is the most novel piece.
3. The mode promotion ladder, shadow → trial → production, as a typed property
   of tasks and workspaces. The coordinator enforces the mode ceiling and
   trial review. A workspace's mode is fixed at creation until
   `workspace.set_mode` is built. `control.set_mode_ceiling`, which is
   privileged and recorded, sets the highest mode a new task may carry.
4. Abstention as a typed decision, through `abstain.declare`. It is a positive
   signal, distinct from a rejection and from silence.
5. The whisper, a question that interrupts a person under a deadline, with a
   defined default if it lapses. It is distinct from a review.

---

## 15. Summary

An implementer can take every layer marked "None" from the standards beside
it.

| Layer            | CHAP's contribution                            | Source of standards |
|------------------|-----------------------------------------------|---------------------|
| Transport        | None                                          | HTTP. WebSocket, SSE and brokers are specified and unbuilt |
| Encoding         | None                                          | JSON, JSON-RPC 2.0, JCS, JSON Patch |
| Identity         | None                                          | OIDC, DPoP, VC, SPIFFE |
| Audit            | The log and its optional hash chain. `audit-scitt` hands statements to SCITT | SCITT (RFC 9943), COSE |
| Cryptography     | None                                          | Ed25519 (RFC 8032), SHA-256 |
| Methods          | The Core and profile methods                  | CHAP itself |
| Override shape   | The override with its rationale               | CHAP itself |
