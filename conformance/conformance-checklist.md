# CHAP conformance checklist

Use this template to attest what a CHAP implementation conforms to:

1. Fill in the Core checklist.
2. Fill in the checklist of each profile the implementation supports.
3. Publish the completed attestation as an
   [in-toto attestation](https://github.com/in-toto/attestation) with
   subject `chap-implementation:<name>:<version>` and predicate type
   `https://chap.dev/conformance/v1`.

A claim of conformance covers Core and the profiles attested. CHAP has no
single overall level, so an implementation announces exactly which
profiles it supports and at what version.

A workspace's `workspace.describe` MUST advertise the same profile list
that its attestation claims.

---

## Implementation identity

| Field                  | Value |
|------------------------|-------|
| Implementation name    |       |
| Version                |       |
| Vendor / author        |       |
| Repository / homepage  |       |
| Date of attestation    |       |
| Attestation signed by  |       |
| Profiles claimed       | `core/1.0`, and each profile with its version, such as `review/1.0, modes/1.0` |

---

## Core conformance (mandatory)

An implementation MUST satisfy every item below to claim any
CHAP conformance. The [harness](./harness/README.md) runs the harness
vectors that items name.

### C1 · Wire format

- [ ] Envelopes are valid [JSON-RPC 2.0](https://www.jsonrpc.org/specification) requests, responses or notifications.
- [ ] The required CHAP fields (`workspace`, `from`, `to`, `ts`) are present inside `params`.
- [ ] `ts` is an RFC 3339 timestamp with millisecond precision.
- [ ] Participant URIs match the grammar in [`../SPECIFICATION.md`](../SPECIFICATION.md#51-participant-uri-scheme) §5.1.

### C2 · Transport

- [ ] Accepts CHAP envelopes over HTTP POST to a documented path (`/chap` is recommended).
- [ ] Uses TLS in production deployments.
- [ ] Returns the corresponding response envelope in the HTTP response body.
- [ ] Refuses, before it reads the call, a POST that is not `application/json` (`415`), a request whose `Origin` names a host the server does not answer to (`403`), and one whose `Host` is none of its names (`421`) (SPECIFICATION.md §14.3). Verified by harness vectors `wf-05`, `wf-06` and `wf-07`.

### C3 · The 7 methods

- [ ] `workspace.describe` returns `id`, `created`, `state`, `members`, `profiles` and `audit_count`.
- [ ] `participant.join` adds the participant to `members`. It is refused with `-32602` for missing fields, for a `type` other than `human`, `agent`, `service`, `group` and `workspace`, and for a `from` whose scheme is not its `type` (SPECIFICATION.md §5.1). Verified by harness vector `cm-13`.
- [ ] `participant.join` and `workspace.invite` refuse `group:` and `workspace:` URIs, which name address scopes, with `-32602` (SPECIFICATION.md §5.1). Verified by harness vector `cm-16`.
- [ ] `role: "admin"` at a join is accepted only from the workspace's first member or a participant an admin's invitation names as admin, and is otherwise refused with `-32011`. It is accepted only for a `human` or a `service` (`-32602`). A member joining again keeps its role (SPECIFICATION.md §6.3). Verified by harness vector `cm-14`.
- [ ] Under `join_policy: "invite"`, a join with no invitation is refused with `-32011`. The exception is the first member, a `human` or a `service`, which becomes the admin. `workspace.invite` is admin only, and the member takes the invitation's role and pinned keys (SPECIFICATION.md §6.3.3). Verified by harness vector `cm-15`.
- [ ] A `participant.join` naming an existing member changes none of its type, role, scopes or keys, except to add a key that an identity profile binds. One that carries only keys the member does not hold, and binds none through an identity profile, is refused with `-32011`, with `data.kids` (SPECIFICATION.md §6.3.2).
- [ ] `participant.leave` removes the caller, who must be a current member. A second leave is refused with `-32011` and changes nothing.
- [ ] `task.create` validates that the assignee is a current member, and returns `task_id` and `state: "created"`.
- [ ] Every actor-action method validates that `from` (the actor) is a current member, and refuses a non-member with `-32011`, or with `-32071` at `participant.rotate_key` (SPECIFICATION.md §6.3.1). Harness vector `rv-07` verifies this for `decide.approve`, and `rv-08` tests the reviewer set.
- [ ] `task.update` enforces the transition table in [`../SPECIFICATION.md`](../SPECIFICATION.md#81-lifecycle) §8.1, and refuses a transition the table does not list with `-32602`.
- [ ] `task.complete` is refused with `-32602` on a task in `cancelled`, `superseded`, `paused` or any other state the §8.1 table does not list for it.
- [ ] `audit.read` supports `range` and at minimum the `method`, `from`, `task_id` and `outcome` filters, and returns `entries` and `next_seq`.

### C4 · Audit log

- [ ] Every accepted state-changing envelope is appended in arrival order. `workspace.describe`, `audit.read`, `audit.verify_chain`, `audit.verify_receipt` and `audit.submit_to_scitt` are never appended, and a `task.create` answered from a seen `idempotency_key` is not appended again.
- [ ] Every refused call that [`../SPECIFICATION.md`](../SPECIFICATION.md) §10.1 names is appended as a refusal entry, with the call under `request` and an `outcome` giving the code, and no other refusal is appended. Verified by `refusal-record-vectors.json`, and over HTTP by harness vector `rv-13`.
- [ ] A call is checked in the order [`../SPECIFICATION.md`](../SPECIFICATION.md) §10.1 gives. A signed copy of a recorded refusal, compared without its `sig`, is answered with that refusal and `data.refused_at_seq` and is not evaluated. A signed copy of an accepted call is refused with `-32075` and `data.accepted_at_seq`, and is neither evaluated nor recorded. `refusal-record-vectors.json` checks the signed-copy rules and that the checks of the request itself come before the pause, and harness vector `rv-18` checks `-32075`.
- [ ] Each entry records the Coordinator's arrival timestamp.
- [ ] `audit.read` results are stable, so a range within the log returns the same entries every time.

### C5 · Error handling

- [ ] Returns `-32700` for malformed JSON.
- [ ] Returns `-32600` for requests that are not JSON-RPC 2.0.
- [ ] Returns `-32601` for unknown methods.
- [ ] Returns `-32602` for missing or wrongly typed parameters.
- [ ] Returns `-32603` for internal failures, with no leaked stack traces.

### C6 · Profile discovery

- [ ] The `profiles` array of `workspace.describe` lists every active profile as `<name>/<version>`.
- [ ] `core/1.0` is in the default profile set, and `workspace.set_profiles` adds it when missing. `workspace.create` advertises an explicit `profiles` list as given, adding `security-signed/1.0`, `identity-oidc/1.0` or `identity-vc/1.0` when the Coordinator enforces it. Both methods refuse an identity profile with `-32602` where its verifier is not configured.
- [ ] `workspace.create` and `workspace.set_profiles` refuse with `-32602` a profile id other than `<name>/<major>.<minor>` for a catalogued profile at its major version.
- [ ] A workspace advertising `security-signed/1.0` verifies signatures whatever the Coordinator's options, under its `signature_policy` (`"all"`, or `"humans"`, where only agents call unsigned). A participant that signs joins it with a key (`-32602`). A `workspace.set_profiles` that would drop the profile, or an identity profile, is refused with `-32011`.

---

## Profile attestations

For each profile the implementation supports, copy the profile's section
and tick every box. An implementation MUST NOT advertise a profile it
does not pass.

### Profile: `review/1.0`

- [ ] Implements `review.request`, `review.acknowledge`, `decide.approve`, `decide.reject`, `decide.override`, `abstain.declare` and `escalate.raise`.
- [ ] Adds the `review_requested`, `abstained` and `escalated` task states.
- [ ] The `diff` of a `decide.override` is validated as a well-formed RFC 6902 JSON Patch and applied deterministically.
- [ ] Review decisions (`decide.*`, `abstain.declare`) require `from` to be one of the reviewers addressed in `review.request`'s `to` set, and a member outside that set is refused with `-32011` (see [`../profiles/review.md`](../profiles/review.md) §3.2). Verified by harness vector `rv-08`.
- [ ] `task.complete` on a task whose review is required opens a review and moves the task to `review_requested`, holding the submitted output as the artefact under review, and only a reviewer decision completes it (see [`../profiles/review.md`](../profiles/review.md) §3.1).
- [ ] The implicit review addresses the `human` members who are neither the completer nor the assignee, so neither a producer nor another agent can approve agent output. With no human member eligible, the completion is refused with `-32011`. Verified by harness vectors `rv-12` and `rv-16`.
- [ ] Every review records its `authors`, the assignee and the completer, and a decision from an author is refused with `-32011` however the review is addressed, broadcast scopes included. On a task that requires review only a human member decides, and a `review.request` naming an author or a member who is not human is refused with `-32011`. On other tasks an explicit `review.request` keeps whatever `to` it was given (see [`../profiles/review.md`](../profiles/review.md) §3.1). Verified by harness vectors `rv-14` to `rv-16`.
- [ ] A task that holds a review completes only through a decision. `task.update` to `completed` is refused with `-32602`, and `task.complete` opens a new round with no decisions and the reviewers less the new artefact's authors. Verified by harness vector `rv-17`.
- [ ] `review.acknowledge` is taken once a round from whoever may decide the open review. It is recorded, and answers `{acknowledged: true, requested_at}`. It is refused with `-32010` where no review is open, with `-32011` from anyone who may not decide it, authors included, and with `-32602` from a reviewer who already acknowledged the round (see [`../profiles/review.md`](../profiles/review.md) §3.6). Verified by harness vector `rv-19`.
- [ ] `review.request` is refused with `-32010` on a task that has been stopped (`cancelled`, `superseded` or `paused`), so a review cannot revive terminated work or step around a pause (see [`../SPECIFICATION.md`](../SPECIFICATION.md#81-lifecycle) §8.1).
- [ ] On a task that requires review, a `review.request` from an author is refused with `-32011` and one naming a `workspace:` or `group:` scope with `-32602`, and only the assignee completes the task (`-32011`). Verified by harness vectors `rv-16`, `rv-20` and `rv-21`.
- [ ] Only the authors of the work take a task back from review (`-32011`), and a task whose review no decision has closed is not declined through `task.update` (`-32602`). Verified by harness vector `rv-22`.
- [ ] The successor `escalate.raise` creates requires review when the original did or held a review, so escalating never removes a required review or ends an open one (see [`../profiles/review.md`](../profiles/review.md) §3.5). Verified by harness vector `rv-22`. The successor `control.supersede` creates requires review when the original did, whatever the successor's `review_required` says (see [`../profiles/control.md`](../profiles/control.md) §4).
- [ ] Override entries preserve `rationale`, `tags` and `policy_refs` as queryable audit data.
- [ ] `audit.read` filters support `method = decide.override`.
- [ ] Returns `-32010` to `-32014` for review-specific failures (see [`../profiles/review.md`](../profiles/review.md) §5).

### Profile: `whisper/1.0`

- [ ] Implements `whisper.ask` and `whisper.answer`.
- [ ] Applies `deadline_ms` through a lapse check that the host runs. The check marks each pending whisper past its deadline as lapsed, applies `default_if_lapsed`, records a `notify.message` of kind `whisper_lapsed` on the audit log and returns it to the host. Until the check has run, a `whisper.answer` that arrives after the deadline is accepted. Once it has run, the answer is refused with `-32021`.
- [ ] Validates that `answer_option` is in the original option set.
- [ ] Returns `-32020` to `-32022` for whisper-specific failures.

### Profile: `deliberation/1.0`

- [ ] Implements `deliberate.open`, `deliberate.comment`, `deliberate.vote` and `deliberate.close`.
- [ ] Supports the rules `any_one_approves`, `all_approve`, `quorum:N`, `weighted_vote:T` and `weighted_vote_with_veto:T`.
- [ ] Vetoes are preserved in the audit log.
- [ ] Returns `-32030` to `-32033` for deliberation-specific failures.

### Profile: `modes/1.0`

- [ ] `workspace.describe` exposes `mode` and `mode_ceiling`.
- [ ] `task.create` refuses a task whose `mode` exceeds `mode_ceiling` with `-32040`, and so do `control.supersede` and `escalate.raise` for the successor they create.
- [ ] A `shadow` task completes and stores its output like any other task.
- [ ] A `trial` task requires review whatever its per-task setting, so `task.complete` on one opens a review, and only a reviewer decision completes it. This holds for a task made by `task.create`, `control.supersede` or `escalate.raise`.
- [ ] Trial forces review only when this profile is loaded, and a `trial` task does not force it on a workspace that has not declared `modes/1.0`. The `mode_ceiling` check on `task.create` applies on every workspace, with `-32040`.
- [ ] Privileged operations, `control.set_mode_ceiling` included, require step-up auth when the Coordinator enforces step-up, an option separate from `identity-oidc/1.0`. A human or OIDC-bound caller whose `auth_time` is missing or outside the window is refused with `-32402`.

### Profile: `handoff/1.0`

- [ ] Implements `handoff.propose`, `handoff.accept` and `handoff.decline`.
- [ ] `handoff.accept` atomically reassigns every accepted task and emits a notification. Neither reference Coordinator emits it yet (see [`../profiles/handoff.md`](../profiles/handoff.md) §3).
- [ ] Group handoffs route to all members, any of whom may accept, and the first to accept wins. Neither reference Coordinator routes the proposal yet (see [`../profiles/handoff.md`](../profiles/handoff.md) §5).
- [ ] Returns `-32050` to `-32052` for handoff-specific failures.

### Profile: `routing/1.0`

- [ ] Implements `task.route`, `review.depth` and `escalate.auto`.
- [ ] Each method produces a `route_decision` artefact, kept in the Coordinator's store. The request that produced it is what reaches the audit chain.
- [ ] `route_decision` artefacts record `decision_type`, `outcome`, `policy_id`, `hints_observed` and `rationale`.
- [ ] Without an operator policy, `task.route` selects the first member in `candidates` who is not paused. An operator policy may select any participant, in `candidates` or outside it. A selection that is not a member is refused with `-32510`, and one who is paused with `-32063`.
- [ ] `task.route`, `review.depth` and `escalate.auto` refuse a caller who is not a workspace member with `-32011`.
- [ ] `review.depth=spot_check` is accompanied by a `sampling_probability` in [0, 1].
- [ ] `escalate.auto=true` is accompanied by a `to` URI and a `triggered_rule` object.
- [ ] `task.route` reassigns the task in every mode, `shadow` and `trial` included.
- [ ] Returns `-32510` to `-32516` for routing-specific failures.
- [ ] Core-only nodes forward `routing_hints` on tasks and artefacts unchanged.

### Profile: `control/1.0`

- [ ] Implements `control.pause`, `control.resume`, `control.cancel`, `control.supersede`, `control.snapshot`, `control.rollback` and `control.set_mode_ceiling`.
- [ ] `control.rollback` appends to the audit log and never truncates it.
- [ ] Privileged operations, `control.set_mode_ceiling` included, require step-up auth when the Coordinator enforces step-up, an option separate from `identity-oidc/1.0`. A human or OIDC-bound caller whose `auth_time` is missing or outside the window is refused with `-32402`.
- [ ] A paused participant is assigned no new tasks. `task.create`, `control.supersede` and `escalate.raise` refuse a paused assignee, and `handoff.accept` a paused acceptor, with `-32063`. The default `task.route` policy passes a paused candidate over, and an operator policy's choice of one is refused with `-32063`.
- [ ] Returns `-32061` to `-32063` for control-specific failures, and `-32402` when a step-up check fails.

### Profile: `security-signed/1.0`

- [ ] Envelopes carry a top-level `sig` field of the form `ed25519:<kid>:<base64-sig>`, or `webauthn:<kid>:<authenticatorData>.<clientDataJSON>.<signature>` for a WebAuthn key, and a tag of any other form is refused with `-32070`.
- [ ] A WebAuthn assertion is verified as [`../profiles/security-signed.md`](../profiles/security-signed.md) §3 lists, by its client data type and challenge, origin, relying party, user presence and verification, and ES256 signature. Verified by [`./webauthn-vectors.json`](./webauthn-vectors.json).
- [ ] Signing canonicalises with RFC 8785 (JCS), with `sig` removed.
- [ ] Signatures under an `ed25519:` tag use RFC 8032 Ed25519.
- [ ] Public keys are advertised at `participant.join`, and subsequent envelopes are validated against them.
- [ ] `participant.rotate_key` requires the old key's signature.
- [ ] A revoked key remains valid for verifying messages on the log dated before its revocation. A new call signed with it is refused with `-32072`, whatever its `ts`.
- [ ] Returns `-32070` to `-32075` for signature-specific failures, with `-32075` for a signed copy of an accepted call.
- [ ] Passes the RFC 8032 test-vector validation in [`./test-vectors.md`](./test-vectors.md) §1.

### Profile: `audit-scitt/1.0`

- [ ] `audit.submit_to_scitt` builds one statement for each entry in the requested range, an accepted envelope or a recorded refusal alike, and statements are built only when it is called. A statement is a JSON object shaped like COSE_Sign1. Its payload is the canonical form of the record the entry's chain link hashes, and its `signature` is the placeholder `"<deployment-supplied>"`. With a submitter configured, each statement goes to it and the receipts are returned. Without one, the statements are returned for submission out of band.
- [ ] SCITT receipts are returned to the caller of `audit.submit_to_scitt`, and `audit.verify_receipt` checks one through the deployment's verifier.
- [ ] The audit log is the Coordinator's hash chain ([`./test-vectors.md`](./test-vectors.md) §3), and SCITT statements are built from it on request.
- [ ] Returns `-32080` to `-32082` for SCITT-specific failures.
- [ ] `audit.verify_chain` returns `ok: true` only with `status: "verified"`, and `status: "not_evaluated"` whenever any entry lies outside the chain (SPECIFICATION.md §10.2, vectors `av-01` to `av-05`).
- [ ] `entries_checked` + `entries_unchecked` = `entries_total` in every verdict, and `checked_from_seq` is the first covered `seq` or `null`.

### Profile: `identity-oidc/1.0`

- [ ] Participant signing keys are bound via OIDC `cnf.jwk` (RFC 7800), or, where the token carries none, through a `nonce` equal to the RFC 7638 thumbprint of exactly one key in the join's `jwks`.
- [ ] Where a token verifier is configured and the workspace advertises the profile, a join of type `human` without an `oidc_token` is refused with `-32403`.
- [ ] A join is recorded with its `oidc_token` replaced by `sha256:<hex>` of the token's UTF-8 bytes.
- [ ] When step-up is enforced, privileged operations apply a window (default 5 minutes) and return `-32402` when it is exceeded.
- [ ] ID-token verification covers `iss`, `aud`, `exp` and the signature, and a token binds only to its participant (`-32404`).
- [ ] Returns `-32402` to `-32405` for identity-specific failures.

### Profile: `identity-vc/1.0`

- [ ] Participant identity is established via a W3C Verifiable Presentation with a Data Integrity Proof.
- [ ] Holder binding (proof of possession) is verified at presentation time.
- [ ] A join under an existing member's name accepts a presentation only from its recorded holder (`-32411`).
- [ ] Where a presentation verifier is configured and the workspace advertises the profile, a join of type `human` without a `vc_presentation` is refused with `-32410`. A join is recorded with its `vc_presentation` replaced by `sha256:<hex>` of its JCS form.
- [ ] Issuer trust is configurable per workspace. Both reference Coordinators take one verifier for all their workspaces.
- [ ] Revocation is checked at presentation time and periodically thereafter. Neither reference Coordinator repeats the check yet (see [`../profiles/identity-vc.md`](../profiles/identity-vc.md) §7).
- [ ] Returns `-32410` to `-32413` for VC-specific failures.

---

## Sample attestation envelope

A published attestation is an in-toto Statement. `harness.ts --attest` writes
one, and leaves you to name your implementation in `subject` and to add
`checklist_uri`, the place where you publish this checklist filled in:

```json
{
  "_type":         "https://in-toto.io/Statement/v1",
  "subject":       [
    { "name": "chap-implementation:example-coordinator:1.4.2",
      "digest": { "sha256": "…" } }
  ],
  "predicateType": "https://chap.dev/conformance/v1",
  "predicate": {
    "timestamp":         "2026-05-17T18:00:00Z",
    "passed":            true,
    "profiles_attested": ["core/1.0", "review/1.0"],
    "tests":             [
      { "id": "cm-01", "group": "Core methods", "status": "pass" },
      { "id": "rv-01", "group": "Review profile", "status": "pass" }
    ],
    "checklist_uri":     "https://example.org/attestations/chap-2026-05-17.md"
  }
}
```

`tests` holds a line for every vector the harness ran, and the sample shows
two. `profiles_attested` names the profiles the harness tested. For any other
profile you implement, the checklist is the evidence. The signature that you
put on the Statement says who made it.

Standard supply-chain tools, such as Sigstore, Rekor and in-toto
verifiers, work with this format. An implementation is not required to
host infrastructure for attestations, because publishing the JSON above
at any reachable URL is sufficient.

---

## Recommended starter sets

These sets of profiles cover most deployments:

| Set name        | Profiles                                                                              |
|-----------------|---------------------------------------------------------------------------------------|
| Minimal-signed  | `core/1.0` and `security-signed/1.0`                                                  |
| Recommended     | `core/1.0`, `security-signed/1.0`, `review/1.0`, `modes/1.0` and `identity-oidc/1.0`  |
| Regulated       | Recommended, with `audit-scitt/1.0`, `deliberation/1.0` and `identity-vc/1.0`         |
| Comprehensive   | Core and all eleven profiles                                                          |

These names are shorthand for choosing profiles and have no normative force,
so an implementation attests to the specific profiles it implements. They
are separate from the conformance levels of SPECIFICATION.md §17 (Minimal,
Recommended and the planned Full), which say what an implementation reaches.
