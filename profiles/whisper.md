# Profile: `whisper`

**Profile id:** `whisper/1.0` · **Depends on:** Core

An agent asked to cancel an order finds that the customer has two, and needs a
quick answer. With a whisper, an agent (or anyone) asks a narrow question with
a deadline, and a default applies if no answer arrives in time. A whisper
differs from a review in needing no artefact, and from a free-form message in
expecting a typed answer.

---

## 1. New methods

| Method            | Type    | Summary                                            |
|-------------------|---------|----------------------------------------------------|
| `whisper.ask`     | request | Ask a question with a deadline, options and a default. |
| `whisper.answer`  | request | Answer a whisper.                                  |

---

## 2. `whisper.ask`

```json
{
  "method": "whisper.ask",
  "params": {
    "workspace":         "wsp_support_triage",
    "from":              "agent:triage-bot",
    "to":                "human:alice@example.org",
    "ts":                "2026-05-17T14:22:01Z",
    "task_id":           "tsk_…",
    "question":          "Customer asked to cancel order ORD-91331 but has two active orders. Cancel only the named one, or ask for confirmation?",
    "options": [
      { "id": "cancel_named_only",     "label": "Cancel only ORD-91331" },
      { "id": "confirm_with_customer", "label": "Ask the customer about both orders" }
    ],
    "deadline_ms":       60000,
    "default_if_lapsed": "confirm_with_customer",
    "urgency":           "medium"
  }
}
```

| Field               | Purpose                                                |
|---------------------|--------------------------------------------------------|
| `to`                | Required. The participant or participants asked. A `workspace:` or `group:` URI lets any workspace member answer. |
| `task_id`           | Required. The task the question is raised against, which must exist. |
| `question`          | Required. The question, in plain English.              |
| `options`           | A closed set of typed answers. The answer must match one of them. |
| `deadline_ms`       | Required. Time budget in milliseconds from the ask. Once it passes, the next lapse check applies the default. |
| `default_if_lapsed` | Required. The option id used if no answer arrives in time. |
| `urgency`           | `low`, `medium` or `high`. A priority hint for the user interface. |
| `whisper_id`        | Optional. An id for the new whisper. One already in use, one that is not a string, or `__proto__`, `constructor` or `prototype` is refused with `-32602`. Without it, the Coordinator generates one. |

If no options are provided, the answer is free text, sent in `answer` (or its
alias `answer_text`) on `whisper.answer`. This is discouraged, because
free-text answers cannot be aggregated for analysis.

---

## 3. `whisper.answer`

```json
{
  "method": "whisper.answer",
  "params": {
    "workspace":     "wsp_support_triage",
    "from":          "human:alice@example.org",
    "to":            "agent:triage-bot",
    "ts":            "2026-05-17T14:22:13Z",
    "whisper_id":    "01HZ…",
    "task_id":       "tsk_…",
    "answer_option": "cancel_named_only",
    "comment":       "Customer was explicit."
  }
}
```

Only a participant the whisper was addressed to in `to` may answer it. A
`workspace:` or `group:` entry in `to` admits any workspace member. Any other
answerer, and a caller of either method who is not a workspace member, is
refused with `-32011`.

`task_id` identifies the task the whisper was raised against and is optional
here. The Coordinator MUST record the envelope as it received it, and MUST
resolve the answer's task from the `task_id` held on the whisper identified by
`whisper_id`, disregarding any value the caller supplied. An `audit.read`
filtered by `task_id` therefore returns the answer alongside the ask, so the
thread is recoverable without knowing the whisper id, and an answer cannot be
filed against a task it did not belong to. The Coordinator SHOULD echo the
resolved `task_id` in the response.

If the resolved value were written into the recorded envelope, the chained
copy would differ from the one the client sent, and under `require_signatures`
a `whisper.answer` would fail to verify against its signature.

---

## 4. Lapse handling

A Coordinator applies lapses when its lapse check runs, on a schedule the
deployment sets. The check marks as lapsed each pending whisper whose
`deadline_ms` has passed, and MUST record a notification of the lapse and the
applied default. Until the check runs, an answer that arrives after the
deadline is accepted. The notification MUST carry the whisper's `task_id`, so a
lapse, where the default is applied with no human input, is visible on an
`audit.read` filtered by task:

```json
{
  "method": "notify.message",
  "params": {
    "workspace": "wsp_support_triage",
    "from":      "service:coordinator@example.org",
    "to":        ["agent:triage-bot", "human:alice@example.org"],
    "ts":        "2026-05-17T14:23:01Z",
    "kind":      "whisper_lapsed",
    "whisper_id": "01HZ…",
    "task_id":    "tsk_…",
    "default_applied": "confirm_with_customer"
  }
}
```

The asker proceeds with the default, and an `audit.read` filtered by the
whisper's task returns the question and its lapse together.

The `whisper.ask` entry records who asked whom, when, and the deadline. The
lapse notification records that no `whisper.answer` arrived before the lapse
check ran, and which default applied. Neither records whether the participants
asked were notified, saw the question or chose not to answer. Delivery is left
to the deployment, and neither reference implementation provides it
([SPECIFICATION.md §15.1](../SPECIFICATION.md#151-mandatory-protections),
item 11). A person who was never told and a person who saw the question and let
it pass therefore leave the same record. A deployment that needs to tell them
apart has to record delivery itself.

---

## 5. When to use whisper vs. review

| Use whisper when…                            | Use review when…                              |
|----------------------------------------------|-----------------------------------------------|
| One person's answer is enough.               | Several people must weigh in.                 |
| The answer fits a closed set of options.     | The output needs editing or approval.         |
| Latency matters (seconds).                   | Quality matters (minutes to hours).           |
| The agent will continue working afterwards.  | The task is essentially done.                 |
| No artefact is produced.                     | An artefact is the unit of approval.          |

An agent can also use both, with a whisper to settle an ambiguity early and a
normal review once it has completed the task.

---

## 6. Error codes

| Code      | Meaning                                          |
|-----------|--------------------------------------------------|
| `-32011`  | The caller is not a workspace member, or the whisper was not addressed to it. |
| `-32020`  | The whisper has already been answered.           |
| `-32021`  | The whisper has already lapsed.                  |
| `-32022`  | The answer option is not in the whisper's option set. |

---

## 7. Worked example

[`../examples/06-whisper-prompt.md`](../examples/06-whisper-prompt.md) is a
full walk-through.
