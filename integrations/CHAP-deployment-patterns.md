# CHAP deployment patterns

This page sets out patterns for running CHAP in production, whatever the
coordinator, the store and the cloud provider. They come from common
multi-agent topologies, and §6 combines them in three reference deployments.

The coordinators in this repository ship HTTP POST, the MCP and A2A adapters
and a SQLite store. They push nothing to clients, enforce no method-role
matrix, hold no key and publish no metrics, so what goes beyond that is for a
coordinator you build or extend.
[`HANDBOOK.md`](../HANDBOOK.md#9-production-deployment) §9 covers production
with the two shipped here, [`core/SPEC.md`](../core/SPEC.md) has the wire
format, [`SPECIFICATION.md`](../SPECIFICATION.md) the method catalogue and
[`ARCHITECTURE.md`](../ARCHITECTURE.md) the architectural model.

---

## 1. The deployment decision space

Four independent choices shape a CHAP deployment:

| Axis              | Options                                                       |
|-------------------|---------------------------------------------------------------|
| Topology          | coordinator-mediated · peer-to-peer · federated               |
| Tenancy           | single-tenant · multi-tenant SaaS · on-premises               |
| Transport         | HTTP POST · WebSocket · HTTP + SSE · message broker (such as NATS or Kafka) |
| Storage           | append-only log · transactional DB · object store (cold)      |

Every combination without peer-to-peer (§2.2) is workable, and the reference
deployments cover the most common pairings.

---

## 2. Topologies

### 2.1 Coordinator-mediated (recommended default)

```
┌──────────────────────────────────────────────────────┐
│              Workspace W                             │
│                                                      │
│   human ──┐                  ┌── agent               │
│           ├──> Coordinator <─┤                       │
│   human ──┘   (mediates,      └── agent              │
│                 signs ack,                           │
│                 keeps chain)                         │
└──────────────────────────────────────────────────────┘
```

The coordinator is a logical role, and in production it is typically a
clustered service. Every message flows through it. It verifies the signature,
enforces the workspace's policy (member list, mode ceiling, method-role
matrix), appends the message to the evidence chain and fans it out to the
recipients, and it may co-sign to attest acceptance.

This topology is the easiest to operate and the most common in production.

### 2.2 Peer-to-peer (advanced)

```
┌────────────────────────────┐
│        Workspace W         │
│                            │
│   human <──────> agent     │
│      ▲             ▲       │
│      └──── peer ───┘       │
│        (gossip chain)      │
└────────────────────────────┘
```

Participants exchange messages directly, and a gossip-style protocol maintains
the evidence chain across them. Each participant acts as the coordinator for
the messages it originates and receives. There is no single point of failure,
but peers may briefly disagree on the chain's head before gossip converges,
and enforcing policy becomes a distributed problem.

No implementation of this topology exists. A CHAP chain is extended by one
writer at a time (SPECIFICATION §10.3), so how several peers' chains would
converge is still open.

### 2.3 Federated

```
┌──── Workspace A ────┐         ┌──── Workspace B ────┐
│                     │         │                     │
│   human ─┐          │         │          ┌─ human   │
│          ├> Coord-A │ <─A2A─> │ Coord-B <┤          │
│   agent ─┘          │         │          └─ agent   │
│                     │         │                     │
└─────────────────────┘         └─────────────────────┘
```

Each workspace has a coordinator and a chain, and work between workspaces
crosses an A2A bridge (see [`CHAP-with-A2A.md`](./CHAP-with-A2A.md)). Each
chain remains authoritative locally, and citations join the evidence across
chains. This is the right topology for collaboration across organisations.

---

## 3. High-availability coordinator

In a coordinator-mediated topology every message depends on the coordinator,
so it has to be highly available. A typical configuration:

```
                ┌────────────┐
                │  Load       │
   clients ──→  │  balancer   │  ──→ N × Coordinator instances
                │  (sticky    │              │
                │   by ws id) │              ▼
                └────────────┘    ┌────────────────────────┐
                                  │ Append-only chain log  │
                                  │ (Postgres, Kafka, etc.)│
                                  └────────────────────────┘
                                              ▲
                                              │
                                      ┌───────────────┐
                                      │ Leader-elect  │
                                      │ (etcd, Raft)  │
                                      └───────────────┘
```

It needs four properties:

- Each workspace has one writer at any moment, because the chain is ordered
  and two writers would race on `prev_hash`. Leader election keyed on the
  workspace id achieves this, through Raft, an etcd lease, Redis Redlock or
  your platform's equivalent. On the shipped SQLite stores, instances take
  turns without it (SPECIFICATION §10.3).
- Clients reach the same instance for a workspace until that instance fails
  over, which minimises state sync between instances.
- Standby instances can serve `workspace.describe`, `audit.read` and other
  read-only methods.
- A workspace takes no writes during leader election, typically for 1-5
  seconds with etcd or Raft leases.

---

## 4. Storage backends

The evidence chain is append-only, and readers either scan forward from a
known `seq` or follow the tail. Three kinds of store suit it, ranked from the
best fit.

### 4.1 Append-only log (Kafka, Pulsar, NATS JetStream)

An append-only log is the best fit for the chain, because its natural order
matches the chain's. Compaction is forbidden for audit data, since the chain
must stay append-only, and tiered storage from hot to cold is fine. A common
pattern is one topic per workspace, or one topic partitioned by workspace id
with sticky partitioning.

### 4.2 Transactional database (Postgres, MySQL)

A database works well for moderate throughput, with a schema such as this
sketch:

```sql
CREATE TABLE evidence (
  workspace_id   TEXT      NOT NULL,
  seq            BIGINT    NOT NULL,
  prev_hash      TEXT      NOT NULL,
  envelope_hash  TEXT      NOT NULL,
  from_uri       TEXT      NOT NULL,
  ts             TIMESTAMPTZ NOT NULL,
  method_or_type TEXT      NOT NULL,
  envelope_id    TEXT,
  envelope_jsonb JSONB     NOT NULL,
  sig            TEXT      NOT NULL,
  coord_sig      TEXT,
  PRIMARY KEY (workspace_id, seq)
);

CREATE INDEX evidence_by_envelope_id ON evidence (envelope_id);
CREATE INDEX evidence_by_ts          ON evidence (workspace_id, ts);
```

Make `sig` nullable, since `workspace.create` and `participant.join` may
arrive unsigned, and keep the `outcome` of a recorded refusal (SPECIFICATION
§10.1). With leader election and this guard on the row, each append is atomic:

```sql
INSERT INTO evidence (...)
SELECT ...
WHERE NOT EXISTS (
  SELECT 1 FROM evidence
  WHERE workspace_id = $1 AND seq = $2
);
```

### 4.3 Object store for cold archive

When a segment of the chain passes its retention threshold for hot storage,
archive it to an object store (S3, GCS) as a signed Parquet or JSON-Lines
file, made from `audit.read` until `audit.export` is built.

Keep the chain head and recent entries in hot storage, and fetch older ones
from cold storage when an audit needs them. The shipped SQLite stores have to
keep the whole log, because a workspace with an entry missing does not load.

---

## 5. Transports

| Transport         | Latency  | Throughput | Best for                                  |
|-------------------|----------|------------|-------------------------------------------|
| WebSocket         | Low      | Medium     | Interactive work, and agents over the public internet |
| HTTP + SSE        | Low-medium | Medium   | A fallback where a firewall blocks WebSocket |
| HTTP poll         | High     | Low        | Agents on restricted networks             |
| NATS / JetStream  | Low      | High       | Agents inside one mesh                    |
| Kafka             | Medium   | Highest    | High-volume flows between servers         |
| RabbitMQ / SQS    | Medium   | High       | Reliable queues, and agents that go offline |

Several transports can coexist, because the wire format is identical and the
coordinator's transport adapters turn every message into the same envelope.

---

## 6. Reference deployments

### 6.1 Single-tenant on a VM pair

One team runs one workspace, on-premises or in a single cloud account.

```
┌────────────────────────────────────────────────────────┐
│  vm-1 (primary)                                        │
│  ├─ Coordinator (leader)                               │
│  ├─ Postgres (primary)                                 │
│  └─ Object store mount (read-write)                    │
├────────────────────────────────────────────────────────┤
│  vm-2 (standby)                                        │
│  ├─ Coordinator (read-only, ready to fail over)        │
│  └─ Postgres (replica, hot standby)                    │
└────────────────────────────────────────────────────────┘
```

Clients connect over WebSocket. Postgres holds the hot data and an object
store the cold. People sign in through the desk at the organisation's identity
provider (`identity-oidc/1.0`), and agents and services sign with keys they
register when they join.

Postgres has a daily snapshot and continuous WAL shipping, and the cold
archive goes to the object store each week. The recovery target is RPO ≤ 1
minute and RTO ≤ 5 minutes.

### 6.2 Multi-tenant SaaS

A service provider hosts CHAP workspaces for many customer organisations.

```
┌────────────────────────────────────────────────────────┐
│  Region (one of several)                               │
│                                                        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐              │
│  │ Coord-A  │  │ Coord-B  │  │ Coord-C  │  (autoscaled)│
│  └────┬─────┘  └────┬─────┘  └────┬─────┘              │
│       └────────────┬┴─────────────┘                    │
│                    ▼                                   │
│           ┌─────────────────┐                          │
│           │ etcd / leader   │                          │
│           │ election plane  │                          │
│           └─────────────────┘                          │
│                    │                                   │
│                    ▼                                   │
│      ┌──────────────────────────┐                      │
│      │ Kafka cluster            │                      │
│      │ (one topic per workspace)│                      │
│      └──────────────────────────┘                      │
│                    │                                   │
│                    ▼                                   │
│      ┌──────────────────────────┐                      │
│      │ Cold archive (S3)        │                      │
│      └──────────────────────────┘                      │
└────────────────────────────────────────────────────────┘
```

Interactive clients connect over WebSocket, with HTTP + SSE as the fallback,
and high-volume agent fleets use Kafka directly. Kafka holds the hot chain and
S3 the cold archive. Tenants are isolated by a Kafka topic per workspace and
IAM per tenant on S3 prefixes.

Each tenant's OIDC trust is configured separately, and the coordinators are
otherwise multi-tenant. (Those in this repository let any caller read any log
until you set `requireReadMembership`, or `require_read_membership` in
Python.) For data residency each region has its deployment, and a workspace
opts in to replication across regions.

### 6.3 On-prem regulated deployment

A regulated organisation, in financial services or healthcare for example,
runs CHAP entirely inside its data centre.

```
┌────────────────────────────────────────────────────────────┐
│  Data centre                                                │
│                                                             │
│  ┌────────────┐    ┌────────────┐    ┌────────────┐         │
│  │ Coord-1    │    │ Coord-2    │    │ Coord-3    │         │
│  └─────┬──────┘    └─────┬──────┘    └─────┬──────┘         │
│        └─────────────────┴──────────────────┘               │
│                          │                                  │
│                ┌─────────▼──────────┐                       │
│                │ Postgres cluster   │                       │
│                │ + WAL archive      │                       │
│                └────────────────────┘                       │
│                          │                                  │
│                ┌─────────▼──────────┐                       │
│                │ Tape / WORM        │                       │
│                │ for cold audit     │                       │
│                └────────────────────┘                       │
│                                                             │
│  Identity: internal OIDC IdP + SPIFFE service mesh          │
│  Network: private VLAN, mTLS everywhere                     │
│  Audit anchoring: per-day checkpoint hash signed by         │
│    workspace admin and stored offline (WORM media)          │
└─────────────────────────────────────────────────────────────┘
```

Clients connect over WebSocket on the internal VLAN, and the load balancer
terminates mTLS. Postgres with its WAL holds the hot data, and a WORM tier the
cold. People sign in at the internal OIDC provider through the desk, and
services register keys provisioned from the mesh's workload identity (SPIFFE)
when they join.

Each day a checkpoint hash is exported to immutable media, and each quarter
auditors read the log through `audit.read` with a scoped account. Until
checkpoints are built, export the chain head, `evidence_head` in
`workspace.describe`.

---

## 7. Monitoring

A production deployment should expose at least these metrics:

| Metric                                  | Why                                              |
|-----------------------------------------|--------------------------------------------------|
| `chap_messages_total{method,workspace}`  | Throughput, overall and per method              |
| `chap_message_latency_ms{method}`        | End-to-end latency budget                       |
| `chap_chain_append_latency_ms`           | Storage-write latency, the primary SLO          |
| `chap_signature_verify_failures_total`   | Should be near zero in steady state             |
| `chap_step_up_required_total`            | Helps tune the step-up window                   |
| `chap_abstain_total{category}`           | Shows what the workspace is not fit to decide   |
| `chap_override_rate{agent}`              | Agent quality, so alert on spikes               |
| `chap_whisper_lapse_total{workspace}`    | Questions nobody was there to answer            |
| `chap_evidence_count{workspace}`         | Chain growth, for capacity planning             |
| `chap_coordinator_leader_election_total` | Health of the failover setup                    |

Alert when any of these happens:

- Signature-verify failures stay above 0.1% (a misconfiguration or an attack).
- An agent's override rate spikes against its 7-day baseline (a regression).
- Step-up requirements decline sharply (a policy regression to investigate).
- Chain-append latency at p99 exceeds the SLO (a storage problem).
- The whisper lapse rate exceeds its target (a coverage gap).

---

## 8. Key management

Three classes of key need managing:

| Class                | Lifetime         | Custody             | Rotation                         |
|----------------------|------------------|---------------------|----------------------------------|
| Person               | Until rotated or revoked | The desk, as a passkey or a key kept in the browser | `participant.rotate_key`. A lost key is revoked, and a new sign-in binds a new one. |
| Agent / service      | Days-weeks       | Workload identity   | `participant.rotate_key`, on a schedule |
| Coordinator          | Months           | HSM or KMS          | Quarterly, as an admin operation |

A coordinator that co-signs acceptances holds the most sensitive of these
keys, and an HSM or a KMS is strongly recommended for it in production.

The log records a revocation (`participant.revoke_key`). A key revoked at T
must still verify messages signed before T, so check a historical entry
against the member's `key_history`, which `workspace.describe` returns.

---

## 9. Disaster recovery

Recovery hinges on the chain, in two scenarios.

### 9.1 Coordinator failure

Leader election makes another instance the leader. At startup it loads the
workspace's state, open whispers and in-flight reviews included, from the
store. The RTO is seconds to a minute.

### 9.2 Storage corruption / total loss

1. Restore hot storage from the continuous backup or a cross-region replica.
2. If hot storage is lost beyond recovery, fall back to the cold archive.
3. After the restore, run `audit.verify_chain` to confirm that the hash links
   survive, and compare the head with one kept elsewhere, since a log cut
   short passes too. The method does not check signatures.
4. If a portion is permanently lost, write a sealed gap entry, a signed admin
   notification that records the lost range and the reason. Later entries
   refer to the state after the gap. CHAP has no method for this yet.

A chain with a sealed gap remains valid before and after the gap, and cannot
be audited across it. Sealed gaps should be rare and require an admin's
attestation.

---

## 10. Operational runbook (skeleton)

A runbook for a CHAP deployment covers at least these procedures:

| Procedure                                        | Reference                              |
|--------------------------------------------------|----------------------------------------|
| Onboard a new workspace                          | `workspace.create`, then the initial members join |
| Onboard a new agent                              | Issue an identity, configure scopes, then run shadow, trial and production in turn |
| Rotate a coordinator key                         | Rotate it in the KMS and broadcast the new JWK |
| Pause / resume a misbehaving agent               | See [`examples/09-pause-resume-rollback.md`](../examples/09-pause-resume-rollback.md) |
| Investigate an audit incident                    | `audit.read` filtered by `from`, then by `arrived` in the client |
| Export an audit segment for compliance           | `audit.read`, in pages (`audit.export` is not built yet) |
| Apply a redaction (GDPR / right-to-be-forgotten) | [`HANDBOOK.md`](../HANDBOOK.md#83-right-to-be-forgotten) §8.3 (`audit.redact`, which preserves the hash, is not built yet) |
| Perform a chain-integrity check                  | `audit.verify_chain`, over the whole log |
| Restore from backup                              | §9                                     |
| Handle a key-compromise incident                 | `participant.revoke_key`, then an audit of the chain |

---

## 11. Recap

| Decision               | Default recommendation                                  |
|------------------------|---------------------------------------------------------|
| Topology               | Coordinator-mediated                                    |
| High availability      | Leader election per workspace, and sticky client routing |
| Storage (hot)          | Postgres for small and medium, Kafka for high throughput |
| Storage (cold)         | Object store with signed exports                        |
| Transport (interactive) | WebSocket, with HTTP + SSE as the fallback             |
| Transport (server flows) | Kafka or NATS for high volume                         |
| Identity (human)        | OIDC sign-in at the desk, by the authorisation code flow with PKCE. The token binds the key (`cnf.jwk`, or a nonce that is its thumbprint) and names the URI (`chap_participant_uri`, or an invitation's `oidc_sub`). |
| Identity (service)      | Keys registered at the join, and provisioned from workload identity (SPIFFE, mTLS) where a mesh has one |
| Coordinator key custody | HSM or KMS                                             |

A single coordinator pair with Postgres is sufficient for most teams. Scale
horizontally when measured load demands it.
