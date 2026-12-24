# CHAP glossary

These are the terms used in CHAP's specification, its roadmap, the
architecture page and the worked examples. A term marked as normative is
one that the specification uses in its requirements, and the others are
informative. Section numbers such as §9.2.1 refer to
[SPECIFICATION.md](./SPECIFICATION.md).

## A

| Term | Normative | Meaning |
|---|---|---|
| A2A | | The [Agent-to-Agent Protocol](https://a2a-protocol.org), an open protocol for agents that work across organisational boundaries. A bridge service participant carries CHAP work out to an A2A peer, and a coordinator can present itself as an A2A agent, with every CHAP method as a skill on its Agent Card. See [`integrations/CHAP-with-A2A.md`](./integrations/CHAP-with-A2A.md). |
| Abstention | | A participant's recorded decision not to decide, because it lacks the information or the authority, or has a conflict of interest. `abstain.declare` records the reason and category on the review and moves the task to `abstained`. It produces no artefact. |
| Actor | Yes | The participant on whose behalf an envelope is sent, named in the `from` field. For every method other than `participant.join`, the actor MUST be a joined member of the named workspace. A breach is refused with `not_authorised`, -32011. Both coordinators check membership for the Core task methods, the `review/1.0` methods, `workspace.set_profiles` and every control, deliberation, handoff and whisper method, and from 0.3.0 for `participant.leave` and the `routing/1.0` methods. `workspace.create`, `participant.join`, `audit.submit_to_scitt` and the reads are exempt by design. See §6.3.1. |
| Admin (role) | Yes | A workspace role held by a `human` or a `service`. Both coordinators require it for `workspace.set_profiles`, `workspace.invite` and revoking another member's key. It has to be granted. Only the workspace's first member, or a participant that an admin's invitation names as admin, may name it at `participant.join`. The specification also lets an admin evict participants and change the mode, through methods not yet built. See §6.3. |
| Admission | | The rules for who may join a workspace, and in which role. See *Join policy*. |
| Anchor | | A chain head published outside the coordinator, for example to a transparency log, so that tampering can be shown from outside. `audit.submit_to_scitt` hands statements to a transparency service the deployment connects. Anchoring a chain head itself is specified and not yet built. |
| Artefact | Yes | A typed payload that a participant produces inside a task, such as a draft, a decision, an override, a set of citations or a structured record. See §9. |
| Assignee | | The participant a task is assigned to. |
| Audit log | Yes | The ordered record of a workspace. Every accepted call that changes state becomes an entry, and from 0.3.0 so does a member's refused attempt at a governed action, such as approving a review addressed to someone else. The specification also calls it the evidence log or the evidence chain. |
| `auth_time` | | The claim in an OIDC ID token that says when the person authenticated. CHAP uses it to enforce the step-up window for privileged operations. |
| Authority (in a URI) | | The `@authority` suffix on a participant URI, as in `human:alice@example.org`, which identifies the issuing identity domain. |

## B

| Term | Normative | Meaning |
|---|---|---|
| Binding | | A way of carrying CHAP messages, such as HTTP, MCP or A2A. |
| Break-glass | | Admitting an actor outside the normal membership flow to handle an emergency, such as a senior approver who steps in to decide a stalled review. CHAP has no separate method for it. The recommended pattern is a flagged join, in which the actor joins with `participant.join` under a role or flag that marks the entry as exceptional and then acts as a normal member. The join is an audited entry too, so the exceptional admission is on the record and no decision is ever attributed to someone who is not a member. |

## C

| Term | Normative | Meaning |
|---|---|---|
| Canonical JSON | | One agreed way to write a JSON document as bytes, so that every implementation computes the same hash of it. CHAP uses *JCS*. |
| Capability profile | Yes | A participant's report of its abilities, the task kinds and modes it supports, its latency and its concurrency. It can inform routing, and grants no authority. |
| Capture fragment | | An ad-hoc evidence entry made with `capture.append`, which attaches a note, tag, link or observation to an active task without a full artefact. Specified and not yet built. |
| CEP | | A CHAP Enhancement Proposal, which is the written proposal, discussion and decision behind a change to the protocol. The proposals are in [`ceps/`](./ceps/). |
| Charter | | The record that says who answers for a workspace's job, who decides what, what each agent may do, how much of its work is checked and what is recorded. The owner records it as the output of a task of kind `charter`, as [the workspace guide](./workspaces/README.md#write-the-charter) shows. |
| Checkpoint | | A coordinator-signed evidence entry that states the chain head and length at a point in time, by default every 1000 entries. Specified and not yet built. |
| Citation | | A reference inside an artefact to an external source, typically an MCP tool call or an A2A exchange, with hashes of the input and output so that their integrity can be checked. |
| `cnf.jwk` | | An OIDC confirmation method ([RFC 7800](https://www.rfc-editor.org/rfc/rfc7800)) that carries a JWK and binds the ID token to that public key. CHAP uses it to tie a person's short-lived signing key to their OIDC session. |
| Coordinator | Yes | The service that runs a workspace. It checks each call, applies the rules of the profiles the workspace advertises, answers the caller and appends to the audit log. Each workspace has exactly one, and the coordinator is not a member of it. |
| Core | Yes | The part of CHAP that every implementation supports, which is the basic methods, the message format and the audit log. Profiles add to it. |

## D

| Term | Normative | Meaning |
|---|---|---|
| Decision rule | Yes | The test of whether enough reviewers have weighed in to close a review or a deliberation. `review/1.0` accepts `any_one_approves`, `all_approve` and `quorum:n`. `deliberation/1.0` accepts those three, `weighted_vote:threshold` and `weighted_vote_with_veto:threshold`, set on each `deliberate.open`. |
| Delegator | | The participant that assigned a task. The task descriptor and the audit log both record it. |
| Deliberation | | A thread in which several participants comment and vote, opened by `deliberate.open`. It closes with an outcome computed under the decision rule set when it was opened. |
| Desk | | The page where reviewers see the work waiting for them and decide it. `@brightbeamai/chap-server` serves one, and so does the Python package's `chap-coordinator serve`. |
| DPoP | | OAuth 2.0 Demonstrating Proof of Possession ([RFC 9449](https://www.rfc-editor.org/rfc/rfc9449)). CHAP borrows its pattern, a `cnf.jwk` claim that binds a token to a key, for the identity of people. |

## E

| Term | Normative | Meaning |
|---|---|---|
| Ed25519 | | The Edwards-curve digital signature algorithm ([RFC 8032](https://www.rfc-editor.org/rfc/rfc8032)) used to sign calls under `security-signed/1.0`. |
| Envelope | Yes | One CHAP call, as a JSON-RPC 2.0 message with `jsonrpc`, `id`, `method` and `params` (`workspace`, `from`, `to`, `ts`), and a top-level `sig` under `security-signed/1.0` ([`core/SPEC.md`](./core/SPEC.md) §2). SPECIFICATION.md §4 describes another shape, which milestone 0.4 reconciles. |
| Escalation | | Handing a task up to a participant with more authority, typically because the current assignee is unable or unwilling to decide. Triggered by `escalate.raise`. |
| Evidence entry | Yes | One entry in a workspace's audit log. It records an accepted call that changed state or, from 0.3.0, a member's refused attempt at a governed action, which is kept under `request` with its outcome. Reads are never recorded. The entry holds `seq`, `arrived`, the call and, when the chain is on, a `prev_hash`. From 0.3.7 it also names what an accepted call made, such as the task of a `task.create`, under `made`. |

## F

| Term | Normative | Meaning |
|---|---|---|
| `from` | Yes | The participant a message comes from. Under `security-signed/1.0`, the signature MUST verify against a key registered to this participant, chosen by the message's timestamp. The coordinator's clock decides whether that key has expired or been revoked. |
| Fuzzer | | A test tool that generates many calls. CHAP's fuzzer sends the same calls to both coordinators and checks that their answers and their logs agree. |

## G

| Term | Normative | Meaning |
|---|---|---|
| Genesis entry | | The first entry in a workspace's log. With the chain on, its `prev_hash` is `sha256:` followed by 64 zeros. |
| Group | Yes | A participant URI prefix (`group:`) that names a set of participants. It is an address, and never joins a workspace itself. Neither coordinator models who belongs to a group, so any workspace member can answer a review, whisper or handoff addressed to a `group:` URI. A deliberation's voter list is matched entry by entry, so a `group:` entry there does not expand to members. |

## H

| Term | Normative | Meaning |
|---|---|---|
| Handoff | | The transfer of a task in progress from one participant to another, for example at a shift change. Triggered by `handoff.propose` and `handoff.accept`. |
| Harness | | The program that runs the shared conformance tests against a live CHAP server. It is in [`conformance/harness/`](./conformance/harness/). |
| Hash chain | Yes | The optional linking of a workspace's log entries by hash, switched on by `audit-scitt/1.0` or a coordinator option. The latest hash is the chain head. An entry's `prev_hash` is the head before it, and the new head is the SHA-256 of the record's JCS form followed by `prev_hash`. The record is an accepted envelope or, from 0.3.0, the `{outcome, request}` of a refusal. `seq` and `arrived` are not hashed. |
| Human | Yes | The participant URI prefix (`human:`) for people. |

## I

| Term | Normative | Meaning |
|---|---|---|
| `id` | Yes | Any string, unique to its sender, that identifies a message ([`core/SPEC.md`](./core/SPEC.md) §2.3). ULIDs are recommended. Refusing a repeated `id` at acceptance is a defence for the deployment to add, as [SECURITY.md](./SECURITY.md#envelope-id-replay) describes. Neither reference implements it, so no error code is allocated for it. |
| Idempotency key | | A value a client attaches to a call, so that sending the call again has the same effect as sending it once. `task.create` is the one method that takes a key until milestone 0.5. |
| `instance_id` | Yes | An optional artefact-descriptor field that identifies the specific version of an artefact. When present, it MUST equal the artefact's `content_hash` or be deterministically derived from it, which lets a reader detect byte-identical revisions across the chain. The one exception is an implementation that needs no separate handle, which MAY set it equal to `id`. See §9.2.1. |
| `intent_preserved` | Yes | An optional boolean on an override or supersession artefact. `true` says that the new artefact refines the expression of the same intent (same decision, better delivery), and `false` that a different decision replaced the original. The field is informational, and CHAP does not constrain its semantics. See §9.4. |
| Invitation | Yes | An admin's `workspace.invite` for a participant that is not a member yet. It names the type and role the member takes, and may pin its keys and its OIDC subject. The invited participant's join uses it up. For a member that holds no key in force, the same call registers new keys. See §6.3.3. |

## J

| Term | Normative | Meaning |
|---|---|---|
| JCS | | The JSON Canonicalization Scheme ([RFC 8785](https://www.rfc-editor.org/rfc/rfc8785)), a deterministic way to encode JSON. It gives the signing input under `security-signed/1.0`, and feeds the chain hash and artefact digests. |
| Join policy | Yes | A workspace's `join_policy`, set at `workspace.create`. `"open"`, the default, admits anyone. `"invite"` admits only invited participants and the first member, which becomes the admin. See §6.3.3. |
| JWK | | JSON Web Key ([RFC 7517](https://www.rfc-editor.org/rfc/rfc7517)), the format used to publish CHAP signing keys. |
| JWKS | | A set of JWKs. A participant lists its keys as `jwks` at `participant.join`, and `workspace.describe` returns each member's keys. |

## K

| Term | Normative | Meaning |
|---|---|---|
| `kid` | | The key ID, which identifies one key within a JWKS. It appears in the top-level `sig` value, `ed25519:<kid>:<base64>`. |
| Kit | | The compatibility test kit, a set of tests that any implementation can run to show it conforms. It grows out of the harness and ships as a package in milestone 0.7, and until then its tests run in the harness. |

## L

| Term | Normative | Meaning |
|---|---|---|
| `logical_id` | Yes | An optional artefact-descriptor field that identifies the durable thing the artefact is about. Two artefacts that share a `logical_id` are two versions of the same item. Producers SHOULD assign it on first creation and reuse it on every revision, override or supersession. The coordinator reads no field of a submitted artefact, and leaves `logical_id` to higher layers that build a graph of versions. See §9.2.1. |

## M

| Term | Normative | Meaning |
|---|---|---|
| Maturity level | | How settled a part of CHAP is, which says what may still change in it. The levels are Draft, Candidate, Stable, Deprecated and Removed, and [the roadmap](./ROADMAP.md#how-parts-of-chap-mature) says what each one means. |
| MCP | | The [Model Context Protocol](https://modelcontextprotocol.io), which connects agents to tools. A CHAP artefact cites the tool calls behind it, and a coordinator can present itself as an MCP server, with every CHAP method as a tool. See [`integrations/CHAP-with-MCP.md`](./integrations/CHAP-with-MCP.md). |
| Message | Yes | A single CHAP envelope. *Evidence entry* says which messages are recorded. |
| Method | Yes | The verb of a CHAP request or notification, of the form `namespace.verb`, such as `task.create` or `decide.approve`. The catalogue is [`schemas/profiles/chap-methods.schema.json`](./schemas/profiles/chap-methods.schema.json). |
| Mode | Yes | The operational regime of a workspace or task, one of `shadow`, `trial` and `production`. See §11. |
| Mode ceiling | Yes | The highest mode a workspace's tasks may carry. The coordinator enforces it on every `task.create`, `control.supersede` and `escalate.raise`. |

## N

| Term | Normative | Meaning |
|---|---|---|
| Notification | Yes | A CHAP message type that expects no response. It is used for status updates, progress and pub-sub events. |

## O

| Term | Normative | Meaning |
|---|---|---|
| OIDC | | OpenID Connect, the identity layer on top of OAuth 2.0. CHAP authenticates people with OIDC ID tokens that carry a `cnf.jwk` binding. |
| Override | Yes | An artefact that records a person's change to an agent's output, with a JSON Patch diff, a rationale and tags. Triggered by `decide.override`. |

## P

| Term | Normative | Meaning |
|---|---|---|
| Participant | Yes | Anyone or anything that can send or receive CHAP messages, which may be a human, an agent, a service, a group or a workspace. See §7. |
| Participant URI | Yes | A URI that identifies a participant. Its scheme is one of `human:`, `agent:`, `service:`, `group:` and `workspace:`. |
| Policy | Yes | The workspace document that maps roles to allowed methods and sets the rules for mode promotion, retention and permitted external endpoints. Neither coordinator stores the descriptor schema's `policy_uri`, and their descriptors reference only a routing policy, by `routing_policy_uri`. *Join policy* and *Admin (role)* say what the coordinators check when someone joins. Until milestone 0.6, authenticate joins to an open workspace and enforce role policy in front of the coordinator. |
| Privileged method | Yes | A method that step-up authentication guards when it is enforced. These are the control methods, `workspace.set_profiles`, `workspace.invite` and the two key methods, `participant.rotate_key` and `participant.revoke_key`. |
| Profile | Yes | An optional set of methods and rules that adds to Core, named with its version, such as `review/1.0`. A workspace advertises the profiles it uses. |
| Profile gate | Yes | The check that refuses a method whose profile the workspace does not advertise. |

## R

| Term | Normative | Meaning |
|---|---|---|
| Recipient | | The `to` field of a message, which holds one participant URI or an array of them. Neither coordinator models who belongs to a group, so a `group:` or `workspace:` address on a review or a whisper is a broadcast that any workspace member satisfies. |
| Redaction | | Replacing the content of an earlier evidence entry while keeping its hash and signature. Triggered by `audit.redact`, and recorded as an evidence entry too. Specified and not yet built. |
| Request | Yes | A CHAP message type that expects a response. It carries `method` and `params`. |
| Response | Yes | A CHAP message type that answers an earlier request. It carries `result` on success or `error` on failure, and its `id` matches the request's `id`. |
| Review | | An approval step in which one or more reviewers evaluate an artefact and reach a decision under the task's decision rule. `review.request` opens it, and the `decide.*` operations close it. |
| Reviewer set | Yes | The reviewers a review was addressed to. They are the `to` set of `review.request` or, where `task.complete` opened a required review, the human members other than the completer and the assignee. Under `review/1.0`, only a member in the reviewer set may act on the review (`decide.*`, `abstain.declare`, `review.acknowledge`), and a member outside it is refused with `-32011`. So is an author of the work, even where the set names them. The decision rule governs how many of the set must decide, and the set governs who is eligible. See profiles/review.md §3.2. |
| Role | | A workspace-local label on each participant's entry in the workspace descriptor. It comes from an admin's invitation where the invitation names one, and otherwise from `participant.join`, which defaults to `participant`. The specification reserves `coordinator` and `admin`. The coordinators check no role but `admin`, so until milestone 0.6 enforce role policy in front of the coordinator. |
| Route decision | | An artefact of kind `route_decision`, produced by each call to `task.route`, `review.depth` or `escalate.auto`. It records the decision type, outcome, policy id, hints consulted and rationale. The coordinator holds it in the workspace and returns it to the caller. The audit log records the request and, from 0.3.7, the id of the artefact. |
| Routing hints | | An optional `routing_hints` object on a task or an artefact, with runtime signals for the `routing/1.0` profile. A task's hints are the budget (`criticality`, `deadline`, `max_cost_usd`, `risk_tier`), and an artefact's are the measurement (`confidence`, `model_id`, `cost_consumed_usd`, `latency_ms`). CHAP defines the shape and records the values with the call, signed under `security-signed/1.0` and hashed when the chain is on. What they mean is for the operator to say. |
| Routing policy | | The document that a workspace's `routing_policy_uri` refers to, with the rules the `routing/1.0` methods consume. It is opaque to CHAP, which carries only a `policy_id` that refers to it. |

## S

| Term | Normative | Meaning |
|---|---|---|
| SCITT | | Supply Chain Integrity, Transparency and Trust, the architecture for transparency services from the Internet Engineering Task Force (IETF, [RFC 9943](https://www.rfc-editor.org/rfc/rfc9943)). The `audit-scitt/1.0` profile follows it. |
| Scope | Yes | A method name that a participant has declared it is willing to receive. Authority is a separate matter, which policy grants. |
| Service | Yes | A participant URI prefix (`service:`) for components that are neither agents nor people, such as coordinators, bridges and evidence exporters. |
| Shadow | Yes | The lowest mode. Output is produced for evaluation and pre-deployment review, and has no external effect. |
| Shadow observer | | A participant that receives copies of shadow-mode output. The descriptor schema's `shadow_observers` is stored by neither coordinator, and delivering shadow output to them is the deployment's job. |
| Signature | Yes | An Ed25519 signature over the JCS form of the call without `sig`, carried as `sig: ed25519:<kid>:<base64>`. From 0.3.5 a passkey can sign too, and its assertion is carried under a `webauthn:` tag. |
| SPIFFE | | The [Secure Production Identity Framework for Everyone](https://spiffe.io), recommended for the workload identities of agents and services. |
| Step-up authentication | Yes | Requiring a human participant to have authenticated within a recent window before a privileged operation. The window is configurable, and 5 minutes by default. |
| Supersede | | To replace a task with another. The superseded task is terminal, and remains in the chain linked to its successor. |

## T

| Term | Normative | Meaning |
|---|---|---|
| Tags (on an override) | | Categories that a workspace defines and attaches to an override artefact, such as `tone-adjustment` or `compensation-offered`. They are useful for analysing override patterns over time. |
| Task | Yes | A unit of work proposed, accepted, performed and resolved inside a workspace. Its lifecycle runs from `created` to `in_progress` and on to an end state such as `completed`, `cancelled` or `superseded`. See §8.1 for the exhaustive transition table. |
| Test vector | | A fixed input with its expected output, shared so that every implementation can check itself against it. CHAP's are in [`conformance/`](./conformance/). |
| Traceability file | | A list that maps each requirement in the specification to the kit test that checks it, or to the reason it cannot be tested. The first ones are planned for milestone 0.7. |
| Transparency service | | An independent service that registers statements and returns receipts, so that anyone can later check that an entry was registered. A deployment connects one through the `audit-scitt/1.0` profile. |
| Trial | Yes | The middle mode. Output reaches a limited audience, such as specified observers or a percentage of traffic, and remains gated for review. |
| `ts` | Yes | The sender's UTC timestamp, with millisecond precision. Neither coordinator requires it to increase, and the log is ordered by arrival. |

## U

| Term | Normative | Meaning |
|---|---|---|
| ULID | | A [Universally Unique Lexicographically Sortable Identifier](https://github.com/ulid/spec), 26 characters of Crockford base32. ULIDs are recommended for message `id` fields, and the coordinators use them in the identifiers they mint for workspaces, tasks, artefacts, deliberations and handoffs. Log entries are numbered by `seq`. |

## V

| Term | Normative | Meaning |
|---|---|---|
| Verifier | | Any party that checks a workspace's chain again, typically an auditor, a regulator or a downstream learning system. |

## W

| Term | Normative | Meaning |
|---|---|---|
| Whisper | | A short question with a deadline, asked in the middle of a task, typically by an agent that needs a person to settle something quickly. Triggered by `whisper.ask` and answered by `whisper.answer`. It carries a `default_if_lapsed`, which applies when no answer arrives in time. |
| Wire format | | The format of the messages that a client and a coordinator exchange. [`core/SPEC.md`](./core/SPEC.md) §2 describes the one in use. |
| Workspace | Yes | A named, addressable context for collaboration, with a membership list, a policy, a mode and an append-only audit log. It is the unit of collaboration in CHAP. See §6. |
| Workspace design | | A JSON file with a workspace's settings, its participants, its charter and the steps of a short run. [`workspaces/`](./workspaces/) has one for each kind of workspace, and each runs on both coordinators. |
