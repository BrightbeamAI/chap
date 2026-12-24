# The design of the templates

A developer who has an agent should be able to put CHAP in front of it, decide
on real work in a browser, and see what each profile changes, before reading
the specification. This page sets out how the templates do that and the rules
that keep them true to the coordinators.

## Where templates sit

[`scenarios/README.md`](../../scenarios/README.md) gives each kind of example
one home, and templates are the fifth. The starter is the first run, each
example walks through one method, each bridge has one demo, and the scenarios
are domain stories on Core. A template takes the pieces those homes show one
at a time and assembles them into a project that a developer runs against
their agent and their data.

## The generator

```
npx create-chap-app my-gate
```

The generator asks for the template, the profiles and the project name. Each
question has a default, and `--template`, `--profiles`, `--yes` and a name on
the command line answer them without a prompt. The questions say which
templates run on Node.js and which on Python, and what each profile adds.

It copies the template and fills in the name, the workspace id, the
participant URIs and the profile list. Then it prints how to run the project,
in commands that a POSIX shell, PowerShell and cmd all have, with the desk's
address as a sentence. It has no dependencies and installs nothing, and the
project's README says what to install.

`upgrade` brings a project forward, and has to tell a file nobody has touched
from one somebody has changed. `lib/released.json` holds the hash of every
file each release wrote into a project, except those with a placeholder in
them, and each release's `package.json` scripts. Upgrade replaces or removes a
file only where its hash is one of those, and otherwise keeps it and names it.
`scripts/released-copies.mjs` writes `lib/released.json` from the tags of the
releases before the version in `package.json`, so run it when you raise that
version. `--check` fails when the file and the tags disagree.

What a project shares with every other project lives in packages, so
`npm update` brings a fix to all of them. `@brightbeamai/chap-server` holds
the server, the desk, the keys, the model providers and the profile
comparison, and `@brightbeamai/chap-code-gate` holds the code gate's library,
hooks and commands. A TypeScript template keeps `chap.config.json`, the sample
data, the agent, the small entry points that start the server and the
commands, the README and the tests. The Python templates pin
`chap-coordinator`, which holds their server and desk.

## The template contract

Every template has these parts:

| Part | What it does |
|---|---|
| `README.md` | Says what the project does, how to run it, how to attach the developer's agent and data, what each chosen profile changes in the project's log, and what the deployment supplies. |
| `chap.config.json` | Holds the workspace id, the participant URIs, the profile list and the store path in one place. The server gives the profile list to a new workspace, and a workspace in an existing store keeps the profiles it has. |
| A desk | One process owns the SQLite store, serves the review desk and answers CHAP calls over HTTP at `POST /chap`. The agent is a separate process, as it is in a deployment. |
| An agent | The developer's, attached through an MCP client, a framework bridge or the HTTP endpoint. Where a template drafts text, it uses the model the environment names, and a scripted agent when none is named. |
| Tests | Run with no model and no network, using the scripted agent. |
| `diff-profiles` | Runs one set of calls under two profile sets and prints the outcomes side by side, with the code of each refusal. |

The developer makes the decisions, in the desk. A template ships scripted
decisions only in its tests and `diff-profiles`, and says so where those run.

A template that can go into a project that exists says how in an `add` section
of its `template.json`:

| Key | What it gives |
|---|---|
| `dir` | The directory the template goes into by default |
| `files` | The generated files that go there |
| `scripts` | The scripts merged into the project's `package.json` |
| `hooks` | The script that installs git hooks, for a template that has them |
| `run` | The steps printed after the install |
| `gitignore` | The lines added to the project's `.gitignore` |

In a script, a step or a line, `{dir}` stands for the directory, as `--into`
names it.

## The desk

Every template has the same desk. It is one page with no build step and no
dependency, served by the process that owns the store.
`@brightbeamai/chap-server` holds it in `desk/`, as `index.html`, a stylesheet
and its modules, and `chap-coordinator` ships the same files.

It has three views. In Review, a queue lists what waits for the reviewer, what
is in progress and what was decided. How the desk shows an artefact depends on
its shape. A code change is a diff, file by file, with line numbers, a message
is a letter, a branch is read commit by commit, and anything else is JSON. The
reviewer approves it as written, requests changes with a note (`decide.reject`
with `request_revision`), rejects it, or edits it and approves the edit
(`decide.override`, with the RFC 6902 operations computed in the browser).
Code is edited one whole file at a time, and the desk writes that file's part
of the patch again in the form `git apply` takes.

Activity shows the log as `audit.read` returns it, a page at a time, with what
each call did, a filter, and a way to see the refusals alone. Insights counts,
in the browser, what the workspace's tasks say. It shows how often work is
accepted as written, edited, sent back and rejected, the time to a first
decision, the agents, models and reviewers, the files reviewers edit or send
back in code changes, and the reviewers' words. It links the pages
`chap-analytics` writes, described [below](#analytics).

A reviewer can work the desk from the keyboard, in light or dark. The text
grows with the window, from a phone to a large monitor, two buttons make it
smaller or larger for each reviewer, and the layout folds on a narrow screen.

The process that owns the store answers `GET /api/reviews` and
`GET /api/tasks` from its workspace state, with each task's decisions across
review rounds read from the log. The lists the desk polls are brief, without
whole-file contents or a branch's patches, and the desk reads the task on show
whole from `GET /api/tasks/<id>`. Which reviews a person is shown is the
deployment's decision, as [SPECIFICATION
§15.1](../../SPECIFICATION.md#151-mandatory-protections) says, since the
coordinator only answers the caller who asked.

Under `security-signed/1.0` the desk signs in the browser what it sends in the
reviewer's name, with a passkey or with an Ed25519 key it makes there and
keeps in IndexedDB, as
[`desk_signing`](../chap-server/README.md#the-reviewers-key) says. It
registers the public key at `participant.join`, and signs only once the
members the read API lists show that the workspace holds that key for the
reviewer. A join under a URI another key holds is refused with `-32011`, and
the desk then signs nothing and says so. It reads the log and the members
through the read API, so no read waits on a signature.

Every decision carries `approved_artefact_digest`, the hash of the artefact
the desk showed, so the coordinator refuses a decision on an artefact the
reviewer did not see. It also carries `round`, the hash of the submission that
opened the review round, which the coordinator records with the call. When the
desk cannot show a patch as git would apply it, or a change lists a file
twice, the reviewer can reject the change or send it back, and the desk offers
no approval. It also [marks characters a reader cannot
see](../chap-server/README.md#what-the-desk-marks) in an agent's work, and
outlines those outside ASCII in names and changed lines, where one can pass
for another.

A `human:` URI in the desk says who is deciding and does not authenticate
them. Unless `oidc` in `chap.config.json` has people sign in at a provider,
the desk and its read API have no login, and the deployment puts one in front.
Under `security-signed/1.0` the signing key is what ties a decision to its
holder.

The server [checks each request](../chap-server/README.md#what-it-refuses) for
its host, its origin, its type and its size, so a page open elsewhere cannot
call it as the reviewer. Its headers let the desk run only its scripts and
styles, none of them inline, and let no page frame the desk and take a click
on it. The analytics pages, which another program writes, are served with
`Content-Security-Policy: sandbox allow-scripts`, so their scripts run in a
separate origin, cannot reach the desk's storage, and are refused when they
call the server.

## The agents

The support desk, outbound approval and production templates ship agents of
one shape, in Python and in TypeScript. Each row of the template's CSV becomes
one task, created with an idempotency key made from the row, so an agent that
restarts finds the tasks it opened before and opens no duplicates. On each
pass the agent reads the file again and moves every open task one step. It
drafts, then waits on `workspace.describe` until a reviewer is a member, since
a review with nobody to address it to is refused and the refusal recorded. It
submits with `task.complete`, and reads `GET /api/tasks/<id>` until the task
is decided.

A rejection that asks for a revision returns the task to `in_progress` with
the reviewer's comment on record, and the agent drafts again with that note.
It writes out only an approved or overridden artefact, as decided. Under
`control/1.0` a paused Python agent sees one refused `task.create`, then waits
on a read until it is resumed. The code gate's built-in agent takes one task
at a time through the same steps, because a working tree holds one change at a
time.

## The templates

### Code gate (TypeScript)

A coding agent proposes every change it makes in a git repository as a patch,
a person reviews it as a diff in the desk and signs the decision, and only
then is it committed. The repository's hooks refuse a commit unless its staged
tree is an approved change. An approval counts when it was given against the
commit's parent, the desk showed the patch as the change git makes with it, no
earlier commit has used it, and it came from reviewers a trust policy names.

The commit carries four trailers:

| Trailer | What it names |
|---|---|
| `Drafted-by` | The model that wrote the change, as the agent's harness gives it. Claude Code names it in the `Co-Authored-By` line it writes on each commit, or as the session's model, which a SessionStart hook hands to the commands it runs. |
| `Reviewed-by` | Each approving reviewer by name and email, from the trust policy. |
| `Signed-off-by` | The committer. |
| `CHAP-Approval` | The task whose evidence the note holds. With it, the checks hold an approval to one commit in a history nobody can rewrite. |

The commit is signed as the committer's other commits are, or with the agent's
key where the team asks for that. A note under `refs/notes/chap` carries the
agent's signed proposal, each reviewer's signed decision, the artefact as
proposed and as approved, and the chain head.

The trust policy, `chap-trust.json` in the governed repository, pins the
reviewers' and agents' keys and the rule. `verify.mjs` checks a range of
commits against it from the repository alone, and a workflow runs the base
branch's verifier and policy on every pull request. Hooks can be switched off
on a developer's machine, so there they are a guardrail, and the pull request
check, required by branch protection, is the boundary. It asks that a pull
request's commits be one line from where they leave the base branch, each
approved on the commit it sits on, with no approval already used in the base
branch's history.

Every git command that reads a change sets the repository's attributes and
configuration aside, so a `.gitattributes` in the change cannot alter what the
reviewer is shown. The contents the desk shows beside a patch are checked
against the repository's blobs.

Claude Code, Cursor or any agent that can run a command proposes with
`propose.mjs`, and a built-in agent and `npm run demo` show the whole path
with nothing else installed. The command carries the review through for the
agent. It starts the gate in the background when none runs on the machine, and
brings the review to the reviewer, in an open desk or else by opening the
browser. It waits within the time an agent's tool call may take. Each decision
comes back as a prompt the agent acts on, with the reviewer's note, their
comments on lines with the code each is about, an edit as a diff, and the
command to run again. A revision shows what changed since the reviewers last
looked, and the agent's context note travels with every proposal.

An agent that commits by itself, in a sandbox for example, has its branch
reviewed before it is pushed (`review_at: push`). `propose-branch.mjs`
proposes the commits as one review, which the desk shows commit by commit. On
approval it seals them, writing each again with the same tree, author and
message and the gate's trailers, and a pre-push hook lets only approved
commits leave the machine. A branch is decided as its commits stand, with no
edit, and the evidence keeps its artefact once, in the agent's signed
submission.

### MCP gate (TypeScript)

One process serves the desk, `POST /chap`, and an MCP server over streamable
HTTP at `/mcp`. Claude Desktop, Cursor or Claude Code connects to it, and
every call the assistant makes that changes state is recorded. A task the
assistant completes with `review_required` opens a review. The assistant
cannot approve its work, and the developer decides in the desk. No API key is
needed.

### Support desk (Python)

Tickets come from a CSV with three sample rows, and the developer points the
agent at their export. The agent drafts a reply to each, the draft waits for a
decision, and the reply as decided is written to `replies/`. A rejected draft
is written nowhere.

### Outbound approval (Python)

Drafts from the agent are held until the named approver decides, and only an
approved message reaches `outbox/`. The template runs under `modes/1.0`, so a
trial task requires review whatever the agent says, and `control/1.0`, so a
paused agent is assigned nothing until someone resumes it.

### Production (TypeScript, Docker Compose)

This is the Handbook's production set, `core/1.0`, `review/1.0`, `modes/1.0`,
`identity-oidc/1.0` and `security-signed/1.0`, with the chain on. The
coordinator runs as one service with SQLite on a volume and refuses unsigned
calls, and the agent runs as a second service with a separate key. The desk
signs in the browser. With an issuer configured, people sign in at the desk,
and the server checks their tokens against the issuer's keys. `doctor` checks
that the store persists, the chain verifies, signatures are required, and the
workspace advertises what the coordinator enforces.

## Review rules and rounds

When the assignee completes a task that requires review, the coordinator opens
the review. It goes to every person in the workspace except the work's
authors, under the rule the workspace was created with. The server takes that
rule from `review.rule` in `chap.config.json`, `any_one_approves` by default,
and a template that needs more than one approval names `all_approve` or
`quorum:<n>` there. Each resubmission after `request_revision` opens a new
round, with the same reviewers and rule and no decisions, so approvals of two
versions never add up to a quorum.

`decide.override` settles a review whatever its rule. The desk therefore
offers no edit under a rule that needs more than one approval, and the code
gate's checks refuse an override there. The code gate applies its rule, from
the trust policy and `chap.config.json`, to the approvals on record, whatever
rule the review ran under, so an agent that opens a one-approval review gains
nothing. It counts an approval only in the round the approval names.

## Analytics

`analytics.py`, shipped with every template, reads the project's store with
`chap-analytics`, whichever coordinator wrote it, and writes three pages under
`analytics/`. One is the package's interactive report. Another holds the
evaluation cases, which are each corrected task with the agent's output and
the reviewer's, and each approved one. The third ranks the correction clusters
and gives the files reviewers edited in code changes, the rejection notes and
the briefs. The server serves them under `/analytics/`, and the desk's
Insights view links them. When a correction recurs, it belongs in the agent's
instructions as a rule, and the next run shows whether the rule held.

## Model providers

A template that drafts text reads `CHAP_MODEL_PROVIDER`, or chooses from the
keys present. `ANTHROPIC_API_KEY` selects the Anthropic Messages API,
`OPENAI_API_KEY` the OpenAI Responses API, and `OLLAMA_URL` a local model.
With none of these set, a scripted agent drafts from the input, and the
project says so on its console. The [playground](../../reference/playground/)
uses the same rule. No vendor SDK is installed, and each provider is one HTTP
call.

## Profiles and `diff-profiles`

`diff-profiles` runs its calls twice on a coordinator in memory, under the
project's profile list and under a second list given on the command line, and
prints each call with its outcome under both. The rows that differ are the
ones a profile changes. Each profile adds this:

| Profile | What it changes |
|---|---|
| `review/1.0` | A person can decide on a draft, and the agent cannot approve its work (`-32011`). |
| `modes/1.0` | A trial task requires review whatever the caller says. The mode ceiling is enforced on every workspace (`-32040`), with this profile or without it. |
| `control/1.0` | A paused task cannot be completed (`-32602`), a paused participant is assigned nothing (`-32063`), and a resumed task returns to the state it held. |
| `whisper/1.0` | An agent can ask a question with a deadline and a default. The default applies when the coordinator's lapse check runs after the deadline. The templates do not run that check, so the deployment has to. |
| `deliberation/1.0` | A vote closes with an outcome under its rule, and one yea under `quorum:2` closes as rejected. |
| `security-signed/1.0` | An unsigned call is refused (`-32070`), except an agent member's under the `"humans"` policy. |
| `audit-scitt/1.0` | The chain is on and `audit.verify_chain` can check it. |

[`docs/profile-explorer.md`](../../docs/profile-explorer.md) collects these
rows. `npm run build:explorer` generates it from a TypeScript template and a
Python template, which must answer every row the same way, and CI fails when
the file would change, so it stays in step with the coordinators.

## What the deployment supplies

Each template's README has a section with this heading, for what the template
leaves to the deployment. The deployment puts TLS in front, with a login there
or an OpenID provider people sign in at. `notify` prints a line or calls a
webhook when a review waits, and the deployment takes that on to the people
the review names ([SPECIFICATION
§15.1](../../SPECIFICATION.md#151-mandatory-protections)). It also runs more
than one coordinator process where it needs them, and keeps the chain head
somewhere the coordinator's operator cannot change
([SECURITY.md](../../SECURITY.md)).

## CI

A workflow generates every template, runs its tests and `diff-profiles`, runs
the analytics script against a store a template wrote, and rebuilds the
explorer. On a push or a pull request each project installs the packages built
from that commit, and once a week it installs the published ones the template
pins. A template that relies on something the coordinators do not do fails
there. The templates ship in the same release as the packages they were tested
against.
