# Security policy and threat model

This document says what CHAP and its coordinators protect, what they expect a
deployment to provide and what they leave open. Section 7 says how to report a
vulnerability.

---

## 1. About this document

This is the one threat model for CHAP, released with the specification under
the same version tags. [SPECIFICATION.md](./SPECIFICATION.md) §15 states the
security requirements and points here.

The threat model covers the two coordinators in this repository, the
TypeScript package `@brightbeamai/chap-coordinator` in
[`packages/coordinator`](./packages/coordinator/) and the Python package
`chap-coordinator` in [`packages/coordinator-py`](./packages/coordinator-py/).
Every statement holds for both unless it says otherwise. A differential fuzzer
in CI sends both the same generated calls, signed and unsigned, and fails the
build if their answers or their chain heads differ. It leaves out the modes
and SCITT profiles.

What follows describes the 0.3 releases. Each behaviour that is new in 0.3.0
is marked (0.3.0), and (0.3.4), (0.3.5) and (0.3.6) mark later ones. Where the
specification describes something neither coordinator builds, this document
says so, and [ROADMAP.md](./ROADMAP.md) names the milestone that closes each
gap.

Option names are given in their TypeScript form. The Python options have the
same names in snake case, such as `require_signatures`.

---

## 2. Assumptions and deployment duties

### Assumptions

- The network can be observed and altered, and transport security comes from
  the deployment.
- Participants can be compromised one at a time. With signatures required, a
  stolen key acts in one member's name, in the workspaces that hold it, until
  it is revoked.
- The coordinator and its store are trusted for the order and completeness of
  the log. Whoever runs the coordinator, or can write to its store, can drop,
  reorder, rewrite or withhold entries and recompute the chain to match.
  Signatures limit what they can forge, since a signed call cannot be altered,
  and a new one cannot be made, without the signer's key. That protection
  holds for a verifier who knows the members' keys from a source outside the
  coordinator, because the coordinator keeps the list of keys itself.
- Identity providers and verifier hooks are trusted. Whatever a verifier hook
  accepts is recorded as given.

### What the deployment supplies

Both coordinators are libraries. An application passes each request to
`dispatch` and returns the answer over its transport, and the coordinator
authenticates no caller and delivers nothing to other participants. The MCP
and A2A adapters leave authentication to the transport, and the servers under
`reference/` add none. The deployment supplies:

- TLS 1.3 or later on every production transport (SPECIFICATION.md §15.1).
- Caller authentication, and a check that the `from` of each call names the
  caller who sent it. The check covers `participant.join`, whose sender the
  coordinators never verify.
- Delivery, which settles who sees which output. It is the deployment's job to
  deliver shadow-mode output only to the workspace's `shadow_observers`
  (SPECIFICATION.md §15.1).
- Rate limits and timeouts for each participant.
- Storage, with a single coordinator writing each workspace (SPECIFICATION.md
  §10.3).
- Verifier hooks for identity tokens, credentials and SCITT receipts, and a
  SCITT submitter, where the deployment uses those profiles.

The desk servers, `@brightbeamai/chap-server` and `chap_coordinator.server`,
supply part of this list for the projects `create-chap-app` generates (0.3.5).
They check `Host` and `Origin`, take JSON only, and admit to their workspace
only the members `chap.config.json` names. A call for any other workspace is
refused (0.3.6).

Where signatures are required and nobody signs in at an identity provider, a
person's first join needs the enrolment code the server prints at start. A
program that cannot read the server's console or the project's `data/` then
cannot take a person's name before they open the desk. The enrolment code is
no boundary against a program that runs as the same user as the person, such
as a coding agent with a shell, since that program reads `data/` and can
change `chap.config.json`. Against such a program, pin the reviewers' keys, as
the code gate's trust policy does, or run the agent as another user.

Where people sign in at an identity provider, the Node desk server starts only
where every call is signed, the agent's included, and only on a store created
to sign people in. Its read API then answers a person signed in at the desk,
or a member whose key signs the read.

Each protection in the coordinator is off until it is configured:

| Protection | Option | Default |
|---|---|---|
| Signature verification | `requireSignatures`, or `security-signed/1.0` in a workspace's profiles | Off |
| Hash chain | `enableChain`, or `audit-scitt/1.0` in a workspace's profiles | Off |
| Step-up on privileged methods | `enforceStepUp` | Off |
| Membership for `workspace.describe` and `audit.read` | `requireReadMembership` | Off |
| Identity verification at join | `verifyOidcToken`, `verifyVc` | None |

With every option at its default, anyone who can reach the coordinator can
join any workspace in any role but `admin`, act in any member's name and read
any workspace's log.

### Threats and what answers them

| Threat | What answers it | Conditions and gaps |
|---|---|---|
| A call made in another member's name | Signature verification against the member's registered keys. An MCP server built with `participant` makes every call as that member (0.3.4). | Needs `requireSignatures`, and control over who joins under which name (section 4) |
| A captured call sent again | A signed copy of an accepted call is refused with `-32075` (0.3.5), and a signed copy of a recorded refusal is answered with that refusal (0.3.0). A repeated `task.create` idempotency key returns the first task. Each entry carries the `seq` and `arrived` the coordinator assigns. | An unsigned copy of an accepted call is evaluated again ([Envelope id replay](#envelope-id-replay)) |
| A review settled by whoever made the work | The authors of the work, including the members who handed it on, cannot decide its review. A review that a task requires is decided by people, opens only when the work is completed, and is not ended by its authors until a reviewer rejects the work. A workspace's `review_rule` sets how many approvals the review needs. All new in 0.3.5. | Needs signatures, so that `from` names its caller |
| A join under another's name or role | A join with keys the member does not hold is refused. The `admin` role is granted by an admin. Under `join_policy: "invite"` only invited participants join. With a token verifier, a person joins with a token that names them and binds their key. A desk server asks for its enrolment code at a person's first join. All new in 0.3.5. | Under the open join policy without a verifier or a desk server, a first join can claim any name nobody holds yet (section 4) |
| An entry altered after it was written | The hash chain, checked by `audit.verify_chain` | Needs the chain switched on, and a head kept where the writer cannot change it |
| Entries removed and the chain re-linked | Nothing inside the log. A SCITT receipt, or an earlier head held elsewhere, shows it. | Needs `audit-scitt/1.0` with a submitter, or another anchor |
| A stolen signing key | Revocation by the key's owner or an admin, effective at once | Needs a revocation in each workspace that holds the key |
| A privileged call from a stale session | Step-up, which asks for a recent OIDC `auth_time` on privileged methods | Needs `enforceStepUp` and a token verifier. Applies only to human members and to members bound to an OIDC token. |
| A method the workspace does not offer | The profile gate (0.3.0) | Follows the advertised profiles. An admin can change them, apart from `security-signed` and the identity profiles, which stay once advertised (0.3.5). |
| Shadow output reaching production | Nothing in the coordinator | Needs the deployment's delivery layer |
| An artefact that claims authority | Authority comes from the method and the caller's membership, role and review assignment. Artefact content grants nothing. | Roles other than `admin` are chosen by the joiner (section 6) |
| Oversized or deeply nested requests | A size limit, 1 MiB by default, and a nesting limit of 64 levels (0.3.0) | Needs rate limits at the transport |
| A patch that grows an artefact | A `decide.override` patch may carry 1,000 operations. After each, the artefact may hold 100,000 values and as much string and key text as `max_envelope_bytes` allows, and nest 64 levels. The patch's copies, and its moves to a deeper place or onto the whole artefact, may carry three times the value and size limits between them (0.3.4) | Needs rate limits at the transport |

### Out of scope

CHAP does not defend against:

- A participant who misbehaves within the rules, such as a reviewer who
  approves without reading or an agent that invents a citation. The log
  records what was decided, and cannot show whether the decider was careful,
  deceived or manipulated, by social engineering or by prompt injection.
- False or harmful artefact content, since content is data to the protocol.
- Compromise of a participant's device or key store.
- Compromise of an identity provider or of a verifier hook.
- Inference from metadata, such as `routing_hints`, timing and the size of
  requests.
- Denial of service at the transport. Rate limits and timeouts belong to the
  deployment.

---

## 3. Messages and signatures

Every message is a JSON-RPC 2.0 request, notification or response. The CHAP
fields `workspace`, `from`, `to` and `ts` travel inside `params`
([core/SPEC.md](./core/SPEC.md) §2). SPECIFICATION.md §4.1 and §5.2 describe a
different envelope, with an `evidence` block, which neither coordinator uses.
Milestone 0.4 settles one format.

Where signatures are not required, `from` is whatever the caller writes, and
nothing in a request is checked against the caller.

### Signatures

Signing is off by default. Where signatures are required:

- Every request except `workspace.create` and `participant.join` must carry a
  top-level `sig`, reads included. A request whose signature or key does not
  check out is refused with `-32070`, `-32071` or `-32072`. Under a
  workspace's `signature_policy` of `"humans"`, a member of type `agent` may
  call unsigned, and people and services sign (0.3.5).
- `sig` has the form `ed25519:<kid>:<signature>`, where the signature is
  Ed25519 (RFC 8032) in canonical standard base64 (0.3.5), made with the
  sender's key that `<kid>` names. A `webauthn:` tag carries a passkey's
  assertion, which is verified against the origins its key lists (0.3.5).
- Each signature covers the JCS canonical form (RFC 8785) of the whole request
  with its top-level `sig` removed, so `jsonrpc`, `id`, `method` and `params`
  are all signed.
- `workspace.create` and `participant.join` are never checked, because they
  run before the sender has a key on record. If either carries a `sig`, it is
  stored and not verified.
- Signatures are required in every workspace that advertises
  `security-signed/1.0` (0.3.5). The option `requireSignatures` requires them
  in all of a coordinator's workspaces, and adds the profile to each one the
  coordinator creates (0.3.0).

### Canonical form

Every number in a request must be an integer no larger in magnitude than
2^53 - 1 (SPECIFICATION.md §5.2). Other numbers travel as strings, such as
`"0.82"`. Both coordinators also refuse a string that is not valid Unicode. A
request that breaks these rules has no canonical form, and the coordinator
refuses it with `-32602`, signed or not.

### Size limits

A request whose canonical form is larger than the limit, 1 MiB by default and
published as `max_envelope_bytes`, is refused with `-32600`. So is a request
nested deeper than 64 levels (0.3.0).

A `decide.override` whose patch would grow the artefact past the same size,
counted as the UTF-8 bytes of its strings and keys, or nest it deeper than 64
levels, is refused with `-32012` (0.3.4). So is one whose copies, and moves to
a deeper place or onto the whole artefact, would together carry more than
three times that size or three times the limit of 100,000 values.

### What is not checked

Neither coordinator checks that a request `id` is new or that `ts` is in
order. A signed copy of a call already accepted is refused with `-32075`
(0.3.5), so a signed call takes effect once. An unsigned call can be sent
again. [Envelope id replay](#envelope-id-replay) and
[Sender-declared timestamps](#sender-declared-timestamps) explain what that
leaves open and what a deployment can add.

A signature shows that the holder of a key registered for a member made the
call. Who that holder is depends on how the key was registered.

---

## 4. Keys

A key belongs to a member of one workspace, and it needs a `kid`. Members
first register their keys at `participant.join`:

- A join that carries an `oidc_token` or a `vc_presentation`, sent to a
  coordinator with the matching verifier hook, is refused if the hook rejects
  it. Otherwise it registers any key the hook confirms, which is the token's
  `cnf.jwk` or the key the credential verifier returns. Where the hook
  confirms a key, keys listed in the join's `jwks` are ignored.
- For any other join the coordinator registers the keys listed in `jwks` as
  given. The join is not signed, so nothing shows that the caller holds those
  keys or owns the name. This is trust on first use. Where signatures are
  required, a join with no key is refused with `-32602` (0.3.5).
- Where a token verifier is configured, a person joins with a token, or is
  refused with `-32403` (0.3.5). The token's `chap_participant_uri`, or an
  admin's invitation, has to name them, and if the token carries `cnf.jwk` or
  a nonce, the join's keys have to be the key it binds. Otherwise the join is
  refused with `-32404` (0.3.5). The coordinator keeps a token or presentation
  sent at join as its SHA-256 digest (0.3.5).
- A token binds only to the participant it belongs to (0.3.0), so one whose
  `chap_participant_uri` names another participant is refused with `-32404`.
- A later join under an existing member's name keeps the member's role. With a
  token, it is accepted only when the token's subject is the member's recorded
  subject, or, for a member with no recorded subject, when the token's
  `chap_participant_uri` names the member. With a presentation, it is accepted
  only from the member's recorded holder, and is otherwise refused with
  `-32411`. Once accepted, the join adds the key the verifier confirms and
  refreshes the member's `auth_time` and `acr`. Without a token or
  presentation, a later join changes nothing about the member, and one with
  keys the member does not hold is refused with `-32011` (0.3.5).

### Rotation and revocation

To change a key, a member calls `participant.rotate_key`, which names the old
key (`old_kid`) and the new one (`new_jwk`). The new key takes a `kid` the
member does not hold, or the call is refused with `-32602` (0.3.5). Where
signatures are required, the call must be signed with the old key, or it is
refused with `-32073`. The old key stops at the moment of rotation and the new
key starts then, with no grace period.

`participant.revoke_key` names a member (`target_uri`) and a key (`kid`). The
key's owner can revoke it, and an admin can revoke any member's key. A revoked
key is refused from the moment of revocation, with `-32072`. Revocation
applies in one workspace, and the same key registered in another workspace
stays valid there.

### Clocks

The coordinator judges revocation and expiry by its clock. It uses the
sender's `ts` only to look the key up, and the key named by `kid` must have
been registered at or before `ts`. A backdated `ts` cannot bring back a
rotated or revoked key, and a sender whose clock runs behind the coordinator's
can be refused right after its key is registered. Both coordinators take a
signature only in canonical standard base64, and choose the key by the `ts` in
`params` (0.3.5).

### After a call is accepted

The coordinator holds no key, and it signs no entry, no checkpoint and no
SCITT statement.

Neither coordinator checks a signature again once it has accepted a call, and
`audit.verify_chain` does not check signatures. `workspace.describe` publishes
each member's current keys and key history. Milestone 0.6 adds an export
format that carries the key history, and an offline verifier in each
implementation.

---

## 5. The log and the chain

The coordinator records each call it accepts on the log of the workspace the
call names. It leaves off the reads (`workspace.describe`, `audit.read`,
`audit.verify_chain` and `audit.verify_receipt`), a repeated `task.create`
answered from its idempotency key, and `audit.submit_to_scitt` (0.3.0). It
also records a member's refused attempt at a governed action (0.3.0), as
[Refused calls](#refused-calls) describes.

An accepted entry holds the call under `envelope`. Where the call made
something that the coordinator gave an id, the entry names it under `made`
(0.3.7):

```json
{ "seq": 7, "arrived": "2026-09-30T10:00:00.000Z",
  "envelope": { "...": "the accepted call" },
  "made": { "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N" },
  "prev_hash": "sha256:..." }
```

A refusal entry holds the refused call under `request`, with an `outcome`
beside it:

```json
{ "seq": 8, "arrived": "2026-09-30T10:00:01.000Z",
  "request": { "...": "the refused call" },
  "outcome": { "status": "refused", "code": -32011 },
  "prev_hash": "sha256:..." }
```

`seq` numbers entries from 0 in the order the coordinator records them, and
`arrived` comes from the coordinator's clock. `prev_hash` is present only when
the chain is on.

### The chain

Where the chain is on, each entry's `prev_hash` is the head before it, and the
head after it is:

```
chain_head = SHA-256( JCS(record) || prev_hash )
```

`record` is the `envelope` of an accepted entry, or
`{"outcome": ..., "request": ...}` for a refusal. `prev_hash` is concatenated
as its full UTF-8 string, prefix included. Every digest is `sha256:` followed
by 64 lowercase hex characters, and the first chained entry's `prev_hash` is
`sha256:` followed by 64 zeros (SPECIFICATION.md §10.1). The workspace
descriptor publishes the head as `evidence_head` and the number of entries as
`audit_count`.

The hash covers `record` and nothing else. `seq`, `arrived` and `made` sit
outside it, and so does the workspace state the coordinator keeps beside the
log, such as members, roles and keys. Someone who can write to the store could
therefore change the id in `made` and the chain would still verify. The plan
for milestone 0.4 is a hash that covers the whole entry.

The chain is optional. It is on for a workspace created with `audit-scitt/1.0`
in its profiles, for every workspace on a coordinator with `enableChain` set,
and from the point where an admin adds `audit-scitt/1.0` with
`workspace.set_profiles`. Entries written before that point carry no
`prev_hash`.

### What `audit.verify_chain` checks

`audit.verify_chain` replays the chained entries and checks each link and the
stored head. It also reports coverage. Where unchained entries come first, the
answer is `not_evaluated` with `ok: false`, and never a pass. Any entry that
does not hold exactly one call, either an accepted `envelope` or a refused
`request` with its outcome, is reported as malformed (0.3.0). The method does
not check signatures, `ts` or `id`, and it refuses a workspace that has no
chain (SPECIFICATION.md §10.2).

A pass shows that the entries agree with the stored head. It does not show
that the log is complete. Whoever can write to the store can rewrite or remove
entries and recompute every later link and the head, and the result still
passes. A head that has been published, or anchored where that writer cannot
change it, pins the log up to that point.

Two or more coordinator instances writing one workspace lose entries, so each
workspace needs a single writer (SPECIFICATION.md §10.3). The stores the
coordinators ship refuse and report the second writer's writes. A store that
implements only `save` loses entries without any error and re-links the chain,
which then passes too.

### Anchoring

With `audit-scitt/1.0`, `audit.submit_to_scitt` builds one statement for each
entry in the range it is given, the whole log by default, with the entry's
record as its payload. It passes each statement to the submitter the
deployment supplies. The coordinator does not sign the statements and leaves
the signature to the deployment. Without a submitter, the call returns the
statements for the caller to submit. `audit.verify_receipt` calls the
deployment's receipt verifier, and fails closed without one.

What shows that an entry existed, independently of the coordinator, is a
receipt from a transparency service or a head published to a store the
coordinator's operator does not control.

### Envelope id replay

A signed request takes effect once (0.3.5). If someone sends a signed copy of
a call the log holds as accepted, the coordinator refuses it with `-32075`,
names the entry in `data.accepted_at_seq` and does not record the copy. The
rest of this section is about unsigned calls.

Neither coordinator checks that a request `id` is new, and
`audit.verify_chain` does not look for repeats, though anyone who reads the
log can find them. Refusing a repeated `id` at acceptance is a stronger
defence, and the choice belongs to the deployment. The protocol does not
require it, and no error code is allocated for it.

A deployment that builds this check has to decide three things first:

- How long to remember an `id`. A set of seen ids grows without end unless it
  is bounded, and the bound is the replay window the deployment accepts. A
  long-running workspace cannot hold every id it has ever seen.
- Where the set lives. Under the single-writer requirement of SPECIFICATION.md
  §10.3, one coordinator owns each workspace's log, so the set can live with
  it. A failover replica needs the set to survive the failover, or the window
  reopens.
- What the check costs a legitimate client. A client that retries a timed-out
  request with the same envelope, the ordinary response to an ambiguous
  network failure, is refused. `task.create` carries `idempotency_key` for
  that case, and it is the mechanism to reach for first. It removes duplicates
  for one method, by a key the caller supplies, and it refuses nothing.

The coordinators answer replay in these ways:

- A repeated `task.create` carrying an `idempotency_key` the workspace has
  seen is answered with the task the first call created, and is not recorded.
  Each workspace keeps a bounded window of recent keys, so a key that has left
  the window creates a new task.
- A signed copy of a recorded refusal is answered with that refusal (0.3.0),
  as [Refused calls](#refused-calls) describes.
- Each entry carries the `seq` and `arrived` the coordinator assigns, so a
  replayed call is recorded as a new event at the time it arrived, whatever
  `ts` it carries.

Any other copy of an accepted call is evaluated again. The coordinator
computes the chain itself, so a client sends no `prev_hash` for it to check,
and `ts` is not required to increase (see
[Sender-declared timestamps](#sender-declared-timestamps)). Whether a copy
takes effect depends on the state it meets. A second approval of a closed
review is refused, and a second `task.create` without an `idempotency_key`
creates a second task.

### Sender-declared timestamps

`ts` is the time on the sender's clock. Neither coordinator checks it for
order or plausibility. The coordinator orders the log, and each entry carries
`arrived` from the coordinator's clock, a `seq` assigned in acceptance order
and, where the chain is on, a `prev_hash` linking it to the entry before. A
sender cannot reorder the log by lying about `ts`. Where signatures are
required, `ts` is also used to look up the sender's key (section 4).

A `ts` that goes backwards for one `from` is still worth watching, because it
means a clock is wrong, a queue is replaying, or a client is fabricating
times. Refusing such a request is a deployment decision, and it has two costs:

- When a participant sends twice inside one millisecond, the two timestamps
  are equal, so a rule that `ts` must increase refuses ordinary traffic. The
  strongest rule that lets it through is that `ts` must not decrease.
- Where a participant runs on several hosts, or NTP corrects its clock, `ts`
  will step backwards with nobody at fault.

What the check buys is a signal, because the order of the log does not depend
on `ts` and the integrity of the log is the same without the check. For most
deployments an alert is enough. Neither coordinator implements the check, and
no error code is allocated for it.

### Refused calls

Everything in this section is new in 0.3.0. In 0.2.13 and earlier a refused
call leaves no entry, and a copy of a refused call is evaluated like any other
request.

When a member's governed attempt is refused, the coordinator records the call
on the log, under `request` with an `outcome` giving the code
(SPECIFICATION.md §10.1). Such attempts include deciding a review addressed to
someone else, pulling an emergency brake the workspace has switched off, and
acting on a paused workspace. Where the chain is on, the entry's link hashes
the outcome together with the request, so altering either half breaks the
chain. Moving the record under `envelope`, to pass the refusal off as a call
that took effect, leaves an entry that is not a JSON-RPC call, and
`audit.verify_chain` reports it as malformed.

Some refusals are never recorded:

- a malformed or invalid request (`-32700`, `-32600`, `-32602`)
- a fault in the coordinator (`-32603`)
- a failed signature or key check (`-32070` to `-32073`)
- a signed copy of a call already accepted (`-32075`)
- a refused read or `audit.submit_to_scitt`
- a `-32601`, unless the profile gate refused a privileged method

SPECIFICATION.md §10.1 fixes the order in which a coordinator makes its
checks, since the first check that fails decides whether the refusal is
recorded.

Anyone who can read the log holds a copy of every signed request on it. Two
rules keep those copies from acting in their signers' names (SPECIFICATION.md
§10.1). Both compare what the signer signed, the request without its `sig`, so
re-encoding a signature does not make a new request:

- A copy of a recorded refusal is answered with that refusal, carrying
  `data.refused_at_seq`, and is not evaluated again. Without this rule, a
  refused request could be sent once the reason for the refusal had passed,
  for instance after the review was re-addressed or the workspace resumed, and
  take effect.
- A copy of a call that took effect is refused with `-32075` and is not
  evaluated again (0.3.5). That refusal is not recorded, so a copy cannot put
  refused attempts on the log in its signer's name.

A request counts as signed when it carries a top-level `sig` string, whether
or not signatures are required. Unsigned requests are not compared with the
log, so each copy of one can be refused and recorded again. To retry
legitimately, a client sends a new request with a new `id`. An unsigned call
that was accepted can take effect a second time where the method allows it, as
described under [Envelope id replay](#envelope-id-replay).

What stays off the log is chosen so that, where signatures are required,
recording refusals opens no new way to write to the log in someone else's
name. The coordinator does not record a call from a sender who is not a
member, a call whose signature or key failed, or a refused `workspace.create`
or `participant.join`, which run before the sender has a key to check. Without
required signatures there is no sender to protect, since anyone can send any
call in any name. The log is also open to outsiders, because
`participant.join` admits any sender who asks, and a member can add entries by
sending calls in a loop, refused or accepted. Where that matters, rate-limit
each participant at the transport.

A refusal entry keeps the refused request's content for the life of the log,
as an accepted entry does. A call refused because its sender had no authority
still puts its parameters on the log, so a deployment that redacts or expires
content applies the same policy to refusals (section 8).

---

## 6. Authority

### Membership

Membership is the least a caller needs (SPECIFICATION.md §6.3.1). In both
coordinators a caller must be a member to use `task.create`, `task.update`,
`task.complete`, `review.request`, `decide.approve`, `decide.reject`,
`decide.override`, `abstain.declare`, `escalate.raise`,
`workspace.set_profiles`, `participant.leave` and the routing methods
`task.route`, `review.depth` and `escalate.auto` (0.3.0), and every
`control.*`, `deliberate.*`, `handoff.*` and `whisper.*` method. A non-member
is refused with `-32011`, or earlier, at the signature check, where signatures
are required, and the refusal is not recorded.

`participant.rotate_key` and `participant.revoke_key` act only on members'
keys. `workspace.create` and `participant.join` admit anyone. The reads need
membership only where read membership or signatures are required, and the
`audit-scitt/1.0` methods do not check it. Without required signatures,
membership itself is a claim, because the caller writes the `from`.

### Roles

A role is the string a participant names when it joins, or `participant` if it
names none. The coordinators check one role, `admin`. `workspace.set_profiles`
and `workspace.invite` need it, and so does revoking another member's key.

The `admin` role has to be granted (0.3.5). A join may name it only as the
workspace's first member, or under an admin's invitation that names it, and is
otherwise refused with `-32011`. Only a `human` or a `service` holds it.

Where a token or credential verifier is configured, an invitation that names
keys for a person, a member or not, is refused with `-32602`, because their
keys arrive with the token or presentation they join with (0.3.5). If an
invitation pinned keys before the verifier was configured, the person's join
does not take them up and is refused with `-32602` (0.3.6).

`control.*` needs membership only, and `control.rollback` can restore members'
roles from a snapshot. No method-role policy is enforced (SPECIFICATION.md
§6.4), and the `required_scope` that each method declares in the catalogue is
not enforced either.

### Who decides a review

Besides membership, a review decision needs the caller to be a reviewer the
review was addressed to. A review addressed to a `workspace:` or `group:`
scope accepts any member.

From 0.3.5 the authors of the work cannot decide its review. The authors are
the task's assignee, the member that completed it, and any member who held the
task and moved it on by routing it, handing it off, escalating it or
superseding it.

A review that a task requires is decided by people only. On such a task the
review opens on `task.complete` from the assignee, under the workspace's
`review_rule`. Before it opens, `review.request` is refused with `-32011`, and
once it is open `review.request` only adds reviewers to it. From the moment
the review opens until a reviewer rejects the round, its authors cannot cancel
or supersede the task, or cancel it after a pause, even once they take the
work back. Nor can they end a successor that an escalation or a supersede
makes, before the successor holds a review itself. Another member can do each
of these.

### Privileged methods and step-up

The privileged methods are `control.pause`, `control.resume`,
`control.cancel`, `control.supersede`, `control.snapshot`, `control.rollback`,
`control.set_mode_ceiling`, `workspace.set_profiles`, `workspace.invite`,
`participant.rotate_key` and `participant.revoke_key`. Step-up is a separate
option, `enforceStepUp`.
When it is on:

- A privileged call from a human member, or from any other member bound to a
  verified OIDC token, needs an `auth_time` no older than the workspace's
  `step_up_window_sec`, 300 seconds by default. Where the workspace sets a
  `min_acr`, the member's `acr` must equal it. Otherwise the call is refused
  with `-32402`.
- `auth_time` and `acr` come from the token verified at join. A later join
  with a fresh token for the same subject replaces them, and a token with no
  `acr` clears the old one.
- A human member who joined without a verified token has no `auth_time`, so
  every privileged call they make is refused, until a later join presents a
  token whose `chap_participant_uri` names them.
- Other members without a verified token are not checked. A member's type is
  the one its first join declared, so a caller that joins as an agent without
  a token is never asked for step-up.

When the profile gate refuses a privileged method, the refusal is recorded
(0.3.0).

### The profile gate

A workspace serves the methods of the profiles it advertises (0.3.0). A method
whose owning profile is not advertised is refused with `-32601`, the same
answer as for a method that does not exist, with `data.profile` and
`data.advertised` for operators. Core methods, the reads and the key methods
`participant.rotate_key` and `participant.revoke_key` are always served. The
gate matches the profile name and ignores the version. In 0.2.13 every method
is served, whatever the workspace advertises.

### What a workspace advertises

At `workspace.create` (0.3.0), a coordinator that requires signatures adds
`security-signed/1.0` to the profiles, and one with a verifier adds the
identity profile that verifier serves. An identity profile advertised with no
verifier configured is refused with `-32602`. `security-signed/1.0` needs
nothing configured, and advertising it turns the signature checks on in that
workspace (0.3.5).

Afterwards an admin can change the advertised list with
`workspace.set_profiles`, under the same rules (0.3.5). Once advertised,
`security-signed/1.0` and the identity profiles cannot be removed (`-32011`).

### Modes

A task's mode is a parameter of `task.create`. `task.create` and
`control.supersede` refuse a mode above the workspace's `mode_ceiling` with
`-32040`, whether or not `modes/1.0` is advertised. The ceiling is
`production` unless `workspace.create` sets it. The workspace's `mode` is the
default for a task that names none, and a task may carry a higher mode as long
as it is within the ceiling.

Under `modes/1.0`, a `trial` task requires review when it is made by
`task.create`, `control.supersede` or, from 0.3.0, `escalate.raise`. The
successor that `escalate.raise` makes takes the mode `new_task.mode` names, or
else the original's, and is refused with `-32040` when that mode is above the
current ceiling (0.3.0). A successor that `escalate.raise` or
`control.supersede` makes also requires review when the task it replaces did
(0.3.0), so neither removes a required review.

Any member can move the ceiling up or down with `control.set_mode_ceiling`,
and `control.rollback` can restore a ceiling from a snapshot. Both are
recorded on the log like any accepted call. Neither needs more than
membership, the `control/1.0` profile (0.3.0) and, with step-up on, a recent
`auth_time` for a human or OIDC-bound member. `workspace.set_mode` is not
built, and no policy check applies to a change of ceiling.

The coordinators do not filter shadow output. `shadow_observers`, a field of
the workspace descriptor schema, lists participant URIs. Neither coordinator
stores it, and delivering shadow output only to those participants is the
deployment's job.

### Pausing a participant

`control.pause` with scope `participant` stops new tasks being assigned to a
member. `task.create` and `control.supersede` refuse the paused member as an
assignee with `-32063`. `escalate.raise` refuses it as an assignee too,
`handoff.accept` refuses it as an acceptor, and `task.route` never assigns it
(0.3.0). Any other member can lift the pause with `control.resume`. The paused
member cannot lift it, nor leave and join again to come back unpaused (0.3.5).

A paused member can still act. It can complete the tasks it holds and decide
reviews, and reviews, whispers and deliberations can still be addressed to it.
Where signatures are required, revoking its keys stops its signed calls until
it registers another key. It can do that with a join carrying a token or
presentation that the verifier accepts and that binds a key.

---

## 7. Reporting a vulnerability

If you believe you have found a security issue in the specification, in either
coordinator or another package in this repository, or in a deployed CHAP
system you operate, please follow coordinated disclosure:

1. Do not open a public issue.
2. For an issue in a deployed CHAP system, contact the security contact for
   that deployment. For an issue in this repository, use GitHub's private
   vulnerability reporting, under the Security tab of the repository or at
   <https://github.com/BrightbeamAI/chap/security/advisories/new>. If you
   cannot use it, contact the maintainers listed in
   [MAINTAINERS.md](./MAINTAINERS.md).
3. Include enough detail to reproduce the issue, with the affected version,
   the message sequence, the environment, and the expected and actual
   behaviour.
4. Allow at least 90 days for a fix before disclosure, or coordinate a shorter
   timeline if the issue is already being exploited.

The maintainers commit to acknowledging reports within 5 business days,
providing a preliminary assessment within 15 business days, and publishing a
fix and advisory within 90 days where feasible.

### Supported versions

| Version | Security fixes |
|---|---|
| main | Unreleased. Fixes land here first. |
| 0.3, at its latest patch release | Yes. |
| 0.2.13 and earlier | No. Upgrade to the latest release. |

Fixes land on main, and on the latest release line as a patch release, for
example 0.3.1. The advisory is published after the fixed release.

---

## 8. Known limitations

These are the gaps in the current design and code. [ROADMAP.md](./ROADMAP.md)
tracks each one with the milestone that closes it.

- Anyone can join an open workspace. Under the default `join_policy: "open"`,
  `participant.join` admits any caller, in any role it names but `admin`, and
  joining a workspace that does not exist creates it. A first join can claim
  any name nobody holds yet (section 4). `join_policy: "invite"`, or a token
  verifier, admits only the participants an admin or the identity provider
  names (0.3.5), and a desk server asks for its enrolment code at a person's
  first join (0.3.5). Without any of these, authenticate joins at the
  transport and bind each `from` to its caller.
- Without required signatures, anyone can act in any member's name. A refusal
  entry then names a sender it cannot prove, because the `from` it records is
  the caller's claim.
- Authority is coarse. Roles other than `admin` are chosen by the joiner,
  `admin` guards only `workspace.set_profiles`, `workspace.invite` and
  revoking another member's key, and the declared scopes are not enforced
  (section 6).
- Reads are open by default, and the log is stored in the clear.
  `workspace.describe` and `audit.read` answer any caller unless read
  membership or signatures are required, and since anyone can join, neither
  stops a determined reader. A Node desk server where people sign in at an
  identity provider answers its read API only to a signed-in person or a
  signed read (0.3.5). The log keeps every request as sent, apart from the
  identity tokens and presentations sent at join, which it keeps as their
  digests (0.3.5). CHAP does not encrypt log content. Hold sensitive content
  in a separate store with access control, and put its URI and hash in the
  artefact (SPECIFICATION.md §15.3). Encrypted log content is planned as a
  Draft profile after 1.0.
- The chain is optional, and its hash leaves out part of an entry. It is off
  until it is switched on, and `seq`, `arrived`, `made` and the workspace state
  sit outside the hash. Where it is on, it shows that the entries agree with a
  head. It does not show that the log is complete, and it needs a single
  writer for each workspace.
- Unsigned accepted calls can be replayed where the method allows it. An
  unsigned copy of an accepted call is evaluated again, and only `task.create`
  takes an idempotency key. A signed copy is refused (0.3.5).
- Checkpoints, redaction and export are not built. `audit.checkpoint`,
  `audit.redact` and `audit.export` are specified only, and the coordinator
  holds no key to sign a checkpoint. Once redaction is built, a redacted
  refusal entry must keep what its signer signed, or the digest of that,
  because each coordinator rebuilds its index of signed calls from the log and
  compares copies with it.
- The signatures are not quantum-resistant, and revocation stays in one
  workspace. Ed25519 would not withstand a large quantum computer. A key
  revoked in one workspace stays valid in others unless the deployment passes
  the revocation on. Quantum-resistant signatures and revocation across
  workspaces are planned as Draft profiles after 1.0.
- Testing covers part of the protocol. The conformance harness covers Core and
  the review profile. It runs against servers built on both coordinators, and
  against a standalone TypeScript server. The differential fuzzer covers signed calls,
  identity, invitations, two writers and store faults (0.3.5), and leaves out
  the modes and SCITT profiles.
- One team wrote both coordinators, and no outside security review has taken
  place. The external review runs in milestone 0.7, and milestone 1.0-rc
  closes its findings.
