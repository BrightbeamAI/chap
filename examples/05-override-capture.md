# Example 05: Override capture

A code-review agent has commented on a pull request. Maya, a staff engineer,
agrees with most of what it says. She softens one comment, corrects another
and approves the review as she has changed it. CHAP records her edit as a diff
with a reason and tags, so the team can learn from it later.

To send the calls on this page to a coordinator and see each answer, run this
from a clone:

```bash
python examples/run.py 05
```

<details>
<summary>The calls that set the workspace up</summary>

```json
[
  { "jsonrpc": "2.0", "id": "05-a", "method": "workspace.create",
    "params": { "workspace": "wsp_code_review", "from": "human:maya@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T13:40:00.000Z",
      "profiles": ["core/1.0", "review/1.0"], "mode": "production" } },
  { "jsonrpc": "2.0", "id": "05-b", "method": "participant.join",
    "params": { "workspace": "wsp_code_review", "from": "human:maya@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T13:40:01.000Z",
      "type": "human", "role": "staff engineer" } },
  { "jsonrpc": "2.0", "id": "05-c", "method": "participant.join",
    "params": { "workspace": "wsp_code_review", "from": "service:ci@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T13:40:02.000Z",
      "type": "service", "role": "build" } },
  { "jsonrpc": "2.0", "id": "05-d", "method": "participant.join",
    "params": { "workspace": "wsp_code_review", "from": "agent:code-reviewer#v1.4",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T13:40:03.000Z",
      "type": "agent", "role": "code reviewer" } }
]
```

</details>

---

## 5.1 The agent's review

The build service gives the agent a pull request, and asks for a person's
review of what it says:

```json
{
  "jsonrpc": "2.0",
  "id": "05-1",
  "method": "task.create",
  "params": {
    "workspace": "wsp_code_review",
    "from": "service:ci@example.org",
    "to": "agent:code-reviewer#v1.4",
    "ts": "2026-05-17T13:44:10.000Z",
    "kind": "code_review",
    "assignee": "agent:code-reviewer#v1.4",
    "input": { "pull_request": "example-service#742" },
    "review_required": true
  }
}
```

The agent hands in three comments and a recommendation:

```json
{
  "jsonrpc": "2.0",
  "id": "05-2",
  "method": "task.complete",
  "params": {
    "workspace": "wsp_code_review",
    "from": "agent:code-reviewer#v1.4",
    "to": "service:ci@example.org",
    "ts": "2026-05-17T13:45:01.221Z",
    "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
    "output": {
      "pull_request": "example-service#742",
      "summary": "One possible nil pointer, one function that does too much, and no test for the new branch.",
      "comments": [
        {
          "file": "handler.go",
          "line": 142,
          "severity": "error",
          "text": "This dereferences a nil pointer if `cfg.RetryPolicy` is unset. Add a nil check or set a default."
        },
        {
          "file": "handler.go",
          "line": 88,
          "severity": "warning",
          "text": "This function is doing too many things. Split it before it grows further."
        },
        {
          "file": "handler_test.go",
          "line": 1,
          "severity": "warning",
          "text": "No test for the new retry branch added in this PR. Coverage will regress."
        }
      ],
      "recommendation": "request_changes"
    },
    "confidence": "0.84"
  }
}
```

---

## 5.2 Maya overrides it

Maya keeps the comment about the nil pointer. She makes the second comment
more constructive, and corrects the third, because an integration test already
covers the new branch. Her client sends the difference as an RFC 6902 JSON
Patch in `decide.override`:

```json
{
  "jsonrpc": "2.0",
  "id": "05-3",
  "method": "decide.override",
  "params": {
    "workspace": "wsp_code_review",
    "from": "human:maya@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T13:51:32.090Z",
    "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
    "diff": [
      { "op": "replace", "path": "/comments/1/severity", "value": "info" },
      { "op": "replace", "path": "/comments/1/text",
        "value": "Consider splitting this function. It routes, validates and dispatches, and smaller parts would make the retry logic easier to test. This need not block the PR." },
      { "op": "replace", "path": "/comments/2/severity", "value": "info" },
      { "op": "replace", "path": "/comments/2/text",
        "value": "`TestRetryWithBackoff` in integration_test.go covers the new retry branch. The coverage report misses it because the test is in another file." },
      { "op": "replace", "path": "/recommendation", "value": "comment" }
    ],
    "rationale": "The nil-pointer comment is right. The one about splitting was too strong for a suggestion that need not block. The missing test was a false positive, because the lint tool does not see across files.",
    "tags": ["tone-softened", "severity-downgraded", "false-positive-corrected"],
    "policy_refs": ["code-review-tone-guidelines-v2"],
    "logical_id": "lgl_example-service_742_review",
    "intent_preserved": true
  }
}
```

```json
{
  "result": {
    "state": "completed",
    "override_artefact_id": "art_01HF7YAT02000KRVQKEBZ99Y1A"
  }
}
```

The coordinator applies the patch to the agent's draft, and the result becomes
the task's output. It refuses a patch that does not apply with `-32012`, and an
override with no `rationale` with `-32602`.

`intent_preserved` is `true` because Maya counts this as the same review, with
its tone softened and a false positive corrected. A reviewer who replaced the
agent's judgement with another would send `false`, so a later reader can tell
the two apart. `logical_id` names the thing under review and stays the same
from one version to the next. Both fields are optional.

---

## 5.3 Learning from overrides

Once a week the team reads the overrides back:

```json
{
  "jsonrpc": "2.0",
  "id": "05-4",
  "method": "audit.read",
  "params": {
    "workspace": "wsp_code_review",
    "from": "human:maya@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-24T08:00:00.000Z",
    "filter": { "method": "decide.override", "outcome": "accepted" }
  }
}
```

```json
{
  "result": {
    "entries": [
      {
        "seq": 6,
        "envelope": {
          "method": "decide.override",
          "params": {
            "from": "human:maya@example.org",
            "ts": "2026-05-17T13:51:32.090Z",
            "tags": ["tone-softened", "severity-downgraded", "false-positive-corrected"]
          }
        }
      }
    ]
  }
}
```

Each entry holds the diff, the reason and the tags as Maya sent them.
[`chap-analytics`](../packages/chap-analytics/) reads the same log and counts
the overrides by tag, by field and by agent. In a busy week the result might
look like this illustrative table:

| Tag | Overrides |
|---|---|
| `tone-softened` | 67 |
| `false-positive-corrected` | 41 |
| `severity-downgraded` | 39 |
| `missing-context-added` | 21 |

Reviewers most often changed the tone, and corrected 41 false positives. The
team can aim the next version of the agent at those. Nobody did extra work to
collect the data, since each override was recorded as the reviewer made it.

---

## What this gives you

The log holds the agent's draft, the exact change and Maya's reason. With the
hash chain on, a later change to any of them shows when the chain is checked
against a head kept outside the coordinator.

Continue with [`06-whisper-prompt.md`](./06-whisper-prompt.md), where an agent
asks a quick question in the middle of a task.
