# CHAP FAQ

This page answers common questions about the Collaborative Human-Agent
Protocol (CHAP), grouped by theme. The [Handbook](./HANDBOOK.md) goes
further into most questions about running it.

---

## Positioning

### Is CHAP a competitor to MCP or A2A?

No, each of the three covers a different layer, and CHAP works with the
other two in both directions.

An agent in a CHAP workspace can use either of them, and its artefact says
what it used:

- MCP connects an agent to tools. When the agent calls one, its artefact
  cites the call with hashes of the input and the output, which can be
  checked against the tool server's log.
- A2A connects agents across organisations. A `service:bridge…`
  participant represents an agent outside the workspace and carries the
  messages across. The A2A traffic stays on A2A.

A client outside CHAP can also drive a workspace:

- A coordinator can run as an MCP server, with every CHAP method as a
  tool. Claude Desktop, Cursor, Claude Code or any other MCP client then
  drives the workspace from natural language. Reference servers are in
  [`reference/mcp-server-ts/`](./reference/mcp-server-ts/) and
  [`reference/mcp-server-py/`](./reference/mcp-server-py/).
- It can also run as an A2A agent, with every CHAP method as an
  `AgentSkill`, so that an A2A orchestrator registers it by URL and
  delegates work to it. Reference servers are in
  [`reference/a2a-server-ts/`](./reference/a2a-server-ts/) and
  [`reference/a2a-server-py/`](./reference/a2a-server-py/). Both adapters
  speak A2A 1.0 and also answer A2A 0.3 clients.

[`integrations/CHAP-with-MCP.md`](./integrations/CHAP-with-MCP.md) and
[`integrations/CHAP-with-A2A.md`](./integrations/CHAP-with-A2A.md) give
the details of each.

### Why not use Slack or Teams with a bot framework?

You can, and for a team's internal chat with an occasional bot Slack is
fine. CHAP is for work that people and agents produce together and that
someone may have to check later. For that it has four things Slack lacks:

1. Audit entries with one documented shape, the same in both reference
   coordinators. Slack's audit records are specific to Slack. A portable
   export format for CHAP's log arrives in milestone 0.6.
2. A structured record of each edit to an agent's output, which in Slack
   is lost in the conversation.
3. Stages for bringing in a new agent, from `shadow` to `trial` to
   `production`. A new Slack bot is either released or not.
4. An open standard behind it. Slack is a closed product.

### Why not use a workflow engine like Temporal or Airflow?

A workflow engine looks after how work happens, with scheduling, fan-out,
retries and durability. CHAP records what the work is and who did each
step, so the two go together. A Temporal workflow can send a CHAP envelope
wherever a person takes part, and then Temporal keeps the orchestration
and CHAP keeps the audit log.

### What does "third pillar" actually mean?

It means that the three protocols form a stack, with CHAP as the third
layer.

```
   ┌─────────────────────────────────────┐
   │  CHAP   humans + agents collaborate  │
   ├─────────────────────────────────────┤
   │  A2A   agents talk to agents        │
   ├─────────────────────────────────────┤
   │  MCP   agents talk to tools         │
   └─────────────────────────────────────┘
```

You can adopt any one of them alone, and they are more useful together. An
agent in a CHAP workspace can use MCP for tools and A2A for remote peers,
and the CHAP log lets you audit both.

### What is actually novel about CHAP when attestation and audit logs already exist?

Most introductions to CHAP start with its audit log, because that is the
easiest part to show. What is new is the vocabulary of the events in it.

SCITT, in-toto and C2PA already provide signed statements with receipts
that can be verified. CHAP reuses that machinery and recommends SCITT as
the anchor for its log.

Before CHAP the events themselves had no shared vocabulary. A person
overrides an agent's draft, or asks the agent what it meant. Someone
senior escalates a case above a threshold. When the night shift ends, its
lead hands the queue to the morning shift and explains where it stands.
Every team that put people and agents on the same work invented its format
for events like these and kept it in application code and ad-hoc tools, so
nobody could move the records, audit them consistently or learn from them
across deployments.

CHAP defines the events on the wire. An override carries its diff and its
reason, an abstention its reason, a handoff its context and a whisper its
typed options. An agent moves up a mode on documented evidence, and a
deliberation closes under a quorum rule.

---

## Adoption

### How long does it take to implement CHAP?

Core takes a weekend in any language with basic JSON tooling. The
reference in [`reference/core/`](./reference/core/) is one short server
file in TypeScript. The `review` profile takes another day, for the state
machine and the method handlers.

A production deployment takes weeks. Little of that goes on the protocol,
where you add `identity-oidc` and `security-signed`. Most of it is the
usual production engineering, such as durable storage for the log,
monitoring, high availability, retention and incident playbooks.

### Can I implement Core and call myself CHAP-compliant?

The 0.3 text does not allow it. The Minimal level in
[SPECIFICATION.md §17](./SPECIFICATION.md#17-conformance) also needs
Ed25519 signing, the hash-chained log, `participant.describe` and three
`review/1.0` methods. Say exactly what you implement and which harness
tests pass. Milestone 0.4 replaces the levels.

### Which profiles are "must have"?

Most production deployments need `review`, which turns people's edits to
an agent's work into data a team can learn from. The rest follow in order
of typical demand:

1. `modes`, for safe rollout.
2. `identity-oidc`, for verified identity.
3. `routing`, for choosing an assignee and a depth of review by cost and
   criticality.
4. `control`, for pausing, resuming and rolling back.
5. `security-signed`, for non-repudiation, so that nobody can deny a call
   they signed.
6. `audit-scitt`, for regulated audits.
7. `deliberation`, `handoff`, `whisper` and `identity-vc`, for workflows
   that need them.

### How do I handle cost, criticality, or confidence in CHAP?

CHAP separates the signals, the decisions made from them and the policies
behind those decisions.

The signals are in Core, where every task and every artefact can carry a
`routing_hints` object. On a task it says what the work is and what it may
cost (`criticality`, `deadline`, `max_cost_usd`, `risk_tier`). On an
artefact it says what was produced and at what cost (`confidence`,
`model_id`, `cost_consumed_usd`, `latency_ms`). The coordinator records
the values with the call, signed under `security-signed/1.0` and hashed
when the chain is on. It gives them no meaning, since confidence depends
on the model and criticality on the operator.

The decisions belong to the optional `routing/1.0` profile. `task.route`
picks an assignee from the candidates, `review.depth` decides whether to
skip, spot-check or fully review, and `escalate.auto` evaluates rules and
says who should take the task when one fires. Each decision is a
`route_decision` artefact that cites the exact hints it used. The
coordinator holds it in the workspace and returns it to the caller. The
audit log records only the request, so keep the response if you will need
the reasons later.

The policies live outside CHAP. A `policy_id` resolves under the
workspace's `routing_policy_uri`, and what that document says is the
operator's business. Routing decisions can be audited from end to end
without CHAP becoming a policy engine.

A workspace that wants cost-aware routing enables `core`, `review`,
`modes` and `routing`. The hints are optional everywhere.

### Do I need every profile to be useful?

No, Core alone is useful when people review the agent's work somewhere
else, and `review` makes it much more so. Profiles add to Core, and one
you leave out costs you nothing.

### Does CHAP guarantee that human feedback actually reaches the next model?

No, that part is work for your team, and CHAP records the feedback in a
form they can use. Every override carries a diff, a reason and tags. It
can be grouped by tag or by reviewer, its original artefact can be cited,
and the log can be replayed. Someone still has to turn it into a better
prompt, a fine-tuning set or a change to what the agent retrieves. A team
that does none of this still has the data, which without CHAP would never
have been captured.

### Is CHAP versioned?

Yes, releases follow
[`ROADMAP.md`, Version numbers](./ROADMAP.md#version-numbers), and a
workspace advertises its profiles with their versions, such as
`review/1.0`. From 0.3.0 it refuses the methods of a profile it does not
advertise. Requests carry a protocol version from 0.4, and the parts of
CHAP gain maturity levels in 0.5. Changes go through a CHAP Enhancement
Proposal (CEP), as [`GOVERNANCE.md`](./GOVERNANCE.md) describes.

### Will my Core implementation keep working as profiles evolve?

There is no guarantee before 1.0. A minor release may break things, and
its changelog lists each break with a migration. From 1.0 the
specification follows Semantic Versioning, and a breaking change to a
Stable profile takes a new major version
([`ROADMAP.md`, Version numbers](./ROADMAP.md#version-numbers)).

---

## Cultural and organisational fit

### Will a permanent record of overrides feel like surveillance to my team?

It can, and the worry deserves to be taken seriously. Data that helps one
team learn from its mistakes can be turned against people in an
organisation where trust is low. We have seen this in practice. "Overrides
by reviewer" reads one way to a senior engineer, another way to a junior
one, and differently again to someone who has been quietly working around
a tool they do not trust.

CHAP does not choose what is aggregated, who sees it or what is done about
the patterns. Your deployment does, and the choice has consequences. A
team that counts overrides by reviewer and uses the count to manage
performance will hurt itself. One that counts them by tag and path, and
uses the count to improve the agent, will help itself.

If your team is not ready for that visibility, CHAP is probably the wrong
thing to introduce yet, and a conversation about trust has to come first.
Their reasons may be entirely legitimate, concerns about job design or
autonomy among them. Aggregates about the agent's behaviour are usually
safe. Aggregates about a named person need the controls you apply to any
other personal performance data, and probably the same consent and
notification.

### Is this overkill for a small team or a single-tool project?

It may be. Five people building a one-off retrieval system for one client,
with no trust boundary to cross and no compliance duty to anyone else, can
probably get by with logs and conversations. Core alone exists for cases
like theirs, and it takes a weekend to build.

Six months later the client may ask the same five people to demonstrate
"AI governance" to its customers, and they will be retrofitting something
shaped like CHAP. These are signs that the structure is starting to pay
for itself:

- Your work crosses an organisational boundary, to a customer, a regulator
  or a partner.
- More than one person needs to know what the agent decided last week.
- You run more than one version of an agent, and want to know which
  version produced which output.
- You are building up compliance debt that will fall due when someone
  outside asks how your AI is governed.
- You want to learn from patterns in the overrides, and today you guess.

If none of these applies, Core alone is fine, and so is no CHAP at all. If
one does, starting now costs less than a retrofit. The twelve worked
scenarios in [`IN_PRACTICE.md`](./IN_PRACTICE.md) run from a solo developer
to manufacturing under good manufacturing practice (GMP), so that you can
find the one nearest to yours.

---

## Identity and security

### Why does Core not require message signing?

Most internal deployments do not need it, and requiring it would have made
Core much harder to implement. Core works over TLS with bearer tokens, or
over mutual TLS (mTLS). Where non-repudiation matters, add the
`security-signed` profile.

### Why Ed25519 and not RSA or ECDSA?

Ed25519 is fast, its signatures are 64 bytes long and it leaves no
parameters to choose. Every major protocol that specified a signature
scheme in the last decade has adopted it, among them TLS 1.3, SSH, DNSSEC
and COSE. RSA brings a range of parameters and ECDSA needs careful
handling of nonces, and neither would add anything that CHAP lacks.

If your compliance rules need another scheme, `security-signed` writes a
signature as `<alg>:<kid>:<sig>`, which leaves room for more algorithms.
Ed25519 is the required baseline, and a CEP can add others.

### Does CHAP require a specific identity provider?

No, nothing in the protocol depends on a vendor. `identity-oidc` works
with any OIDC-compliant provider that supports `cnf.jwk`, or that you can
wrap with a shim that issues DPoP. `identity-vc` works with any
W3C-compliant issuer of verifiable credentials.

### Who can approve, reject, or override a review?

The coordinator checks four conditions, in order, and refuses a decision
that fails one with `-32011`. The sender named in `from` must be a joined
member of the workspace. (Every method outside the exemptions in
SPECIFICATION.md §6.3.1 has this check, the `routing/1.0` methods and
`participant.leave` from 0.3.0.) From 0.3.5 the sender must not be an
author of the work under review, and must be a person where the task
requires review. The sender must also be one of the reviewers in the `to`
of `review.request`.

The `rule` field (`any_one_approves`, `all_approve`, `quorum:N`) says how
many of those reviewers must decide. To let any member review, address the
request to the workspace (`to: "workspace:<id>"`) or to a group
(`to: "group:<id>"`). Either is a broadcast, which opens the review to
every member except the authors. A `group:` address does not narrow the
review to the members of that group, and a review that the task requires
takes no broadcast address.

`identity-oidc` and `identity-vc` add a verified real-world identity on
top of membership, which is checked with or without them. Someone who has
not joined yet, such as an escalation target or an emergency approver, has
to join before they can decide. The audit log records the join, so no
decision is ever attributed to someone who was not a participant. See
SPECIFICATION.md §6.3.1 and profiles/review.md §3.2.

### How does CHAP handle GDPR / right-to-be-forgotten?

An append-only log conflicts with a right to erasure, so CHAP's pattern
keeps personal data outside the log ([`HANDBOOK.md`](./HANDBOOK.md) §8.3,
and the limitation on confidentiality in [`SECURITY.md`](./SECURITY.md)
§8):

1. Pseudonymise personal data in envelopes wherever possible.
2. Refer to what is left through a redaction key, and keep the data in a
   separate store that can be changed.
3. When someone exercises the right, rotate or destroy the key. The
   cleartext cannot be recovered after that, and the envelope keeps its
   hash and signature, so the chain still verifies.

### What is the threat model?

[`SECURITY.md`](./SECURITY.md) sets it out in full, and these are its main
points:

- The transport may be observed, and the integrity of the log does not
  depend on confidentiality.
- The coordinator is trusted to order the log and store it. Where
  `security-signed/1.0` is in force, a malicious coordinator cannot forge
  a signed call. That holds for a verifier who knows the members' keys
  from an outside source, since the coordinator itself keeps the list of
  keys. The coordinator still writes the chain and, from 0.3.0, the
  outcome of each refusal.
- One compromised participant must not destroy the integrity of decisions
  that others made.
- The log is ordered by acceptance, whatever the sender's clock says. From
  0.3.0, a signed copy of a recorded refusal is answered with that
  refusal, and from 0.3.5 a signed copy of an accepted call is refused
  with `-32075`. An unsigned copy is evaluated again
  ([`SECURITY.md`](./SECURITY.md#envelope-id-replay)).

Three things are out of scope. Use TLS for confidentiality, normal rate
limiting against denial of service, and a hardened library against
side-channel attacks on the signing code.

---

## Audit and compliance

### Is CHAP suitable for regulated environments?

It can be, with the right profiles and deployment controls. Until
milestone 0.6, authenticate joins in front of the coordinator. No outside
security review has taken place yet ([`SECURITY.md`](./SECURITY.md) §8).

A regulated deployment typically uses `core`, `review`, `identity-oidc`
(or `identity-vc`), `security-signed` and `audit-scitt`, which give you:

- A verified identity for each participant.
- Non-repudiation for each message.
- A hash-chained log that `audit.verify_chain` checks, and SCITT
  statements for a transparency service you connect.
- Structured records of approvals, rejections, overrides, abstentions and
  escalations.
- Step-up authentication for privileged operations.

CHAP provides the hooks, and whether you satisfy a regime such as SOX,
HIPAA, GDPR, FDA QSR or the EU AI Act depends on your deployment's
controls.

### Does the audit log work offline?

You cannot verify it offline yet. The coordinator keeps the log and, with
the chain on, links its entries by hash
([SPECIFICATION.md §10.1](./SPECIFICATION.md#101-evidence-chain)).
`audit.verify_chain` checks the links on the coordinator, and neither
coordinator ships an offline verifier. Milestone 0.6 adds one, with an
export format.

`audit-scitt/1.0` adds an outside witness under the SCITT architecture
([RFC 9943](https://www.rfc-editor.org/rfc/rfc9943)).
`audit.submit_to_scitt` builds a statement for each entry and hands it to
a submitter you supply, which signs and registers it, and
`audit.verify_receipt` calls a verifier you supply.

### How long should I keep the audit log?

Your deployment decides, since the protocol imposes no retention policy.
Operational workspaces typically keep theirs for 1 to 2 years,
compliance-relevant ones for 7 and healthcare-regulated ones for 10 or
more.

### Who runs the SCITT service?

You can, or a third-party notary or a federation can. SCITT is the
standard, and the service is software. In production use a third party, so
that whoever runs the coordinator is not also its notary. For development,
a service in the same organisation is fine. Neither reference coordinator
runs one, and you connect yours through the submitter option.

---

## Composition and interop

### Can I mix CHAP with my existing app?

Yes, CHAP is a protocol, and your app calls it like any other API. You use
it for the work that several parties share, and the rest of the app stays
as it is. This is a common pattern:

- The app's UI calls CHAP methods.
- Its database mirrors the workspace's state for the UI to render.
- Its audit needs are met by querying the CHAP audit log.
- Your existing identity system feeds OIDC tokens to CHAP.

### What if I already use MCP?

You keep using it, and nothing about your MCP setup changes. Your agents
call their tools as before, and the library helper `wrapMcpToolCall`, or
`wrap_mcp_tool_call` in Python, records the citation of a call in one
line. If a coordinator runs as an MCP server, the MCP clients you already
use can drive a CHAP workspace alongside their other servers.

### What about A2A?

The same goes for A2A. A peer appears in the workspace as a
`service:bridge…` participant, and `wrapA2aMessageExchange`, or
`wrap_a2a_message_exchange` in Python, records the citation of an
exchange. If a coordinator runs as an A2A agent, other orchestrators
register it by URL and delegate work to it.

### Can I use CHAP without MCP or A2A?

Yes, neither is required. Your agents then reach their tools and remote
peers in whatever way they do today.

### Can CHAP carry binary content?

Envelopes are JSON, so a small payload of a kilobyte or two can be
embedded in an artefact as base64. Store anything larger, such as images,
PDFs and audio, separately, and refer to it by URL or by content hash.

---

## Governance and licensing

### Who runs CHAP?

The maintainers listed in [`MAINTAINERS.md`](./MAINTAINERS.md) review and
merge changes and run releases, and protocol decisions rest with the
maintainer named there. Substantive changes go through a CEP.
[`GOVERNANCE.md`](./GOVERNANCE.md) describes the structure intended for
CHAP's promotion to the standards track.

### Is CHAP free to use?

Yes, the specification text listed in `LICENSE-SPEC.md` is CC BY 4.0, and
everything else, the reference code included, is Apache 2.0, which carries
a patent licence from the people who contributed the code. A royalty-free
patent commitment for the specification arrives in milestone 0.5.

### Can my company contribute?

Yes, as [`CONTRIBUTING.md`](./CONTRIBUTING.md) describes. Send small
changes, such as clarifications, typos and schema fixes, as pull requests.
Substantive changes go through a CEP.

### Can my company brand a fork?

Yes, under three constraints ([`GOVERNANCE.md`](./GOVERNANCE.md) §7):

1. Use a name that is clearly distinct from CHAP.
2. Claim CHAP conformance only if you pass the suite.
3. Submit changes back upstream if they should be part of CHAP.

---

## Implementation specifics

### What language should I implement CHAP in?

Any language with libraries for HTTP and JSON will do, and
`security-signed` also needs Ed25519 and JCS. The reference
implementations are in TypeScript and Python. Ports to Go, Rust, Java and
C# are welcome.

### Do I need a database for Core?

No, both coordinators hold state in memory. They can save it to a store
you configure, such as the SQLite store each package ships, and the
protocol has no opinion on the database. From 0.3.5 a call whose write to
a synchronous store fails is refused with `-32603` and takes no effect. An
asynchronous store writes after the call has been answered, and milestone
0.5 decides whether a call must be stored first.

### How do I handle high throughput?

Core's bottleneck is typically the audit log, and two patterns help:

1. A single coordinator writes to append-only storage, such as Postgres
   COPY, or Kafka as the log.
2. Each coordinator owns a subset of the workspaces, and traffic between
   workspaces uses the bridge pattern.

Most deployments reach the limits of audit volume before those of
throughput, so size for storage.

### What about partial failures and idempotency?

Neither coordinator tracks envelope ids. From 0.3.5 a signed call that is
sent again unchanged is refused with `-32075`, which tells the client that
the first one took effect. An unsigned call that took effect is evaluated
again. To retry `task.create` safely, give it an `idempotency_key`. When a
create arrives with a key the coordinator has already seen, it returns the
original task and makes no duplicate and no second audit entry.
`task.create` is the one method that takes a key until milestone 0.5.

### How do real-time UIs get updates?

Neither reference coordinator pushes, so a UI polls `audit.read` and
passes the last `next_seq` it received as `range.from_seq`. An application
that embeds a coordinator can also register an audit listener (`onAudit`
in TypeScript, `add_audit_listener` in Python) and forward entries itself.
[SPECIFICATION.md §14](./SPECIFICATION.md#14-transports) describes
bindings for WebSocket, server-sent events (SSE) and message brokers that
neither coordinator implements. Milestone 0.5 decides on notifications.

---

## What to read next

| For | Read |
|---|---|
| Something to run | [`START_HERE.md`](./START_HERE.md) |
| Operating CHAP | [`HANDBOOK.md`](./HANDBOOK.md) |
| Details of the messages | [`core/SPEC.md`](./core/SPEC.md) and the profile documents |
| Scenarios from end to end | [`examples/`](./examples/) |
| Use with adjacent protocols | [`integrations/`](./integrations/) |
| Governance and contribution | [`GOVERNANCE.md`](./GOVERNANCE.md) and [`CONTRIBUTING.md`](./CONTRIBUTING.md) |
