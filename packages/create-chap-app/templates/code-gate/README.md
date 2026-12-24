# __PROJECT_NAME__

This project is a gate between a coding agent and your git history, and a
person decides what goes through it. The agent works in a git repository as it
does today, and proposes each change it wants to commit as a patch. You read
the patch as a diff in the review desk, a page in your browser, then decide
and sign your decision. The gate's git hooks then let that change be committed
and refuse anything else.

Each commit made this way names its reviewers and the model that wrote it, and
the evidence travels beside it as a git note. A verifier checks any range of
commits against a trust policy the team keeps in the repository. A workflow on
the base branch runs it on every pull request, so a pull request cannot change
the check it has to pass.

An agent that commits as it goes proposes its whole branch, and a pre-push
hook lets only approved commits leave the machine. The gate works with Claude
Code, Cursor and any other agent that can run a command or POST JSON.

## See it work

```
npm install
npm run demo
```

The demo makes the agent's key, starts the gate on port 8791 with its store
under `data/`, makes a small repository under `demo-repo/` with the gate's
hooks in it, and runs the built-in agent on the three tasks in `tasks.csv`.

Open the desk at the address the demo prints, <http://localhost:8791/> with
the enrolment code after `#enrol=`. The desk joins you as `__HUMAN_URI__` with
a [signing key made in your browser](#the-reviewers-key), and the agent's
first change arrives as a diff. Your first join needs the code, and the desk
asks for it where the address lacks it. When one of the agent's commands
started the gate, the code is in `data/enrolment-code`, and the agent's output
does not show it.

A coding agent that runs as your user can still read `data/` or change
`chap.config.json`. Against such an agent, rely on the
[trust policy](#the-trust-policy), which pins your key, or run the agent as
another user.

Decide each change as it arrives:

- Press **Approve as written**, and the agent commits the change on
  `agent/demo`, with its [trailers](#what-a-governed-commit-carries) and the
  evidence note.
- Press **Request changes** with a note, and the agent drafts again and
  submits the revision to the same task.
- Press **Edit** on a file, look at the patch your edit makes, and approve
  that version with a rationale. The agent commits your version, recorded as
  approved with an edit.
- Press **Reject**, and the agent takes the change back out.

Then look at what was recorded, with the demo still running:

```
cd demo-repo
git log --show-notes=chap agent/demo
node ../verify.mjs main..agent/demo
cd .. && npm run report
```

A demo stopped at any point carries on where it was. `npm run demo -- --fresh`
removes `data/`, `demo-repo/` and `analytics/` and starts again. `npm test`
runs the whole path in-process with no model and no network, and tries the
ways an unapproved change could land.

## Put a repository under the gate

```
npm run keys                                     the agent's key, once
npm start                                        the gate
node install-hooks.mjs --repo /path/to/repo      the hooks
```

`install-hooks.mjs` writes hooks for the repository in `.git/chap/hooks` and
points `core.hooksPath` there, so every `git commit` and `git push` runs them:

- `pre-commit` refuses the commit unless the staged change is exactly a change
  that was approved against the commit's parent and has not been committed
  before. It then checks the approval as [the verifier](#verify) will.
- `commit-msg` writes the [trailers](#what-a-governed-commit-carries) for that
  approval.
- `post-commit` writes the evidence note under `refs/notes/chap`, when the
  commit made is the one approved.
- `pre-push` refuses a push that would send a commit without an approval that
  holds, each checked as the verifier checks it.

`CHAP_GATE=off git commit` commits without an approval and says so. The commit
carries no trailers, and the verifier fails it. `CHAP_GATE=off git push`
pushes without the check, as the first push of a repository's existing history
needs to.

A repository keeps the hooks it has. Each gate hook runs the gate's check and
then the hook of that name the repository ran before, from husky's `.husky/_`,
another `core.hooksPath` or `.git/hooks`. A push's refs go to both, and every
other hook runs as it did. `--remove` takes the gate's hooks out and puts back
the `core.hooksPath` that was there.

On `npm install`, husky's `prepare` script sets `core.hooksPath` again, so run
`install-hooks` after it. In a project that has the gate as a dependency,
which `npx create-chap-app add` sets up, the script is
`"prepare": "husky && chap-code-gate install-hooks --gate <this project> --if-repo"`.

A hook that cannot find the gate's package, or `node`, refuses the commit and
says why. A repository hooked up before 0.3.5 points at this project's
`hooks/`, which still works, and running `install-hooks` again gives it hooks
in `.git/chap/hooks`.

Where the repository sets no `gpg.ssh.allowedSignersFile`, `install-hooks.mjs`
points it at `keys/allowed_signers`, so `git log --show-signature` names the
agent on commits [signed with its key](#how-commits-are-signed).

### Claude Code, Cursor and other assistants

For Claude Code, copy `AGENT_INSTRUCTIONS.md` into the repository as
`CLAUDE.md`, or into the project's instructions. It tells the assistant never
to commit itself, and how to ask for [your review](#the-review-loop). So that
each commit names [the model](#the-model-that-wrote-it) the session runs, run:

```
node install-hooks.mjs --repo <path> --claude
```

For the `chap.*` tools, which let the assistant read its tasks and the log,
run:

```
claude mcp add --transport http chap http://127.0.0.1:8791/mcp
```

`/mcp` acts as the agent `chap.config.json` names, with the tools the agent's
work needs. Its calls are unsigned, so it works under
`"require_signatures": "humans"`, the setting here, and is refused under
`true`. The gate makes the agent's key at start where `npm run keys` has not,
and joins the agent with it the first time `/mcp` is used. A change goes
through `propose.mjs` either way, because its proposal is signed and the hooks
refuse an unsigned one.

Cursor and other assistants take the same file in the project rules. With one
that cannot run a command, run `propose.mjs` and commit yourself.

### An agent you write

`propose.mjs` runs `chap-code-gate propose`, a thin command over
`@brightbeamai/chap-code-gate/gate`. There `describeChange` takes the patch of
the working tree, `propose` opens the task and submits it, and
`waitForDecision` polls the read API.

An agent in another language makes the same calls. It sends `POST /chap` a
`task.create` with `kind: "code_change"` and `review_required: true`, then a
`task.complete` with the artefact,
`{ summary, repo, branch, base, files, patch, drafted_by }`, and reads
`GET /api/tasks/<id>` until the task leaves `review_requested`. Under
`security-signed/1.0` it signs each call with the agent's key, as
`@brightbeamai/chap-server/client` shows. The hooks accept only a patch the
desk reads as the change git makes, so write it with
`git diff --binary --full-index --no-renames`, as
`@brightbeamai/chap-code-gate/git` does.

### Settings the commands read

The hooks and the commands read `chap.config.json` beside them, or the file
`CHAP_CONFIG` names. The gate's address there is `url` for a gate elsewhere,
or else `http://127.0.0.1:8791/chap` from `host` and `port`, which `CHAP_HOST`
and `PORT` replace as they do for the server. `CHAP_URL` counts only where it
names that same gate on this machine, under `localhost` for example. Any other
address is set aside, with a line that says so, so a hook cannot be sent to a
server that approves whatever it is asked. Whether signatures are required
comes from the configuration too (`require_signatures`, or
`security-signed/1.0` among the profiles), whatever a running gate reports.

`CHAP_AGENT_URI` replaces the agent's URI, and `CHAP_AGENT_KEY` the path of
its key, by default under `keys/`. A commit made by `propose.mjs` or the
built-in agent passes `CHAP_CONFIG` to its hooks, so they ask the gate the
command asked.

## The review loop

With the hooks in and `AGENT_INSTRUCTIONS.md` in the repository's `CLAUDE.md`,
the loop runs with no terminal of yours:

1. Claude writes a short context note for you and runs one command,
   `propose.mjs` with `--wait --commit`, or `propose-branch.mjs` with `--wait`
   under `review_at: push`. The command starts the gate in the background when
   it is not running on this machine, and brings the review to you, in a desk
   already open or else in the browser.
2. With `--timeout 9` the command hands back exit code 4 within the ten
   minutes a command may run, and Claude runs it again while the review stays
   open in the desk.
3. You read the context note, which says what was asked, what changed and how
   it was tested, and then the change. `+` on a line comments on it, and "Show
   N unchanged lines" opens the code around a change.
4. You decide, and the command acts on your decision:
   - Approve, and the change is committed, or the branch is sealed and, with
     `--push`, pushed.
   - Request changes, and the command hands Claude your review as a prompt,
     with your note, your comments and the code each is about, and the command
     to run again. Claude fixes the change and runs the command, and the same
     review shows the revision with what changed since you looked.
   - Edit, and your version is committed. Claude gets a prompt that shows what
     you changed and why, to make the same correction elsewhere.
   - Reject, and Claude gets your reasons and stops.

The desk shows each decision's prompt too, with a button that copies it, for
an agent that is not waiting on a command. `npm run stop` stops a gate started
in the background, whose log is `data/gate.log`. `--no-open` (or
`CHAP_NO_BROWSER=1`) leaves the browser alone, and `CHAP_AUTOSTART=0` keeps a
command from starting the gate.

## Agents that commit as they go

An agent running in a sandbox or a loop, or an assistant told to commit after
each step, brings its work as a branch, which the gate reviews before it is
pushed. Set `"review_at": "push"` in `chap.config.json`
(`create-chap-app --review-at push` writes it) and install the hooks.
`pre-commit` then lets an unapproved commit through and says so, and
`pre-push` refuses every commit that would leave without an approval. When the
branch is ready, propose the commits it adds as one review:

```
node propose-branch.mjs origin/main..agent/work --by "Claude Code" --wait --push origin
```

`--to <branch>` pushes it under another name, and `--help` lists the options.

The desk lists the commits in order, each with its message, author, files and
diff. `n` and `p` move between them, and the desk marks the ones you have
opened. Your approval covers every commit as it stands, so the desk asks first
when you approve with commits unread. A branch has no edit, so request
changes, and the agent amends its commits.

Once approved, the branch is sealed. Each commit is written again with the
same tree, author and message, followed by the gate's trailers. It is
[signed as your commits are](#how-commits-are-signed) and has the evidence
beside it as a note. The branch then points at the sealed commits, and
`--push` pushes them through the pre-push hook, then the notes. Without
`--push`, push the branch yourself, then run `node push-notes.mjs`.

The same command, run again, carries on. It waits while the review is open,
seals the commits once they are approved, sends amended commits to a review
sent back for a revision, and pushes a branch that is sealed already. Commits
at the start of the range that are approved already stay as they are, and a
new review covers the rest. A branch has one open review at a time. Commits
made while it waits join it if the reviewers ask for changes, and go to a new
review if they approve.

A branch is one line of commits from where it leaves its base, so the command
refuses a merge in it and says what to do. It also drops every line in a
commit message that only the gate writes (`Drafted-by`, `Reviewed-by`,
`Signed-off-by` and `CHAP-*`), so a commit cannot name a reviewer the approval
does not. An approved branch is pushed whole, and the pre-push hook and the
pull request check refuse part of one. The hook asks the remote which commits
it already has, so a local remote-tracking ref cannot hide a commit from it.

Commits people make themselves pass the hook when `chap.config.json` sets
`"allow_people": true` and they are signed with a key that `chap-trust.json`,
as the remote holds it, lists under `people`. Any other commit goes through
review.

## The trust policy

Whose approvals count, and which agents may commit, is written in
`chap-trust.json`, a file the team keeps at the root of the governed
repository. Write it from the running gate:

```
npm run trust -- --out /path/to/repo/chap-trust.json
```

The file holds the review rule, the name, email and public keys of each
reviewer `chap.config.json` names, and the keys of each agent that has joined:

```
{
  "chap_trust": 1,
  "workspace": "__WORKSPACE__",
  "rule": "any_one_approves",
  "reviewers": {
    "__HUMAN_URI__": { "name": "__HUMAN_NAME__", "email": "__HUMAN_EMAIL__", "keys": [{ "kty": "OKP", "crv": "Ed25519", "x": "...", "kid": "..." }] }
  },
  "agents": { "__AGENT_URI__": [{ "kty": "OKP", "crv": "Ed25519", "x": "...", "kid": "..." }] },
  "people": []
}
```

A reviewer who signs with a passkey is pinned by its P-256 key, `"kty": "EC"`,
with the `webauthn` member the desk registered, which names the relying party
and the origin the desk signs on. An agent signs with an Ed25519 key.
`npm run trust` prints each key's fingerprint. Confirm each one with whoever
holds the key, then commit the file through a change people review.

An approval counts only under the keys and the rule given here, whatever keys
a note carries and whatever rule the review itself ran under. The pre-commit
hook takes the policy at the commit's parent. In a repository with none, it
takes the reviewers `chap.config.json` names and the keys the workspace
records.

Whoever joins the workspace first under a URI holds it, unless the deployment
ties joins to a login. Pinned keys close that gap. At start the gate reads
`chap-trust.json` in this project, or the file `trust` in `chap.config.json`
names (a path from this project), and joins every reviewer and agent pinned
there before anyone else can join under those URIs. It says so when its store
holds one of them under a key the policy does not pin. The desk joins you only
while the workspace does not hold its key for you. A join under a URI another
key holds is refused (`-32011`), and the desk then signs nothing and says so.

### The reviewer's key

With `"desk_signing": "auto"`, the setting here, the desk signs your approvals
with a passkey where the browser has an authenticator built in that verifies
you, such as Touch ID or Windows Hello. The authenticator holds the private
key and asks for your fingerprint, face or PIN for each signature, so a coding
agent with a shell on your machine, running as you, cannot approve in your
name. It can only put a prompt in front of you, and a prompt you did not
expect is one to refuse. The desk makes the passkey when you ask it to, at
`http://localhost:8791/`, since no passkey can be made for an IP address.

Where the browser has no such authenticator, the desk makes a key in the
browser that cannot be exported and keeps it in IndexedDB for the desk's
address. A program running as you can have the browser sign with that key, or
copy it from the browser's files, as a notice in the desk says. Run the agent
as another user, in a container or in a sandbox, and keep the
[pull request check](#where-the-gate-holds) as the boundary.

`"webauthn"` asks for a passkey always, a security key or a phone included,
and `"browser-key"` keeps the key in the browser. Either key is named by its
RFC 7638 thumbprint, and the signing badge opens a panel with its kind and
whole fingerprint, to check against what `npm run trust` prints. A desk from
before 0.3.5 kept its key in `localStorage`, at `127.0.0.1`. Open the desk
there, and it moves the key into IndexedDB under the id it was registered with
and goes on signing with it.

### Changing a reviewer's key

A new key counts once the trust policy pins it, and the policy changes through
a reviewed commit like any other. To move from the key kept in the browser to
a passkey:

1. Move your name to the passkey in the desk, which offers the move under
   `"desk_signing": "webauthn"`, and under `"auto"` once a passkey can be
   made. The old key signs the move, and the desk then gives it up.
2. Pin the passkey's key, which `npm run trust` now writes, beside the old one
   in `chap-trust.json`. Have another reviewer approve this change, since the
   passkey cannot approve the commit that first pins it. A sole reviewer has
   to commit it with `CHAP_GATE=off`, and the pull request check fails that
   commit.
3. Take the old key out of the policy, through a change the passkey approves.

A cleared browser loses its key, and the workspace holds that key for your
name all the same. Unless people sign in through OIDC, you then need a new
participant URI.

## Where the gate holds

The hooks run on the developer's machine, and whoever controls that machine
can switch them off, with `CHAP_GATE=off`, `git commit --no-verify`, another
`core.hooksPath` or an edit to the gate project itself. A coding agent with a
shell there can do any of these. The hooks guard against mistakes, such as a
commit made before its review, and record the evidence while the decision is
fresh.

The boundary is the check on every pull request, which
[step 6 of the rollout](#rolling-it-out-to-a-team) sets up. A commit made
around the hooks fails there. Beyond each commit's approval, the check asks
two things of a pull request:

- Its commits are one line from the point where they leave the base branch,
  with no merge among them. Each was approved on the commit it sits on, so a
  pull request behind its base passes as it is, and a rebased one, whose
  commits sit on new parents, is proposed again.
- No approval in it was used anywhere in the base branch's history, so a
  change that landed and was reverted cannot return with its old approval.

Merge pull requests with a merge commit, which keeps the commits, signatures
and notes the check verified. A squash or rebase merge writes new commits that
carry none of them. Branch protection's "require branches to be up to date"
asks for a rebase before each merge, and so for a fresh review of every change
behind its base. Turn it on if you want each change reviewed against the code
it lands on.

## Rolling it out to a team

1. Run one gate for the team, as a service. That is `npm start` behind TLS and
   the team's login, or the production template's Compose file with this
   project's files. Name the host the proxy passes in `allowed_hosts` or
   `CHAP_ALLOWED_HOSTS`. To tie each reviewer's key to a person, set
   `OIDC_ISSUER` and `OIDC_CLIENT_ID`, as the production template describes,
   and `"require_signatures": true`. With an issuer set, the gate does not
   start without the other two.
2. Commit this project as `tools/chap-gate` in the governed repository, with
   its `package-lock.json`. Its `.gitignore` keeps `keys/`, `data/` and
   `node_modules/` out. The check installs the verifier from that lock file
   with `npm ci --ignore-scripts`, so it runs the version the base branch pins
   and no package's install script. Beyond that it uses git, OpenSSH and Node.
3. Give each developer's agent a URI. The gate project's `chap.config.json`
   names the team's gate as `url`, its `POST /chap` address. Each developer
   sets `CHAP_AGENT_URI`, to `agent:claude-code@alice` say, runs
   `npm run keys` once to make that agent's key, and runs `install-hooks.mjs`
   in their clone. The gate refuses a join under a URI that neither its
   `chap.config.json` nor its trust policy names, so add each agent's public
   key, which `npm run keys` prints, to `agents` in the policy of step 5, and
   start the gate again.
4. Set a review rule before the gate first starts.
   `"review": { "rule": "quorum:2" }` in `chap.config.json` makes every change
   wait for two reviewers, and `all_approve` needs every reviewer the policy
   names. The gate creates its workspace under this rule, and an agent cannot
   ask for fewer approvals. A store created under a rule that needs fewer
   keeps that rule, and the gate refuses proposals until it starts on a new
   store. Where a rule needs more than one approval, the desk offers no edit,
   since an edit settles a review with one person's decision. Request changes,
   and the agent revises.
5. Commit the trust policy. Run `npm run trust` once the reviewers and agents
   have joined, then commit `chap-trust.json` at the root. Set
   `"trust": "../../chap-trust.json"` in the gate project's
   `chap.config.json`, so a gate started on a fresh store joins them with
   their pinned keys first. Add the policy, the gate project and
   `.github/workflows/` to CODEOWNERS.
6. Check every pull request. Copy `.github/workflows/chap-verify.yml` into the
   repository and make the job a required check in the branch protection. It
   runs on `pull_request_target` and reads the pull request's commits as data.
   Push the notes with the commits. `node tools/chap-gate/push-notes.mjs`
   fetches the notes already on the server, merges them with yours and pushes.
   Push agent branches to the repository itself, since a fork cannot push
   notes there.

## What a governed commit carries

The message ends with four trailers:

```
Drafted-by: Claude Opus 5.5
Reviewed-by: __HUMAN_NAME__ <__HUMAN_EMAIL__>
Signed-off-by: __HUMAN_NAME__ <__HUMAN_EMAIL__>
CHAP-Approval: tsk_01HV...
```

- `Drafted-by` names
  [the model that wrote the change](#the-model-that-wrote-it), or the agent's
  URI when no model is named.
- `Reviewed-by` names each approving reviewer, one line each, by the name and
  email the trust policy gives, or `chap.config.json` where there is no
  policy.
- `Signed-off-by` names the committer, as git records them on the commit.
- `CHAP-Approval` names the task whose evidence the note holds, with the
  commit's place (`3/9`) when it is one of an approved branch.

Everything else is in the note under `refs/notes/chap`, which
`git log --show-notes=chap` prints. The note holds the agent's signed
submission of the change, every decision of the final review round with its
signature, the artefact as proposed and as approved, the workspace, the rule
and who the round was addressed to, the keys the workspace recorded, the
gate's address and the chain head. A branch's commits share one note, which
holds the branch once, in the agent's signed submission.

### The model that wrote it

The gate reads the model from the agent's harness, so nobody types it:

- Claude Code ends each commit it makes with
  `Co-Authored-By: <model> <noreply@anthropic.com>`, naming the model of that
  moment. The gate takes the line out of the message and names the model in
  `Drafted-by`. A branch written partly by one model and partly by another
  then says which wrote which, and a governed commit never carries that
  address.
- Another agent may end a commit with `Drafted-by: <model>`, which the gate
  reads the same way.
- `install-hooks.mjs --claude` adds a SessionStart hook to the repository's
  `.claude/settings.local.json` (kept out of git). As each Claude Code session
  starts, `claude-session.mjs` hands its model to the commands it runs as
  `CHAP_MODEL`. `propose.mjs` reads it, and so does `propose-branch.mjs` for
  commits that carry no line. A model chosen with `/model` partway through a
  session is named only by the line on the commits it makes.
- `--model` names the model where none of these says, and the command says
  when no model is named.

The desk shows where the name came from. Each of these is a record of what the
harness or the agent said, since the agent writes its commit messages and runs
its commands. The reviewer's signature covers the name as it was proposed.

### How commits are signed

`sign_commits` in `chap.config.json` says how the gate's commits are signed.
The approval's signatures are in the note whatever it says.

- `"committer"`, the default, signs them as your other commits are signed,
  with your key when git is set to sign (`commit.gpgsign`). GitHub shows them
  as verified once that key is on your account as a signing key. When git is
  not set to sign, they are unsigned.
- `"agent"` signs with the agent's key, which a code host verifies only for an
  account that holds that key and commits under that account's email.
- `false` signs nothing.

## Verify

```
node verify.mjs main..HEAD --trust chap-trust.json
```

The command checks every commit in the range with nothing but the repository
and the policy:

- The approvals come from reviewers the policy names, with none from an agent.
  They verify against the pinned keys, sign the digest of what the agent
  proposed, and meet the policy's rule. An edit counts only where one approval
  is enough.
- Each approval names the workspace the policy covers and the review round it
  was made in, by the digest of the submission that opened the round, so
  approvals from before and after a revision do not add up to a quorum.
- An agent the policy names signed the submission, and an override's
  operations lead from the proposed artefact to the approved one.
- The commit's parent is the commit the change was approved against. The desk
  reads the approved patch as the change git makes, and the patch gives the
  commit's tree.
- No other commit in the range uses the same approval.
- The trailers say what the evidence says, reviewers' names and emails and the
  model included, and the sign-off names the committer.
- A sealed commit has the tree, author and message of the commit the reviewers
  saw, and the patch the desk showed for it. It sits in its place in the
  branch, on the sealed commit before it, and each place is used once.

The other options are:

- `--trust-ref <ref>` reads the policy as the repository holds it at a
  revision. With no policy given, the verifier asks the gate in
  `chap.config.json`, or the one `--coordinator <url>` names, and takes the
  reviewers the configuration names and the keys the workspace records.
- `--base <commit>` checks the range as a pull request into that commit, as
  [the workflow](#where-the-gate-holds) does.
- `--require-signed-commit` fails a commit that is not signed with a key the
  policy lists, the agent's or a person's.
- `--allow-people` passes a commit with no approval when it is signed by a
  person's SSH key that the policy lists under `people` (an `allowed_signers`
  file given to `npm run trust -- --people`). The agent's key never passes
  that way.
- `--allow-clean-merges` passes a merge commit whose tree is the clean merge
  of its parents (git 2.38 or later), and without it every merge commit fails.
  A host writes clean merges on the base branch, so audit its history with
  `node verify.mjs <from>..main --trust chap-trust.json --allow-clean-merges`.

## The desk

The queue lists what waits for you, what is in progress and what was decided.
A code change opens as a diff, file by file, with its mode changes, and with
the task, the agent, the model, the branch and the base commit beside it. A
file can be edited whole, and the code around its change opened, only when the
contents that came with it agree with its patch.

The desk marks a change it cannot show as git would apply it, and offers only
to reject it or request changes. Such a change has text before the first file,
names that differ between its header lines, a binary section for a text file,
or a file listed twice.

A character a reader cannot see, or one that changes how the text around it
reads, is shown as a marker naming its code point, in file names, changed and
unchanged lines, commit messages and the context note. Bidirectional controls,
zero-width characters, the Hangul fillers, the soft hyphen, variation
selectors, tag characters, a carriage return inside a line and any space other
than the ASCII one are all shown this way. A character outside ASCII in a file
name, a branch name or a changed line is outlined, unless it is a Latin-1
letter or common punctuation such as curly quotes and dashes, because a
Cyrillic а passes for a Latin a. A warning above the diff names the files that
hold either kind in their names or changed lines.

Every decision carries the digest of the artefact you saw and of the
submission that opened the round. A decision on a draft that changed under you
is refused. Where a rule needs more than one approval, the queue shows the
approvals so far, and a change you have approved leaves your queue until the
next round.

Activity reads the log with what each call did. `j` and `k` move through the
queue, `a` approves once you confirm, `r` takes you to the note to request
changes, `x` rejects with the note you wrote, `e` edits, and `?` lists the
keys. The text grows with the window, from a phone to a large monitor. The two
A buttons at the top resize it, and the desk keeps your choice.

## Insights and analytics

The Insights view counts how many of the gate's changes were accepted as
written, approved with an edit, sent back and rejected. It shows the time to a
first decision, how often each model's work was accepted as written, which
files reviewers edit or send back, and the latest override rationales and
rejection notes, each linked to its change. `npm run report` prints the same
figures as Markdown, with every rationale and note.

`npm run analytics` goes further with `chap-analytics`, which reads a CHAP log
into documented tables. From the gate's store it writes three things under
`analytics/`, which the desk links from Insights:

- an interactive report, with filters, charts and briefs
- cases for an evaluation harness, which are each corrected change with the
  agent's patch and the reviewer's, and each approved change
- a refinement page, with the correction clusters ranked, the files reviewers
  edited with their rationales, and the latest rejection notes

The command needs Python 3.10 or later and
`pip install "chap-analytics>=0.2.6"`. `--watch 300` keeps the pages current,
and `npm run demo` does that by itself where the package is installed.

When a correction recurs, write it as a rule in `AGENT_INSTRUCTIONS.md`, or in
the prompt in `agent.mjs`, and watch the cluster shrink on the next run.

## The built-in agent

`agent.mjs` takes each row of `tasks.csv` (`title`, `brief`, and a `files`
hint, semicolon separated) as one task, on one branch, one at a time. It asks
the model for the files to change, writes them into the working tree, proposes
the patch, waits, and commits an approved change through the hooks.

It writes only real files inside the repository, and nothing under `.git` in
any letter case or under a name a file system takes for it (`.git.`, `GIT~1`),
nothing inside the gate project when the repository holds it, and nothing
through a symbolic link.

The model comes from `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or `OLLAMA_URL`,
and `CHAP_MODEL_PROVIDER` chooses when more than one is set. With none, a
scripted drafter handles the three sample tasks and leaves a note in
`NOTES.md` for any other. A restarted agent finds its tasks by their
idempotency keys, carries on with a change that was still waiting or a draft
it had not submitted, and commits what was approved and not yet committed.

## What each profile changes here

- `core/1.0` gives the workspace, its members, the tasks and the log.
- `review/1.0` has a change wait for a decision. The coordinator refuses the
  agent's approval of a review addressed to people (`-32011`), and records an
  edit at the desk as an override with its patch and rationale.
- `modes/1.0` runs the workspace in trial mode with a trial ceiling, so every
  task requires review whatever the agent passes, and a task asking for
  `production` is refused (`-32040`).
- `control/1.0` assigns a paused agent nothing (`-32063`) until it is resumed.
- `security-signed/1.0` has a person's calls signed with their key or refused
  (`-32070`). Under `"require_signatures": "humans"`, the setting here, an
  agent member may call unsigned, and under `true` every call after the join
  is signed. A coordinator from before 0.3.5 treats `"humans"` as `true`.
- `audit-scitt/1.0` turns on the hash chain over the log. `audit.verify_chain`
  checks it, and the note beside each commit carries its head.

`npm run diff-profiles -- --against core/1.0` runs the same workload under the
configured profiles and under `core/1.0` alone and prints each call with its
outcome under both.

## Limits

- Each approval covers one commit on the commit it was approved against. When
  the branch moves on first, or the commit is amended or rebased, propose the
  change again. A merge commit carries no approval.
- A binary file is shown as binary, without its content. A submodule change,
  or a text file that is not UTF-8, cannot be proposed.
- A branch review takes up to 100 commits, and the branch's patches must fit
  in one envelope (`max_envelope_bytes`, 16 MiB here). Review a longer branch
  in parts.

## Upgrading

`npx create-chap-app@latest upgrade` in this directory brings the project up
to the latest release. The CHAP packages move forward, and a file or a script
the template ships is replaced only where it is still as a release wrote it.
Every file kept because it differs is named, `--diff` shows how, and
`--dry-run` changes nothing.

## What the deployment supplies

- TLS and the team's login in front of the gate, for agents as well as people.
  Unless people sign in through OIDC, the read API under `/api/` serves every
  task, its patch and its file contents to whoever reaches it. A `human:` URI
  in the desk is a label, and the reviewer's key is what ties a decision to
  its holder.
- Delivery beyond a webhook. `notify` in `chap.config.json` prints a line and
  POSTs a signed notice when a change waits for review, and the receiver turns
  it into a message a reviewer reads, in chat or by email (chap-server's
  README shows the notice).
- A key per reviewer and per agent, kept outside the gate's `keys/` directory.
  Use a passkey for each reviewer, and a secrets store, an HSM or the team's
  identity provider for the agents.
- A chain head kept where the gate's operator cannot change it, as a SCITT
  receipt or a head published elsewhere (SECURITY.md), since whoever can write
  to the store can rewrite the log.

`tests/` and `diff-profiles.mjs` script the decisions, because nobody is at
the desk when they run. The project itself never does.
