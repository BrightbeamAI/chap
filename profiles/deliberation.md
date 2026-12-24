# Profile: `deliberation`

**Profile id:** `deliberation/1.0` · **Depends on:** Core

Three people have to decide together whether a hotfix ships, and one of
them can veto it. A deliberation holds that vote, with quorum, weights and
vetoes. It differs from a review, which approves a single artefact, and from
a whisper, which gets one person's quick answer.

---

## 1. New methods

| Method                | Type         | Summary                                              |
|-----------------------|--------------|------------------------------------------------------|
| `deliberate.open`     | request      | Open a thread with a defined rule and participants.  |
| `deliberate.comment`  | notification | Add context to an open deliberation.                 |
| `deliberate.vote`     | request      | Cast a vote.                                         |
| `deliberate.close`    | request      | Close the deliberation and compute the outcome.      |

---

## 2. Decision rules

A deliberation's `rule` field is one of:

| Rule                                  | Behaviour                                          |
|---------------------------------------|----------------------------------------------------|
| `any_one_approves`                    | The first "yea" wins.                              |
| `all_approve`                         | Every named voter must say "yea".                  |
| `quorum:N`                            | At least N voters must vote yea or nay, and abstentions do not count towards N. A majority of those votes wins, and a tie is rejected. |
| `weighted_vote:T`                     | The yeas must weigh T or more, such as `2`.        |
| `weighted_vote_with_veto:T`           | As `weighted_vote:T`, and any veto-holder can block it. |

`N` is written in digits, and `T` in digits with an optional decimal part,
such as `2` or `1.5`. A rule written any other way, `quorum:1e9` or
`weighted_vote:1.5x` for instance, is refused with `-32033`, so every
Coordinator reads the same number from a rule it accepts.

Custom rules MAY be supported by an implementation, and clients MUST handle
`-32033` from `deliberate.open` when their named rule is unknown.

---

## 3. Worked example

The engineering lead puts the question, and security holds a veto:

```json
{
  "method": "deliberate.open",
  "params": {
    "workspace":      "wsp_release_decisions",
    "from":           "human:lee-eng-lead@example.org",
    "to":             ["human:lee-eng-lead@example.org", "human:morgan-security@example.org", "human:sam-product@example.org"],
    "ts":             "2026-05-17T15:10:01Z",
    "deliberation_id": "del_…",
    "question":       "Ship hotfix v4.2.1 today?",
    "rule":           "weighted_vote_with_veto:2",
    "weights":        { "human:lee-eng-lead@example.org": 1, "human:morgan-security@example.org": 1, "human:sam-product@example.org": 1 },
    "veto":           { "human:morgan-security@example.org": true },
    "deadline":       "2026-05-17T16:00:00Z"
  }
}
```

`deliberation_id` is optional. One already in use, one that is not a
string, or `__proto__`, `constructor` or `prototype` is refused with
`-32602`, so a closed deliberation cannot be opened again under its id.
Without it, the Coordinator generates one.

Weights come from the `weights` map set at `deliberate.open`, and a voter
the map omits has a weight of 1. Each weight is an integer, and each `veto`
entry a boolean. Any other value is refused with `-32602` when the
deliberation opens, since the tally reads weights and vetoes only when it
closes. Only the participants named in `to` may vote. The `deadline` is
recorded and never enforced.

Each participant sends a vote:

```json
{
  "method": "deliberate.vote",
  "params": {
    "workspace":       "wsp_release_decisions",
    "from":            "human:sam-product@example.org",
    "deliberation_id": "del_…",
    "vote":            "yea",
    "comment":         "Risk acceptable; pre-approved category.",
    "veto_invoked":    false
  }
}
```

Any workspace member may close a deliberation at any time, and closing it
again returns the stored outcome:

```json
{
  "method": "deliberate.close",
  "params": {
    "workspace":       "wsp_release_decisions",
    "from":            "human:lee-eng-lead@example.org",
    "deliberation_id": "del_…"
  }
}
```

Once all three have voted `yea`, the close returns:

```json
{
  "result": {
    "outcome": "approved",
    "rule":    "weighted_vote_with_veto:2",
    "tally":   { "yea": 3, "nay": 0 },
    "vetoes":  []
  }
}
```

---

## 4. Vetoes preserve dissent

A veto and the reasoning given with it stay permanently in the audit log, so
the minority view is kept.

---

## 5. Error codes

| Code      | Meaning                                              |
|-----------|------------------------------------------------------|
| `-32030`  | The voter is not in the deliberation's participant list. |
| `-32031`  | The voter has already voted.                         |
| `-32032`  | The deliberation has already closed. The `deadline` is never enforced, so a deliberation does not lapse. |
| `-32033`  | The decision rule is unknown.                        |

---

## 6. Worked example

[`../examples/08-multi-human-deliberation.md`](../examples/08-multi-human-deliberation.md)
walks through a deliberation in full.
