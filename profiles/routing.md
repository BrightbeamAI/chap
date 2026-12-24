# Profile: `routing`

**Profile id:** `routing/1.0` · **Depends on:** Core · **Composes with:** `review/1.0`, `modes/1.0`

When a refund request comes in, someone has to decide who handles the
request, how closely the answer is reviewed and when to call in a more
senior colleague. This profile adds three methods that make those decisions
from `routing_hints`, the signals Core already defines for tasks and
artefacts. The profile adds no new signals, and stores each decision as an
artefact.

---

## 1. The split: signals vs decisions

Core carries the signals, and this profile interprets them.

| Layer | Belongs in | Why |
|-------|-----------|-----|
| `criticality`, `deadline`, `max_cost_usd`, `risk_tier` on a task | Core (`Task.routing_hints`) | Any intermediary must forward and sign them. |
| `confidence`, `model_id`, `cost_consumed_usd`, `latency_ms` on an artefact | Core (`Artefact.routing_hints`) | They too have to pass intact through nodes that know nothing about routing. |
| "If criticality is `high` and confidence < 0.7, escalate." | This profile | A policy that not every workspace shares. |
| "Pick model A for criticality `low`, model B for `high`." | This profile | A routing rule specific to the operator. |

In CHAP the protocol carries the evidence and the operator runs the
policy. This profile gives the policy a wire format, in which each request
is recorded and the response carries the decision.

The hints that can hold a fraction, `confidence`, `max_cost_usd` and
`cost_consumed_usd`, are carried as decimal strings such as `"0.62"`.
Envelope numbers are integers, so that canonicalisation, and with it the
audit hash, agrees across implementations
([SPECIFICATION.md §5.2](../SPECIFICATION.md#52-signing-algorithm)). A JSON
number with a fractional part, such as `0.62`, is refused on arrival with
`-32602`. Policy code reads the string and parses it.

---

## 2. New methods

| Method            | Type    | Summary                                          |
|-------------------|---------|--------------------------------------------------|
| `task.route`      | request | Pick an assignee for a task from candidates, given its hints. |
| `review.depth`    | request | Decide the review depth for an artefact (skip, spot-check or full). |
| `escalate.auto`   | request | Evaluate auto-escalation rules against a task's routing hints. |

Each method stores its decision, with the hints consulted, as a
`route_decision` artefact in the workspace's state, and returns the
artefact's id as `decision_artefact`. The audit log records the request
and, from 0.3.7, the artefact's id. No method returns a stored decision, so
callers keep the response.

The caller in `from` MUST be a workspace member, as for every method
outside the exemptions in [SPECIFICATION.md §6.3.1](../SPECIFICATION.md#631-actor-membership-precondition).
A call from anyone else is refused with `-32011` and leaves nothing on
the log.

---

## 3. `task.route`

Given a task and its routing hints, the routing policy picks one assignee
from a list of candidates. The response returns the selected URI and a
structured rationale.

```json
{
  "method": "task.route",
  "params": {
    "workspace":   "wsp_support_triage",
    "from":        "human:jordan-ops@example.org",
    "task_id":     "tsk_01HZ9YX7K3X8M2V4N6P8R0T3B",
    "candidates": [
      "agent:fast-draft-v3@example.org",
      "agent:careful-draft-v2@example.org",
      "human:senior-pool@example.org"
    ],
    "ts": "2026-05-17T09:14:02Z"
  }
}
```

The Coordinator answers:

```json
{
  "result": {
    "selected": "agent:careful-draft-v2@example.org",
    "decision_artefact": "art_01HZ9YX7K3X8M2V4N6P8R0T3C",
    "rationale": {
      "policy_id":     "routing-policy-v4",
      "hints_used":    ["criticality", "max_cost_usd"],
      "summary":       "criticality=high routed to careful tier; max_cost_usd=$50 ruled out human-pool.",
      "alternatives_considered": [
        { "candidate": "agent:fast-draft-v3@example.org", "reason_excluded": "criticality=high not in fast-draft policy" },
        { "candidate": "human:senior-pool@example.org", "reason_excluded": "max_cost_usd exceeded by human-pool tariff" }
      ]
    }
  }
}
```

`decision_artefact` is the id of a new `route_decision` artefact (§2),
which captures the inputs (the task's hints), the policy id and the
selected assignee.

After `task.route` succeeds, the Coordinator MUST set the task's
`assignee` to `selected` and, where the caller moves the task from itself,
add the caller to the task's `prior_authors`, so that the caller stays
among the authors of the work ([`review.md`](./review.md) §3.1). In every
mode, the Coordinator changes nothing else.

A participant paused under `control/1.0` is assigned no new tasks
([`control.md`](./control.md) §2). The default policy takes the first
candidate that is a workspace member. It passes over a paused candidate,
which it lists in `alternatives_considered` with the reason `paused`. When
a deployment's policy selects a paused participant, the call is refused
with `-32063` and the task keeps its assignee.

### `task.route` error codes

| Code      | Meaning                                          |
|-----------|--------------------------------------------------|
| `-32510`  | `no_eligible_assignee`. No candidate is a workspace member who is not paused, or the policy chose one who is not a member. |
| `-32511`  | `routing_policy_violation`. Reserved, and no Coordinator returns it. |
| `-32513`  | `candidates_empty`. The `candidates` array was empty. |
| `-32515`  | `policy_unreachable`. The deployment's policy raised an error. |
| `-32063`  | The policy chose a participant who is paused. |

---

## 4. `review.depth`

Given an artefact and its hints, the depth policy decides whether to skip
the review, spot-check the artefact or review it in full. The response
returns a depth tier and its rationale.

```json
{
  "method": "review.depth",
  "params": {
    "workspace":      "wsp_support_triage",
    "from":           "human:jordan-ops@example.org",
    "task_id":        "tsk_01HZ9YX7K3X8M2V4N6P8R0T3B",
    "artefact_routing_hints": {
      "confidence": "0.91",
      "model_id":   "draft-bot:2026-05"
    },
    "ts":             "2026-05-17T09:14:48Z"
  }
}
```

The optional `artefact_routing_hints` carries the artefact's hints. The
Coordinator merges it with the task's `routing_hints`, and a key in
`artefact_routing_hints` takes precedence. Neither reference Coordinator
reads an `artefact_id`.

The built-in policies read `confidence` from an integer or a decimal
string, such as `"0.91"`, and take any other value, or none, as 1.0. They
read a `criticality` other than `low`, `medium`, `high` or `critical` as
`medium`. Every Coordinator therefore reaches the same depth tier from the
same hints. A general number parser would read `""` or `"0x10"` one way in
one language and another way in the next.

The Coordinator answers:

```json
{
  "result": {
    "depth":               "spot_check",
    "decision_artefact":   "art_01HZ9YX7K3X8M2V4N6P8R0T3E",
    "sampling_probability": 0.10,
    "rationale": {
      "policy_id":  "review-depth-v2",
      "hints_used": ["criticality", "confidence", "model_id"],
      "summary":    "criticality=low + confidence>0.85: sampled at 10%."
    }
  }
}
```

Clients MUST accept the depth tiers defined here, and profiles MAY add
more:

| Tier         | Meaning                                                  |
|--------------|----------------------------------------------------------|
| `skip`       | No review is required, and the artefact is released immediately. |
| `spot_check` | Artefacts are sampled at random. `sampling_probability` is in [0, 1], and the caller applies it. |
| `full`       | Every artefact is reviewed.                              |
| `escalated`  | Reserved for when the depth policy has invoked `escalate.auto`. |

`review.depth` records a recommendation, and the caller acts on it. The
Coordinator takes no samples, and changes neither `review_required` nor
the reviewers.

### `review.depth` error codes

| Code      | Meaning                                          |
|-----------|--------------------------------------------------|
| `-32514`  | `depth_not_applicable`. There is no routing hint on the task or in `artefact_routing_hints`. |
| `-32515`  | `policy_unreachable`. The deployment's policy raised an error. |

---

## 5. `escalate.auto`

The Coordinator evaluates the workspace's auto-escalation rules against a
task's routing hints, and returns whether to escalate and to whom. When a
rule fires, the response names it in `triggered_rule`, and the stored
decision keeps the rule's id and summary.

```json
{
  "method": "escalate.auto",
  "params": {
    "workspace":   "wsp_support_triage",
    "from":        "human:jordan-ops@example.org",
    "task_id":     "tsk_01HZ9YX7K3X8M2V4N6P8R0T3B",
    "default_escalation_target": "group:senior-reviewers@example.org",
    "ts":          "2026-05-17T09:15:30Z"
  }
}
```

`escalate.auto` reads the task's `routing_hints`. The optional
`default_escalation_target` names the target for the built-in rule. A
deployment's `escalationPolicy` hook (`escalation_policy` in Python)
chooses the target itself.

When an escalation fires, the Coordinator answers:

```json
{
  "result": {
    "escalate":          true,
    "to":                "group:senior-reviewers@example.org",
    "decision_artefact": "art_01HZ9YX7K3X8M2V4N6P8R0T3G",
    "triggered_rule": {
      "rule_id":   "auto-esc-3",
      "summary":   "criticality=critical AND confidence<0.6 → senior pool",
      "hints_used": ["criticality", "confidence"]
    }
  }
}
```

When none fires, it answers:

```json
{
  "result": {
    "escalate": false,
    "decision_artefact": "art_01HZ9YX7K3X8M2V4N6P8R0T3H"
  }
}
```

`escalate.auto` creates no task and leaves the task's state alone. It
stores the decision, calls the deployment's `onAutoEscalate` hook
(`on_auto_escalate` in Python) where one is set, and returns the target. A
caller that wants the escalation to happen sends `escalate.raise`.

### `escalate.auto` error codes

| Code      | Meaning                                          |
|-----------|--------------------------------------------------|
| `-32512`  | `auto_escalation_triggered`. Reserved, and no Coordinator returns it. |
| `-32515`  | `policy_unreachable`. The deployment's policy raised an error. |
| `-32516`  | `escalation_target_unavailable`. An escalation fired with no target, or the target is neither a workspace member nor a `group:` address. |

---

## 6. New artefact kind: `route_decision`

Each routing method stores its decision in an artefact with this
structure:

```json
{
  "id":          "art_01HZ9YX7K3X8M2V4N6P8R0T3E",
  "kind":        "route_decision",
  "produced_by": "service:coord@example.org",
  "produced_at": "2026-05-17T09:14:48Z",
  "task":        "tsk_01HZ9YX7K3X8M2V4N6P8R0T3B",
  "content": {
    "decision_type": "review.depth",
    "outcome":       "spot_check",
    "policy_id":     "review-depth-v2",
    "hints_observed": {
      "criticality": "low",
      "confidence":  "0.91",
      "model_id":    "draft-bot:2026-05"
    },
    "rationale": "criticality=low + confidence>0.85: sampled at 10%."
  }
}
```

`decision_type` is one of `task.route`, `review.depth` and `escalate.auto`.
`outcome` is the selected URI for `task.route`, the depth tier for
`review.depth`, and an object `{escalate, to}` for `escalate.auto`.
`hints_observed` records the exact hint values used, so that the policy can
be audited deterministically. Neither reference Coordinator computes a
`content_hash` for a route decision.

---

## 7. Workspace-level configuration

A workspace running this profile MAY publish a `routing_policy_uri` in its
description. The URI points at a document that defines the routing rules.
CHAP places no constraints on what the document contains, and consistency
is the operator's responsibility.

```json
{
  "workspace_id":         "wsp_support_triage",
  "profiles":             ["core/1.0", "review/1.0", "modes/1.0", "routing/1.0"],
  "routing_policy_uri":   "https://policies.techcorp.example/routing/v4"
}
```

The `policy_id` in any routing decision artefact MUST reference a policy
that resolves under this URI, unless the workspace has no URI, in which
case the `policy_id` is opaque.

---

## 8. Composition with other profiles

### With `review/1.0`

`review.depth` decides whether to review and how thoroughly, and
`review.request` then carries out the review at that depth. This is a
typical flow:

```
task.complete → review.depth → (if not skip) review.request → decide.*
```

The Coordinator does not link the two calls. A caller that wants the link
on the audit log can cite the `decision_artefact` from `review.depth` in
the `review.request` params, which the log records as sent.

### With `modes/1.0`

Routing behaves alike in every mode. `task.route` reassigns the task, and
the other two methods only recommend. Enforcement belongs to modes, and the
recommendation to routing.

### With `deliberation/1.0`

`review.request` always opens a review. When `review.depth` returns `full`
and the operator wants a group decision, the caller opens a deliberation
with `deliberate.open`. The routing profile leaves that choice to the
operator's policy.

---

## 9. Confidence calibration: a caveat

Two `confidence: "0.83"` values from different models are not comparable
without calibration data, and CHAP does not standardise calibration.
Operators using `confidence` for routing SHOULD:

1. Restrict each rule to a single `model_id` or model family.
2. Maintain a calibration table that maps confidence to expected accuracy
   for each model.
3. Re-derive thresholds whenever a model is upgraded.

A rule that spans models, such as "escalate if confidence < 0.7", is
dangerous in a deployment that mixes them. The protocol cannot prevent it,
so the practice above should.

---

## 10. What this profile does not do

- Whether to use an agent or a person is the workspace designer's
  decision. `task.route` operates over candidates the designer has already
  declared eligible.
- The operator defines the cost model. `cost_consumed_usd` is whatever the
  operator says it is, and CHAP does not standardise costing per token, per
  API or per second.
- CHAP does not standardise the routing policy, which is a document
  resolved through `routing_policy_uri` in a format the operator defines.
- Routing decisions are not reversible. Each is stored as an artefact that
  no method deletes, and the request that produced it stays on the audit
  log. Later events correct a bad decision.

---

## 11. Worked example

Maya is a senior member of an illustrative support team, whose workspace
has `routing/1.0` enabled. An incoming refund request becomes a task with
hints:

```json
{
  "id":   "tsk_…",
  "kind": "refund_request",
  "routing_hints": {
    "criticality":  "high",
    "max_cost_usd": 50,
    "risk_tier":    "financial-tier-2",
    "deadline":     "2026-05-17T17:00:00Z"
  }
}
```

The caller sends `task.route` with a fast agent, a careful agent and one of
Maya's colleagues as candidates. Because high criticality routes to the careful
tier and the $50 limit rules out a person's time, the routing policy returns
`agent:careful-draft-v2`. The Coordinator reassigns the task and stores the
decision artefact.

The careful agent produces a draft with measured hints:

```json
{
  "routing_hints": {
    "confidence":         "0.62",
    "model_id":           "careful-draft-v2:2026-05",
    "cost_consumed_usd":  "3.40",
    "latency_ms":         2810
  }
}
```

The caller sends `review.depth` with the draft's hints in
`artefact_routing_hints`. The policy sees high criticality and a confidence
of 0.62 and returns `full`, so the caller summons a reviewer with
`review.request`.

Before the reviewer arrives, the caller sends `escalate.auto`. The
operator's rule reads the task's high criticality and its risk tier,
`financial-tier-2`, and fires with `group:senior-reviewers` as the target. A
group cannot be an assignee, so the caller picks Maya from it and names her in
`escalate.raise`, which opens a new task for her.

Every call is on the audit log, and the caller keeps each routing
response. Together they show the hints on the task, what each model
produced and with what confidence, which routing decisions and rules
fired, who reviewed the work, what that person overrode and why.

---

## 12. Schema reference

The schemas for the `task.route`, `review.depth` and `escalate.auto`
methods are in [`../schemas/profiles/chap-routing.schema.json`](../schemas/profiles/chap-routing.schema.json).
