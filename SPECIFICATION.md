# Collaborative Human-Agent Protocol (CHAP): Specification

This specification is for implementers who want every detail in one place.
It combines Core and every profile in a single document, with
cross-references.

---

> ### Orientation
>
> If CHAP is new to you, start with one of these:
>
> - [START_HERE](./START_HERE.md) follows one recorded decision, in about
>   two minutes.
> - [README](./README.md) gives an overview and reading paths.
> - [Handbook](./HANDBOOK.md) is a practical manual for operators.
> - [`core/SPEC.md`](./core/SPEC.md) is the minimal Core specification,
>   which can be implemented in a weekend.
> - [`profiles/PROFILES.md`](./profiles/PROFILES.md) is the profile
>   catalogue.
>
> This document is normative for the protocol as a whole. The Core and
> profile documents are each normative for their part and link back here.

---

## Status of this document

The keywords MUST, MUST NOT, REQUIRED, SHALL, SHALL NOT, SHOULD, SHOULD NOT,
RECOMMENDED, MAY and OPTIONAL in this document are to be interpreted as
described in [RFC 2119] and [RFC 8174] when, and only when, they appear in
all capitals.

[RFC 2119]: https://www.rfc-editor.org/rfc/rfc2119
[RFC 8174]: https://www.rfc-editor.org/rfc/rfc8174

CHAP 0.3.6 is a public Draft. The protocol surface, schemas and reference
implementations are stable enough for experimentation and early production
pilots, and not yet for a normative conformance claim. One team wrote both
reference implementations, the TypeScript and Python coordinators in this
repository, and a standards-track promotion would expect independent
authors. A conformance harness covering Core and `review/1.0` is published
as a draft (see [`conformance/`](./conformance/)).

Before 1.0 a minor release may break the wire format, and the changelog
lists each break with a migration. From 1.0 the specification follows
Semantic Versioning ([ROADMAP.md](./ROADMAP.md), "Version numbers"). Expect
the profiles to change faster than Core. Findings from production pilots are
welcome, and deployments that need stability guarantees should wait for 1.0.

---

## Table of contents

1. [Introduction](#1-introduction)
2. [Terminology](#2-terminology)
3. [Protocol stack and positioning](#3-protocol-stack-and-positioning)
4. [Wire format](#4-wire-format)
5. [Identity and signing](#5-identity-and-signing)
6. [Workspaces](#6-workspaces)
7. [Participants](#7-participants)
8. [Tasks](#8-tasks)
9. [Artefacts](#9-artefacts)
10. [Evidence and audit](#10-evidence-and-audit)
11. [Modes](#11-modes)
12. [Methods](#12-methods)
13. [Error model](#13-error-model)
14. [Transports](#14-transports)
15. [Security considerations](#15-security-considerations)
16. [Composition with MCP and A2A](#16-composition-with-mcp-and-a2a)
17. [Conformance](#17-conformance)
18. [IANA considerations](#18-iana-considerations)

---

## 1. Introduction

### 1.1 Motivation

An agent drafts a reply to a customer, and a person must review, approve,
override or escalate it before it goes out. As more software works this way,
every team building it re-invents the same primitives:

- A queue for handing work between people and agents.
- An approval-and-override interface.
- A custom audit log.
- A different identity scheme for each integration.
- A fragile bridge between agent tool calls (MCP) and a person's approval.

These ad hoc layers do not interoperate or compose with existing standards,
and the integrity of their audit logs is hard to verify afterwards. CHAP
standardises this layer.

### 1.2 Design goals

1. People and agents are both Participants, with the same protocol standing
   and different capability profiles.
2. Every interaction happens inside a named workspace, the unit of
   collaboration, with explicit membership and policy.
3. Evidence comes first, with messages that can be signed, a log that can be
   hash-chained, and audit a first-class operation.
4. The modes `shadow`, `trial` and `production` are envelope-level concerns
   that the Coordinator enforces.
5. Every transport carries the same semantics, whether WebSocket, HTTP+SSE,
   polling, NATS, Kafka or RabbitMQ.
6. CHAP composes with MCP and A2A by citing tool calls and cross-system
   agent messages inside its evidence chain.
7. The technology is boring on purpose, with a JSON-RPC-2.0-style envelope,
   JSON Schema for every primitive, and Ed25519 and JCS for signing.

### 1.3 Non-goals

CHAP stops short of several neighbouring jobs:

- User interfaces, approval dialogs included, are for others to design. CHAP
  defines a wire format and a method catalogue.
- Workflow engines execute long-running business logic, and CHAP carries the
  messages they produce.
- MCP and A2A keep their places, and CHAP composes with both.
- Sensitive payloads get no confidentiality from CHAP. Use opaque artefact
  references and external content storage.
- Business-process notation is out of scope, because CHAP supplies a
  mechanism and no policy.

CHAP also deliberately leaves the following to deployments and profiles:

- How claims and evidence are typed is the deploying organisation's choice
  or a profile's contribution. CHAP carries an artefact's `content` and
  `citations` opaquely, whether the scheme is Evidence/Inference/Assumption,
  Premise/Conclusion or domain-specific.
- Time goes no further than `produced_at` and the order of the chain.
  Domains that also need the time a statement is about, or validity windows,
  should layer those into the artefact `content` shape or define them in a
  profile.
- Confidence is not calibrated. `routing_hints.confidence` is a
  model-reported value, carried as a decimal string (§9.5), and CHAP makes
  no claim about cross-model comparability or about what a value implies for
  routing.
- What evidence satisfies a regulatory regime is outside CHAP, which
  produces a verifiable record of who decided what, when, and on the basis
  of which inputs. The deploying organisation and its regulators determine
  whether that record meets a particular audit, conformity assessment or
  accountability standard.
- Semantic relations between artefacts stop at `based_on` and supersession.
  Richer graphs (causation, mitigation, verification) belong in domain
  layers above CHAP.

---

## 2. Terminology

These terms are used normatively throughout. [GLOSSARY.md](./GLOSSARY.md) is
an extended glossary with adjacent terms.

- A workspace is a named, addressable context for collaboration, with a
  membership list, a policy, a mode and an append-only audit log.
- Participants are the entities that can send or receive CHAP messages
  inside a workspace, typed as `human`, `agent`, `service`, `group` or
  `workspace`.
- The Coordinator is the component that mediates a workspace. It routes
  messages, enforces policy and mode, and appends entries to the evidence
  chain. It is not a member of the workspaces it mediates.
- Tasks are units of work proposed, accepted, performed and resolved inside
  a workspace. They have a lifecycle and produce artefacts.
- An artefact is a typed payload produced by a Participant in the course of
  a task, such as a draft, a decision, an override, a citation set or a
  structured record.
- An override is an artefact that records a person's modification of an
  agent's output, including the diff, rationale and applicable tags.
- Each evidence entry is a record of a single CHAP message inside a
  workspace's audit log, signed and hash-linked where the workspace asks for
  that.
- Mode, which is `shadow`, `trial` or `production`, is the operational
  regime of a workspace or a specific task.

---

## 3. Protocol stack and positioning

CHAP sits alongside MCP and A2A as the third layer of the agent-protocol
stack. The three protocols address separate concerns:

| Protocol | Concern                               | Primary endpoints      |
|----------|---------------------------------------|------------------------|
| MCP      | An agent calling a tool               | Agent ↔ Tool server    |
| A2A      | Agents talking across systems         | Agent ↔ Agent          |
| CHAP     | People and agents sharing a workspace | Human ↔ Agent ↔ Human  |

A typical deployment looks like this:

```
┌────────────────────────────────────────────────────────────────────┐
│                          CHAP Workspace                              │
│  (humans, agents, services as peers; one evidence chain)            │
│                                                                     │
│   human ──┐                       ┌── agent ──[ MCP ]── tool        │
│           ├─ CHAP ─ Coordinator ─┤                                   │
│   human ──┘                       └── agent ──[ A2A ]── peer        │
└────────────────────────────────────────────────────────────────────┘
```

When an agent calls a tool over MCP, the call and its result are cited
inside the CHAP evidence chain, so a single audit covers the full path from
person to tool. When an agent delegates work to a peer in another
organisation over A2A, a CHAP bridge participant represents the remote work
in the local workspace.

---

## 4. Wire format

### 4.1 Envelope

> Neither reference coordinator sends the envelope this section describes.
> [`core/SPEC.md`](./core/SPEC.md) §2 describes the messages both send
> today, which are JSON-RPC 2.0 with the CHAP fields inside `params` and,
> under `security-signed/1.0`, a top-level `sig`. Milestone 0.4 settles the
> message format for the whole specification. The `ts` row below still
> requires `ts` to be monotonic per `from`. That requirement is withdrawn
> (§4.3).

Every CHAP message is a JSON object conforming to
[`schemas/chap-envelope.schema.json`](./schemas/core/chap-envelope.schema.json).

```json
{
  "chap": "0.3",
  "id": "01HZ9YWQ7K3X8M2V4N6P8R0T2A",
  "ts": "2026-05-17T09:14:22.184Z",
  "workspace": "wsp_support_triage",
  "from": "human:alice@example.org",
  "to":   "agent:triage-bot#v3.2",
  "type": "request",
  "method": "task.create",
  "params": { /* method-specific */ },
  "evidence": {
    "prev_hash": "sha256:5f1c4e9b7a8d2f3e1c0a9b8d7e6f5c4b3a29180716054433221100ffeeddccbb",
    "sig": "ed25519:V8M2cQ7K3X8M2V4N6P8R0T2AV8M2cQ7K3X8M2V4N6P8R0T2AV8M2cQ7K3X8M2V4N6P8R0T2AV8M2cQ7K3X8M2V4N6P8R0T2Aq0kg=="
  }
}
```

The fields are:

| Field       | Type            | Required | Description                                                                 |
|-------------|-----------------|----------|-----------------------------------------------------------------------------|
| `chap`      | string (SemVer) | yes      | Wire version. Implementations MUST refuse unrecognised major versions.      |
| `id`        | string (ULID)   | yes      | Globally unique message identifier. MUST be a ULID (Crockford-base32, 26 characters). |
| `ts`        | string (RFC3339) | yes     | UTC timestamp with millisecond precision. MUST be monotonic per `from`.     |
| `workspace` | string          | yes      | Workspace identifier, with the prefix `wsp_`.                               |
| `from`      | Participant URI | yes      | The originator.                                                             |
| `to`        | Participant URI \| string[] | yes | Recipient or recipients. Use `workspace:wsp_…` to broadcast.         |
| `type`      | enum            | yes      | One of `request`, `response` or `notification`.                             |
| `method`    | string          | conditional | Required for `request` and `notification`. Of the form `namespace.verb`. |
| `params`    | object          | conditional | Required for `request` and `notification`.                              |
| `result`    | any             | conditional | Required for a successful `response`.                                   |
| `error`     | Error object    | conditional | Required for a failed `response`.                                       |
| `evidence`  | object          | yes      | Hash chain pointer (§10) and signature (§5).                                |

### 4.2 Message types

CHAP has three message types, modelled loosely on JSON-RPC 2.0:

- A `request` solicits a response, and carries `method` and `params`. The
  Coordinator MAY answer requests directly, for example for routing or
  policy queries, but typically forwards them to the addressed Participant,
  which replies with a `response` whose `id` echoes the request's `id`.
- A `response` answers a previous `request`. It carries `result` on success
  or `error` on failure. The `id` MUST match the request's `id`.
- A `notification` carries `method` and `params`, and expects no response.
  It is used for status updates, progress reports and pub-sub events.

### 4.3 ID and timestamp constraints

The `id` field MUST be a [ULID](https://github.com/ulid/spec), which is 26
Crockford-base32 characters. ULIDs encode their creation time in their
prefix, so they can be sorted and accidental reuse is detectable.

The `ts` field MUST be UTC with millisecond precision. It is declared by the
sender and carries the sender's clock, so it does not order the chain. The
Coordinator records `arrived` on each evidence entry from the Coordinator's
clock and assigns `seq` in acceptance order, and that pair, with
`prev_hash`, orders the chain.

A sender whose `ts` goes backwards is worth an operator's attention, and
[SECURITY.md](./SECURITY.md#sender-declared-timestamps) describes the check
a deployment can add and what it costs. Neither reference coordinator
refuses a call for the order of its `ts`, and no error code is allocated for
that. Where signatures are required, `ts` selects the sender's key (§5.2).

### 4.4 Size limits

Conformant implementations MUST accept envelopes up to 1 MiB. They MAY
accept larger envelopes but SHOULD prefer referencing large artefact content
by URI to inlining it. Coordinators MUST publish their configured maximum in
the workspace descriptor.

---

## 5. Identity and signing

### 5.1 Participant URI scheme

Participant identifiers are URIs with five reserved schemes:

```
human:<local-id>[@<authority>]
agent:<name>[@<authority>][#<version>]
service:<name>[@<authority>]
group:<name>[@<authority>]
workspace:<workspace-id>
```

Examples:

- `human:alice@example.org`
- `human:reviewer-7@hospital.example.com`
- `agent:triage-bot#v3.2`
- `agent:code-reviewer@example.org#v1.0`
- `service:coordinator@example.org`
- `group:on-call-engineers@example.org`
- `workspace:wsp_support_triage`

The `@authority` portion identifies the issuing identity domain. The
`#version` portion is OPTIONAL and identifies a specific agent build. Two
URIs that differ only in `#version` are different Participants for the
purposes of authorisation but MAY be aliased in human-readable UI.

A Participant's `type` is one of the five schemes, and the scheme of its URI
is its type. A Coordinator MUST refuse with `-32602` a `participant.join`
whose `type` is not one of the five, or whose `from` does not start with
`<type>:`. What a member may do, such as deciding a review that needs a
person, depends on its type, and its URI is how the log names it, so the two
cannot disagree.

`group:` and `workspace:` URIs are address scopes. Any review, whisper or
handoff addressed to one reaches every member it covers (§6.3.1). Such a
scope names no one who could act, and a member named `workspace:<id>` would
stand in for the broadcast scope of the workspace it joined. A
`participant.join` or `workspace.invite` of type `group` or `workspace` MUST
therefore be refused with `-32602`, "group: and workspace: URIs name address
scopes, which cannot join". Members are of type `human`, `agent` or
`service`.

A member's `type` is what its join declared, and the URI scheme confirms
only that the two agree. A deployment that needs the type `human` to stand
for a verified person binds each person with an identity profile (§5.4), or
admits people only by invitation (§6.3.3).

### 5.2 Signing algorithm

> The procedure below signs the envelope of §4.1, which neither reference
> coordinator sends. Today a participant signs the JSON-RPC 2.0 message of
> [`core/SPEC.md`](./core/SPEC.md) §2, and the signature travels in a
> top-level `sig` (see
> [`profiles/security-signed.md`](./profiles/security-signed.md)). Milestone
> 0.4 also settles what a signature covers.

Signing is the `security-signed/1.0` profile (§6.5). A workspace requires
signatures when it advertises that profile, or when its Coordinator is
configured to require them. In such a workspace a Coordinator MUST verify a
signature on every call except `workspace.create` and `participant.join`,
which run before the sender has a registered key. The workspace's
`signature_policy`, set at `workspace.create` and `"all"` by default, says
which of those calls are verified:

- `"all"` covers every one of them.
- `"humans"` covers every one except a call that carries no signature and
  names in `from` an existing member whose `type` is `agent`. People and
  services sign, so every decision a person makes is signed. A signed call
  is verified whoever sends it, and an agent on the server's transport, such
  as `/mcp`, works unsigned. The policy is safe only where the transport
  itself establishes who the agent is.

Where a workspace requires signatures, a participant that signs its calls
under the policy joins with a key, which is in the join's `jwks`, bound by
an identity profile (§5.4) or pinned by an invitation (§6.3.3). A
Coordinator MUST refuse such a join that brings none with `-32602`, "`<uri>`
must sign in this workspace, and joins with no key". Admitted, the member
would hold a name it could never sign for.

The signature algorithm is Ed25519 ([RFC 8032]). The signed input is the JCS
canonicalisation ([RFC 8785]) of the envelope, with the `evidence.sig` field
removed and `evidence.prev_hash` retained.

[RFC 8032]: https://www.rfc-editor.org/rfc/rfc8032
[RFC 8785]: https://www.rfc-editor.org/rfc/rfc8785

CHAP restricts the canonical number space so that agreement between
implementations can be proved. RFC 8785 §3.2.2.3 specifies number
serialisation via the ECMAScript number-to-string algorithm, which is hard
to reproduce byte for byte across languages, and any mismatch would make a
chain or signature from one implementation fail verification in another. A
number in a CHAP envelope or artefact MUST be an integer whose absolute
value is at most 2^53 - 1 (the ECMAScript safe-integer bound). Non-integer
values and integers of larger magnitude are not valid CHAP canonical numbers
and MUST be represented as strings, for example the decimal reading `"8.2"`
or the digits of a large identifier. A JSON literal such as `2.0` is
integer-valued and canonicalises to `2`.

Conforming implementations MUST reject out-of-range and non-integer numbers
identically. The shared vectors in
`conformance/canonical-number-vectors.json` pin the accepted outputs and the
rejected inputs. A future protocol version MAY define a canonical
decimal-string format to admit fractional values without ambiguity.

To sign an envelope:

1. Construct the envelope as a JSON object.
2. Set `evidence.prev_hash` to the SHA-256 of the previous evidence entry in
   this workspace (see §10).
3. Remove `evidence.sig` from the object. A `sig` set to `null` is a field
   like any other, and its canonical bytes are not the ones a verifier
   checks.
4. Canonicalise the object with JCS.
5. Sign the canonical bytes with the Participant's Ed25519 private key.
6. Set `evidence.sig` to `ed25519:<base64-encoded-signature>`, in standard
   padded base64 and no other spelling
   ([`profiles/security-signed.md`](./profiles/security-signed.md) §3).

Verification reverses the procedure. The verifier MUST look up the public
key for the claimed `from` Participant as of the message's `ts`. Keys may
have rotated since.

A key held by a browser's authenticator signs through WebAuthn ([WebAuthn]),
with the base64url SHA-256 of the same canonical bytes as the assertion's
challenge. The tag is
`webauthn:<kid>:<authenticatorData>.<clientDataJSON>.<signature>`, and the
Coordinator MUST verify it as a WebAuthn relying party does, with the checks
[`profiles/security-signed.md`](./profiles/security-signed.md) §3 lists,
refusing a failure with `-32070`.

[WebAuthn]: https://www.w3.org/TR/webauthn-3/

### 5.3 Key formats

Public keys are represented as JWKs ([RFC 7517]). An Ed25519 key has
`kty: "OKP"` and `crv: "Ed25519"`. A WebAuthn key has `kty: "EC"`,
`crv: "P-256"`, `alg: "ES256"` and a `webauthn` member naming the relying
party's `rp_id` and the `origins` it accepts, at least one (§5.2). Keys are
advertised in the workspace's participant descriptor (the
`participant.describe` result), or via a JWKS endpoint that the descriptor's
`jwks_uri` field references. Both are specified and not yet built. In both
reference coordinators a member's keys appear as `jwks` and `key_history` in
its entry in the `workspace.describe` descriptor (§6.2).

[RFC 7517]: https://www.rfc-editor.org/rfc/rfc7517

Keys carry a `kid` (key ID). The `evidence.sig` field MAY be prefixed with a
key ID hint, as in `ed25519:<kid>:<base64-signature>`.

### 5.4 Human identity binding

Human participants SHOULD use ephemeral signing keys bound to an OIDC ID
token. The binding follows DPoP ([RFC 9449]) in spirit:

1. The client generates an Ed25519 keypair at session start.
2. The client requests an OIDC ID token carrying a `cnf.jwk` claim whose
   value is the public key.
3. On a `participant.join` carrying the ID token as `oidc_token`, the
   Coordinator verifies it and pins the `cnf.jwk` as a signing key for this
   human Participant, under its `kid` or, where it has none, its RFC 7638
   thumbprint. The key has no expiry and stays valid until rotated or
   revoked (§5.7).
4. The Coordinator MAY require periodic re-binding (token refresh and key
   rotation) for long-lived sessions.

A token binds only to the participant it belongs to, and one whose
`chap_participant_uri` names another participant is refused with `-32404`.
Under an existing member's name, a later join is accepted with a token only
for the member's recorded `sub`, or, for a member with no recorded subject,
with a token whose `chap_participant_uri` names the member (`-32404`
otherwise). Once accepted, it adds the token's key without retiring the old
one. A `vc_presentation` is accepted on a later join only from the member's
recorded holder (`-32411`, profiles/identity-vc.md §4).

A client whose identity provider cannot put its key in `cnf.jwk` asks for
the token with the key's RFC 7638 ([RFC 7638]) thumbprint as its `nonce`.
That is SHA-256 over `{crv, kty, x}` for an OKP key or `{crv, kty, x, y}`
for an EC key, base64url without padding. Where the verified token carries a
`nonce` and no `cnf.jwk`, the Coordinator binds the join's key whose
thumbprint the nonce is, as it would a `cnf.jwk`.

A token that carries a `cnf.jwk` or a `nonce` names the key its holder signs
with, so every key in the join's `jwks` MUST be that key, the same `kid` and
thumbprint. A join bringing any other is refused with `-32404`, "The join's
keys are not the key the token binds", so a token taken from its holder
admits no key of the taker's. When a token verifies a person, no key is
registered for them on the join's word alone. A new member's join of type
`human` whose token binds no key, and which carries `jwks` its invitation
does not pin (§6.3.3), is refused with `-32404`.

The token also names the person. An identity provider vouches for its user,
and only the token, or an admin's invitation naming the token's subject,
says which participant that user is. A new member's join of type `human`
with a token whose `chap_participant_uri` is not the join's `from`, and for
which no invitation names the token's `sub` as `oidc_sub`, MUST therefore be
refused with `-32404`, "OIDC token does not name this participant".
Otherwise any user of the provider could join under any name not yet taken.

Where a Coordinator has a token verifier and the workspace advertises
`identity-oidc/1.0`, a `participant.join` of type `human` MUST carry an
`oidc_token`, and is otherwise refused with `-32403`. The same requirement
applies to a `vc_presentation` (`-32410`) where the Coordinator has a
presentation verifier and the workspace advertises `identity-vc/1.0`. Where
both apply, either credential admits the person. Without these rules, a
workspace that tells relying parties its people are verified could include
one who joined with no credential.

The log keeps credentials off the chain, since anyone who can read the log
could otherwise present a member's credential. A `participant.join` is
recorded with its `oidc_token` replaced by `sha256:` and the hex SHA-256 of
the token's UTF-8 bytes, and its `vc_presentation` by `sha256:` and the hex
SHA-256 of its JCS form, so a holder can still match a credential to its
entry. A signed join is compared with the log in the form the log records
(§10.1).

[RFC 9449]: https://www.rfc-editor.org/rfc/rfc9449
[RFC 7638]: https://www.rfc-editor.org/rfc/rfc7638

Binding a person's key to a token guarantees that:

- A password is presented only to the identity provider (IdP). Anyone who
  can authenticate there as the member can bind a new key, so the IdP's
  controls and `min_acr` guard the binding.
- The evidence chain ties every signed action to a specific authentication
  event, addressable by `auth_time` and `acr`.

A leaked ephemeral key stays usable until rotated or revoked. A deployment
SHOULD revoke it when the session ends.

### 5.5 Agent and service identity

Agents and services SHOULD use workload identities. The recommended options,
in order of preference, are:

1. SPIFFE SVIDs for service mesh deployments.
2. mTLS with X.509 certificates issued by an internal CA.
3. OIDC client credentials with a bound JWK.

In every case, the signing key for CHAP messages is bound to the workload
identity. Long-lived agent identifiers, such as `agent:triage-bot`, MAY map
to a sequence of short-lived keys. The mapping is published in the
participant descriptor.

### 5.6 Step-up authentication

Methods marked `privileged: true` in the method catalogue (see §12 and
[`schemas/profiles/chap-methods.schema.json`](./schemas/profiles/chap-methods.schema.json))
require step-up authentication. Of the methods the reference coordinators
implement, these are every `control.*` method, `workspace.set_profiles`,
`workspace.invite`, `participant.rotate_key` and `participant.revoke_key`.
Enforcing step-up is an option, separate from advertising `identity-oidc/1.0`. A Coordinator that
enforces it MUST refuse these methods with `-32402` from a human or
OIDC-bound member whose latest `auth_time` is missing or older than the
window, or whose `acr` differs from the workspace's `min_acr` where one is
set. The window is 5 minutes by default, and the workspace descriptor
publishes it as `step_up_window_sec`.

### 5.7 Key rotation

Participants rotate keys with `participant.rotate_key`. The request includes
the new public key (as a JWK) and is signed with the old key. After
acceptance:

- Messages from the old key are accepted for verification of historical
  evidence indefinitely.
- Where signatures are required, a new message signed with the old key is
  refused with `-32071` from the moment of rotation. There is no grace
  window.

Keys are revoked with `participant.revoke_key`. A Participant MAY revoke a
key it holds. Revoking another member's key requires the `admin` role and is
otherwise refused with `-32011`. Revocation is recorded in the evidence
chain. A member whose keys are all revoked signs again once an admin
registers a new key for it with `workspace.invite` (§6.3.3).

---

## 6. Workspaces

### 6.1 Lifecycle

A workspace is created with `workspace.create`, which makes no member, so
the creator joins with `participant.join` like anyone else. The first
participant to join may take the `admin` role (§6.3).

A workspace starts `active`. `control.pause` with `scope: "workspace"` moves
it to `paused`, and `control.resume` with the same scope moves it back to
`active`. A paused workspace refuses every method with `-32063` except
`workspace.create`, `workspace.describe`, `audit.read`, `participant.join`,
`participant.leave` and `control.resume`. Task methods,
`workspace.set_profiles`, `participant.revoke_key` and `audit.verify_chain`
therefore wait until it resumes.

`closed` is reserved for `workspace.close` (§12.1), which no reference
coordinator implements yet. A closed workspace accepts no new operations of
any kind, and its evidence chain is sealed. `archived`, a read-only state
after `closed`, is likewise specified and not yet built.

### 6.2 Descriptor

`workspace.describe` returns a descriptor that conforms to
[`schemas/chap-workspace.schema.json`](./schemas/core/chap-workspace.schema.json):

```json
{
  "id": "wsp_support_triage",
  "created": "2026-05-01T09:00:00.000Z",
  "state": "active",
  "mode": "production",
  "mode_ceiling": "production",
  "max_envelope_bytes": 1048576,
  "step_up_window_sec": 300,
  "signature_policy": "all",
  "join_policy": "open",
  "review_rule": "any_one_approves",
  "profiles": ["core/1.0", "review/1.0", "audit-scitt/1.0"],
  "members": [
    { "uri": "human:alice@example.org", "type": "human",
      "role": "reviewer", "joined": "2026-05-01T09:01:00.000Z" },
    { "uri": "agent:triage-bot#v3.2", "type": "agent",
      "role": "drafter", "joined": "2026-05-01T09:02:00.000Z" }
  ],
  "audit_count": 14823,
  "task_count": 3120,
  "override_count": 211,
  "evidence_head": "sha256:8b1c…d9e0"
}
```

`evidence_head` appears only where the workspace keeps a chain, and
`routing_policy_uri` only where one is set. `signature_policy`,
`join_policy` (§6.3.3) and `review_rule` are always present.
`signature_policy` matters where the workspace requires signatures (§5.2).
`review_rule` is the rule of a review that `task.complete` opens
([review profile §3.1](./profiles/review.md#31-reviewrequest)). It is set by
the `review_rule` param of `workspace.create` and fixed afterwards, and a
rule other than `any_one_approves`, `all_approve` or `quorum:<n>` is refused
with `-32602`. Member entries add `display_name`, `capabilities`, `scopes`,
`jwks`, `key_history`, `paused`, `oidc_sub` and `vc_holder` when set.

### 6.3 Membership and roles

Roles are workspace-local strings. The protocol reserves two role names:

- `coordinator` is held by exactly one Participant per workspace, of type
  `service`, and carries routing and mode-enforcement authority.
- `admin` is held by one or more Participants, of type `human` or `service`,
  who may invite, evict, set mode and rotate Coordinator responsibilities.

All other role names are deployment-defined. The workspace's `policy_uri`
describes which roles may invoke which methods.

The admin role is granted and never claimed. Calls that need it, among them
`workspace.set_profiles`, `workspace.invite` and revoking another member's
key, govern what the workspace guarantees, so a role any joiner could name
would hand those guarantees to whoever asked. A Coordinator MUST accept
`role: "admin"` at `participant.join` only from the workspace's first
member, which is the first participant to join it, or from a participant an
admin's invitation names as admin (§6.3.3), and otherwise refuse it with
`-32011`, "The admin role is granted by an admin". Once all its members have
left, a workspace has still had its first member.

Only a `human` or a `service` holds the admin role. A join or an invitation
that names it with another `type` MUST be refused with `-32602`. A member
joining again keeps its role, whatever role the join names (§6.3.2), and
`control.rollback`, which any member may call, neither grants the role nor
takes it away ([`profiles/control.md`](./profiles/control.md) §3).

The `coordinator` role is specified and not yet built. Neither reference
coordinator assigns it, and the Coordinator is not a member (§2).

#### 6.3.1 Actor membership (precondition)

Every method's `from` field names the actor, the Participant on whose behalf
the envelope is sent. The actor MUST be a current member of the named
workspace at the time the envelope is processed, and a Coordinator MUST
reject an envelope whose `from` is not a joined member. The exemptions are:

- `workspace.create` and `participant.join`, which run before the sender is
  a member.
- The reads `workspace.describe` and `audit.read`, unless the Coordinator is
  configured to require membership for reads.
- `audit.verify_chain`, `audit.verify_receipt` and `audit.submit_to_scitt`.

Every other method is bound by the precondition, the `routing/1.0` methods
and `participant.leave` included. The refusal is `-32011` (`not_authorised`,
[`profiles/review.md`](./profiles/review.md) §5), and
`participant.rotate_key` refuses a non-member with `-32071`. A decision,
completion or review request on the audit log can then never name a
Participant who never joined.

Individual profiles MAY impose a stricter eligibility rule on top of
membership. In particular, the `review/1.0` profile requires that the actor
of a review decision (`decide.approve`, `decide.reject`, `decide.override`,
`abstain.declare`) or of a `review.acknowledge` not be an author of the work
under review, be a person where the task requires review, and be one of the
reviewers the review was addressed to in `review.request`'s `to` set (see
[`profiles/review.md`](./profiles/review.md)).

Any workspace member other than the authors satisfies a `to` entry that is a
broadcast scope (`workspace:<id>` or `group:<name>`). A review the task
requires names its reviewers, so it takes no scope (§8.1). The Coordinator
does not model group membership, so a `group:` target means any member of
the workspace, whether or not they are in the named group. Deployments that
need a decision restricted to a named group MUST enforce that restriction
externally (for example via an `identity-*` profile or an application-layer
check). A future profile MAY introduce a first-class group-membership model.

The `identity-oidc/1.0` and `identity-vc/1.0` profiles bind a verified
real-world identity to a Participant. Membership is verified separately, and
the precondition here applies whether or not those profiles are in force.

A new actor, such as an escalation target or an emergency "break-glass"
approver, joins first, which the log records as a separate audit event. How
it joined, and under what role, shows what was exceptional about the
admission. Outside the exemptions above, a non-member has no way to act.

#### 6.3.2 Joining again

A `participant.join` naming an existing member does not replace it. The
member keeps its type, role, scopes and keys, and the join refreshes a
verified identity binding (§5.4) and adds a key that an identity profile
binds. A member's keys otherwise change through `participant.rotate_key`,
signed with the old key (§5.7).

A join under an existing member's name that carries `jwks` keys, none of
which the member holds, and binds no key through an identity profile, MUST
therefore be refused with `-32011`, "`<uri>` is already a member, with other
keys; a new key arrives through participant.rotate_key", with `data.kids`
naming the keys it carried. Answered as joined, it would leave its sender
holding a key the Coordinator does not accept. Where the sender is someone
else, the refusal tells them the name is taken. A join with a key the member
holds, or with no `jwks`, is answered as joined and changes nothing else.
The member holds a key when it holds one with the same `kid` and the same
RFC 7638 thumbprint, so a `kid` on other key material is another key.

#### 6.3.3 Invitations and the join policy

A workspace's `join_policy` says who may join. `"open"`, the default, admits
anyone. `"invite"` admits a participant an admin has invited, and the
workspace's first member. The policy is set by the `join_policy` param of
`workspace.create`, falling back to the Coordinator's configuration. It does
not change afterwards, and `workspace.describe` returns it. A value other
than these two is refused with `-32602`.

Under `"invite"`, a `participant.join` from a participant with no invitation
MUST be refused with `-32011`, "`<uri>` has no invitation to this
workspace". The exception is the first member, which becomes the workspace's
admin, since otherwise nobody could ever be invited. That first join MUST be
of type `human` or `service`, else it is refused the same way, and one
naming a role other than `admin` is refused with `-32602`.

An admin invites with `workspace.invite`:

```json
{
  "method": "workspace.invite",
  "params": {
    "workspace": "wsp_support_triage",
    "from":      "service:operator@example.org",
    "uri":       "human:alice@example.org",
    "type":      "human",
    "role":      "reviewer",
    "jwks":      { "keys": [ { "kty": "OKP", "crv": "Ed25519", "kid": "alice-1", "x": "…" } ] },
    "oidc_sub":  "248289761001"
  }
}
```

The call is privileged (§5.6), is verified like any other where the
workspace requires signatures, and is recorded on the chain. A sender
without the admin role is refused with `-32011`. `uri` and `type` must pass
a join's checks (§5.1), and `role: "admin"` the type rule of §6.3. Each key
in `jwks` needs a `kid`, and `oidc_sub` needs a token verifier on the
Coordinator. Otherwise the call is refused with `-32602`. The reference
coordinators pass over a key with no `kid`, and refuse a `jwks` in which no
key has one.

The call's effect depends on whom it names:

- For a participant that is not a member, the call records an invitation,
  replacing any earlier one for the same URI, and answers
  `{"invited": true, "uri": "<uri>"}`. The invitation applies under either
  join policy, and is used up by the invitee's join. The member takes the
  invitation's type, which the URI fixes, and its role where it names one,
  whatever role the join names. A join naming `admin` where the invitation
  names another role is refused with `-32011`.

  Where the invitation pins keys, the join's keys and any key an identity
  profile binds MUST be among them, compared by `kid` and RFC 7638
  thumbprint, or the join is refused with `-32011` and `data.kids` naming
  the others. The member holds the pinned keys. Where the invitation names
  `oidc_sub`, the join MUST carry an `oidc_token` (`-32403`) whose verified
  `sub` matches (`-32404`).

  Where a token or presentation verifier is configured, an invitation for a
  participant of type `human`, or one naming `oidc_sub`, MUST NOT pin keys
  (`-32602`). Their keys arrive with the token or presentation they join
  with. A join under such an invitation that pinned keys before the verifier
  was configured MUST be refused with `-32602`, and an admin invites the
  participant again without keys. Taken up, the pinned keys would be ones
  the admin chose, and the admin could sign as the person.

- For a member that holds no key in force, none of its keys being both
  unrevoked and unexpired, the call registers the keys `jwks` names and
  answers `{"invited": true, "uri": "<uri>", "registered": ["<kid>", …]}`.
  This is the way back for a member whose keys were all revoked, and for a
  member with no key in a workspace that requires signatures. A join brings
  such a member no new key (§6.3.2), and `participant.rotate_key` needs a
  signature from a key in force. The call needs `jwks` and changes nothing
  else. A `role` or `oidc_sub` other than the member's is refused with
  `-32602`, and so is a `kid` the member held before, since a signature
  naming a revoked `kid` is refused whatever key holds it now.

  Where a token verifier is configured, an invitation for a member of type
  `human`, or for a member bound to a token subject, MUST be refused with
  `-32602`. Their key is the one their token binds, and they register a new
  one by joining again with a token that binds it (§5.4). A key registered
  by an invitation would be one the admin chose, and an admin could revoke a
  person's keys and sign as them. The reference coordinators apply the same
  rule under a presentation verifier, for a person and for a member bound to
  a presentation's holder.

- For a member that holds a key in force, the call is refused with `-32602`,
  because that member's keys change through `participant.rotate_key`.

### 6.4 Policy

A workspace's policy describes:

- The mapping from role to allowed methods (the method-role matrix).
- The mode ceiling and promotion rules (§11).
- The step-up authentication window.
- The retention policy for evidence and artefacts.
- The list of permitted MCP servers and A2A peers.

Policy is referenced by URI, and the policy itself is out of scope for this
specification. The policy document SHOULD be a signed JSON object fetchable
over HTTPS, with a hash committed to the workspace descriptor at creation
time.

### 6.5 What advertising a profile does

A workspace's `profiles` list is normative. This table says what each entry
means, and the dispatch rule of §15.4 follows from it.

| Profile | What advertising it does |
|---|---|
| `core/1.0` | Nothing. Core is always present, and a Core method is never refused for want of an entry. |
| `review/1.0` | Admits `review.request`, `review.acknowledge`, `decide.approve`, `decide.reject`, `decide.override`, `abstain.declare` and `escalate.raise`. |
| `modes/1.0` | Makes a `trial` task require review whatever its `review_required` says. Task modes and the mode ceiling of §11 apply whether or not it is advertised. |
| `control/1.0` | Admits `control.*` (pause, resume, cancel, supersede, snapshot, rollback and the mode ceiling). |
| `whisper/1.0` | Admits `whisper.ask` and `whisper.answer`. |
| `deliberation/1.0` | Admits `deliberate.open`, `deliberate.vote`, `deliberate.comment` and `deliberate.close`. |
| `handoff/1.0` | Admits `handoff.propose`, `handoff.accept` and `handoff.decline`. |
| `routing/1.0` | Admits `task.route`, `review.depth` and `escalate.auto`. |
| `audit-scitt/1.0` | Turns the hash-linked chain on, and admits `audit.submit_to_scitt`. The reads are never gated and are listed below. |
| `security-signed/1.0` | Turns signature checks on (§5.2). Every accepted call except `workspace.create` and `participant.join` carries a verified signature, apart from the unsigned calls of agent members under the `"humans"` policy. A Coordinator configured to require signatures MUST add this entry at `workspace.create`. Once advertised it MUST NOT be removed, and a `workspace.set_profiles` that leaves it out is refused with `-32011`. |
| `identity-oidc/1.0` | States that a token verifier is configured and that a person joins with a token (§5.4). A Coordinator configured with one MUST add this entry at `workspace.create`. A Coordinator MUST refuse a `workspace.create` or `workspace.set_profiles` carrying it where none is configured (`-32602`). Once advertised it MUST NOT be removed (`-32011`). Step-up freshness is a separate option. |
| `identity-vc/1.0` | States that a presentation verifier is configured and that a person joins with a presentation (§5.4). The rules for `identity-oidc/1.0` apply to it, with its presentation verifier. |

Two sets of methods are never refused for want of an entry, whichever
profile owns them:

- The reads are `workspace.describe`, `audit.read`, `audit.verify_chain` and
  `audit.verify_receipt`. A workspace MUST be able to say what it is and to
  check its chain. `audit.verify_chain` belongs to `audit-scitt/1.0`, and
  chaining also turns on through an implementation option, so gating the
  method would let a workspace write a hash-linked chain it is refused
  permission to verify.
- The key lifecycle methods, `participant.rotate_key` and
  `participant.revoke_key`, belong to Core, so an operator can respond to a
  compromised key in every deployment. A conformant Coordinator answers them
  whatever the workspace advertises.

What is enforced MUST be advertised, because a relying party reads the
descriptor to decide what the chain is worth. Advertising
`security-signed/1.0` also turns its checks on, so the descriptor never
states a guarantee the Coordinator does not keep. Verification goes on when
a Coordinator not configured to require signatures reopens the store, and
when an admin moves a workspace onto the profile with
`workspace.set_profiles`. For the same reason a workspace cannot move off
this profile, or off an identity profile. Dropping `identity-oidc/1.0` would
let a person join on nobody's word from then on. The identity profiles need
the verifier the Coordinator is configured with, so a `workspace.create` or
`workspace.set_profiles` advertising one where none is configured MUST be
refused with `-32602`.

Each entry is a profile id, `<name>/<major>.<minor>` in ASCII digits, naming
a profile this table lists at its major version. A later minor version names
the same profile (§15.4). A `workspace.create` or `workspace.set_profiles`
naming anything else MUST be refused with `-32602`, so the descriptor never
names a profile the specification does not describe, such as
`security-signed/0.0-off`. The machine-readable catalogue lists the profiles
and their versions
([`schemas/profiles/chap-methods.schema.json`](./schemas/profiles/chap-methods.schema.json)).

---

## 7. Participants

### 7.1 Descriptor

Every Participant has a descriptor, obtainable via `participant.describe`,
that conforms to
[`schemas/chap-participant.schema.json`](./schemas/core/chap-participant.schema.json):

```json
{
  "uri": "agent:triage-bot#v3.2",
  "type": "agent",
  "display_name": "Support Triage Bot",
  "version": "3.2.0",
  "jwks": {
    "keys": [
      { "kty": "OKP", "crv": "Ed25519", "kid": "k-2026-05",
        "x": "11qYAYKxCrfVS_7TyWQHOg7hcvPapiMlrwIaaPcHURo" }
    ]
  },
  "capabilities": {
    "kinds": ["draft_response", "classify", "extract_entities"],
    "modes": ["shadow", "trial", "production"],
    "max_concurrent": 32,
    "avg_latency_ms": 480
  },
  "scopes": ["task.update", "task.complete", "review.request"],
  "supported_methods": [
    "task.update", "task.complete", "review.request",
    "whisper.ask", "abstain.declare"
  ],
  "mcp_servers": [
    { "uri": "mcp+https://tools.example.org/orders", "name": "order-lookup" }
  ]
}
```

`participant.describe` is specified and not yet built. Today a member's
entry in the `workspace.describe` descriptor (§6.2) carries part of this
shape. `participant.join` keeps `display_name`, `capabilities`, `scopes` and
keys, and drops `version`, `supported_methods` and `mcp_servers`.

### 7.2 Capability profile

The `capabilities` block describes what the Participant is good at and at
what rate. The Coordinator stores the block at `participant.join`, returns
it in `workspace.describe` and reads none of it, so claiming a capability
does not change the Participant's authority.

The capability fields are:

| Field             | Type            | Description                                              |
|-------------------|-----------------|----------------------------------------------------------|
| `kinds`           | string[]        | Task kinds the Participant can perform.                  |
| `modes`           | enum[]          | Modes the Participant may operate in.                    |
| `max_concurrent`  | integer         | Maximum simultaneous tasks the Participant claims. No reference coordinator throttles on it. |
| `avg_latency_ms`  | integer         | Expected time to first response.                         |
| `confidence_calibration` | object   | Agents only. Self-reported calibration metrics.          |
| `tool_inventory`  | string[]        | Agents only. MCP tools the Participant has access to.    |
| `working_hours`   | object          | People only. Availability window for routing.            |

### 7.3 Scopes

A Participant's `scopes` field declares the methods it is willing to handle.
The workspace's policy (method-role matrix) determines the Participant's
authority, whatever the Participant claims. A Participant that has not
declared a scope is not eligible to receive that method.

---

## 8. Tasks

### 8.1 Lifecycle

A Task moves through a defined state machine:

```
created ──▶ in_progress ──▶ review_requested ──▶ completed
   │             │                  │
   │             └──────────────────┴──▶ declined
   │                                └──▶ abstained
   └──────────────────────────────────▶ escalated
   └──────────────────────────────────▶ paused ──▶ in_progress
   └──────────────────────────────────▶ cancelled
   (any state)                       ──▶ superseded
```

A Task has ten states (`created`, `in_progress`, `review_requested`,
`completed`, `declined`, `abstained`, `escalated`, `paused`, `cancelled` and
`superseded`). Terminal states are `completed`, `cancelled` and
`superseded`. `control.supersede` moves a task out of any of them,
`review.request` reopens a `completed` task for review (see below), and no
other method moves a task out of one.

`task.create`, `task.update`, `task.complete`, `review.request`, `decide.*`,
`abstain.declare`, `escalate.raise` and `control.*` drive the lifecycle. The
table below is exhaustive and normative, and a transition it does not list
MUST be refused. The `From` column names each state, because several methods
carry preconditions that no category of states fits.

| From | Method | To |
|------|--------|-----|
| created, in_progress | `task.complete` (review not required, no review held) | completed |
| created, in_progress | `task.complete` (review required, or a review held) | review_requested, output held as the artefact under review |
| created, in_progress | `task.complete` (review required) from a member other than the assignee | refused, -32011 |
| created | `task.update` | in_progress, declined |
| in_progress | `task.update` | in_progress, completed, declined |
| in_progress | `task.update` to completed (review required, or a review held) | refused, -32602 |
| in_progress | `task.update` to declined (a review held that no decision closed) | refused, -32602 |
| review_requested | `task.update` from an author of the work under review | in_progress |
| review_requested | `task.update` from any other member | refused, -32011 |
| paused | `task.update` | cancelled |
| created, in_progress, completed, declined, abstained, escalated | `review.request` (review not required) | review_requested |
| created, in_progress, completed, declined, abstained, escalated | `review.request` (review required) | refused, -32011 |
| review_requested | `review.request` (same artefact) | review_requested, reviewer set widened |
| review_requested | `review.request` (different artefact) | refused, -32014 |
| cancelled, superseded, paused | `review.request` | refused, -32010 |
| review_requested | `decide.approve` | completed once the review rule is satisfied, otherwise review_requested |
| review_requested | `decide.reject` | declined, or in_progress with `request_revision` |
| review_requested | `decide.override` | completed, with an override artefact |
| review_requested | `abstain.declare` | abstained |
| created, in_progress, review_requested, declined, abstained, escalated, paused | `escalate.raise` | escalated |
| created, in_progress, review_requested, abstained, escalated, paused | `control.pause` | paused |
| paused | `control.resume` | the state held at the pause (created, in_progress, review_requested, abstained or escalated), or in_progress where none was captured |
| created, in_progress, review_requested, abstained, escalated, paused | `control.cancel` | cancelled |
| any state | `control.supersede` | superseded |

Some preconditions are narrower or wider than "non-terminal":

- `task.complete` and `review.request` refuse a stopped task, so that
  neither revives a terminated task nor steps around a pause.
  `review.request` accepts `completed`, because completing a task and then
  requesting review of its output is how a draft is commonly submitted.
  `review_required` is the alternative to that pattern.
- `control.pause` and `control.cancel` treat `declined` as settled, like the
  three terminal states, and answer `-32061`.
- `abstain.declare` requires an open review, so a non-terminal task is not
  enough, and answers `-32010` otherwise. So does `review.acknowledge`,
  which changes no state and records that a reviewer has begun the review.
- `escalate.raise` accepts any non-terminal state, including `declined`,
  `abstained` and `escalated`. A second escalation of the same task replaces
  its `superseded_by` link with the newer successor.
- Only `control.pause` pauses a task. `task.update` reaches no paused state
  in either direction, so pause and resume both require `control/1.0`. A
  workspace that could pause through Core and resume only through
  `control/1.0` would let any member strand a task in a pause that the
  workspace's profiles could not lift.
- `control.pause` on a paused task succeeds and changes nothing, so the
  state held at the first pause is the one a resume restores.
- `control.resume` restores the state captured at the corresponding
  `control.pause`, so a review paused mid-flight is actionable again on
  resume. `in_progress` is the result only where no prior state was
  captured, for example a task resumed from a snapshot written before this
  was recorded.
- `task.update` does not open a review. A review opens with
  `review.request`, or with `task.complete` on a task that requires one, and
  either way carries the artefact and the reviewers a decision acts on.
  `task.update` to `review_requested` would leave the task under review with
  no review to decide, and is refused with `-32602`.
- `task.update` MUST NOT complete a task that requires review, or one that
  holds a review. `in_progress → completed` is otherwise legal, so without
  this the review could be skipped, and the task would finish with no
  artefact and no `decide.*` on the chain. The refusal is `-32602`, and the
  route through is `task.complete` followed by a reviewer decision.
- `review.request` compares only a rule the caller supplied. Omitting `rule`
  on a second request for the same artefact is not a change to the rule. It
  leaves the open review's rule in place and widens the reviewer set.

A task whose review is required does not complete on `task.complete`. The
call opens a review that holds the submitted output as the artefact under
review, and only a reviewer decision then reaches `completed`. Review is
required when the task carries `review_required`, or when it runs in `trial`
mode on a workspace that has loaded `modes/1.0`. Only the assignee completes
such a task. The successor that `escalate.raise` or `control.supersede`
makes requires review when the task it replaces did, and the successor of
`escalate.raise` also when the task it replaces held a review, so neither
removes a required review or ends an open one.

A review once opened is decided. A task that holds a review can be taken
back to `in_progress` by `task.update` or by a reject with
`request_revision`. `task.complete` then opens a new round of that review,
whether or not the task requires one, and only a reviewer decision reaches
`completed`. Only the work's authors take it back with `task.update`, and a
task whose review no decision has closed is not declined through
`task.update` ([`profiles/review.md`](./profiles/review.md) §3.1).

`task.complete` reads no reviewer list from `to`, so the Coordinator selects
the reviewer set, the members of `type: "human"` other than the completer
and the assignee. Where none qualifies, the completion MUST be refused with
`-32011`. Every review records its authors (the assignee and the completer),
and a Coordinator MUST refuse a decision from an author with `-32011`. Where
review is required, a decision MUST come from a member of `type: "human"`.
On such a task, a `review.request` from an author, or whose `to` names an
author or a member of another type, MUST be refused with `-32011`, and one
whose `to` names a broadcast scope with `-32602`. Where review is not
required, an explicit `review.request` keeps whatever `to` it was given. See
[`profiles/review.md`](./profiles/review.md) §3.1.

[§12.3](#123-task) reserves a finer-grained lifecycle of `task.assign`,
`task.accept`, `task.start` and `task.progress`. It is not part of this
state machine, and the states it implies, `assigned` and `accepted`, are not
task states.

### 8.2 Task descriptor

No method returns a task yet (`task.describe` is reserved, §12.3). Both
reference coordinators hold this shape plus a `history` list, adding
`routing_hints`, `output`, `confidence`, `supersedes`, `superseded_by` and
`paused_from` when set:

```json
{
  "id": "tsk_01HZ9YWQ7K3X8M2V4N6P8R0T3B",
  "kind": "draft_response",
  "state": "review_requested",
  "mode": "production",
  "assignee": "agent:triage-bot#v3.2",
  "delegator": "human:alice@example.org",
  "input": { "ticket_id": "INC-48219" },
  "deadline": "2026-05-17T09:30:00Z",
  "review_required": true,
  "review": {
    "requested_at": "2026-05-17T09:14:56.012Z",
    "requested_to": ["human:bob@example.org"],
    "rule": "any_one_approves",
    "decisions": []
  },
  "created_at": "2026-05-17T09:14:22.184Z",
  "updated_at": "2026-05-17T09:14:56.012Z"
}
```

`task.create` takes the top-level `review_required` and reads no nested
`review` or `constraints`. The schema in
[`schemas/chap-task.schema.json`](./schemas/core/chap-task.schema.json) does
not match this shape. It requires `workspace` and `created`, which neither
reference coordinator holds on a task.

### 8.3 Review rules

The `review.rule` field, set by the `rule` parameter of `review.request`,
defines the predicate for moving from `review_requested` to `completed`.
`review/1.0` supports the rules below and refuses others with `-32602`:

- `any_one_approves`, the default, lets the first `decide.approve` complete
  the task.
- `all_approve` needs every named reviewer to approve. A broadcast-only
  review completes on the first approval.
- `quorum:<n>` needs approvals from `n` distinct reviewers, `n` at least 1.

Under every rule one `decide.reject` ends the review, leaving the task
`declined`, or `in_progress` with `request_revision`. One `decide.override`
completes the task. When a task that holds a review is completed again, the
review opens a new round with the same rule, the same named reviewers less
the authors of the new artefact, and no decisions, so a decision made in an
earlier round does not count towards the new artefact (review/1.0 §3.1).
Weighted rules belong to `deliberate.open` (`deliberation/1.0`), which takes
weights and vetoes as parameters.

### 8.4 Routing hints (optional)

A Task MAY carry an optional `routing_hints` object that captures
business-runtime signals (criticality tier, deadline, maximum cost and risk
classification). CHAP defines the field shape and signs the values into the
evidence envelope hash.

```json
{
  "routing_hints": {
    "criticality": "high",
    "deadline": "2026-05-17T17:00:00Z",
    "max_cost_usd": "49.99",
    "risk_tier": "financial-tier-2"
  }
}
```

The fields are:

| Field          | Type    | Constraint                                        |
|----------------|---------|---------------------------------------------------|
| `criticality`  | string  | one of `low`, `medium`, `high` or `critical`      |
| `deadline`     | string  | RFC 3339 timestamp for when the work is needed    |
| `max_cost_usd` | integer or decimal string | non-negative, and a fractional amount MUST be a decimal string (§5.2), such as `"49.99"` |
| `risk_tier`    | string  | opaque to CHAP and specific to the organisation   |

Additional operator-defined fields are permitted. CHAP signs whatever is
present and assigns it no semantics, so interpretation is the operator's
responsibility. The `routing/1.0` profile defines methods that consume the
hints (`task.route`, `review.depth` and `escalate.auto`).

A Core-only implementation MUST forward `routing_hints` unchanged when
relaying messages. It MUST NOT discard hints it does not understand.

---

## 9. Artefacts

### 9.1 Purpose

An Artefact is a typed payload produced inside a workspace, such as a draft
to be reviewed, a final decision, an override record, a structured
extraction or a citation set. One sent in a request, such as the `artefact`
of a `review.request` or the `output` of a `task.complete`, is recorded in
the chain with that request. The Coordinator holds the records it builds
itself (§9.3) in workspace state, under the `art_` identifier it returns,
and the chain holds only the request that produced each.

### 9.2 Descriptor

```json
{
  "id": "art_01HZ9YX1A2B3C4D5E6F7G8H9J0",
  "kind": "draft_response",
  "produced_by": "agent:triage-bot#v3.2",
  "produced_at": "2026-05-17T09:14:55.901Z",
  "task": "tsk_01HZ9YWQ7K3X8M2V4N6P8R0T3B",
  "schema": "https://schemas.example.org/draft-response.v1.json",
  "logical_id": "lgl_01HZ9YX1A2B3C4D5E6F7G8H9J0",
  "instance_id": "art_01HZ9YX1A2B3C4D5E6F7G8H9J0",
  "content": {
    "text": "Hello   thank you for reaching out about order #...",
    "tone": "apologetic",
    "compensation_offered": null
  },
  "citations": [
    {
      "kind": "mcp_tool_call",
      "server": "mcp+https://tools.example.org/orders",
      "tool": "lookup_order",
      "input_hash": "sha256:b2c3…",
      "output_hash": "sha256:d4e5…"
    }
  ],
  "confidence": "0.86",
  "content_hash": "sha256:7f8e9d0c…"
}
```

#### 9.2.1 Artefact identity: `id`, `logical_id`, `instance_id`

An artefact can carry three identifiers:

- `id` (required) is a globally unique handle for this particular artefact
  record. Each new artefact gets a fresh `id`.
- `logical_id` (OPTIONAL) names the thing the artefact is about, and lasts
  from one revision to the next. Two artefacts that share a `logical_id` are
  two versions of the same underlying item, such as one draft response,
  policy statement or recommendation. Producers SHOULD assign a `logical_id`
  on first creation and reuse it on every subsequent revision.
- `instance_id` (OPTIONAL) is a stable handle for one specific version. When
  present, an `instance_id` MUST equal the artefact's `content_hash` or be a
  function of it, with one exception. Implementations that do not need a
  separate instance handle MAY set `instance_id` equal to `id`. Where it comes
  from the content hash, consumers can detect whether two artefacts with the
  same `logical_id` are byte-identical. Where it equals `id`, it says nothing
  of the content.

With these fields a reader of the chain can tell revision, supersession and
override apart. A deployment without them can still trace which artefact
replaced which, through `based_on`, and for tasks through `supersedes` and
`superseded_by`. It cannot tell whether an item is the one somebody approved
last week or a different item with the same shape.

The Coordinator reads no field of a submitted artefact, `id` included. To
tell artefacts apart, for a second `review.request` on an open review or for
`approved_artefact_digest`, it compares the JCS content hash of the whole
artefact, so changing any field makes a different artefact. Higher layers,
such as analytics, dashboards and external indexes, can use `logical_id` and
`instance_id` to project the chain into a version graph.

### 9.3 Standard artefact kinds

The specification defines a small set of standard kinds:

| Kind                | Produced by | Purpose                                              |
|---------------------|-------------|------------------------------------------------------|
| `draft`             | any         | Pre-review content of any sort.                      |
| `decision`          | any         | An approve/reject/override outcome.                  |
| `override`          | human       | A person's modification of an agent's draft.         |
| `abstention`        | any         | A record of declining to decide.                     |
| `escalation`        | any         | A task passed upwards, with its context.             |
| `citation_set`      | any         | A bundle of supporting references.                   |
| `snapshot`          | service     | A serialised workspace state for replay or rollback. |
| `capture_fragment`  | any         | An ad-hoc record produced via `capture.append`.      |

The records the reference coordinators build themselves are the override
record (§9.4), the `snapshot`, whose `produced_by` is the caller of
`control.snapshot`, and the `route_decision` (§9.6). `capture_fragment`
depends on `capture.append`, which is specified and not yet built.

Implementations MAY define additional kinds. For any non-standard kind, the
`schema` field MUST reference a published JSON Schema.

### 9.4 Override artefacts

`decide.override` MUST carry `diff` and `rationale`, and MAY carry
`tags`, `policy_refs`, `logical_id`, `instance_id` and
`intent_preserved`:

```json
{
  "diff": [
    { "op": "replace", "path": "/content/text",
      "value": "I'm sorry for the delay. I've also waived shipping on your next order." }
  ],
  "rationale": "Compensation offered to retain customer per policy CSAT-3.",
  "tags": ["tone-adjustment", "compensation-offered"],
  "policy_refs": ["CSAT-3"],
  "logical_id": "lgl_01HZ9YX1A2B3C4D5E6F7G8H9J0",
  "intent_preserved": true
}
```

The Coordinator applies the diff, which is JSON Patch ([RFC 6902]), to the
artefact under review and stores an override record of `id`, `task_id`,
`reviewer`, `based_on_artefact`, `diff`, `result` (the patched artefact),
`rationale`, `tags`, `policy_refs`, `ts` and the optional fields. In the
diff, a `replace` operation MUST carry `value`, and other members on it are
ignored. A diff that cannot be applied is refused with `-32012`. The
rationale is free text, and the tags are categories the workspace defines,
useful for analysing override patterns over time.

When the artefact under review carries a `logical_id`, the override SHOULD
carry the same `logical_id` and SHOULD set `intent_preserved` to indicate
whether the override changes the underlying intent (`false`, a different
decision) or refines its expression (`true`, the same decision better
delivered). The field is informational, and CHAP does not constrain its
semantics. Without it, a reviewer who edits an agent's draft and one who
replaces the draft with a different decision send envelopes of identical
structure.

`control.supersede` replaces a task. Where the work is versioned, the
successor's artefacts SHOULD carry the same `logical_id` and set
`intent_preserved` accordingly.

An artefact MAY carry an optional `fulfils` field naming the `id` of the
decision it acts on, so that an execution, such as a tool call, can be
traced back to the decision that authorised it.

`fulfils` and `based_on` both express derivation, and they differ in what
they name and in what they prove. `based_on` names the input an override was
derived from, and is reconstructible by replaying the chain. `fulfils` names
the authority an action claims. The producer asserts it, and the Coordinator
does not verify it. An incorrect `fulfils` identifier is a dangling
reference that the chain still verifies, so it MUST NOT be read as evidence
of the same strength as `approved_artefact_digest`, which the Coordinator
checks and refuses on mismatch.

[RFC 6902]: https://www.rfc-editor.org/rfc/rfc6902

### 9.5 Routing hints on artefacts (optional)

An Artefact MAY carry an optional `routing_hints` object that records how it
was produced, with model confidence, model identifier, cost incurred and
latency. `review.depth` reads these signals when they are passed as its
`artefact_routing_hints` parameter, merged over the task's `routing_hints`.
`escalate.auto` reads the task's `routing_hints` alone, and no method reads
a `routing_hints` object inside an artefact. The evidence envelope hash
covers the signals even when `routing/1.0` is not in use.

```json
{
  "routing_hints": {
    "confidence": "0.62",
    "model_id": "careful-draft-v2:2026-05",
    "cost_consumed_usd": "3.40",
    "latency_ms": 2810
  }
}
```

The fields are:

| Field               | Type            | Constraint                                 |
|---------------------|-----------------|--------------------------------------------|
| `confidence`        | decimal string  | in [0, 1], with model-specific calibration |
| `model_id`          | string          | recommended whenever `confidence` is set   |
| `cost_consumed_usd` | decimal string  | non-negative                               |
| `latency_ms`        | integer         | non-negative                               |

`confidence` and `cost_consumed_usd` are fractional, so §5.2 has them
carried as decimal strings, such as `"0.62"`. A JSON number with a
fractional part, such as `0.62`, is rejected at ingress.

Two `confidence: "0.83"` values from different models are not comparable
without calibration data. CHAP recommends restricting routing rules that
consult `confidence` to a single `model_id` or model family.

### 9.6 Route-decision artefacts (informative)

The `routing/1.0` profile defines an additional artefact kind,
`route_decision`, which records the outcome of a routing method call
(`task.route`, `review.depth` or `escalate.auto`). Its schema is in
[`profiles/routing.md`](./profiles/routing.md).

---

## 10. Evidence and audit

### 10.1 Evidence chain

Each workspace maintains a single append-only chain of evidence entries, and
every accepted state-changing CHAP message produces exactly one entry. The
Coordinator also writes some entries itself. It records the lapse of a
whisper, for example, as a `notify.message` from `service:coordinator`.

An entry for an accepted call holds the call under `envelope`. Some calls make
something that the Coordinator gives an id, such as the task a `task.create`
makes, and the call cannot hold that id because it was sent before the id
existed. A Coordinator MAY name what the call made under `made`, beside
`envelope`:

```json
{
  "seq":      6,
  "arrived":  "2026-09-30T09:59:00.000Z",
  "envelope": { /* the accepted task.create, as received */ },
  "made":     { "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N" },
  "prev_hash": "sha256:..."
}
```

`made` holds one id, under a name that says what the call made:

| Name | Methods whose entries hold it |
|---|---|
| `task_id` | `task.create`, `control.supersede` and `escalate.raise` |
| `artefact_id` | `decide.override`, `control.snapshot`, `task.route`, `review.depth` and `escalate.auto` |
| `deliberation_id` | `deliberate.open` |
| `whisper_id` | `whisper.ask` |
| `handoff_id` | `handoff.propose` |

The reference coordinators write `made` from 0.3.7. An entry has none where
the call made nothing with an id, or where the Coordinator that recorded it
does not write the field, so a reader has to allow for entries without it.
Like `seq` and `arrived`, `made` comes from the Coordinator and the hash below
does not cover it. A chain verifies the same with it and without it.

Five methods are not recorded. `workspace.describe`, `audit.read`,
`audit.verify_chain` and `audit.verify_receipt` are read-only, and
`audit.submit_to_scitt` reads the chain and sends it to a transparency
service. A chain that grew when it was read would change the state the read
reports. Verifying a chain would alter the chain that had been verified, and
a recorded submission would leave the receipt attesting a chain one entry
shorter than the log. Implementations MUST NOT record these five methods,
since a Coordinator that records them produces a different chain for the
same sequence of state changes and so fails cross-implementation comparison.

A Coordinator MUST also record a refused call when it is a governed attempt,
meaning that the call is a JSON-RPC request or notification for a method
other than the five above, its `from` names a current member of an existing
workspace, and its refusal is none of the following:

- `-32700`, `-32600` or `-32602` for a malformed or invalid call.
- `-32603` for a fault in the Coordinator.
- `-32070` to `-32073`, the signature and key codes. Most of these mean that
  the sender is not authenticated, so an entry in its name would attribute
  to it a call it may not have made. The same codes answer a key rotation or
  revocation that fails, and those refusals are left off as well. `-32074`,
  which answers a decision whose artefact digest does not match the artefact
  under review, is recorded.
- `-32075` for a signed copy of a call already accepted (below). Its signer
  made that call once, and the log holds it.
- `-32601`, except where the profile gate (§15.4) refuses a method the
  catalogue marks `privileged`. Such a call is an attempt to pull an
  emergency brake the workspace has switched off, and is recorded. A
  `-32601` for a method that does not exist or is not implemented, or for an
  ordinary method the gate refuses, is not recorded.

A refused `workspace.create` or `participant.join` is not recorded. Both run
before the sender has joined or registered a key to check its signature
against, so a refusal of either says nothing reliable about who sent it. A
request that cannot be canonicalised is not recorded either, because it
cannot be hashed. A Coordinator MUST NOT record any other refusal. As with
the reads, a Coordinator that recorded a different set would produce a
different chain for the same calls.

A refusal entry holds the request exactly as it arrived, signature included,
with an `outcome` beside it. The request is under `request`, where the entry
for an accepted call has `envelope`:

```json
{
  "seq":      7,
  "arrived":  "2026-09-30T10:00:00.000Z",
  "request":  { /* the refused call, as received */ },
  "outcome":  { "status": "refused", "code": -32011 },
  "prev_hash": "sha256:..."
}
```

Because the call is under `request`, a reader that replays `envelope` does
not treat the refusal as a call that took effect. The entry takes a `seq`,
`audit_count` counts it and `evidence_head` covers it. A chain written
before refusals were recorded holds none, and reads as it always has.

Which refusal a call receives decides whether it is recorded, so a
Coordinator MUST make these checks in this order and answer with the first
that fails:

1. The request itself, as a JSON-RPC 2.0 call with a non-empty string
   `method`, nested no deeper than 64 levels counting the envelope as the
   first, within the size limit, with `params` an object when present, for a
   method the Coordinator implements, with a canonical form, and naming its
   workspace, where `params` carries `workspace`, with a non-empty string
   (`-32600`, `-32601`, `-32602`).
2. Whether it is a signed copy of a call on the log, either a recorded
   refusal or an accepted call (below).
3. The signature, where the workspace requires signatures under its
   `signature_policy` (§5.2) (`-32070` to `-32073`).
4. Step-up freshness for a privileged method, where it is enforced
   (`-32402`).
5. The profile gate (§15.4).
6. The pause (`-32063`), for every method except `workspace.create`,
   `workspace.describe`, `audit.read`, `participant.join`,
   `participant.leave` and `control.resume`.
7. The method's checks. A `task.create` whose `idempotency_key` has been
   seen is answered here, with the task created under that key.

The list does not say where a caller who is not a member is refused, because
that refusal is never recorded. When a call fails more than one of its
method's checks, this specification does not fix which code answers it, and
two Coordinators can record different codes. The two reference
implementations make each method's checks in the same order.

Every reader of the log holds a copy of each signed call on it, signature
included. A call is signed when it carries a top-level `sig` that is a
string, whether or not the Coordinator requires signatures. Two signed calls
are the same call when what their senders signed, the call without its
`sig`, has the same canonical form, however the signature is encoded.

- A Coordinator MUST answer a signed call that is the same call as a
  recorded refusal with the recorded code and `data.refused_at_seq` set to
  that refusal's `seq`, and MUST NOT evaluate or record it again. Otherwise
  a refused request copied from the log could be sent once the reason for
  the refusal had passed, and take effect in its signer's name.
- A Coordinator MUST refuse a signed call that is the same call as an
  accepted entry with `-32075`, "Accepted at seq N; a signed request takes
  effect once", and `data.accepted_at_seq` set to that entry's `seq`, and
  MUST NOT evaluate or record it. Otherwise an accepted request copied from
  the log could be sent when it applied again, and take effect a second time
  in its signer's name. A reviewer's reject, for instance, applies again
  once the artefact is resubmitted unchanged.

To retry a refused call, a client sends a new request with a new `id`, as
§4.1 requires of every message. A client that is not sure a signed call
arrived may send the same request again, and `-32075` tells it that the call
took effect, and where. Unsigned calls are not compared with the log,
because without a signature anyone can send any call in any name, and each
of their refusals is recorded.

Entries are linked by SHA-256 hashes over the canonical record and the
previous head:

```
entry_n.prev_hash = chain head before entry_n
chain_head        = SHA-256( JCS(record_n) || entry_n.prev_hash )
```

For an accepted call, `record_n` is the recorded envelope. For a refusal it
is the object `{"outcome": outcome_n, "request": request_n}`. The entry's
`seq`, `arrived` and `made` are not part of the record. An entry with no
outcome hashes exactly as it always has. Altering or removing either half of a
refusal breaks the chain, and moving the record under `envelope` leaves an
entry whose `envelope` is not a JSON-RPC call, which §10.2 reports as
malformed.

Every digest is the string `sha256:` followed by 64 lowercase hex
characters. `JCS(record_n)` is the canonical serialisation of the record,
and `prev_hash` is concatenated as its full UTF-8 string form, prefix
included. The genesis entry's `prev_hash` is `sha256:` followed by 64 zeros.

The workspace descriptor publishes the chain head, where there is one, as
`evidence_head`, and the number of log entries as `audit_count`.

### 10.2 Verification

Given the workspace's genesis entry and the current head, any verifier can
replay the chain and confirm that:

1. Each message's signature verifies against the claimed `from`
   Participant's key as of `ts`.
2. Each `prev_hash` matches the recomputed previous entry hash.
3. The `arrived` times are monotonically non-decreasing.
4. No `id` is reused.

`audit.verify_chain` replays the chained entries of the log and checks
item 2. It also checks that each chained entry holds an accepted `envelope`
alone, or a refused `request` with an `outcome` of status `refused` and an
integer code, and that the call it holds is a JSON-RPC 2.0 call with a
string `method`. Any other chained entry is reported as malformed. The
reference implementations do not check items 1, 3 and 4. Range parameters
are declared on the request and honoured by neither implementation. A call
that carries one is refused, since answering for the whole log would
silently widen the question.

A successful replay proves that the entries a verifier holds are internally
consistent. It does not prove that they are complete. A chain that lost
entries, and was then re-linked from an earlier head, verifies exactly as a
chain that never lost any. Every `prev_hash` matches, every signature
verifies, and the result is `ok`.

Detecting absence needs a witness outside the chain, as with any
self-referential hash chain, and `audit-scitt/1.0` provides one. A
transparency-service receipt for an entry is evidence that the entry existed
at a point in time, independent of whatever the Coordinator now holds.
Deployments that need completeness as well as integrity SHOULD anchor
externally, since `audit.verify_chain` alone does not establish
completeness.

In practice, entries are lost when more than one Coordinator instance runs
against a shared store that does not report its version (§10.3).

A workspace MAY enable chaining part-way through its life, in which case
entries written earlier carry no `prev_hash` and lie outside the chain.
Those entries were checked against nothing, so they are evidence neither of
tampering nor of integrity. Coverage of the log MUST therefore be part of
the verdict, and a verifier MUST NOT report a pass over a range it did not
evaluate.

`audit.verify_chain` returns one of three terminal outcomes, and they are
mutually exclusive:

| Outcome | Shape | Meaning |
|---|---|---|
| Broken | JSON-RPC error | The replay contradicted the stored evidence. |
| `not_evaluated` | `status: "not_evaluated"`, `ok: false`, `reason` | Part of the log lies outside coverage. |
| `verified` | `status: "verified"`, `ok: true` | Coverage is complete and the replay passed. |

`ok` MUST be `true` only when `status` is `verified`. A coverage count
reported beside a pass is not sufficient, because a reader under time
pressure takes the pass and does not read the count. Implementations MUST
report the two numbers `entries_checked` and `entries_unchecked`, which MUST
sum to `entries_total`, and `checked_from_seq`, the `seq` of the first
covered entry, or `null` when nothing was covered.

The one defined `reason` is `unchained_prefix`, and further reasons MAY be
added for other mechanisms. A reason adds detail to the verdict and never
modifies it.

`audit.verify_chain` on a workspace that never enabled chaining is refused
outright, because there is no chain to ask about.

### 10.3 Writers

A Coordinator handles one call at a time. It holds workspace state in memory
and computes each chain link from the head it holds, so a call reads and
writes that state across many steps. The Python Coordinator holds a lock for
each call.

A write through `Store.apply` carries the new audit entries and names the
number of entries the Coordinator expects the store to hold for the
workspace already. The reference stores refuse a write that does not match,
and write nothing.

Where the store also reports how many entries it holds for a workspace
(`version`) and loads one workspace (`loadOne`, `load_one`), as the
reference stores do, a Coordinator keeps up with other writers. Before each
call it compares that number with the entries it last wrote for the call's
workspace, and reloads the workspace when they differ, so instances that
share a store take turns.

When another instance writes first, between the check and the write, the
store refuses the later write. The Coordinator then reloads the workspace
and answers the call with `-32603` and `data: {"reason": "store"}`, and the
caller MAY send the call again. It does not run the call again on the
caller's behalf, because the call's handler may have reached outside the
workspace, to a token verifier or a policy hook, and a second run would
reach it twice. The reference SQLite stores wait up to five seconds for
another process's lock before a write fails.

A synchronous write that fails MUST NOT be answered as if it took effect.
The call is answered with `-32603` and `data: {"reason": "store"}`, and the
workspace goes back to what the store holds. While the store cannot be read,
the workspace is held, and calls on it are refused the same way. The audit
listeners hear of an entry once it is written, and the Python Coordinator
calls them after it lets its lock go, so a listener may wait on a call from
another thread.

Work a Coordinator does outside any call, such as a whisper lapse check,
keeps the same rules. It waits for a held workspace, and where the write it
makes fails, nothing it did stands or is announced.

A Coordinator configured with `storeErrors: "log"` (`store_errors="log"` in
Python) keeps the behaviour of earlier releases. It reports the failure,
answers the call as if the write had succeeded, and carries the change in
its next write. A write another instance got to first is still answered as
failed. An asynchronous write that fails after its call was answered is
reported, and the next write carries its change.

When a store implements only `Store.save`, it does not detect a stale write,
because `save` replaces the stored workspace wholesale. A stale instance's
write then replaces a newer one, the entries the other instance wrote are
lost, and the chain is re-linked from the surviving instance's head. The
loss is silent, since `audit.verify_chain` reports `ok` on the result.

Deployments running more than one instance on a store that does not report
its `version` MUST serialise writes above the Coordinator, by partitioning
workspaces across instances so that no workspace is ever written by two, or
by an external lock.

### 10.4 Checkpoints

The Coordinator SHOULD emit periodic checkpoint entries (every 1000 entries
by default) signed with its long-lived key. A checkpoint is a notification
with method `audit.checkpoint` whose params include the current head, the
entry count and the Coordinator's signature over both. Verifiers MAY anchor
checkpoints to external transparency logs.

### 10.5 External anchoring

For deployments requiring stronger tamper-evidence, workspaces MAY
periodically publish their chain head to:

- An internal append-only store with separate access controls.
- A transparency log, such as a Trillian-style Merkle log.
- A third-party notarisation service.

The workspace descriptor's `anchors[]` array refers to the anchors, in a
format specific to each kind. Neither reference coordinator records anchors
or returns `anchors[]` from `workspace.describe`. `audit.submit_to_scitt`
hands its statements or receipts to the caller.

### 10.6 Retention and redaction

Evidence entries are immutable. To remove a message's content (for
compliance, for example), the Coordinator SHALL emit an `audit.redact` entry
that replaces the content of a prior entry with a placeholder while
preserving the entry's hash and signature. Redaction MUST itself be signed
by an admin Participant. The original content is retained only if policy
permits. The fact of redaction is permanent.

---

## 11. Modes

### 11.1 The three modes

Every workspace and every task carries a mode:

- `shadow` output is produced and does not reach external effects. Teams use
  this mode for offline evaluation, regression testing and pre-deployment
  review of agent changes.
- `trial` output reaches a limited audience, either specified observers or a
  percentage of traffic. Where the workspace advertises `modes/1.0`, every
  `trial` task requires review.
- `production` output reaches its intended audience with full effect.

### 11.2 Promotion

Modes form a strict order, `shadow < trial < production`. Promotion moves a
workspace or task forward in this order, and demotion moves it back. Both
transitions are recorded as evidence entries.

A workspace declares a `mode_ceiling`, the highest mode its tasks may carry.
`control.set_mode_ceiling` changes the ceiling in either direction. Neither
reference coordinator checks a role or a policy entry for it, so any member
may call it, subject to step-up where that is enforced (§11.3).

### 11.3 Enforcement

The Coordinator MUST:

- Reject with error `-32040` (`mode_ceiling_exceeded`) any `task.create` or
  `control.supersede` whose mode exceeds the workspace's ceiling.
- Record every mode change as a first-class evidence entry.
- Reject with `-32402` (`step_up_required`) a privileged method,
  `control.set_mode_ceiling` among them, where the Coordinator enforces
  step-up (§6.5) and the caller is a human member, or a member with an OIDC
  binding, whose sign-in does not pass the check of §5.6.

The deployment's delivery layer limits delivery of shadow-mode output to the
`shadow_observers` list the deployment keeps (§15.1).

### 11.4 Per-task overrides

Each task carries a mode. It is set at `task.create`, where it defaults to
the workspace's mode, or on a `control.supersede` successor, where it
defaults to the mode of the task replaced. It MAY be lower or higher than
the workspace's mode, as when a single task runs in `shadow` inside an
otherwise `production` workspace for debugging, and MUST NOT exceed the
`mode_ceiling` in force when the task is created. `escalate.raise` gives the
new task the mode `new_task.mode` names, or else the mode of the task it
escalates, and refuses the escalation with `-32040` when that mode is above
the ceiling in force.

---

## 12. Methods

This section is the method catalogue, and its authoritative machine-readable
form is
[`schemas/profiles/chap-methods.schema.json`](./schemas/profiles/chap-methods.schema.json).

Every method has:

- A namespace, such as `workspace`, `participant` or `task`.
- A type (`request`, `response` or `notification`).
- A list of the scopes required of the caller.
- A privileged flag, set where step-up authentication is required.
- A status, which is `implemented` where a reference coordinator provides
  the method, `spec-only` where it is specified and not yet built, and
  `reserved` for the assignment lifecycle of §12.3.

### 12.1 `workspace.*`

| Method                  | Type         | Privileged | Status      | Description                                |
|-------------------------|--------------|------------|-------------|--------------------------------------------|
| `workspace.create`      | request      | no         | implemented | Create a new workspace.                    |
| `workspace.describe`    | request      | no         | implemented | Return the workspace descriptor.           |
| `workspace.set_profiles`| request      | yes        | implemented | Replace the advertised profile list. Admin only. |
| `workspace.invite`      | request      | yes        | implemented | Invite a Participant, or register keys for a member that holds none in force. Admin only (§6.3.3). |
| `workspace.evict`       | request      | yes        | spec-only   | Remove a Participant.                      |
| `workspace.set_mode`    | request      | yes (for promotions towards production) | spec-only | Change the workspace mode. |
| `workspace.pause`       | request      | yes        | spec-only   | Suspend new task acceptance.               |
| `workspace.resume`      | request      | yes        | spec-only   | Resume operation.                          |
| `workspace.close`       | request      | yes        | spec-only   | Seal the workspace.                        |

### 12.2 `participant.*`

| Method                  | Type         | Privileged | Status      | Description                                |
|-------------------------|--------------|------------|-------------|--------------------------------------------|
| `participant.join`      | request      | no         | implemented | Join a workspace, creating it if absent.   |
| `participant.leave`     | request      | no         | implemented | Leave the workspace.                       |
| `participant.describe`  | request      | no         | spec-only   | Return a Participant's descriptor.         |
| `participant.announce`  | notification | no         | spec-only   | A Participant announces presence/availability. |
| `participant.heartbeat` | notification | no         | spec-only   | Periodic liveness signal.                  |
| `participant.rotate_key`| request      | yes        | implemented | Replace signing key (signed with old key). |
| `participant.revoke_key`| request      | yes        | implemented | Mark a key compromised. Revoking another member's key requires the admin role. |

### 12.3 `task.*`

| Method               | Type         | Privileged | Status     | Description                                   |
|----------------------|--------------|------------|------------|-----------------------------------------------|
| `task.create`        | request      | no         | implemented | Open a task and assign it.                    |
| `task.update`        | request      | no         | implemented | Move a task between states, with an optional progress note. |
| `task.complete`      | request      | no         | implemented | Submit a completed task with its artefact.    |
| `task.assign`        | request      | no         | reserved   | Propose a task to an assignee.                |
| `task.accept`        | response     | no         | reserved   | Accept an assignment.                         |
| `task.decline`       | response     | no         | reserved   | Decline an assignment.                        |
| `task.start`         | notification | no         | reserved   | The assignee has begun work.                  |
| `task.progress`      | notification | no         | reserved   | Progress update.                              |
| `task.describe`      | request      | no         | reserved   | Return a task's current state.                |

The six reserved methods belong to a finer-grained assignment lifecycle that
no implementation provides. A conforming implementation MUST NOT be expected
to answer them, and the state machine in §8.1 does not use them.

`task.create` accepts an optional `idempotency_key`, so an at-least-once
transport can retry safely. When a repeat carries a key already seen in the
workspace, it returns the original task, and no duplicate is created or
recorded. A signed repeat that is the same request, `id` included, is
answered with `-32075` before the key is read (§10.1), and its
`data.accepted_at_seq` names the entry that created the task. Keys are not
part of the task descriptor. The Coordinator keeps a bounded map of recent
keys for each workspace.

An `idempotency_key` of `__proto__`, `constructor` or `prototype` MUST be
refused with `-32602`. A key map held in a JavaScript object reads those
names from the object itself and keeps no key named `__proto__`, so a retry
carrying one could make a second task.

### 12.4 `review.*`

| Method               | Type         | Privileged | Status      | Description                                   |
|----------------------|--------------|------------|-------------|-----------------------------------------------|
| `review.request`     | request      | no         | implemented | Ask one or more reviewers to evaluate an artefact. |
| `review.acknowledge` | request      | no         | implemented | Reviewer signals they have begun review.      |

### 12.5 `decide.*` / `abstain.*` / `escalate.*`

| Method               | Type         | Privileged | Status      | Description                                   |
|----------------------|--------------|------------|-------------|-----------------------------------------------|
| `decide.approve`     | request      | no         | implemented | Approve a draft as-is.                        |
| `decide.reject`      | request      | no         | implemented | Reject a draft with a reason.                 |
| `decide.override`    | request      | no         | implemented | Approve a modified version and produce an override artefact. |
| `abstain.declare`    | request      | no         | implemented | Decline to decide, and flag the task for escalation. |
| `escalate.raise`     | request      | no         | implemented | Pass a task upwards, with its context.        |

### 12.6 `whisper.*` / `capture.*`

| Method               | Type         | Privileged | Status      | Description                                   |
|----------------------|--------------|------------|-------------|-----------------------------------------------|
| `whisper.ask`        | request      | no         | implemented | Interrupt with a quick question that has a deadline. |
| `whisper.answer`     | request      | no         | implemented | Answer a whisper.                             |
| `capture.append`     | request      | no         | spec-only   | Append an ad-hoc fragment (note, tag, link) to a task. |

### 12.7 `handoff.*`

| Method               | Type         | Privileged | Status      | Description                                   |
|----------------------|--------------|------------|-------------|-----------------------------------------------|
| `handoff.propose`    | request      | no         | implemented | Propose transferring work to another participant. |
| `handoff.accept`     | request      | no         | implemented | Accept a handoff.                             |
| `handoff.decline`    | request      | no         | implemented | Decline a handoff.                            |

### 12.7a `routing.*` (profile `routing/1.0`)

| Method            | Type    | Privileged | Status      | Description                                       |
|-------------------|---------|------------|-------------|---------------------------------------------------|
| `task.route`      | request | no         | implemented | Pick an assignee from candidates given `routing_hints`. Produces a `route_decision` artefact. |
| `review.depth`    | request | no         | implemented | Decide review depth (`skip` / `spot_check` / `full`). Produces a `route_decision` artefact. |
| `escalate.auto`   | request | no         | implemented | Evaluate auto-escalation rules and report the target when one fires. The task is unchanged. |

These methods are only present when the workspace advertises `routing/1.0`
in `workspace.describe.profiles`. They read the optional `routing_hints` on
Tasks (§8.4), and `review.depth` also takes the artefact signals of §9.5 as
a parameter. Each records its decision as a `route_decision` artefact, held
in the workspace under the identifier returned to the caller. The evidence
chain holds the request, and the selected assignee, review depth and
escalation target are not written to it.
[`profiles/routing.md`](./profiles/routing.md) specifies the full profile.

### 12.8 `notify.*`

| Method               | Type         | Privileged | Status      | Description                                   |
|----------------------|--------------|------------|-------------|-----------------------------------------------|
| `notify.message`     | notification | no         | spec-only   | Generic free-text message between participants. |
| `notify.alert`       | notification | no         | spec-only   | High-priority alert with a severity field.    |

### 12.9 `deliberate.*`

| Method               | Type         | Privileged | Status      | Description                                   |
|----------------------|--------------|------------|-------------|-----------------------------------------------|
| `deliberate.open`    | request      | no         | implemented | Open a multi-party thread with a decision rule. |
| `deliberate.comment` | notification | no         | implemented | Add a comment to an open deliberation.        |
| `deliberate.vote`    | request      | no         | implemented | Cast a vote (yea/nay/abstain, optional weight). |
| `deliberate.close`   | request      | no         | implemented | Close the deliberation and compute the outcome by its rule. |

### 12.10 `control.*`

| Method               | Type         | Privileged | Status      | Description                                   |
|----------------------|--------------|------------|-------------|-----------------------------------------------|
| `control.pause`      | request      | yes        | implemented | Pause a task, a participant or the whole workspace (`scope`). |
| `control.resume`     | request      | yes        | implemented | Resume a paused task, participant or workspace (`scope`). |
| `control.cancel`     | request      | yes        | implemented | Cancel a task (terminal).                     |
| `control.supersede`  | request      | yes        | implemented | Replace a task with another (terminal).       |
| `control.snapshot`   | request      | yes        | implemented | Produce a workspace snapshot artefact.        |
| `control.rollback`   | request      | yes        | implemented | Roll back to a prior snapshot.                |
| `control.set_mode_ceiling` | request | yes       | implemented | Change the workspace's mode ceiling.          |

### 12.11 `audit.*`

| Method               | Type         | Privileged | Status      | Description                                   |
|----------------------|--------------|------------|-------------|-----------------------------------------------|
| `audit.read`         | request      | no         | implemented | Read a range of evidence entries, accepted and refused (§10.1). |
| `audit.verify_chain` | request      | no         | implemented | Replay the hash chain and report coverage (§10.2). |
| `audit.submit_to_scitt` | request   | no         | implemented | Build SCITT statements, and submit them where a submitter is configured. |
| `audit.verify_receipt` | request    | no         | implemented | Verify a SCITT receipt through the configured hook. |
| `audit.verify`       | request      | no         | spec-only   | Verify the chain over a range.                |
| `audit.checkpoint`   | notification | no         | spec-only   | Coordinator-emitted checkpoint.               |
| `audit.redact`       | request      | yes        | spec-only   | Redact a prior entry (preserves hash).        |
| `audit.export`       | request      | yes        | spec-only   | Export the chain in a portable format.        |

---

## 13. Error model

### 13.1 Error object

Error responses carry an `error` object:

```json
{
  "code": -32402,
  "message": "Step-up authentication required",
  "data": { "window_sec": 300, "age_sec": 1200 }
}
```

### 13.2 Error code ranges

Error codes follow JSON-RPC conventions with CHAP-specific extensions:

| Range                      | Meaning                                     |
|----------------------------|---------------------------------------------|
| -32700, -32600 to -32603   | JSON-RPC 2.0 standard errors                |
| -32010 to -32099           | Profile errors, one decade per profile      |
| -32400 to -32499           | Identity profile errors                     |
| -32500 to -32599           | Routing and policy errors                   |
| -32900 to -32999           | Implementation-defined                      |

The JSON-RPC specification fixes its band, and CHAP does not reuse it. Each
profile owns one decade, and a code identifies the profile that allocated
it. Core methods also return codes from profile decades. They answer with
`-32011` from `review/1.0`, `-32040` from `modes/1.0` and `-32063` from
`control/1.0`. The key methods return the `security-signed/1.0` codes, and
`participant.join` returns the identity codes. The decades are:

| Decade   | Profile              | Decade   | Profile              |
|----------|----------------------|----------|----------------------|
| -3201x   | `review/1.0`         | -3206x   | `control/1.0`        |
| -3202x   | `whisper/1.0`        | -3207x   | `security-signed/1.0`|
| -3203x   | `deliberation/1.0`   | -3208x   | `audit-scitt/1.0`    |
| -3204x   | `modes/1.0`          | -3240x   | `identity-oidc/1.0`  |
| -3205x   | `handoff/1.0`        | -3241x   | `identity-vc/1.0`    |
|          |                      | -3251x   | `routing/1.0`        |

### 13.3 Standard error codes

The five JSON-RPC 2.0 codes carry their standard meanings:

| Code   | Symbol             | Meaning                                     |
|--------|--------------------|---------------------------------------------|
| -32700 | `parse_error`      | Invalid JSON.                               |
| -32600 | `invalid_request`  | Not a JSON-RPC 2.0 call with a non-empty string `method`, or nested deeper than 64 levels, or larger than `max_envelope_bytes`. |
| -32601 | `method_not_found` | Unknown method, or one whose owning profile the workspace does not advertise (§15.4). |
| -32602 | `invalid_params`   | Params missing or ill-typed, or a call the current state rules out (unknown workspace or task, illegal transition, terminal task, broken chain). Never recorded (§10.1). |
| -32603 | `internal_error`   | Implementation defect, or a write the store did not take. The error carries no text from the fault, because that text can name a path, a query or another workspace's data. The Coordinator reports the fault to its operator. |

Every other code belongs to the profile that defines it (§13.2), and each
profile's error table is authoritative. The tables are in
`profiles/review.md` §5, `profiles/whisper.md` §6,
`profiles/deliberation.md` §5, `profiles/modes.md` §6, `profiles/handoff.md`
§6, `profiles/control.md` §6, `profiles/security-signed.md` §7,
`profiles/audit-scitt.md` §8, `profiles/identity-oidc.md` §8,
`profiles/identity-vc.md` §8 and `profiles/routing.md` §3 to §5.

Implementations MUST use the codes their profiles define, MUST NOT reuse the
JSON-RPC band, and MAY define implementation-specific codes in the -32900
range.

---

## 14. Transports

CHAP's semantics are the same on every transport. A binding says how
envelopes are serialised onto a specific one.

### 14.1 Common requirements

For all transports:

- The wire encoding is UTF-8 JSON.
- TLS 1.3 or later is REQUIRED in production.
- The transport MUST preserve message boundaries (each envelope is a
  discrete unit).
- The transport SHOULD support back-pressure or rate limiting.
- The transport MUST NOT alter the envelope content (no transport-level
  framing that mutates the JSON).

### 14.2 WebSocket binding (RECOMMENDED)

The WebSocket binding uses `wss://` URLs and the subprotocol identifier
`chap.v1`, and each WebSocket frame contains exactly one envelope. Opening
the connection requires an `Authorization` header carrying the OIDC ID token
or service credential.

> The reference implementations use plain HTTP POST. A WebSocket reference
> binding is planned for a future revision.

### 14.3 HTTP+SSE binding (RECOMMENDED)

The binding has two endpoints:

- `POST /chap` submits a single envelope. It returns the Coordinator's
  acknowledgement (a `response` envelope) in the HTTP response body.
- `GET /chap/events` is a Server-Sent Events stream of the envelopes
  addressed to the authenticated participant. Each event's `data:` field is
  a single envelope, and its `id:` field carries the envelope's `id`.

A page in a browser can reach a server on the same machine or network,
so before it reads a call the server MUST refuse:

- a request whose `Host` header is none of the server's names, with `421`.
  The server's names are its loopback names on the port it listens on, the
  address it listens on, and any the deployment gives it for a proxy in
  front. A page served under a name that resolves to the server's address
  arrives with that name, and is refused.
- a request whose `Origin` header names a host other than those, or names no
  host, with `403`. A client that is not a browser sends no `Origin`.
- a `POST /chap` whose `Content-Type` is not `application/json`, with `415`.
  A browser sends a cross-site `text/plain` or form POST without asking the
  server first.

The answer to a refused request is not an envelope, and the call is not
recorded. The reference servers take further names from
`CHAP_ALLOWED_HOSTS`, a comma-separated list of `host:port` names.

The playground at [`reference/playground/`](./reference/playground/) serves
JSON-RPC on `POST /rpc` and a demonstration stream on `GET /events`. It does
not implement this binding, and it makes the same three checks.

### 14.4 HTTP polling binding

This binding is a fallback for clients that cannot maintain a persistent
connection:

- `POST /chap` submits an envelope, as in §14.3.
- `GET /chap/inbox?since=<cursor>` returns all envelopes addressed to the
  authenticated participant since the cursor.

Polling intervals SHOULD NOT exceed 5 seconds in production.

### 14.5 Message broker bindings (NATS, Kafka, RabbitMQ)

For broker-based deployments, the binding rules are:

- Each workspace has one subject, topic or queue, plus one per Participant
  for direct-addressed messages.
- The message payload is the envelope JSON.
- The broker's message ID MUST match the envelope's `id`.
- Broker-level retention does not replace the CHAP evidence chain. The
  Coordinator appends evidence regardless of broker durability.

---

## 15. Security considerations

This section summarises the security requirements normative to this
specification. The full threat model is in [SECURITY.md](./SECURITY.md).

### 15.1 Mandatory protections

Each protection falls to the Coordinator, to a profile the workspace
advertises, or to the deployment.

A conformant Coordinator MUST:

1. Order the chain by acceptance, whatever the sender's clock says. Record
   arrival, assign a sequence, and link each entry to the one before. A
   sender-declared timestamp that goes backwards is an operational signal,
   described in [SECURITY.md](./SECURITY.md#sender-declared-timestamps).
2. Record every accepted operation on the chain, and the refused calls §10.1
   names. The five methods §10.1 names as unrecorded are the exception.
3. Refuse a method whose owning profile the workspace does not advertise
   (§15.4). At `workspace.create`, add `security-signed/1.0` or an identity
   profile where the Coordinator enforces it and the request omits it, and
   refuse a request advertising an identity profile whose verifier is not
   configured (§6.5).
4. Enforce the authorisation the workspace holds, which is membership where
   a profile requires it, and the role checks the method defines. A
   `required_scope` is declared per method in the catalogue and is not yet
   enforced by either reference coordinator. Treat it as descriptive until
   it is.
5. Enforce the mode ceiling, refusing a `task.create` or `control.supersede`
   above it with `-32040`, and record every mode change on the chain.
6. Generate `id` values as cryptographically random ULIDs outside test mode.

A profile turns these on, and §6.5 ties advertising a profile to enforcing
it at `workspace.create`:

7. Under `security-signed/1.0`, verify every signature before accepting a
   message into the chain, and refuse a message that does not verify,
   wherever the workspace advertises the profile or the Coordinator is
   configured to require signatures. `workspace.create` and
   `participant.join` are exempt, since they run before the sender has a
   registered key, and so are the unsigned calls of agent members where the
   workspace's `signature_policy` is `"humans"` (§5.2). Refuse with `-32602`
   a join that brings no key from a participant that signs (§5.2), and with
   `-32011` a `workspace.set_profiles` that would stop advertising the
   profile.
8. Under `identity-oidc/1.0`, verify the OIDC token a `participant.join`
   presents, refuse one that does not verify (`-32403`), refuse one that
   does not bind to the joining participant (`-32404`, §5.4), and pin its
   `cnf.jwk`, or the key its `nonce` names, as the member's key. Where a
   token verifier is configured, refuse a person's join that carries no
   token (`-32403`), and record a token as its digest (§5.4).

Step-up is a Coordinator option, independent of the advertised set (§6.5).
Where it is on, a human member, or one with an OIDC binding, whose sign-in
does not pass the check of §5.6 is refused a privileged method with `-32402`.

A Coordinator library has no transport or delivery layer in which to do the
rest. The deployment MUST:

9. Use TLS 1.3 or later for every production transport.
10. Refuse, on the HTTP binding, a call under a host name or from an origin
    that is not the server's, and a `POST /chap` that is not
    `application/json`, before the call is read (§14.3).
11. Filter delivery of shadow-mode output to a `shadow_observers` list the
    deployment keeps, since neither reference coordinator stores one. A
    Coordinator answers the caller who asked. The delivery layer decides
    which participants are notified of what, and neither reference
    coordinator implements one.

### 15.2 Recommended protections

Conformant implementations SHOULD:

1. Use ephemeral signing keys for human Participants, bound via OIDC.
2. Use workload identities (SPIFFE, mTLS, OIDC client credentials) for
   agents and services.
3. Anchor chain heads to an external transparency log.
4. Rate-limit each Participant.
5. Apply per-method timeouts and reject stale requests.
6. Use mutual TLS for service-to-service transports.

### 15.3 Confidentiality

CHAP does not encrypt artefact content in the evidence chain.
Sensitive content SHOULD be:

- Referenced by URI (with content held in a separately access-controlled
  store), and the URI's hash committed in the artefact, or
- Replaced inline with the content hash and a short summary.

Encrypted log content is planned as a Draft profile after 1.0
([ROADMAP.md](./ROADMAP.md)).

### 15.4 Threat model

This section gives the threats CHAP defends against, the protocol's
countermeasures for each, and what it leaves out of scope.

In a replay, an adversary captures a previously valid envelope and
re-injects it into the chain. Each entry carries the arrival time and
sequence the Coordinator assigns, whatever the sender's `ts` says. Signed
copies are never evaluated, since a copy of a recorded refusal is answered
with that refusal and a copy of an accepted call is refused with `-32075`
(§10.1). When a `task.create` repeats a seen `idempotency_key`, it returns
the original task. An unsigned copy of an accepted call is evaluated as a
new call and, if still valid, takes effect and is recorded again, since
without a signature nothing ties it to its sender. Rejecting an envelope
`id` on second observation is a deployment-level defence, described in
[SECURITY.md](./SECURITY.md#envelope-id-replay). Neither reference
coordinator keeps a seen-id set.

In a downgrade, an adversary forces capability negotiation in
`workspace.describe` to advertise fewer profiles than both peers support,
hoping to suppress a defensive profile such as `security-signed/1.0` or
`audit-scitt/1.0`. The advertised set is on the log, where the
`workspace.create` call sets the first list and each change is a recorded
`workspace.set_profiles` call, which needs the admin role. A workspace that
advertises `security-signed/1.0` cannot stop, because the call that would
remove it is refused with `-32011`, and recorded. `workspace.create` is
never signature-checked, and `workspace.set_profiles` can otherwise narrow
or widen the set, so a relying party SHOULD read the set's history from the
log. Deployments concerned about downgrade SHOULD treat the profile set as
policy, under which any participant whose `participant.join` declares a
lower profile set than the workspace's mandatory minimum MUST be refused. No
field of `participant.join` declares one yet.

Capability confusion across profiles arises when two profiles define methods
with similar names and different security properties, such as
`decide.override` in `review/1.0` and a hypothetical `decide.override` in a
forked profile. Methods are therefore namespaced (`namespace.verb`), and a
Coordinator MUST refuse a method whose owning profile is not in the
workspace's advertised set, except for Core methods and the reads named in
§6.5.

The rule is per method, because several namespaces span profiles.
`workspace` covers Core, `modes` and `control`, and `audit` covers Core and
`audit-scitt`. `task`, `review` and `escalate` each straddle their home
profile and `routing`. The `since` field on each entry in
[`chap-methods.schema.json`](./schemas/profiles/chap-methods.schema.json)
declares which profile owns the method.

The refusal is `-32601` with the message an unknown method receives. Both
reference coordinators add `data: {"profile": …, "advertised": [...]}` to
it, and nothing to an unknown method, so any caller can tell the two apart.
When this profile gate refuses a privileged method, a member's attempt is
also recorded (§10.1).

Key rotation happens mid-chain, when a participant replaces a signing key
through the Core method `participant.rotate_key`, naming `old_kid` and
`new_jwk`. Where signatures are required the call MUST be signed with the
old key, and is refused with `-32073` otherwise. Verifiers walking the chain
MUST treat the post-rotation entries as signed by the new key only after the
rotation event itself has been verified by the old key. A rotation event
MUST NOT retroactively re-sign earlier entries.

An evidence chain forks when two Coordinators serve the same workspace under
a network partition. Each accepts envelopes into its local chain head, and
when the partition heals the chains have diverged. CHAP's evidence chain is
per-workspace and per-Coordinator, and the protocol does not provide a
Byzantine fault tolerant consensus layer. Deployments that require
continuity through partition MUST run a single logical Coordinator with HA
replication that preserves chain linearity. Neither the chain nor
`audit.verify_chain` detects a fork, because each branch verifies by itself.
Deployments SHOULD anchor chain heads to an external transparency log via
`audit-scitt/1.0` to make fork detection independent of the Coordinators
themselves.

A compromised Coordinator is under an adversary's control, and may attempt
to forge entries, suppress entries or rewrite history. Participant
signatures exist only under `security-signed/1.0`. Where it is in force,
each call is signed by the participant that sends it, so the Coordinator
cannot forge a call from a participant whose key it does not hold. That
protects only a verifier that knows the members' keys from outside the
Coordinator, which keeps the key list itself. Even then `workspace.create`
and `participant.join` are never verified, so a compromised Coordinator can
forge joins.

A participant that keeps a record of what it sent can show that a call was
suppressed. When a Coordinator rewrites history it can recompute every
`prev_hash` and the head (§10.2), so only a head published or anchored
outside its control, such as a SCITT receipt's witnessed root, shows the
rewrite. A Coordinator that is the sole signer of receipts can equivocate by
showing different readers different histories. Deployments defending against
this MUST use `audit-scitt/1.0` with an externally operated transparency
service whose witnesses are not under the same administrative control as the
Coordinator.

Identity confusion arises when a participant adopts a Participant URI that
resembles another's. Participant URIs in the `human:`, `agent:` and
`service:` namespaces MUST be bound to a verified identity (OIDC subject
claim or VC subject DID) before being admitted to a workspace via
`participant.join`. The binding is recorded in the participant descriptor
and signed. Both reference coordinators refuse a URI whose scheme is not the
participant's type (§5.1), and a person's join without a credential where a
verifier is configured and the workspace advertises its identity profile
(§5.4). Neither requires a verified identity of an agent or a service, or
signs a descriptor. Until milestone 0.6, deployments authenticate those
joins at the transport.

CHAP does not defend against:

- A Participant who chooses to lie within the schema, such as a person who
  clicks Approve having not read the artefact, or an agent that hallucinates
  a citation.
- The content of artefacts. The protocol carries opaque content, and
  semantic integrity is the deploying application's concern.
- Side-channel inference on `routing_hints` or other metadata.
- Denial of service at the transport layer, which the underlying transport's
  controls handle.

---

## 16. Composition with MCP and A2A

CHAP works alongside MCP and A2A, and replaces neither.

### 16.1 MCP composition

When an agent calls an MCP tool, the CHAP artefact it produces cites the
call. The reference helpers (`wrapMcpToolCall`, `wrap_mcp_tool_call`) write
a citation of kind `mcp_tool_call` with `server` (an identifier the caller
supplies), `tool`, `input_hash` and `output_hash`, each hash being SHA-256
over the JCS form. They also place the arguments and result in the task, so
both bodies enter the evidence chain beside the hashes. A deployment that
must keep bodies off the chain writes the citation itself and omits them.

Where the bodies are kept off the chain, a verifier with access to the MCP
server's audit log can reconstruct the full input and output and confirm
that they match the hashes. A verifier without that access still has
cryptographic proof of which tool was called, and that the recorded inputs
and outputs have not been altered.

[`integrations/CHAP-with-MCP.md`](./integrations/CHAP-with-MCP.md) describes
the full pattern.

### 16.2 A2A composition

When work crosses an organisational boundary, an A2A bridge service
participates in both protocols. Inside the local CHAP workspace, the bridge
appears as `service:bridge@example.org`. It accepts CHAP tasks, forwards
them over A2A, returns the result as a CHAP artefact, and cites
`remote_agent`, `sent_hash` and `received_hash`. The reference helpers
(`wrapA2aMessageExchange`, `wrap_a2a_message_exchange`) record both messages
and no correlation IDs.

[`integrations/CHAP-with-A2A.md`](./integrations/CHAP-with-A2A.md) describes
the full pattern.

### 16.3 CHAP as MCP server / A2A agent

Sections 16.1 and 16.2 describe outward composition, in which a CHAP
workspace cites external MCP or A2A events. Composition also runs inward. A
CHAP Coordinator MAY present itself as an MCP server or an A2A agent, with
every CHAP method exposed as a tool (MCP) or skill (A2A). MCP clients or A2A
orchestrators then drive the workspace directly.

Inward composition is a transport binding and does not change the wire
format. A Coordinator produces byte-identical audit chains for the same
envelope sequence whether or not it exposes an inward MCP or A2A interface.
The inward adapters packaged in this repository, in both languages, target MCP
2026-07-28 and A2A 1.0, and continue to serve MCP 2025-11-25 and A2A 0.3
clients. Implementation notes are in
[`integrations/CHAP-with-MCP.md`](./integrations/CHAP-with-MCP.md) §10 and
[`integrations/CHAP-with-A2A.md`](./integrations/CHAP-with-A2A.md) §8.

---

## 17. Conformance

### 17.1 Levels

CHAP defines two implementable conformance levels in the current draft,
Minimal and Recommended, and one planned level, Full. An implementation MAY
claim a level only against the method set it has implemented and exercised
against the test vectors in
[`conformance/test-vectors.md`](./conformance/test-vectors.md). A claim
against a method declared but not implemented is non-conformant.

#### Minimal

An implementation conforms at the Minimal level if it:

- Implements the envelope format and schema validation.
- Implements Ed25519 signing and JCS canonicalisation.
- Implements the hash-chained evidence log.
- Implements at least one transport binding.
- Implements `workspace.describe`, `participant.describe`,
  `task.create`, `task.update`, `task.complete`, `review.request`,
  `decide.approve`, `decide.reject`, and `audit.read`.
- Enforces the mandatory protections of §15.1.

#### Recommended

A Recommended implementation additionally:

- Implements `decide.override`, `abstain.declare`, `escalate.raise`,
  `handoff.*`, `whisper.*`, `capture.append`, `audit.verify`, and
  the full `control.*` namespace.
- Implements OIDC-bound human identity (§5.4).
- Implements at least two transports.
- Implements MCP composition (§16.1).
- Publishes a method-role policy document.

#### Full (planned)

The Full level is reserved for a future revision of this specification.
Reaching Full requires:

- Implementation of all methods in the catalogue, including the
  profile-defined methods marked `spec-only`.
- A2A composition (§16.2).
- External evidence anchoring via `audit-scitt/1.0`.
- Successful execution of the published interop test suite against a second,
  independently authored implementation.

Both coordinators and a standalone TypeScript server pass the harness.
The two coordinators in this repository share authorship, so no
implementation can correctly claim the Full level under this revision.
Implementations that already meet the technical requirements above are
welcome to publish a Recommended attestation and a list of the additional
methods they implement. Promotion to Full will open once the interop tests
of §17.3 are in place.

### 17.2 Self-attestation

Implementations MAY self-attest a conformance level by publishing a
conformance statement listing the implemented methods, transports and
protections. The template is
[`conformance/conformance-checklist.md`](./conformance/conformance-checklist.md).
The attestation MUST state which methods are implemented and which are only
declared. Consumers SHOULD treat a method named in the catalogue but not in
the attestation as unavailable in that implementation.

### 17.3 Interop testing

A formal interop test suite is in draft. The test vectors in
[`conformance/test-vectors.md`](./conformance/test-vectors.md) provide
canonical input/output pairs for signing, canonicalisation and evidence
chaining that every implementation MUST reproduce exactly.
[`conformance/harness/`](./conformance/harness/) holds a harness that runs
tests against a live endpoint. A full interoperability test suite, covering
end-to-end method exchange between two implementations under both
Coordinator-mediated and peer topologies, is planned alongside the Full
conformance level.

---

## 18. IANA considerations

This specification requests IANA registration of:

- The URI scheme prefixes `human:`, `agent:`, `service:`, `group:` and
  `workspace:`, under the provisional URI scheme registry.
- The media type `application/chap+json`, for envelopes.
- The WebSocket subprotocol `chap.v1`, in the WebSocket Subprotocol Name
  Registry.

CHAP needs no new OIDC confirmation method, since it reuses the existing
`cnf.jwk` claim from RFC 7800. Registrations will be filed when the
specification reaches Last Call.

---

## Appendix A: Normative references

- [RFC 2119] Key words for use in RFCs.
- [RFC 8174] Ambiguity of uppercase vs lowercase in RFC 2119 key words.
- [RFC 7517] JSON Web Key (JWK).
- [RFC 7800] Proof-of-Possession Key Semantics for JWTs.
- [RFC 8032] Edwards-Curve Digital Signature Algorithm (EdDSA).
- [RFC 8785] JSON Canonicalization Scheme (JCS).
- [RFC 6902] JavaScript Object Notation (JSON) Patch.
- [RFC 9449] OAuth 2.0 Demonstrating Proof of Possession (DPoP).
- [ULID Specification](https://github.com/ulid/spec).

## Appendix B: Informative references

- Model Context Protocol, https://modelcontextprotocol.io
- Agent-to-Agent (A2A) Protocol, https://a2a.dev
- OpenID Connect Core 1.0, https://openid.net/specs/openid-connect-core-1_0.html
- SPIFFE, https://spiffe.io
