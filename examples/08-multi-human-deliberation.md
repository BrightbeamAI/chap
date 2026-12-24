# Example 08: Deliberation among several people

Three people have to decide together whether to ship a hotfix. It closes a
low-severity bug, at the cost of a small risk in a code path that carries
heavy traffic. The engineering lead, security and product each have a vote,
and security can also veto.

A review approves one artefact. A deliberation reaches a group's decision, and
may have no artefact at all.

To send the calls on this page to a coordinator and see each answer, run this
from a clone:

```bash
python examples/run.py 08
```

<details>
<summary>The calls that set the workspace up</summary>

```json
[
  { "jsonrpc": "2.0", "id": "08-a", "method": "workspace.create",
    "params": { "workspace": "wsp_release_decisions", "from": "human:lee@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T15:00:00.000Z",
      "profiles": ["core/1.0", "deliberation/1.0"], "mode": "production" } },
  { "jsonrpc": "2.0", "id": "08-b", "method": "participant.join",
    "params": { "workspace": "wsp_release_decisions", "from": "human:lee@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T15:00:01.000Z",
      "type": "human", "role": "engineering lead" } },
  { "jsonrpc": "2.0", "id": "08-c", "method": "participant.join",
    "params": { "workspace": "wsp_release_decisions", "from": "human:morgan@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T15:00:02.000Z",
      "type": "human", "role": "security" } },
  { "jsonrpc": "2.0", "id": "08-d", "method": "participant.join",
    "params": { "workspace": "wsp_release_decisions", "from": "human:sam@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T15:00:03.000Z",
      "type": "human", "role": "product" } }
]
```

</details>

---

## 8.1 Lee opens the thread

```json
{
  "jsonrpc": "2.0",
  "id": "08-1",
  "method": "deliberate.open",
  "params": {
    "workspace": "wsp_release_decisions",
    "from": "human:lee@example.org",
    "to": ["human:lee@example.org", "human:morgan@example.org", "human:sam@example.org"],
    "ts": "2026-05-17T15:10:01.001Z",
    "question": "Ship hotfix v4.2.1 today? It closes #1187, a low-severity rendering bug, and touches the order-confirmation path.",
    "context": {
      "patch": "Three lines in the confirmation template. Adds a null check on display_name.",
      "tests": "Unit and integration tests pass. Staging looks right.",
      "risk": "A mistake here would show customers a broken order confirmation.",
      "alternative": "Wait four days for the Tuesday release."
    },
    "rule": "weighted_vote_with_veto:2",
    "weights": {
      "human:lee@example.org": 1,
      "human:morgan@example.org": 1,
      "human:sam@example.org": 1
    },
    "veto": { "human:morgan@example.org": true },
    "deadline": "2026-05-17T16:00:00Z"
  }
}
```

```json
{
  "result": { "deliberation_id": "dlb_01HF7YAT010009WDVSQ5ZMMZ0N" }
}
```

The people named in `to` are the ones who may vote, so Lee names herself as
well. The rule asks for yea votes that weigh 2 or more, and Morgan's vote can
carry a veto. The coordinator notifies nobody. It records the `deadline`, and
the thread stays open until someone closes it.

---

## 8.2 They discuss it

A `deliberate.comment` has no effect on the outcome. Morgan raises a policy:

```json
{
  "jsonrpc": "2.0",
  "id": "08-2",
  "method": "deliberate.comment",
  "params": {
    "workspace": "wsp_release_decisions",
    "from": "human:morgan@example.org",
    "to": "workspace:wsp_release_decisions",
    "ts": "2026-05-17T15:12:42.108Z",
    "deliberation_id": "dlb_01HF7YAT010009WDVSQ5ZMMZ0N",
    "comment": "The patch looks safe. We are in a quiet window until Wednesday under the change policy, though."
  }
}
```

Lee and Sam answer:

```json
{
  "jsonrpc": "2.0",
  "id": "08-3",
  "method": "deliberate.comment",
  "params": {
    "workspace": "wsp_release_decisions",
    "from": "human:lee@example.org",
    "to": "workspace:wsp_release_decisions",
    "ts": "2026-05-17T15:14:03.000Z",
    "deliberation_id": "dlb_01HF7YAT010009WDVSQ5ZMMZ0N",
    "comment": "The quiet window lets through hotfixes on the pre-approved list. #1187 has been on it since last week."
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": "08-4",
  "method": "deliberate.comment",
  "params": {
    "workspace": "wsp_release_decisions",
    "from": "human:sam@example.org",
    "to": "workspace:wsp_release_decisions",
    "ts": "2026-05-17T15:15:20.000Z",
    "deliberation_id": "dlb_01HF7YAT010009WDVSQ5ZMMZ0N",
    "comment": "About 200 customers a day see this bug in their confirmation email. Four more days would cost us."
  }
}
```

---

## 8.3 They vote

```json
{
  "jsonrpc": "2.0",
  "id": "08-5",
  "method": "deliberate.vote",
  "params": {
    "workspace": "wsp_release_decisions",
    "from": "human:lee@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T15:18:01.011Z",
    "deliberation_id": "dlb_01HF7YAT010009WDVSQ5ZMMZ0N",
    "vote": "yea",
    "comment": "The risk is acceptable, and the fix is pre-approved."
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": "08-6",
  "method": "deliberate.vote",
  "params": {
    "workspace": "wsp_release_decisions",
    "from": "human:sam@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T15:18:22.000Z",
    "deliberation_id": "dlb_01HF7YAT010009WDVSQ5ZMMZ0N",
    "vote": "yea",
    "comment": "The effect on customers persuades me."
  }
}
```

Morgan votes yea and leaves the veto unused:

```json
{
  "jsonrpc": "2.0",
  "id": "08-7",
  "method": "deliberate.vote",
  "params": {
    "workspace": "wsp_release_decisions",
    "from": "human:morgan@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T15:18:47.000Z",
    "deliberation_id": "dlb_01HF7YAT010009WDVSQ5ZMMZ0N",
    "vote": "yea",
    "veto_invoked": false,
    "comment": "I have checked the pre-approval. Ship it."
  }
}
```

Each person votes once. The weights come from `deliberate.open`, so a vote
does not need to repeat them.

---

## 8.4 Lee closes the thread

Any member of the workspace may close a thread, at any time:

```json
{
  "jsonrpc": "2.0",
  "id": "08-8",
  "method": "deliberate.close",
  "params": {
    "workspace": "wsp_release_decisions",
    "from": "human:lee@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T15:19:00.000Z",
    "deliberation_id": "dlb_01HF7YAT010009WDVSQ5ZMMZ0N"
  }
}
```

The coordinator works out the outcome:

```json
{
  "result": {
    "outcome": "approved",
    "rule": "weighted_vote_with_veto:2",
    "tally": { "yea": 3, "nay": 0 },
    "vetoes": []
  }
}
```

The log keeps the rule, the weights and each vote, so anyone can work the
outcome out again.

A release agent, or a person, then starts the deployment as a separate task.
Naming the deliberation in the task's `input` puts the release one step from
the decision in the log.

---

## 8.5 What if security had vetoed?

The same three people take up a second hotfix, and this time Morgan objects:

```json
{
  "jsonrpc": "2.0",
  "id": "08-9",
  "method": "deliberate.open",
  "params": {
    "workspace": "wsp_release_decisions",
    "from": "human:lee@example.org",
    "to": ["human:lee@example.org", "human:morgan@example.org", "human:sam@example.org"],
    "ts": "2026-05-17T15:30:00.000Z",
    "question": "Ship hotfix v4.2.2 today?",
    "rule": "weighted_vote_with_veto:2",
    "veto": { "human:morgan@example.org": true }
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": "08-10",
  "method": "deliberate.vote",
  "params": {
    "workspace": "wsp_release_decisions",
    "from": "human:lee@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T15:31:10.000Z",
    "deliberation_id": "dlb_01HF7YAT02000KRVQKEBZ99Y1A",
    "vote": "yea"
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": "08-11",
  "method": "deliberate.vote",
  "params": {
    "workspace": "wsp_release_decisions",
    "from": "human:sam@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T15:31:40.000Z",
    "deliberation_id": "dlb_01HF7YAT02000KRVQKEBZ99Y1A",
    "vote": "yea"
  }
}
```

```json
{
  "jsonrpc": "2.0",
  "id": "08-12",
  "method": "deliberate.vote",
  "params": {
    "workspace": "wsp_release_decisions",
    "from": "human:morgan@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T15:32:05.000Z",
    "deliberation_id": "dlb_01HF7YAT02000KRVQKEBZ99Y1A",
    "vote": "nay",
    "veto_invoked": true,
    "comment": "The pre-approval covers the sign-in code. This fix is outside it."
  }
}
```

A veto decides the outcome whatever the other votes say. Someone still has to
close the thread:

```json
{
  "jsonrpc": "2.0",
  "id": "08-13",
  "method": "deliberate.close",
  "params": {
    "workspace": "wsp_release_decisions",
    "from": "human:lee@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T15:33:00.000Z",
    "deliberation_id": "dlb_01HF7YAT02000KRVQKEBZ99Y1A"
  }
}
```

```json
{
  "result": {
    "outcome": "rejected",
    "vetoes": ["human:morgan@example.org"]
  }
}
```

After a veto the reference coordinators return a `tally` of zeros. The votes
and Morgan's reason are in the log.

---

## 8.6 The rules

| Rule | When to use it |
|---|---|
| `any_one_approves` | Routine decisions with low stakes, where one yea is enough |
| `all_approve` | Small decisions that everyone must agree to |
| `quorum:<n>` | Boards and committees that need a minimum turnout |
| `weighted_vote:<t>` | Decisions where some voices weigh more |
| `weighted_vote_with_veto:<t>` | Weighted votes that security or compliance can block |

---

## What this gives you

The log keeps the question, the rule, the comments and every vote, the
minority's included, so the reason a hotfix shipped can be found later. A
coordinator refuses a rule it does not know with `-32033`.

Continue with
[`09-pause-resume-rollback.md`](./09-pause-resume-rollback.md), where an
operator stops an agent that has gone wrong.
