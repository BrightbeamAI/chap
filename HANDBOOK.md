# CHAP handbook

This handbook shows people who build or run a system on CHAP how to use it
in practice. If CHAP is new to you, begin with the [README](./README.md)
and [START_HERE.md](./START_HERE.md), which gets you to one recorded
decision. The names, thresholds and policies in the examples are
illustrative.

---

## Table of contents

1. [Concepts in 10 minutes](#1-concepts-in-10-minutes)
2. [Roles and responsibilities](#2-roles-and-responsibilities)
3. [Designing a workspace](#3-designing-a-workspace)
4. [Choosing profiles](#4-choosing-profiles)
5. [Rolling out a new agent](#5-rolling-out-a-new-agent)
6. [Capturing overrides as learning data](#6-capturing-overrides-as-learning-data)
7. [Identity, authentication, authorisation](#7-identity-authentication-authorisation)
8. [Audit, retention, and right-to-be-forgotten](#8-audit-retention-and-right-to-be-forgotten)
9. [Production deployment](#9-production-deployment)
10. [Monitoring and observability](#10-monitoring-and-observability)
11. [Incident response](#11-incident-response)
12. [Common patterns](#12-common-patterns)
13. [Anti-patterns](#13-anti-patterns)

---

## 1. Concepts in 10 minutes

A support team triages its tickets in one workspace and decides on
releases in another. A workspace is a named context in which a defined set
of participants do work, send messages, delegate tasks and build up an
audit log. It shares no state with any other workspace.

Participants are people, agents, services and groups, each identified by a
URI:

```
human:alice@example.org   a person
agent:triage-bot#v3.2   a specific agent version
service:coordinator@example.org   a service or component
group:on-call@example.org   a named group of participants
workspace:wsp_release-decisions   a workspace acting as a peer
```

They act by calling methods. Core is a small set of methods that every
implementation supports, and profiles add more, such as `review.request`,
`decide.override` and `abstain.declare`. A task is a piece of work that
one participant delegates to another, and it moves through a defined set
of states.

The service that runs a workspace is its coordinator. It appends every
accepted call that changes state to the audit log, in the order the calls
arrive. From 0.3.0 it also appends a member's refused attempt at a
governed action, such as approving a review addressed to someone else, and
marks it as refused. The log is the source of truth for what happened, who
decided what, and on what basis.

---

## 2. Roles and responsibilities

CHAP recognises five roles, which are the same across implementations.
Your deployment's policy enforces them, since the protocol does not.

| Role | Typical work |
|---|---|
| Drafter | Produces draft output. Usually an agent. |
| Reviewer | Approves, rejects or overrides drafts. Usually a person. |
| Operator | Runs the workspace. Pauses, resumes, takes snapshots and sets the mode ceiling. Privileged. |
| Auditor | Reads the audit log and produces reports. Read-only. |
| Bridge | Represents an external A2A peer inside the workspace. |

A participant can hold different roles in different workspaces. Someone
may review drafts in one and ask for a review of their policy document in
another. An agent can draft in `trial` mode and act as an operator does in
the workspace where it is retrained.

---

## 3. Designing a workspace

Three decisions shape every workspace, and the
[workspace guide](./workspaces/README.md) has a design to start from for
each kind of job.

### 3.1 Scope

Keep workspaces narrow. "Customer support triage" is one workspace,
"refund decisions over £200" is another and "release approvals" is a
third. You can then query an audit trail by its workspace, with no need
for tags. Policy, which says who can do what, belongs to a workspace too,
and so does the mode ceiling. You can raise one workspace to `production`
without affecting another. A workspace's mode is fixed at creation until
`workspace.set_mode` is built.

A coordinator handles the calls of all its workspaces one at a time, so a
busy workspace can slow a quiet one. Put busy workspaces on separate
coordinators.

### 3.2 Membership policy

Decide who can join, who can draft, who can review and how operators are
appointed. These are common shapes:

| Policy | Means |
|---|---|
| Closed | An operator explicitly admits each participant. |
| Open within the organisation | Anyone with the right OIDC scope joins automatically. |
| Federation | Members of named partner workspaces join automatically, through bridge participants. |

By default `participant.join` admits any caller, in any role but `admin`,
and a workspace can ask for invitations (§7.4). Until milestone 0.6,
authenticate joins to an open workspace and enforce role policy in front
of the coordinator.

### 3.3 Decision policy

For each kind of task, decide who approves it, what counts as approved and
how a disagreement escalates. The [`review`](./profiles/review.md) and
[`deliberation`](./profiles/deliberation.md) profiles give you the
mechanisms, and your policy maps each kind of task onto a rule:

```yaml
# Example policy (deployment-specific, not standardised)
task_kinds:
  draft_response:
    review:        required
    rule:          any_one_approves
    override_tags: [tone-softened, severity-downgraded, factual-fix]
  refund_over_500:
    review:        required
    rule:          quorum:2
  release_decision:
    deliberation:  required
    rule:          weighted_vote_with_veto:2
    weights:       { eng-lead: 1, security: 1, product: 1 }
    veto:          { security: true }
```

---

## 4. Choosing profiles

Start with Core, and add a profile when the workflow has a concrete need
for it.

| Add | When | What you get |
|---|---|---|
| `review` | People review agent output | Their edits as data. This is the most valuable profile. |
| `modes` | You are rolling out new agents | The ladder from shadow to trial to production, which avoids surprises. |
| `whisper` | Quick questions interrupt the work | A closed question with a deadline, such as "should I cancel this order or confirm with the customer?", and a default if no one answers. |
| `deliberation` | Several people must agree | Quorum, weighted votes and vetoes. |
| `handoff` | Shifts change, or work moves between people | A transfer of tasks in progress. |
| `control` | You need to intervene in production | Pausing an agent, taking a snapshot of a workspace, and rolling back the mode ceiling and members' roles and scopes. |
| `security-signed` | Non-repudiation matters | Signed calls, which nobody can later deny. |
| `audit-scitt` | Regulatory audit matters | The hash chain, and statements that `audit.submit_to_scitt` prepares for a transparency service you connect. |
| `identity-oidc` | You need to verify who people are | OIDC tokens checked by `verifyOidcToken`. `enforceStepUp` adds step-up. |
| `identity-vc` | Identity crosses organisations, or the profession is regulated | W3C Verifiable Credentials. |

Switch on `security-signed` in the `workspace.create` profiles or with the
`requireSignatures` option (`require_signatures` in Python). Every call
except `workspace.create` and `participant.join` then needs a client
signature, and under `signature_policy: "humans"` an agent's calls are
exempt too. The workspace cannot drop the profile later, and people and
services join it with a key.

A typical production deployment is:

```
core/1.0 + review/1.0 + modes/1.0 + identity-oidc/1.0 + security-signed/1.0
```

A regulated deployment adds:

```
+ audit-scitt/1.0 + deliberation/1.0
```

---

## 5. Rolling out a new agent

The `modes` profile makes a rollout part of the protocol, so that everyone
can see how far an agent has come:

```
shadow → trial → production
```

### 5.1 Shadow (1-4 weeks)

The new agent processes real traffic, and its output is not delivered to
the end recipient. Your delivery layer sends it only to shadow observers,
who compare it with the live flow's output. Withholding shadow output is
the deployment's job, since the coordinator checks a new task's mode
against the ceiling and keeps no list of shadow observers.

Typical criteria for promotion are:

- Output matches the live flow at least 95% of the time per task kind.
- There are no protocol-level errors, such as malformed envelopes or
  illegal state transitions.
- Throughput meets the service-level agreement (SLA).

### 5.2 Trial (1-2 weeks)

The agent's output is delivered to the recipient, and a reviewer approves,
rejects or overrides each output. How often they override is the main
input to the decision on production, so watch these figures:

| Metric | What it tells you |
|---|---|
| Overall override rate | How often people edit the output. |
| Override rate by tag | Which kinds of edit dominate, such as tone or accuracy. |
| Abstention rate | Whether reviewers routinely decline. If they do, re-scope the work. |
| Time to review | Whether people have the time for it. |

A common threshold is an override rate under your target, 10% for example,
for two consecutive weeks.

### 5.3 Production

Review now follows your policy, which may be random sampling, a risk
trigger or none. Overrides are still captured, so you go on learning from
them, over a fraction of the traffic.

### 5.4 Demoting

When the override rate climbs in production, after an incident or when
policy changes, an agent can go back to `trial` or `shadow`. The
`control.set_mode_ceiling` operation records the change in the audit log,
and new tasks above the lowered ceiling are refused with `-32040`. A task
that names no mode takes the workspace's, so in a production workspace
pass `mode: "trial"` on new tasks.

---

## 6. Capturing overrides as learning data

When a reviewer corrects an agent's draft, the log gains a structured
record of what changed and why. No other property of CHAP is as valuable.

### 6.1 What is in an override

Four fields of an override are worth analysing:

| Field | Meaning |
|---|---|
| `diff` | The exact edit, as an RFC 6902 JSON Patch. |
| `rationale` | A free-text explanation of why. |
| `tags` | Category labels (`tone-softened`, `severity-downgraded`, `factual-fix`). |
| `policy_refs` | The guidelines the override implements. |

### 6.2 Querying overrides

Read the audit log with a filter for `decide.override`:

```json
{
  "method": "audit.read",
  "params": {
    "workspace": "wsp_code_review",
    "filter":    { "method": "decide.override", "outcome": "accepted" }
  }
}
```

Each accepted `decide.override` entry holds its call under `envelope`.
Filter by date on the client, using `arrived`, and find the originating
agent through the task's `review.request` entry, or through its
`task.complete` where the task required review. Aggregate by `tags`, by
`from` (the reviewer) or by `policy_refs`.

### 6.3 What to do with the aggregates

- When `tone-softened` overrides spike for one agent, tune its system
  prompts, which probably put too much weight on urgency.
- When `severity-downgraded` overrides spike on a code-review agent, tune
  its severity rubric, which is too eager.
- When the mix of tags changes from week to week, look for drift in the
  agent, since the mix moves before the override rate does.
- Use the pairs of drafts and corrections as preference data for
  fine-tuning.
- Codify the guidelines that `policy_refs` cite often, and treat the ones
  never cited as dead text.

### 6.4 A weekly review cadence

A minimal cadence pays for itself, and two weeks of it leave an agent
measurably better than where it started:

| Day | Action |
|---|---|
| Monday | Pull last week's overrides and aggregate them by tag and agent. |
| Tuesday | Discuss the top three tags in the product and engineering sync. |
| Wednesday | Make one concrete change per tag, to a prompt or a rubric or by retraining. |
| Thursday | Push the change to the next agent version, in `trial` mode. |
| Friday | Compare shadow output with the current live output. |

---

## 7. Identity, authentication, authorisation

### 7.1 Layers

There are three layers, and each answers one question:

| Layer | Question it answers | Standard |
|---|---|---|
| Authentication | Who is this party? | OIDC, W3C VC, SPIFFE |
| Key binding | What key are they signing with? | `cnf.jwk` (RFC 7800), DPoP (RFC 9449) |
| Authorisation | What can they do in this workspace? | Your policy |

### 7.2 Picking the identity profile

| Use case | Profile |
|---|---|
| Internal SaaS with a single identity provider, employees only | `identity-oidc` |
| Regulated profession (clinicians, lawyers, accountants) | `identity-vc` |
| Several organisations with no shared identity provider | `identity-vc` |
| Service-to-service in a service mesh | OIDC client credentials or SPIFFE (use `identity-oidc` for the binding format) |

You can use OIDC and VC in the same workspace for different categories of
participant.

### 7.3 Step-up auth

With `enforceStepUp` on (`enforce_step_up` in Python), whoever makes a
privileged call must have signed in recently. Step-up guards the control
methods, `workspace.set_profiles`, `workspace.invite` and the two methods
that rotate and revoke keys. It applies to people and to OIDC-bound
members, and uses the `auth_time` of the token last verified at
`participant.join`:

```
privileged call arrives
   │
   ▼
Coordinator checks the auth_time stored at participant.join
   │
   ├── within step_up_window_sec → proceed
   │
   └── stale → return -32402; the client signs in again (prompt=login)
               and repeats participant.join with the new token
```

Set `step_up_window_sec` (default 300) on `workspace.create`. A `min_acr`
set there also requires the token's `acr` to match.

### 7.4 Mapping OIDC scopes to CHAP roles

This is a reasonable map to start from:

```yaml
oidc_scope_to_role:
  chap.read:    auditor
  chap.user:    [drafter, reviewer]
  chap.admin:   operator
  chap.audit:   auditor
```

Your deployment's policy says which methods each role may call, as in this
example:

```yaml
role_permissions:
  auditor:    [audit.read]
  drafter:    [task.update, task.complete, notify.message]
  reviewer:   [review.acknowledge, decide.approve, decide.reject, decide.override, abstain.declare, escalate.raise]
  operator:   [control.*, workspace.*, participant.leave]
```

Neither coordinator reads a `role_permissions` map, so until milestone 0.6
a rule such as "only `reviewer` may call `decide.*`" is enforced in front
of the coordinator. The only role the coordinators check is `admin`, on
`workspace.set_profiles`, `workspace.invite` and revoking another member's
key.

A workspace whose `join_policy` is `"invite"` admits only the participants
an admin invites with `workspace.invite`, each in the role its invitation
names and with the keys it pins. Under the default, `"open"`,
`participant.join` admits a caller in the role it asks for, except for the
`admin` role, which only the first member or an admin's invitation grants.

### 7.5 What the coordinator enforces before your policy runs

The coordinator makes two checks underneath whatever policy you configure,
and a participant your policy allows still has to pass both.

1. A caller who is not a member is refused with `-32011`. This check is
   always on for `task.create`, `task.update`, `task.complete`, the
   `review/1.0` methods, `workspace.set_profiles` and every control,
   deliberation, handoff and whisper method, and from 0.3.0 for
   `participant.leave` and the `routing/1.0` methods. `workspace.create`,
   `participant.join`, `audit.submit_to_scitt` and the reads are exempt by
   design. The `requireReadMembership` option adds the check to
   `audit.read` and `workspace.describe`.
2. Under `review/1.0`, a review decision (`decide.*`, `abstain.declare`)
   or a `review.acknowledge` is accepted only from a member named in the
   review's `to` set. From 0.3.5 that member must not be an author of the
   work, and must be a person where the task requires review. The decision
   `rule` controls how many of those reviewers must act. To let any member
   but the authors review, address the request to `workspace:<id>` or a
   `group:<id>`. Either address is a broadcast, and a `group:` target does
   not narrow eligibility to the members of that group. A review that the
   task requires takes no broadcast address.

Someone new, such as an escalation target or an emergency approver, has to
join before they can decide a review, so the admission itself is always on
the record. See SPECIFICATION.md §6.3.1 and profiles/review.md §3.2.

---

## 8. Audit, retention, and right-to-be-forgotten

### 8.1 What the audit log contains

The log holds every accepted envelope that changed state, verbatim and in
arrival order, with the coordinator's arrival timestamp. From 0.3.5 an
identity token or credential sent at a join is replaced by its digest.
From 0.3.0 it also holds every refused call that
[SPECIFICATION §10.1](./SPECIFICATION.md) records, under `request` with
its outcome. Reads are not recorded. Under `security-signed` the
signatures are preserved, and with `audit-scitt` and a configured
submitter `audit.submit_to_scitt` sends a statement for each entry to a
transparency service and returns the receipts to the caller.

### 8.2 Retention

The protocol leaves retention to your deployment, and these settings are
common:

| Workspace kind | Typical retention |
|---|---|
| Operational (support, ops) | 1-2 years |
| Compliance-relevant | 7 years |
| Healthcare-regulated | 10+ years per jurisdiction |
| Federal-finance | Per regulation |

### 8.3 Right-to-be-forgotten

An append-only log conflicts with the GDPR's right to erasure, and CHAP
recommends this pattern:

1. Keep personal data out of envelopes that do not need it. Pseudonymise
   wherever possible, and refer to a customer by an opaque id.
2. Keep a redaction registry for the personal data that the log does refer
   to, each item under a redaction key. When a subject exercises erasure
   rights, rotate the key and remove the cleartext from any side store.
   The envelope's hash stays intact, and the cleartext it referred to
   cannot be recovered.
3. Publish your data-handling policy alongside the workspace, since
   neither coordinator stores the descriptor schema's `policy_uri`. A
   subject's request then has a defined path.

[SPECIFICATION §10.6](./SPECIFICATION.md#106-retention-and-redaction)
specifies `audit.redact`, which is not yet built, so for now the mechanism
is the deployment's. [`SECURITY.md`](./SECURITY.md) §8 records that the
content of the evidence chain is not confidential, and recommends opaque
artefact URIs with external content storage.

### 8.4 Auditor access

An auditor reads the log and never writes to it. With the chain on,
`audit.verify_chain` checks the hash links. Under `audit-scitt/1.0`,
receipts are checked against the transparency service your deployment
connects, and `audit.verify_receipt` passes a receipt to a verifier your
deployment supplies. Neither coordinator runs a transparency service.

---

## 9. Production deployment

This section covers what the coordinators support today, and
[`integrations/CHAP-deployment-patterns.md`](./integrations/CHAP-deployment-patterns.md)
sketches wider patterns, some using transports and stores that neither
coordinator ships.

### 9.1 Topology

| Component | What it does | Typical implementation |
|---|---|---|
| Coordinator | Accepts envelopes, checks them and appends the audit log. | Stateful. Instances on the shipped stores take turns. On other stores, run one per workspace. |
| Audit store | Durable storage of workspace state and the log. | The SQLite store each package ships, or your store |
| Identity provider | OIDC tokens and key issuance. | Okta, Auth0, Keycloak or similar |
| SCITT service (optional) | Transparency log and receipts. | A SCITT-compliant service, connected through the submitter option |
| Participant clients | A UI for people, libraries for agents, and services. | Implementation-specific |

### 9.2 Transport

| Transport | Status |
|---|---|
| HTTP POST | Required by Core. Both reference servers speak it. |
| MCP, A2A | Through the adapter packages. |
| WebSocket, HTTP + SSE, Kafka / NATS | Specified in SPECIFICATION.md §14 and not built. |

Neither reference coordinator pushes, so a UI polls `audit.read` and
passes the last `next_seq` it received as `range.from_seq`. Milestone 0.5
decides on notifications.

### 9.3 Sizing

No benchmark is published yet, and milestone 0.4 adds one to every
release. Size from measurements of your workload.

### 9.4 High availability

The coordinator holds state in memory. Instances that share one of the
stores the coordinators ship take turns, because before each call an
instance reloads a workspace another has written. With a store that
implements only `save`, two instances writing one workspace lose entries
silently ([SPECIFICATION.md §10.3](./SPECIFICATION.md#103-writers)), so run
one active instance per workspace, partition workspaces or lock writes
externally.

On failover, start a standby from the store. Replicate the store, keep
each workspace in one region, and federate across regions through the
bridge pattern.

---

## 10. Monitoring and observability

These metrics are worth publishing:

| Metric | Source |
|---|---|
| Envelopes/sec by method | Coordinator |
| p50/p95/p99 envelope handling latency | Coordinator |
| Override rate by task kind | Audit query |
| Abstention rate by participant | Audit query |
| Time to review (review.request → decide.*) | Audit query |
| Mode ceiling changes | `control.set_mode_ceiling` entries |
| Active participants per workspace | `workspace.describe` |
| SCITT receipt latency (if audit-scitt enabled) | SCITT service |

Metrics derived from the audit log need no instrumentation of the
participants.

---

## 11. Incident response

An agent's override rate has jumped to 38% in fifteen minutes, and whoever
is on call has to act.

### 11.1 Pause the agent

```json
{
  "method": "control.pause",
  "params": {
    "workspace":       "wsp_support_triage",
    "from":            "human:oncall@example.org",
    "scope":           "participant",
    "participant_uri": "agent:triage-bot#v3.3",
    "reason":          "Override-rate spike: 38% in last 15 minutes.",
    "in_flight_policy": "allow_to_complete"
  }
}
```

From now on no new task is assigned to the agent. `task.create` and
`control.supersede` refuse it as an assignee with `-32063`. From 0.3.0
`escalate.raise` and `handoff.accept` refuse it too, and `task.route`
never assigns it. Tasks already in flight carry on, and nothing is
abandoned half done, because the coordinator echoes `in_flight_policy` and
leaves them alone.

A pause binds an agent that cooperates, since the agent can still act on
its tasks and call other methods. From 0.3.5 it can neither lift its pause
nor leave. Where signatures are required, revoking its keys with
`participant.revoke_key` stops its signed calls until it registers another
key.

### 11.2 Demote the mode

```json
{
  "method": "control.set_mode_ceiling",
  "params": {
    "workspace":   "wsp_support_triage",
    "from":        "human:oncall@example.org",
    "new_ceiling": "trial"
  }
}
```

New tasks above `trial` are now refused with `-32040`, so pass
`mode: "trial"` as §5.4 explains. Under `modes/1.0`, a trial task requires
review.

### 11.3 Take a snapshot and investigate

```json
{
  "method": "control.snapshot",
  "params": {
    "workspace": "wsp_support_triage",
    "from":      "human:oncall@example.org",
    "label":     "pre-rollback-investigation"
  }
}
```

Use the snapshot to gather state for the incident review. Its `audit_seq`
marks where it was taken, so pass that to `audit.read` as `range.from_seq`
to see everything since, and query for the methods involved.

### 11.4 Roll back if appropriate

If a misconfiguration is the cause, `control.rollback` restores the mode
ceiling and members' roles and scopes from the named snapshot, and is
appended to the log.

### 11.5 Reactivate

Raise the ceiling again when the fix is verified:

```json
{
  "method": "control.set_mode_ceiling",
  "params": {
    "workspace":   "wsp_support_triage",
    "from":        "human:oncall@example.org",
    "new_ceiling": "production"
  }
}
```

Then resume the agent:

```json
{
  "method": "control.resume",
  "params": {
    "workspace":       "wsp_support_triage",
    "from":            "human:oncall@example.org",
    "scope":           "participant",
    "participant_uri": "agent:triage-bot#v3.3"
  }
}
```

The full incident can be reconstructed from the audit log, which shows
when the pause happened, who issued it, what was rolled back and when
normal operations resumed.

---

## 12. Common patterns

### 12.1 Drafter and reviewer

An agent drafts, and a person approves or overrides.

```
human creates task → agent drafts → review.request → human decides → done
```

Use `review`, and `modes` if you want it. See
[`examples/03-review-and-approve.md`](./examples/03-review-and-approve.md).

### 12.2 Drafter, reviewer and approver

A decision with higher stakes gets two steps of approval.

```
human creates task → agent drafts → reviewer approves → approver final-approves → done
```

Use `review` and `deliberation`, with `rule: all_approve`.

### 12.3 A quorum of three reviewers

A regulated decision goes to three reviewers, under a quorum of two.

```
agent drafts → deliberate.open(rule: quorum:2) → three reviewers vote → close
```

See [`examples/08-multi-human-deliberation.md`](./examples/08-multi-human-deliberation.md).

### 12.4 Mid-task whisper

An agent without enough information asks a quick question before it
proceeds.

```
agent starts task → whisper.ask → human chooses → agent proceeds → review.request
```

See [`examples/06-whisper-prompt.md`](./examples/06-whisper-prompt.md).

### 12.5 Follow-the-sun handoff

```
shift-A-handler → handoff.propose(group:on-call) → shift-B-handler accepts → continues
```

See [`examples/07-handoff-shift-change.md`](./examples/07-handoff-shift-change.md).

### 12.6 Federation via A2A bridge

Organisations work together without exposing a full workspace.

```
internal workspace → service:bridge.partner → A2A → partner org
```

The bridge participant is a workspace member, and the A2A traffic is its
internal concern. See
[`integrations/CHAP-with-A2A.md`](./integrations/CHAP-with-A2A.md).

### 12.7 Tool-using agent with MCP

```
human creates task → agent calls MCP tool → result cited in artefact → review.request → done
```

See [`integrations/CHAP-with-MCP.md`](./integrations/CHAP-with-MCP.md).

---

## 13. Anti-patterns

CHAP does not stop you from doing these things, and you should avoid them.

- One huge workspace for everything makes audit queries slow, tangles
  policy and lets mode promotion affect unrelated work. Keep workspaces
  narrow, as §3.1 says.
- Skipping `review` on agent output for "small" tasks leaves nothing to
  capture the overrides. Even where you need no approval, the structured
  record of edits is the point.
- Free-text answers in `whisper` defeat aggregation, so provide a closed
  option set unless the question needs free text.
- Replacing or truncating the audit log when GDPR erasure is requested
  breaks every signature chain and every SCITT receipt downstream. Use the
  redaction keys of [§8.3](#83-right-to-be-forgotten).
- Treating `mode_ceiling` as configuration bypasses
  `control.set_mode_ceiling`, a privileged call that is recorded and that
  step-up guards where the coordinator enforces step-up. Do not read the
  ceiling from an unsigned config file.
- Separate audit logs for each participant split a record that belongs to
  the workspace. For one participant's view, query the workspace log with
  `filter.from = participant_uri`.
- Custom URI schemes inside the protocol break interop, so reuse the five
  CHAP URI schemes (`human:`, `agent:`, `service:`, `group:`,
  `workspace:`) with DNS or DID authorities.
- Copying MCP or A2A traffic into CHAP envelopes is never needed. Cite it,
  and the audit log links to the MCP transcript without containing it.

---

## Where to next

| For | Read |
|---|---|
| Envelopes in detail | [`core/SPEC.md`](./core/SPEC.md) and the relevant profile in [`profiles/`](./profiles/) |
| Ten worked examples whose calls you can run | [`examples/`](./examples/) |
| Use with adjacent protocols | [`integrations/`](./integrations/) |
| Frequently asked questions | [`FAQ.md`](./FAQ.md) |
