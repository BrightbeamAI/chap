# create-chap-app

`create-chap-app` generates a CHAP project that runs against your agent and
your data, with a review desk, one setting for its profiles and a
`diff-profiles` command that shows what each profile changes.

```bash
npx create-chap-app my-gate
cd my-gate && npm install && npm run demo
```

It asks three questions, for the template, the profiles and the project name.
The prompt says which templates run on Node.js and which on Python, and what
each profile adds. Each question has a default, and flags answer them without
a prompt:

```bash
npx create-chap-app my-desk --template support-desk --profiles core/1.0,review/1.0,modes/1.0 --yes
```

The generator copies the template, fills in the names and prints how to run
the project, in commands that work in PowerShell and cmd as well as in a POSIX
shell. It installs nothing, and the project's README says what to install.

A Node.js project depends on `@brightbeamai/chap-server`, which holds the
server and the desk, and the code gate on `@brightbeamai/chap-code-gate` too,
so `npm update` brings a fix to them. A Python project pins
`chap-coordinator`, which holds both. Each project keeps its configuration,
its sample data, its agent and the small entry points that start them.

`--human` gives the reviewer's participant URI, `human:you@local` by default.
`--human-name` and `--human-email` give the name and email a reviewed commit
names them by, and default to `user.name` and `user.email` in `git config`.
`--agent` gives the agent's URI. For the code gate, `--review-at push` reviews
an agent's branch before it is pushed, and the default, `commit`, reviews each
change before it is committed. `npx create-chap-app --help` lists every flag.

## Upgrading a project

```bash
npx create-chap-app@latest upgrade my-gate --dry-run
npx create-chap-app@latest upgrade my-gate
npx create-chap-app@latest upgrade my-gate --adopt-settings
```

Upgrade brings a project this generator wrote, from 0.3.1 on, up to this
release, and keeps what you changed in it:

- The CHAP packages move forward. In `package.json` the `@brightbeamai/chap-*`
  dependencies, and in `requirements.txt` the `chap-` lines, take the ranges
  the template pins now, and the packages it has gained are added.
- A file the template ships, or a `package.json` script, is replaced only
  where its hash shows it is still as a release wrote it, and a file the
  template has gained is added. One it has stopped shipping is removed on the
  same condition. A project from 0.3.1 to 0.3.4 carried copies of the server,
  the desk and the gate's library, which `@brightbeamai/chap-server` and
  `@brightbeamai/chap-code-gate` hold now, and a Python one carried
  `chap_server.py`, `chap_client.py` and `desk/`, which `chap-coordinator`
  holds. `hooks/` and `gate-hook.mjs` stay whatever they hold, since a
  repository hooked up before 0.3.5 runs them by path.
- Upgrade names every file it keeps because it differs, and `--diff` shows
  how, with `git diff`. A `.gitignore` it keeps gains `keys/` where it lacks
  it, since an agent's private key is kept there.
- `chap.config.json` keeps its settings. Upgrade brings its `template` stamp
  up to date, adds the entries the template's code needs and the file lacks,
  such as the `operator` the outbound-approval template's `pause.py` and
  `resume.py` act as, and names each setting the template now writes
  differently.
- A Python project gains `requirements-dev.txt`, which installs the project
  and pytest for its tests, and upgrade's next step says so.

The project runs as before with the settings it has. The template's tests
check the template's settings, so a test that reads one the project sets
differently fails. `--adopt-settings` writes the template's values, except for
the settings that say where and for whom the project runs, such as the port,
the store and the identity provider.

Where `--adopt-settings` changes `require_signatures`, `signature_policy` or
`chain`, it moves the store aside to `<store>.before-<version>`. The server
then starts a new store, and the old one stays beside it. A workspace keeps
the settings it was created with, and one made with signatures off holds its
members with no keys, so changing those settings by hand on its store leaves
people unable to sign.

Upgrade recognises a project from before the stamp by the released copies it
holds, and `--template` names its template where none are left. `--dry-run`
says what would change and changes nothing.

## Adding CHAP to a project you have

```bash
cd my-app
npx create-chap-app@latest add                       # the code gate
npx create-chap-app@latest add --template mcp-gate   # the desk and /mcp
npm install
```

Add puts a template into a Node.js project that exists. Its files go in a
separate directory, `chap/` unless `--into` names another, so nothing the
project has is overwritten. They are the configuration, the server's entry
point, the agent's instructions and, for the code gate, its commands. The
template's dependencies join `package.json`, its scripts join under names the
project does not use (`npm run chap` starts the server), and `.gitignore`
keeps the store and the keys out of git.

The code gate's hooks run the gate's check and then the hooks the repository
ran before, husky's or another `core.hooksPath`.
`npx chap-code-gate install-hooks --gate chap --remove` puts those back. husky
points `core.hooksPath` at its directory each time `npm install` runs its
`prepare` script. So where `prepare` runs husky, add puts the hooks' install
after it, and every `npm install` keeps both. `--dry-run` says what would
change and changes nothing.

A Python template with an `add` section in its `template.json` goes into a
Python project the same way, with its `chap-` lines joining
`requirements.txt`. No Python template in this release has one.

## The templates

| Template | Runs on | What it does |
|---|---|---|
| `code-gate` | Node.js | A coding agent proposes each change it makes in a git repository as a patch, a person reviews it as a diff and signs the decision, and only an approved change is committed. The branch of an agent that commits by itself is reviewed commit by commit before it is pushed. Each governed commit names its reviewers by name and email and the model that wrote it, with the evidence beside it. There is a verifier for CI, and insights on what reviewers correct. It works with Claude Code, Cursor, the built-in agent or any agent that can run a command, and `npm run demo` runs it all. |
| `mcp-gate` | Node.js | Claude Desktop, Cursor or Claude Code connects to an MCP server over HTTP. Every call that changes state is recorded, and work that requires review waits for you in the desk. It needs no API key. |
| `support-desk` | Python | The agent drafts a reply to each ticket in a CSV, the draft waits for your decision, and the reply as you decided it is written to `replies/`. |
| `outbound-approval` | Python | Drafts are held until the named approver decides, and only an approved message reaches `outbox/`. Trial mode requires review whatever the agent says, and a paused agent is assigned nothing. |
| `production` | Node.js | The Handbook's production set, with signed calls, people signing in at an OpenID provider, the chain on and SQLite on a volume. It has a coordinator service, an agent service with a separate key, the desk signing with a passkey where the browser has one, and a `doctor` that checks the setup. |

`npx create-chap-app --list` prints the list.

## What every project has

| Part | What it is |
|---|---|
| `README.md` | How to run the project, how to attach your agent and data, what each chosen profile changes in its log, and what the deployment supplies. |
| `chap.config.json` | The workspace, the participants, the profiles and the store path. A workspace keeps the profiles it was created with, so a change to the list applies to a new store. The `template` entry names the template and the `create-chap-app` release that wrote the project. |
| A desk | One process owns the SQLite store, serves the review desk and answers CHAP calls at `POST /chap`. The agent is a separate process. The desk has a review view shaped by the artefact (a diff for code, a letter for a message), the log as activity, and insights on what reviewers accept, edit and send back. |
| `analytics.py` | Writes the `chap-analytics` report, the evaluation cases and a refinement page from the project's store, and the desk links them. |
| An agent | Yours, through an MCP client, a framework bridge or `POST /chap`. Where a template drafts text, it uses the model named in the environment (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or `OLLAMA_URL`) and a scripted agent when none is named. |
| Tests | They run with no model and no network. |
| `diff-profiles` | Runs one set of calls under two profile sets, side by side, with the code of each refusal. `docs/profile-explorer.md` in the CHAP repository collects these rows, from one Node.js and one Python template. |

You make every decision in the project, at the desk. The tests and
`diff-profiles` script theirs, because nobody is at the desk when they run.

[DESIGN.md](./DESIGN.md) is the design and the rules the templates keep to.
