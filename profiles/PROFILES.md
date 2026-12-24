# CHAP profiles

When a job needs a person to approve each draft, or every call to be signed,
its workspace adds a profile to CHAP Core. A profile is an optional, named and
versioned extension with one focused capability, such as message signing,
SCITT-backed audit, structured review or multi-party deliberation. It leaves
Core unchanged.

An implementation picks the set of profiles it needs, and a workspace's
`workspace.describe` advertises which profiles are active.

---

## 1. The profile catalogue

Each profile has a self-contained document:

| Profile                                   | What it adds                                                       | When you need it                                              |
|-------------------------------------------|--------------------------------------------------------------------|---------------------------------------------------------------|
| [`security-signed`](./security-signed.md) | Ed25519 and WebAuthn (ES256) message signing, JCS canonicalisation, a signature policy, and the rule that a key rotation is signed with the old key. | Deployments that cross a trust boundary or require non-repudiation. |
| [`audit-scitt`](./audit-scitt.md)         | A cryptographic transparency log via IETF SCITT.                   | Regulatory audit and offline-verifiable proofs.               |
| [`identity-oidc`](./identity-oidc.md)     | OIDC-bound human identity with `cnf.jwk` or a nonce-bound key, and step-up authentication. | Most enterprise SaaS deployments.     |
| [`identity-vc`](./identity-vc.md)         | W3C Verifiable Credentials for richer identity claims.             | Regulated professions and cross-organisation credentials.     |
| [`review`](./review.md)                   | `review.request`, `review.acknowledge`, `decide.approve`/`reject`/`override`, `abstain`. | People approving agent output. Add this profile first. |
| [`whisper`](./whisper.md)                 | Questions with a deadline and a default answer.                    | Settling an ambiguity in the middle of a task.                |
| [`deliberation`](./deliberation.md)       | Multi-party voting with a quorum, weights and vetoes.              | Group decisions and release-gate boards.                      |
| [`modes`](./modes.md)                     | A ladder of task modes, from shadow to trial to production.        | Rolling out new agents safely.                                |
| [`handoff`](./handoff.md)                 | `handoff.propose`/`accept`/`decline` between participants.         | Shift changes and follow-the-sun coverage.                    |
| [`routing`](./routing.md)                 | `task.route`, `review.depth` and `escalate.auto`, driven by `routing_hints`. | Routing by cost, criticality or confidence at run time. |
| [`control`](./control.md)                 | Pause, resume, snapshot, supersede and rollback.                   | Production operations and incident response.                  |

Two integration documents complement the profiles:

- [`../integrations/CHAP-with-MCP.md`](../integrations/CHAP-with-MCP.md) shows how to cite MCP tool calls inside CHAP artefacts.
- [`../integrations/CHAP-with-A2A.md`](../integrations/CHAP-with-A2A.md) shows how to bridge cross-organisation peers as `service:` participants.

---

## 2. How profile discovery works

A Coordinator advertises its active profiles in `workspace.describe`:

```json
{
  "profiles": [
    "core/1.0",
    "review/1.0",
    "modes/1.0",
    "security-signed/1.0"
  ]
}
```

The list is normative, and SPECIFICATION §6.5 says what each entry means.

Clients check it before they call a method that belongs to a profile. A method
whose owning profile is not on the list is refused with
`-32601 Method not found`, with the message a Coordinator that never
implemented it would give. The error also carries
`data: {"profile": …, "advertised": [...]}`, which a refusal for an
unimplemented method lacks, so the caller can see that the profile gate
refused the call. When the gate refuses a privileged method, such as
`control.pause` on a workspace that has switched `control/1.0` off, a member's
attempt is also recorded as a refusal entry (SPECIFICATION §10.1).

Two sets of methods answer whatever the list says. The reads,
`workspace.describe`, `audit.read`, `audit.verify_chain` and
`audit.verify_receipt`, answer because a workspace must be able to say what it
is and to check its chain. The key lifecycle, `participant.rotate_key` and
`participant.revoke_key`, belongs to Core, so an operator can respond to a
compromised key whichever profiles are on the list.

---

## 3. Picking profiles for your use case

Start from the kind of workspace your job needs, such as a control room for a
live process or a council for a contested decision.
[`../workspaces/README.md`](../workspaces/README.md) matches kinds of job to
profiles, and has a tested design for each kind.

These combinations are common:

| Situation | Profiles, and why |
|---|---|
| Internal-team chatbot | `core` only. The conversation stays in your existing chat platform, and CHAP structures the task delegation and audit, with no cryptography and no external dependencies. |
| Production support triage | `core`, `review` and `modes`. Agents draft, and people review or override. New agent versions move from shadow to trial to production. |
| High-stakes triage with cost-aware routing | `core`, `review`, `modes` and `routing`. As above, and `routing/1.0` also decides which agent or pool of people handles each task, from its criticality, deadline and budget hints. Review depth is decided per artefact from measured confidence and cost. |
| Regulated approval workflow | `core`, `review`, `deliberation`, `identity-oidc`, `security-signed` and `audit-scitt`. Several parties approve, and the audit is signed and transparency-logged, which suits a regulatory examination. |
| Cross-organisation collaboration | `core`, `review` and `identity-vc`, with the MCP and A2A integration patterns. Verified credentials cross the trust boundary, and A2A bridge participants mediate the work. |
| Solo developer with agents | `core` and `review`. The overrides you record show what to tune. |

---

## 4. Profile dependencies

Every profile depends on Core, and some compose with others:

| Profile         | Depends on                            |
|-----------------|---------------------------------------|
| `review`        | Core                                  |
| `whisper`       | Core                                  |
| `deliberation`  | Core                                  |
| `modes`         | Core                                  |
| `handoff`       | Core                                  |
| `routing`       | Core. `review.depth` recommends a review depth for `review/1.0`, and the caller applies it. |
| `control`       | Core. Strongly recommended with `modes` for full effect. |
| `security-signed` | Core                                |
| `audit-scitt`   | Core. Composes with `security-signed`. |
| `identity-oidc` | Core. Composes with `security-signed` for key binding. |
| `identity-vc`   | Core. Composes with `security-signed` for key binding. |

Profiles that do not depend on each other can be added or removed without
affecting the others. `security-signed` and the identity profiles stay once a
workspace advertises them ([SPECIFICATION §6.5](../SPECIFICATION.md#65-what-advertising-a-profile-does)).

---

## 5. Versioning profiles

Each profile versions independently. A workspace can advertise `review/1.0`
and `modes/1.0` (or `modes/2.0` once published). Profile versions follow the
versioning rules in [`../GOVERNANCE.md`](../GOVERNANCE.md) §4.

Within v0.x, a profile may include small breaking changes between minor
versions if `CHANGELOG.md` announces them. Stability is promised at the 1.0
release.

---

## 6. Writing a new profile

If no existing profile covers a pattern in your workflow, this is the path to
standardising it:

1. Write a CEP (CHAP Enhancement Proposal), as described in
   [`../GOVERNANCE.md`](../GOVERNANCE.md) §3.2.
2. Build a reference implementation alongside the proposal.
3. Demonstrate at least one production use.
4. Submit the profile's specification as a pull request to
   `profiles/<name>.md`.

Profiles MUST NOT:

- Redefine Core methods in incompatible ways.
- Require modifications to the JSON-RPC envelope shape.
- Force every workspace to enable them.

Profiles MAY:

- Add new methods.
- Add new envelope fields under `params`.
- Add new error codes in a decade that is theirs alone, allocated in [SPECIFICATION §13.2](../SPECIFICATION.md#132-error-code-ranges).
- Tighten Core's optional behaviours, for example by requiring signatures.
- Add new state-machine transitions on existing entities.

---

## 7. Why CHAP is extended through profiles

Extension points without a registry tend to fragment. A profile has a name, so
two implementations that claim it mean the same thing. It has a version, so a
change is visible, and a workspace advertises it, so clients know what is
available before they call it. Two orthogonal profiles can be enabled together
without ambiguity.

When you are about to add a custom field, write a profile for it.
