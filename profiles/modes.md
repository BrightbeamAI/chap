# Profile: `modes`

**Profile id:** `modes/1.0` · **Depends on:** Core

A team with a new agent wants to see how it does on real work before anyone
relies on it. This profile gives tasks and workspaces a promotion ladder, on
which the agent first runs alongside the existing flow (`shadow`), then has its
output delivered under review (`trial`), and then is trusted in `production`.

The profile adds typed fields and policy enforcement. Its one method,
`workspace.set_mode`, is specified and not yet built.

---

## 1. The three modes

| Mode         | Output delivered? | Reviewed? | Used for                            |
|--------------|-------------------|-----------|-------------------------------------|
| `shadow`     | No                | When the task sets `review_required` | Side-by-side comparison against the existing flow. |
| `trial`      | Yes               | Every output | Gated rollout of a new agent or version. |
| `production` | Yes               | When the task sets `review_required` | Steady-state operation. |

A new agent version SHOULD spend time in `shadow` mode (typically 1 to 4
weeks) before promotion to `trial`, and in `trial` (typically 1 to 2 weeks)
before `production`. Each deployment sets its concrete promotion criteria, and
§5 lists common ones.

---

## 2. New fields

`workspace.describe` returns `mode` and `mode_ceiling`:

```json
{
  "mode":         "production",
  "mode_ceiling": "production"
}
```

`mode` is the workspace's current default mode for new tasks, and no method
changes it after creation. `mode_ceiling` is the highest mode any task in this
workspace may use. It is a safety bound, and raising it requires elevated
privilege, though neither reference Coordinator checks a role for it yet.

`modes/1.0` depends on Core and Core does not depend on it, so these semantics
apply only where this profile is loaded. Outside it, `trial` does not force
review. A Coordinator that forced review regardless would be imposing a
profile nobody opted into.

Two parts of mode handling run in every workspace. `workspace.create` takes
`mode` (default `trial`) and `mode_ceiling` (default `production`) without
checking either. `task.create` refuses a mode above the ceiling, or outside
the ladder, with `-32040`, and `control.supersede` and `escalate.raise` refuse
a successor whose mode is above the ceiling in the same way.

`task.create` takes a mode for the task:

```json
{
  "method": "task.create",
  "params": {
    "...":  "...",
    "mode": "trial"
  }
}
```

The Coordinator MUST reject a `task.create` whose `mode` exceeds the
workspace's `mode_ceiling` with error `-32040`.

---

## 3. Behaviour by mode

### 3.1 `shadow`

- The Coordinator handles a shadow task like any other and records every call.
- Holding output back, or sending it only to `shadow_observers`, is the
  deployment's job (SPECIFICATION §11.3).
- Review is not forced, and a shadow task that sets `review_required` is
  reviewed.

A new agent can therefore process real traffic without affecting users.
Comparing the shadow output with the live flow's output is the primary input
to promotion decisions.

### 3.2 `trial`

- The task runs to completion.
- The output is delivered.
- Review is mandatory whatever the task's `review_required` field says,
  because `trial` mode sets the field on every task that `task.create`,
  `control.supersede` or `escalate.raise` creates.
- `task.complete` opens a review, and the task completes only on a reviewer
  decision.
- The Coordinator addresses that review to the human members who are not
  authors of the work, and refuses the completion with `-32011` where none
  qualifies. The authors are the assignee, the completer and any the task
  carries from a task it replaced, so a trial workspace needs at least one
  person who is none of these. See [`review.md`](./review.md) §3.1.

A person sees every output in this mode, and the override rate is the most
important signal for whether to promote.

### 3.3 `production`

- The task runs to completion.
- The output is delivered.
- The task is reviewed when it sets `review_required`. The deployment decides
  when to set it, for example for a random 5% of tasks or for high-value cases.

---

## 4. Mode transitions

A privileged operation changes a workspace's `mode_ceiling` and records the
change in the audit log:

```json
{
  "method": "control.set_mode_ceiling",
  "params": {
    "workspace":  "wsp_demo",
    "from":       "human:admin@example.org",
    "to":         "service:coordinator@example.org",
    "ts":        "2026-05-17T17:00:00Z",
    "new_ceiling": "production",
    "reason":     "Trial complete; override rate < 5% for 2 weeks; promoting."
  }
}
```

The `control` profile provides this method, and is strongly recommended
alongside `modes`.

---

## 5. Promotion criteria (informative)

These are common criteria for moving from one mode to the next. They are
recommended and are not normative.

| Transition                     | Typical signal                                  |
|--------------------------------|-------------------------------------------------|
| `shadow` → `trial`             | Shadow output matches the live flow ≥ 95% (per kind). |
| `trial` → `production`         | An override rate below a threshold for N consecutive days, and a stable abstention rate. |
| `production` → `trial` (demote) | An incident or an override-rate spike (see [`control.md`](./control.md)). |

The protocol provides the data, and your governance picks the thresholds.

---

## 6. Error codes

| Code      | Meaning                                                     |
|-----------|-------------------------------------------------------------|
| `-32040`  | The task's mode exceeds the workspace's `mode_ceiling`.     |
| `-32041`  | Allocated, and no Coordinator returns it. A stale step-up is refused with `-32402`. |

---

## 7. Composition notes

- With `review`, a trial-mode task created by `task.create`,
  `control.supersede` or `escalate.raise` has `review_required` set to true,
  whatever the task's setting.
- With `control`, `control.set_mode_ceiling`, snapshots and rollbacks cover
  the operational side of mode changes.
- With `identity-oidc`, where step-up is enforced, `control.set_mode_ceiling`
  needs a fresh `auth_time`.

---

## 8. Worked example

No worked example covers promotion yet.
