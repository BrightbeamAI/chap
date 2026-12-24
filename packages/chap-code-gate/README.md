# @brightbeamai/chap-code-gate

The CHAP code gate puts every change a coding agent makes in a git repository
in front of a person before it is committed. The agent proposes the change as
a patch, the person reads it as a diff in the desk and signs a decision, and
git hooks refuse any commit that was not approved. When an agent commits by
itself, people review its branch commit by commit, and the gate seals it
before it is pushed.

Each governed commit names its reviewers and the model that wrote it, and
carries the evidence as a git note. In CI, a verifier checks any range of
commits against a trust policy.

`npx create-chap-app my-gate` makes a gate project that depends on this
package, and the project's README walks through the whole gate. This page is
the package's reference.

## The gate project

The commands run against a gate project, which is the directory that holds its
`chap.config.json`, its `keys/` and its `data/`. The server is
`@brightbeamai/chap-server`, started from the project with `npm start`.

The gate's address comes from the configuration, as `url` for a gate
elsewhere, or as `host` and `port`, which `CHAP_HOST` and `PORT` replace.
`CHAP_URL` counts only where it names that same gate on this machine. The
hooks also read there whether signatures are required, and never take that
from what a running gate reports.

`serveGate` and `startGate` start chap-server and act on the trust policy
first. They join the reviewers and agents that the project's `chap-trust.json`
pins, or the file `trust` in the configuration names, with their pinned keys,
so nobody else can join first under their URIs.

## The commands

```
chap-code-gate propose "<summary>" [--wait --commit]   propose the working tree's change for review
chap-code-gate propose-branch <base>..<head> [--wait]  propose a branch for review before it is pushed
chap-code-gate verify [<range>] [--trust <file>]       check that commits were approved through the gate
chap-code-gate trust [--out <file>]                    write the trust policy, chap-trust.json
chap-code-gate install-hooks --repo <path> [--if-repo] put a repository under the gate's git hooks
chap-code-gate hook <name>                             run one of the git hooks, as git does
chap-code-gate push-notes [--remote origin]            send the evidence notes with the commits
chap-code-gate report [--json]                         what the gate recorded, as Markdown
chap-code-gate stop                                    stop a gate a command started in the background
```

`install-hooks` writes hooks for the repository in `.git/chap/hooks` and
points `core.hooksPath` there. Each runs the gate's check, then the hook of
the same name the repository ran before, from husky, another `core.hooksPath`
or `.git/hooks`. `--remove` puts the earlier `core.hooksPath` back. A hook
that cannot find this package refuses the commit.

husky points `core.hooksPath` at `.husky/_` each time its `prepare` script
runs, so a project with husky installs the gate's hooks after it, with
`"prepare": "husky && chap-code-gate install-hooks --gate chap --if-repo"`.
`--if-repo` makes the install do nothing where there is no repository, as in a
container build, where it would otherwise fail.

`--gate <dir>` names the gate project, and the hooks keep it by its full path.
Without it, a command takes the nearest directory, from the working directory
up, that holds `chap.config.json`. A gate project keeps a small file for each
command that other places call by path, such as `propose.mjs` for an agent
working in another repository and `verify.mjs` for CI. Each runs its command
for the project it is in.

## The library

The modules behind the commands are the package's subpaths:

| Import | What it holds |
|---|---|
| `@brightbeamai/chap-code-gate/gate` | The configuration, the agent's client, a change as a task under review, the trust policy, the evidence note and the checks on it |
| `@brightbeamai/chap-code-gate/git` | Git as the gate uses it, with canonical patches, the tree a patch gives, trailers, notes and signatures |
| `@brightbeamai/chap-code-gate/range` | A branch under review, and sealing it once approved |
| `@brightbeamai/chap-code-gate/verify` | `verifyRange`, `verifyCommit` |
| `@brightbeamai/chap-code-gate/hook` | The git hooks |
| `@brightbeamai/chap-code-gate/install-hooks` | `installHooks`, `installClaudeHook` |
| `@brightbeamai/chap-code-gate/demo-repo` | The demo repository the built-in agent works in |

## Licence

Apache-2.0
