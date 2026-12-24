# What each profile changes

Each table runs the same calls in two workspaces, one without a profile and
one with it, and shows the calls they answer differently. Both advertise
`core/1.0` and, except in the first table, `review/1.0`. The TypeScript and
Python templates answer every row the same way, which the build checks. The
decisions in the workload are scripted. In a generated project a person makes
each decision at the desk.

A workspace that does not advertise a profile refuses the methods the
profile owns with `-32601`. `audit.verify_chain` and `audit.verify_receipt`
are the exceptions, and a workspace that keeps no chain refuses the first
with `-32602`. The mode ceiling is enforced on every workspace, and
`modes/1.0` adds the rule that a trial-mode task requires review.
`identity-oidc/1.0` and `identity-vc/1.0` are not shown, because each needs a
verifier for the credentials people join with.

## review/1.0

A reviewer decides on work before it counts as done.

| Step | Without | With |
|---|---|---|
| The agent approves its work | refused `-32601` | refused `-32011` |
| The reviewer approves the work | refused `-32601` | accepted, `completed` |

## modes/1.0

Tasks run in shadow, trial or production mode, and a trial task requires review.

| Step | Without | With |
|---|---|---|
| The agent submits its output, with no review asked for | accepted, `completed` | accepted, `review_requested` |

## control/1.0

A member can pause, resume and cancel work, take a snapshot and roll back to it.

| Step | Without | With |
|---|---|---|
| The reviewer pauses the agent | refused `-32601` | accepted |
| A task is assigned to the paused agent | accepted, `created` | refused `-32063` |

## whisper/1.0

An agent asks a person a quick question, with a deadline and a default.

| Step | Without | With |
|---|---|---|
| The agent asks the reviewer a quick question with a default | refused `-32601` | accepted |
| Someone who was not asked answers the question | refused `-32601` | refused `-32011` |

## deliberation/1.0

Several people decide under a rule.

| Step | Without | With |
|---|---|---|
| The reviewer opens a vote under quorum:2 | refused `-32601` | accepted, `open` |
| The vote closes after one yea | refused `-32601` | accepted, outcome `rejected` |

## handoff/1.0

Work moves from one person to another.

| Step | Without | With |
|---|---|---|
| The reviewer hands a task to the second reviewer | refused `-32601` | accepted, `proposed` |

## routing/1.0

The coordinator chooses an assignee or a review depth.

| Step | Without | With |
|---|---|---|
| The agent asks the coordinator to choose an assignee | refused `-32601` | accepted |

## security-signed/1.0

Every call is signed by its sender.

| Step | Without | With |
|---|---|---|
| The reviewer sends an unsigned call | accepted, `created` | refused `-32070` |

## audit-scitt/1.0

The coordinator keeps a hash chain, and builds statements for a transparency service.

| Step | Without | With |
|---|---|---|
| Anyone verifies the chain | refused `-32602` | accepted |

## Every row

Here the whole workload runs under Core alone, and under Core with every
profile above.

| Step | `core/1.0` | every profile above |
|---|---|---|
| The agent opens a trial-mode task that requires review | accepted, `created` | accepted, `created` |
| The agent opens a production-mode task above a trial ceiling | refused `-32040` | refused `-32040` |
| The agent submits the task's output | accepted, `review_requested` | accepted, `review_requested` |
| The agent approves its work | refused `-32601` | refused `-32011` |
| The reviewer approves the work | refused `-32601` | accepted, `completed` |
| The agent opens a trial-mode task without asking for review | accepted, `created` | accepted, `created` |
| The agent submits its output, with no review asked for | accepted, `completed` | accepted, `review_requested` |
| The reviewer sends an unsigned call | accepted, `created` | refused `-32070` |
| The agent asks the reviewer a quick question with a default | refused `-32601` | accepted |
| Someone who was not asked answers the question | refused `-32601` | refused `-32011` |
| The reviewer opens a vote under quorum:2 | refused `-32601` | accepted, `open` |
| The vote closes after one yea | refused `-32601` | accepted, outcome `rejected` |
| The reviewer pauses the agent | refused `-32601` | accepted |
| A task is assigned to the paused agent | accepted, `created` | refused `-32063` |
| The reviewer hands a task to the second reviewer | refused `-32601` | accepted, `proposed` |
| The agent asks the coordinator to choose an assignee | refused `-32601` | accepted |
| Anyone verifies the chain | refused `-32602` | accepted |

`packages/create-chap-app/scripts/build-explorer.mjs` generates this page from
the `diff-profiles` workload of the code-gate and outbound-approval templates.
