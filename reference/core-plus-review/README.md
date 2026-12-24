# CHAP Core + Review reference

When a reviewer corrects an agent's draft, this server keeps the correction as
structured data that anyone can query in the audit log. It is a reference
implementation of [CHAP Core](../../core/SPEC.md) and the [`review`
profile](../../profiles/review.md) in TypeScript, on the built-ins of Node 22+
with no external dependencies at runtime.

| File                      | What it is                                                            |
|---------------------------|-----------------------------------------------------------------------|
| `server.ts`               | The server, with the Core methods, `workspace.create`, `workspace.invite` and the review methods. State is in memory, and calls are JSON-RPC 2.0. |
| `client.ts`               | A demo that goes from workspace setup to a draft, a review request and an override. |
| `analyze-overrides.ts`    | Reads the audit log and produces the learning-data report.            |
| `patch.test.ts`           | JSON Patch refuses unsafe pointer segments.                           |
| `review_required.test.ts` | Completion opens a review when one is required (review/1.0 §3.1).     |
| `refusal_record.test.ts`  | The log records a member's refused attempt, and no other refusal.     |
| `http_checks.test.ts`     | A request under another host name, from another origin or not in JSON is refused. |
| `package.json`            | The npm scripts.                                                      |
| `tsconfig.json`           | Strict TypeScript, ES2022, Node 22+.                                  |

---

## Quickstart

```bash
npm install
npm run start:demo                 # server on http://localhost:8080/chap
# in another terminal:
npm run demo:client                # walks the override-capture flow
npm run analyze                    # produces the learning-data report
```

The server binds `127.0.0.1` by default, and `CHAP_HOST` and `PORT` bind it
elsewhere. Nothing authenticates its callers, so it warns at startup when the
host is not a loopback one. Only expose it on a trusted network.

It answers under `127.0.0.1`, `localhost` and `[::1]` on its port, and under
`CHAP_HOST`. If a proxy in front forwards another name, add that to
`CHAP_ALLOWED_HOSTS`, a comma-separated list of `host:port` names. A request
under any other name is refused with 421, one from a page on another origin
with 403, and a POST that is not `application/json` with 415 (SPECIFICATION.md
§14.3).

One command runs the server, the demo and the analysis:

```bash
npm run demo
```

If your `sh` has no job control, as on Debian and Ubuntu, the server stays up
afterwards and you have to stop it.

---

## What the demo shows

The client script follows one draft from end to end:

1. Alice, who works in senior support, and Triage Bot, an agent, join the
   `wsp_support_triage` workspace.
2. Alice creates a `draft_response` task for the bot.
3. The bot moves the task to `in_progress`, produces a draft and requests
   review.
4. Alice finds the draft too apologetic for a tracking question. She submits
   an override with a JSON Patch, a rationale, tags and policy references,
   which softens the tone and downgrades the severity.
5. A filtered `audit.read` returns the override as structured data, with no
   extra instrumentation.

---

## What the analyser shows

`analyze-overrides.ts` queries the audit log for every `decide.override`
envelope and answers these questions:

| Part of the report | Question |
|---|---|
| Tag frequency | Which kinds of edit dominate, such as `tone-softened`, `severity-downgraded` or `factual-fix`? |
| By reviewer | Who overrides most often? |
| Policies cited | Which guidelines drive overrides? |
| Most-edited fields | Which paths in the draft get patched most? |
| Override intent | How many overrides refined the agent's decision, and how many replaced it? |
| Interpretation | What does the most common tag suggest changing in the agent? |

After a week of overrides in a real workspace, the report shows where to spend
the next hour of work on the agent.

---

## Implementing the review profile yourself

Build the 7 methods of the review profile in this order:

1. `review.request` opens a review on a task. It takes the draft artefact, the
   rule (`any_one_approves` or `all_approve`) and the deadline. This server
   stores the rule and does not apply it, so the first approval completes the
   task.

   On a task created with `review_required: true`, `task.complete` opens the
   review itself. The task moves to `review_requested` with the submitted
   output as the artefact under review, and only a reviewer's decision then
   completes it. That review is addressed to the human members who are neither
   the completer nor the assignee, so neither a producer nor another agent can
   approve an agent's output. If nobody qualifies, the completion is refused
   with `-32011`. On any other task, an explicit `review.request` keeps the
   `to` it was given.
2. `review.acknowledge` records that a reviewer has begun the open review. It
   decides nothing, and is taken once from each reviewer in a round. Only
   someone who may decide the review may send it.
3. `decide.approve` accepts the work and sets the task's state to `completed`.
4. `decide.reject` ends the task as `declined`, or returns it to `in_progress`
   for a revision if `request_revision` is `true`.
5. `decide.override` accepts an RFC 6902 JSON Patch and applies it
   deterministically to the base artefact. It stores the patch, rationale,
   tags and policy references as an override artefact, which is the data the
   analyser reads.
6. `abstain.declare` records that a reviewer should not decide this one, with
   a category for the reason.
7. `escalate.raise` creates a successor task that refers to the original
   through `supersedes`. The successor keeps the original's review
   requirement, so completing the successor of a reviewed task opens a review.

JSON Patch is the part that takes work. The small implementation here supports
`add`, `replace` and `remove`, and its `add` overwrites an array element where
RFC 6902 inserts one. In production, use a full library, such as
`fast-json-patch` for JavaScript, `jsonpatch` for Go or `python-json-patch`
for Python.

---

## Beyond this reference

The other profiles (`security-signed`, `audit-scitt`, `identity-oidc`,
`identity-vc`, `whisper`, `deliberation`, `modes`, `handoff`, `control` and
`routing`) follow the same pattern. Add the methods, add the state, and add
the profile's id to the `workspace.describe` response.

[`../../profiles/PROFILES.md`](../../profiles/PROFILES.md) has the full
catalogue, and [`../../HANDBOOK.md`](../../HANDBOOK.md) helps an operator
choose among the profiles.
