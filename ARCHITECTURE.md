# CHAP architecture

This page explains the design choices behind CHAP, how its parts fit
together, and which deployment topologies are practical. It is
informative, and sets no requirements. For the messages the coordinators
send, see [core/SPEC.md](./core/SPEC.md) §2.

---

## 1. The protocol stack

CHAP sits alongside MCP and A2A, and each protocol has a single concern.
MCP connects an agent to tools, A2A connects it to agents outside, and
CHAP holds the workspace in the middle.

```mermaid
%%{init: {
  "theme": "base",
  "themeVariables": {
    "fontSize": "20px",
    "fontFamily": "Arial, Helvetica",
    "primaryColor": "#FFFFFF",
    "primaryTextColor": "#1A1A1C",
    "primaryBorderColor": "#1A1A1C",
    "lineColor": "#8A8580",
    "edgeLabelBackground": "#FFF8F2"
  },
  "flowchart": { "curve": "linear", "nodeSpacing": 70, "rankSpacing": 90 }
}}%%
flowchart LR
    classDef human fill:#1A1A1C,stroke:#1A1A1C,stroke-width:2px,color:#FFFFFF
    classDef agent fill:#FF8247,stroke:#BC3900,stroke-width:2px,color:#1A1A1C
    classDef coord fill:#FFFFFF,stroke:#1A1A1C,stroke-width:4px,color:#1A1A1C
    classDef tool fill:#F6EEE8,stroke:#B9AEA5,stroke-width:2px,color:#1A1A1C
    classDef peer fill:#FFE3D5,stroke:#EA4700,stroke-width:2px,color:#1A1A1C

    H1["Human<br/>Reviewer"]:::human
    H2["Human<br/>Approver"]:::human
    A1["Agent<br/>Drafter"]:::agent
    C["Coordinator<br/>(CHAP)"]:::coord
    T["Tool Server<br/>(MCP)"]:::tool
    P["Peer Agent<br/>(A2A)"]:::peer

    H1 ===|CHAP| C
    H2 ===|CHAP| C
    A1 ===|CHAP| C
    A1 -.->|MCP| T
    A1 -.->|A2A| P
```

Solid lines are CHAP, and dotted lines are MCP and A2A.

---

## 2. Core primitives

CHAP has a small set of primitives. Tasks live inside workspaces and
produce artefacts, and participants send messages.

```mermaid
%%{init: {
  "theme": "base",
  "themeVariables": {
    "fontSize": "20px",
    "fontFamily": "Arial, Helvetica",
    "primaryColor": "#FFFFFF",
    "primaryTextColor": "#1A1A1C",
    "primaryBorderColor": "#1A1A1C",
    "lineColor": "#8A8580",
    "edgeLabelBackground": "#FFF8F2"
  }
}}%%
classDiagram
    direction TB
    class Workspace {
      +id
      +state
      +mode
      +members
      +routing_policy_uri
      +evidence_head
    }
    class Participant {
      +uri
      +type
      +jwks
      +capabilities
      +scopes
    }
    class Task {
      +id
      +kind
      +state
      +mode
      +assignee
      +delegator
    }
    class Artefact {
      +id
      +kind
      +content
      +citations
      +content_hash
    }
    class EvidenceEntry {
      +seq
      +arrived
      +envelope
      +made
      +request
      +outcome
      +prev_hash
    }
    class Message {
      +jsonrpc
      +id
      +method
      +params
      +sig
    }

    Workspace "1" --> "*" Participant : members
    Workspace "1" --> "*" Task : holds
    Workspace "1" --> "*" EvidenceEntry : append-only log
    Task "1" --> "*" Artefact : produces
    Message "1" --> "0..1" EvidenceEntry : becomes
    Participant "1" --> "*" Message : sends
```

Every accepted message that changes state becomes one entry in the
workspace's log, the `EvidenceEntry` of the diagram. From 0.3.0 so does a
member's refused attempt at a governed action, held under `request` with
its outcome
([SPECIFICATION.md §10.1](./SPECIFICATION.md#101-evidence-chain)). Reads
are never recorded. `audit-scitt/1.0` or a coordinator option switches the
hash chain on. A message carries `workspace`, `from`, `to` and `ts` inside
`params`, and a top-level `sig` under `security-signed/1.0`.

The coordinator decides whether to accept a message in layers, from the
innermost outwards:

1. Core checks membership. The actor, named in `from`, must be a joined
   member of the workspace. Both coordinators check this for the Core task
   methods, the `review/1.0` methods, `workspace.set_profiles` and every
   control, deliberation, handoff and whisper method, and from 0.3.0 for
   `participant.leave` and the `routing/1.0` methods.
2. A profile may narrow which members can call a method. `review/1.0`
   requires the actor of a review decision to be one of the reviewers the
   review was addressed to and, from 0.3.5, not to be an author of the
   work and to be a person where the task requires review.
   `deliberation/1.0` requires a voter to be in the deliberation's voter
   list, and `handoff/1.0` requires the recipient to be a member.
3. `identity-oidc/1.0` and `identity-vc/1.0` bind a verified real-world
   identity to the actor. They add to membership, so where one of them is
   in force the actor must be a member with a freshly verified identity.

Each layer is audited. A conforming Core implementation must enforce the
first unconditionally, and the workspace's profiles switch on the others.

---

## 3. Task lifecycle

A task is the unit of work, and its state machine is small and explicit.
The diagram shows the common path, and
[SPECIFICATION.md §8.1](./SPECIFICATION.md#81-lifecycle) has the
exhaustive transition table.

```mermaid
%%{init: {
  "theme": "base",
  "themeVariables": {
    "fontSize": "20px",
    "fontFamily": "Arial, Helvetica",
    "primaryColor": "#FFFFFF",
    "primaryTextColor": "#1A1A1C",
    "primaryBorderColor": "#1A1A1C",
    "lineColor": "#8A8580",
    "edgeLabelBackground": "#FFF8F2"
  }
}}%%
stateDiagram-v2
    direction TB
    [*] --> Created : task.create
    Created --> InProgress : task.update
    Created --> ReviewRequested : review.request
    Created --> Completed : task.complete
    InProgress --> ReviewRequested : review.request
    InProgress --> Completed : task.complete
    Completed --> ReviewRequested : review.request
    ReviewRequested --> Completed : decide.approve / decide.override
    ReviewRequested --> Declined : decide.reject
    ReviewRequested --> InProgress : decide.reject (request_revision)
    ReviewRequested --> Abstained : abstain.declare
    Abstained --> Escalated : escalate.raise
    InProgress --> Escalated : escalate.raise
    InProgress --> Paused : control.pause
    Paused --> InProgress : control.resume
    InProgress --> Cancelled : control.cancel
    InProgress --> Superseded : control.supersede
    Completed --> [*]
    Cancelled --> [*]
    Superseded --> [*]
```

Four of the states need explaining:

- `Completed` is terminal, and `review.request` still accepts a completed
  task. Completing a task and then requesting review of its output is one
  of the two ways to submit a draft. The other is `review_required` on
  `task.create`, where `task.complete` opens the review itself.
- `Declined` does not block the work, which can go back to a reviewer with
  another `review.request` or move on with `escalate.raise`.
- `Abstained` is where `abstain.declare` leaves a task, with no one new
  assigned to it. A follow-up `escalate.raise` marks the task `Escalated`
  and creates a successor task for the escalation target.
- `Superseded` is how work is redone. The superseded task remains in the
  evidence chain, linked to its successor.

---

## 4. The evidence chain

CHAP's audit guarantee is an append-only log for each workspace, whose
entries are linked by hash when the chain is on.

```mermaid
%%{init: {
  "theme": "base",
  "themeVariables": {
    "fontSize": "20px",
    "fontFamily": "Arial, Helvetica",
    "primaryColor": "#FFFFFF",
    "primaryTextColor": "#1A1A1C",
    "primaryBorderColor": "#1A1A1C",
    "lineColor": "#8A8580",
    "edgeLabelBackground": "#FFF8F2"
  },
  "flowchart": { "curve": "linear", "nodeSpacing": 50, "rankSpacing": 50, "padding": 16 }
}}%%
flowchart TB
    classDef entry fill:#FFFFFF,stroke:#1A1A1C,stroke-width:2px,color:#1A1A1C
    classDef chkpt fill:#FFE3D5,stroke:#EA4700,stroke-width:2px,stroke-dasharray:6 5,color:#1A1A1C
    classDef anchor fill:#F6EEE8,stroke:#B9AEA5,stroke-width:2px,color:#1A1A1C

    E0["<b>entry 0</b><br/>workspace.create"]:::entry
    E1["<b>entry 1</b><br/>task.create"]:::entry
    E2["<b>entry 2</b><br/>task.update"]:::entry
    E3["<b>entry 3</b><br/>task.complete"]:::entry
    E4["<b>entry 4</b><br/>review.request"]:::entry
    E5["<b>entry 5</b><br/>decide.approve"]:::entry
    CK["<b>checkpoint</b><br/>specified and unbuilt"]:::chkpt
    AN["<b>external anchor</b>"]:::anchor

    E0 -->|prev_hash| E1
    E1 -->|prev_hash| E2
    E2 -->|prev_hash| E3
    E3 -->|prev_hash| E4
    E4 -->|prev_hash| E5
    E5 -. signs head .-> CK
    CK -. publishes to .-> AN
```

`audit.verify_chain` replays the whole log, so its cost is O(n) in
entries, and it refuses ranges. Checkpoints are specified and not yet
built.

---

## 5. Mode ceilings

Each task runs in `shadow`, `trial` or `production` mode, and a
workspace's mode ceiling is the highest mode a new task may carry. The
coordinator checks it at `task.create`, `control.supersede` and
`escalate.raise`, and under `modes/1.0` a trial task requires review.
Withholding shadow output is the deployment's job.

```mermaid
%%{init: {
  "theme": "base",
  "themeVariables": {
    "fontSize": "20px",
    "fontFamily": "Arial, Helvetica",
    "primaryColor": "#FFFFFF",
    "primaryTextColor": "#1A1A1C",
    "primaryBorderColor": "#1A1A1C",
    "lineColor": "#8A8580",
    "edgeLabelBackground": "#FFF8F2"
  },
  "flowchart": { "curve": "linear", "nodeSpacing": 70, "rankSpacing": 90, "padding": 22 }
}}%%
flowchart TB
    classDef mode fill:#FFFFFF,stroke:#1A1A1C,stroke-width:2px,color:#1A1A1C
    classDef ok fill:#E3F2E9,stroke:#1B7F4B,stroke-width:2px,color:#1A1A1C
    classDef block fill:#1A1A1C,stroke:#1A1A1C,stroke-width:2px,color:#FFFFFF

    IN["task.create or control.supersede<br/>mode = X"]:::mode
    CHK{"X ≤ workspace<br/>mode_ceiling?"}
    NO["refuse<br/>-32040<br/>mode_ceiling_exceeded"]:::block
    TRIAL{"X = trial and<br/>modes/1.0 advertised?"}
    REVIEW["create the task<br/>review required"]:::ok
    PLAIN["create the task"]:::ok

    IN --> CHK
    CHK -- no  --> NO
    CHK -- yes --> TRIAL
    TRIAL -- yes --> REVIEW
    TRIAL -- no  --> PLAIN
```

A workspace's mode is fixed at creation until `workspace.set_mode` is
built. Promotion goes through `control.set_mode_ceiling`, which raises or
lowers the ceiling. The call is privileged and recorded, and step-up
guards it where the coordinator enforces step-up.

---

## 6. Override capture

A person who modifies an agent's draft produces a structured record, with
the diff, the rationale and tags.

```mermaid
%%{init: {
  "theme": "base",
  "themeVariables": {
    "fontSize": "18px",
    "fontFamily": "Arial, Helvetica",
    "primaryColor": "#FFFFFF",
    "primaryTextColor": "#1A1A1C",
    "primaryBorderColor": "#1A1A1C",
    "lineColor": "#8A8580",
    "edgeLabelBackground": "#FFF8F2",
    "actorBkg": "#1A1A1C",
    "actorTextColor": "#FFFFFF",
    "actorBorder": "#1A1A1C",
    "actorLineColor": "#8A8580",
    "signalColor": "#1A1A1C",
    "signalTextColor": "#1A1A1C",
    "sequenceNumberColor": "#FFFFFF",
    "labelTextColor": "#1A1A1C",
    "noteBkgColor": "#FFE3D5",
    "noteTextColor": "#1A1A1C",
    "noteBorderColor": "#EA4700"
  }
}}%%
sequenceDiagram
    autonumber
    participant A as Agent (Drafter)
    participant C as Coordinator
    participant H as Human (Reviewer)

    rect rgb(255, 248, 242)
      A->>C: task.complete (draft output)
      A->>C: review.request (draft artefact, to: reviewer)
      H->>C: audit.read (finds the request)
      H->>H: edits the draft locally
      H->>C: decide.override<br/>(diff + rationale + tags)
      C->>C: produce override artefact<br/>+ append to the log
      A->>C: audit.read (finds the override)
      Note over C: override artefact keeps<br/>the original draft in<br/>"based_on_artefact"
    end
```

Without CHAP, all anyone knows of an override is that a person changed
something and clicked Save. The record that CHAP keeps, signed where
`security-signed/1.0` is on, lets other systems learn from the change at
once, without reverse-engineering the UI. Anyone can analyse the patterns
in a workspace's overrides, which used to be lost as tribal knowledge.

---

## 7. Multi-human deliberation

When more than one person needs to weigh in, CHAP carries the thread. In
this illustrative example two leads vote for a hotfix and the security
lead vetoes it.

```mermaid
%%{init: {
  "theme": "base",
  "themeVariables": {
    "fontSize": "18px",
    "fontFamily": "Arial, Helvetica",
    "primaryColor": "#FFFFFF",
    "primaryTextColor": "#1A1A1C",
    "primaryBorderColor": "#1A1A1C",
    "lineColor": "#8A8580",
    "edgeLabelBackground": "#FFF8F2",
    "actorBkg": "#1A1A1C",
    "actorTextColor": "#FFFFFF",
    "actorBorder": "#1A1A1C",
    "actorLineColor": "#8A8580",
    "signalColor": "#1A1A1C",
    "signalTextColor": "#1A1A1C",
    "sequenceNumberColor": "#FFFFFF",
    "labelTextColor": "#1A1A1C",
    "noteBkgColor": "#FFE3D5",
    "noteTextColor": "#1A1A1C",
    "noteBorderColor": "#EA4700"
  }
}}%%
sequenceDiagram
    autonumber
    participant C as Coordinator
    participant H1 as Human (Eng Lead)
    participant H2 as Human (Security)
    participant H3 as Human (Product)

    rect rgb(255, 248, 242)
      H1->>C: deliberate.open (ship hotfix?<br/>rule, weights, veto, to: H1 H2 H3)
      H1->>C: deliberate.comment ("risk seems low")
      H2->>C: deliberate.comment ("CVE-2026-1234 still open")
      H3->>C: deliberate.comment ("CSAT impact significant")
      H1->>C: deliberate.vote (yea)
      H3->>C: deliberate.vote (yea)
      H2->>C: deliberate.vote (nay, veto)
      H1->>C: deliberate.close
      C->>C: rule: weighted_vote_with_veto<br/>→ outcome: rejected
      C-->>H1: outcome + tally
      Note over H2,H3: read the entries<br/>with audit.read
    end
```

Each `deliberate.open` sets the decision rule. `deliberation/1.0` accepts
`any_one_approves`, `all_approve`, `quorum:n`, `weighted_vote:threshold`
and `weighted_vote_with_veto:threshold`, and `review/1.0` accepts the
first three. The coordinator pushes nothing to participants, so each reads
the thread with `audit.read`.

---

## 8. Composition: CHAP + MCP + A2A

A deployment can compose all three protocols.

```mermaid
%%{init: {
  "theme": "base",
  "themeVariables": {
    "fontSize": "20px",
    "fontFamily": "Arial, Helvetica",
    "primaryColor": "#FFFFFF",
    "primaryTextColor": "#1A1A1C",
    "primaryBorderColor": "#1A1A1C",
    "lineColor": "#8A8580",
    "edgeLabelBackground": "#FFF8F2",
    "clusterBkg": "#FFF8F2",
    "clusterBorder": "#DCCFC4",
    "titleColor": "#1A1A1C"
  },
  "flowchart": { "curve": "linear", "nodeSpacing": 50, "rankSpacing": 60, "padding": 16 }
}}%%
flowchart TB
    classDef human fill:#1A1A1C,stroke:#1A1A1C,stroke-width:2px,color:#FFFFFF
    classDef agent fill:#FF8247,stroke:#BC3900,stroke-width:2px,color:#1A1A1C
    classDef coord fill:#FFFFFF,stroke:#1A1A1C,stroke-width:4px,color:#1A1A1C
    classDef tool fill:#F6EEE8,stroke:#B9AEA5,stroke-width:2px,color:#1A1A1C
    classDef bridge fill:#FFFFFF,stroke:#1A1A1C,stroke-width:2px,color:#1A1A1C
    classDef ext fill:#FFE3D5,stroke:#EA4700,stroke-width:2px,color:#1A1A1C

    subgraph WS["<b>CHAP Workspace</b>"]
      H["Human"]:::human
      A["Agent"]:::agent
      C["<b>Coordinator</b>"]:::coord
      B["A2A Bridge"]:::bridge
    end

    T1["Tool<br/>(orders)"]:::tool
    T2["Tool<br/>(shipping)"]:::tool
    EXT["External Agent<br/>(partner org)"]:::ext

    H -->|CHAP| C
    A -->|CHAP| C
    B -->|CHAP| C
    A -.->|MCP| T1
    A -.->|MCP| T2
    B ====>|A2A| EXT
```

When a regulator asks to see everything that produced one customer reply,
the coordinator returns:

- The CHAP messages, signed under `security-signed/1.0` and hash-linked
  when the chain is on.
- The MCP tool invocations they cite, with hash-verified inputs and
  outputs.
- The A2A correlations they cite, with cross-system attestation.

### 8.1 Inward composition: MCP-clients and A2A-orchestrators driving CHAP

In the diagram CHAP reaches outward, citing MCP tool calls and bridging to
A2A peers. Composition also runs inward, in the same way. A coordinator
can present itself as an MCP server or an A2A agent, with every CHAP
method exposed as a tool or skill. Then an MCP client (Claude Desktop,
Cursor, Claude Code) or an A2A orchestrator (Azure AI Foundry, Amazon
Bedrock AgentCore, Google ADK) can drive the workspace with no
CHAP-specific code.

Both directions can be used together. `packages/coordinator-mcp/` holds
the adapter for MCP and `packages/coordinator-a2a/` the one for A2A, and
runnable reference servers for each are in `reference/mcp-server-{ts,py}/`
and `reference/a2a-server-{ts,py}/`. Both A2A adapters speak A2A 1.0 and
also answer A2A 0.3 clients.

---

## 9. Deployment topologies

CHAP describes three deployment topologies, each with different trade-offs
in trust and operation.

```mermaid
%%{init: {
  "theme": "base",
  "themeVariables": {
    "fontSize": "20px",
    "fontFamily": "Arial, Helvetica",
    "primaryColor": "#FFFFFF",
    "primaryTextColor": "#1A1A1C",
    "primaryBorderColor": "#1A1A1C",
    "lineColor": "#8A8580",
    "edgeLabelBackground": "#FFF8F2",
    "clusterBkg": "#FFF8F2",
    "clusterBorder": "#DCCFC4",
    "titleColor": "#1A1A1C"
  },
  "flowchart": { "curve": "linear", "nodeSpacing": 50, "rankSpacing": 60, "padding": 18 }
}}%%
flowchart TB
    classDef coord fill:#FFFFFF,stroke:#1A1A1C,stroke-width:4px,color:#1A1A1C
    classDef part fill:#1A1A1C,stroke:#1A1A1C,stroke-width:2px,color:#FFFFFF
    classDef peer fill:#FFE3D5,stroke:#EA4700,stroke-width:2px,color:#1A1A1C

    subgraph T1["<b>1. Coordinator-mediated</b>"]
      direction LR
      P1A["participant"]:::part
      P1B["participant"]:::part
      P1C["participant"]:::part
      C1["<b>Coordinator</b>"]:::coord
      P1A --- C1
      P1B --- C1
      P1C --- C1
    end

    subgraph T2["<b>2. Peer-to-peer</b>"]
      direction LR
      P2A["participant"]:::part
      P2B["participant"]:::part
      P2C["participant"]:::part
      P2A --- P2B
      P2B --- P2C
      P2A --- P2C
    end

    subgraph T3["<b>3. Federated</b>"]
      direction LR
      C3A["<b>Coord A</b>"]:::coord
      BR["<b>Bridge</b><br/>A2A"]:::peer
      C3B["<b>Coord B</b>"]:::coord
      C3A --- BR
      BR --- C3B
    end

    T1 ~~~ T2
    T2 ~~~ T3
```

1. Coordinator-mediated is the default, and simple to operate. One
   coordinator for each workspace checks each call and keeps the log. A
   standby started from the store can take over, and instances on the
   stores the coordinators ship take turns, each reloading a workspace
   another has written before its next call
   ([SPECIFICATION.md §10.3](./SPECIFICATION.md#103-writers)).
2. Peer-to-peer is unsupported. No implementation exists, convergence is
   open, and a chain is extended by one writer at a time
   ([SPECIFICATION.md §10.3](./SPECIFICATION.md#103-writers)).
3. In a federated deployment each organisation runs a coordinator, and
   work crosses between them over A2A through a bridge participant. Each
   local chain remains authoritative within its organisation, and the
   bridge's citations join the evidence across organisations.

---

## 10. Performance characteristics

No benchmark is published yet, and milestone 0.4 adds one to every
release.

---

## 10a. Routing signals vs routing decisions

Real deployments route work by its cost and criticality, since giving
every refund draft and every ad-copy draft the same review would be
absurd. Protocols like CHAP are often pressed to write that logic into the
wire format, as cost thresholds, criticality taxonomies and
auto-escalation rules. We have resisted this, and CHAP carries the signals
without interpreting them.

Core defines two opaque `routing_hints` objects:

| Object | Fields | What it holds |
|---|---|---|
| `Task.routing_hints` | `criticality`, `deadline`, `max_cost_usd`, `risk_tier` | The budget, meaning what the work is and what it may cost |
| `Artefact.routing_hints` | `confidence`, `model_id`, `cost_consumed_usd`, `latency_ms` | The measurement, meaning what was produced, by what and at what cost |

CHAP says nothing about what the values mean. `criticality: high` means
whatever the operator's policy says it means, `confidence: "0.7"` is
calibrated only against the model that produced it, and a `risk_tier` of
`pci-cardholder` is opaque to the protocol. Decimals travel as strings,
because both coordinators refuse a number that is not an integer.

The coordinator records the hints with the call, signed under
`security-signed/1.0` and hashed when the chain is on. If a routing
decision was made because confidence was 0.62 and criticality was high,
the audit log keeps those exact values, so the decision can be audited
later.

The `routing/1.0` profile defines the decisions. `task.route` picks an
assignee, `review.depth` decides how thoroughly to review, and
`escalate.auto` evaluates rules. Each decision produces a `route_decision`
artefact that cites the hints it consulted. The coordinator holds the
artefact in the workspace and returns it to the caller, and the audit log
records the request that produced it.

Because signals and decisions are separate, a Core-only deployment can
carry routing signals across hops without understanding them, and the
audit chain stays intact when an intermediary does not run the routing
profile. Routing rules can also change independently of the protocol. A
new version of a policy is a new `policy_id` that decision artefacts refer
to, and CHAP's version stays the same.

The same principle holds beyond routing. Behaviour belongs to operators,
and CHAP carries the evidence that makes it observable.

---

## 11. What CHAP is not

| CHAP is not | What it does |
|---|---|
| A workflow engine | It carries the messages a workflow engine produces. Which task comes next is state that lives in the application. |
| A knowledge base | It carries artefacts as typed payloads, and the application defines what they mean. |
| A chat protocol | It has `notify.message` for protocol-adjacent communication, and leaves chat to tools such as Slack. |
| A permission system | It leaves roles and method-permission matrices to the deployment. The coordinators check invitations, where a workspace asks for them, and the `admin` role. Until milestone 0.6, authenticate joins to an open workspace and enforce role policy in front of the coordinator. |
| An identity provider | It relies on OIDC, SPIFFE and workload identities, and does not issue tokens. |

---

## 12. Open questions for the next draft

[ROADMAP.md](./ROADMAP.md) is the reference for what is planned and when.
Open items include:

1. Confidentiality, through per-field encryption for evidence entries with
   sensitive content.
2. Convergence of peer-to-peer chains, through CRDT-style merging for the
   peer-to-peer topology.
3. Evidence joins across workspaces, through a canonical algorithm for
   joining the chains of federated deployments.
4. A capability descriptor that states in finer detail what an
   implementation supports. Milestone 0.4 replaces the conformance levels
   with conformance by profile.
5. Post-quantum signatures, with a hybrid Ed25519 + ML-DSA option.
6. An interop test suite, as a formal conformance harness with negative
   tests.
