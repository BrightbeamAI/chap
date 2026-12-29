<div align="center">

# Collaborative Human-Agent Protocol (CHAP)

<p align="center">
  <a href="https://github.com/BrightbeamAI/chap/releases/latest"><img src="https://img.shields.io/github/v/release/BrightbeamAI/chap?display_name=tag&style=for-the-badge&label=release&color=ea4700" alt="Latest release" height="28"></a>
  <a href="https://pypi.org/project/chap-coordinator/"><img src="https://img.shields.io/pypi/v/chap-coordinator?style=for-the-badge&logo=pypi&logoColor=white&label=PyPI&color=ea4700" alt="PyPI package" height="28"></a>
  <a href="https://www.npmjs.com/package/@brightbeamai/chap-coordinator"><img src="https://img.shields.io/npm/v/%40brightbeamai%2Fchap-coordinator?style=for-the-badge&logo=npm&logoColor=white&label=npm&color=ea4700" alt="npm package" height="28"></a>
  <br>
  <a href="https://github.com/BrightbeamAI/chap/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/BrightbeamAI/chap/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI" alt="CI status" height="28"></a>
  <a href="https://github.com/BrightbeamAI/chap/blob/main/LICENSE-SPEC.md"><img src="https://img.shields.io/badge/spec-CC_BY_4.0-232324?style=for-the-badge" alt="Specification licensed CC BY 4.0" height="28"></a>
  <a href="https://github.com/BrightbeamAI/chap/blob/main/LICENSE"><img src="https://img.shields.io/badge/code-Apache_2.0-232324?style=for-the-badge" alt="Code licensed Apache 2.0" height="28"></a>
</p>

<p align="center">
  <strong>The open protocol for people, agents and services doing accountable work together.</strong>
</p>

<p align="center">
  CHAP gives them a shared workspace and a shared notation for how work moves between them. Every step lands in one record that can be checked.
</p>

<p align="center">
  <a href="./START_HERE.md"><strong>Start here</strong></a> ·
  <a href="#watch">Watch</a> ·
  <a href="./course/README.md">Course</a> ·
  <a href="#why-chap">Why CHAP</a> ·
  <a href="#concepts">Concepts</a> ·
  <a href="./workspaces/README.md">Workspaces</a> ·
  <a href="#install">Install</a> ·
  <a href="./docs/tour.md">90-second tour</a> ·
  <a href="./examples/drive-chap-from-claude-desktop.md">MCP quickstart</a> ·
  <a href="./IN_PRACTICE.md">Scenarios</a> ·
  <a href="./IMPLEMENTATIONS.md">Implementations</a> ·
  <a href="https://github.com/BrightbeamAI/chap/wiki">Wiki</a> ·
  <a href="https://github.com/BrightbeamAI/chap/discussions">Discussions</a> ·
  <a href="https://brightbeam.works/chap/">Website</a> ·
  <a href="https://arxiv.org/abs/2606.09751">Paper</a>
</p>

<p align="center">
  <a href="https://github.com/BrightbeamAI/chap">
    <img src="./docs/img/star-chap-cta.svg" width="560" alt="Star CHAP on GitHub to help more people find and test the protocol">
  </a>
</p>

</div>

<p align="center">
  <img src="docs/img/chap-story.gif" alt="An animation that follows one job. It opens over hundreds of people, agents and services in many small workspaces, and moves into one of them. A service opens the job, an agent asks which date applies, a person answers, the agent hands in a draft, and the person corrects it and says why. Each step joins one record, whose links are then checked. The record goes on to show which kinds of task an agent does well, and each kind of task runs in production, trial or shadow mode to suit. The view moves back over eight kinds of workspace, from the studio to the rehearsal hall, and on to where it began." width="100%">
</p>

## Watch

Two films introduce CHAP. The first says why the work that people and agents share needs a record, and the second shows how CHAP writes that record down. The [CHAP website](https://brightbeam.works/chap/) has a session to step through, one call at a time.

<p align="center">
  <a href="https://www.youtube.com/watch?v=ECGqKo9R7Ng"><img src="docs/img/watch-why-chap.svg" alt="Watch Why CHAP on YouTube. The film runs for two minutes." width="49%"></a>
  <a href="https://www.youtube.com/watch?v=iPJlNfrCYlc"><img src="docs/img/watch-notation.svg" alt="Watch Notation for the human-agent symphony on YouTube. The film runs for six minutes." width="49%"></a>
</p>

[Learn CHAP](./course/README.md) is the course. Each of its 26 short films follows somebody at work, in a hospital ward, a newsroom or a wind farm, and each has a program that you can run without a model or a key.

<p align="center">
  <a href="./course/README.md"><img src="course/banner.jpg" alt="Learn CHAP, 26 short films about people and AI agents at work. A ranger in a tent goes through photographs of animals. Beside her stands her agent, a glass cube with a light in it, and one line is drawn round both of them." width="100%"></a>
</p>

## Why CHAP

Work is moving towards teams in which hundreds of agents, people and services take part. Each kind of worker brings something different. People bring judgement and answer for the outcome, agents work fast on many tasks at once, and services apply the same rule every time.

Agents are also jagged. An agent can do one task better than most people and fail at the task beside it, so the oversight it needs changes from one task to the next. CHAP runs each task in `shadow`, `trial` or `production` mode, and [chap-analytics](./packages/chap-analytics/) reads the record to show when a task is ready for a lighter mode.

Work like this needs a shared workspace, where every worker has a name and a role, and a shared notation for how work moves between them. CHAP provides both. The same verbs describe each step whoever takes it, and every step lands in one record that can be queried and verified.

- A structured override records a person's edit to an agent's work with a diff, a rationale and tags your team defines, so corrections can be analysed later.
- A tamper-evident log records every change in order. With the hash chain on, an altered entry is detected on verification, provided a recent chain head is kept out of the operator's reach ([`SECURITY.md`](./SECURITY.md) §5). The history survives key rotation, expired vendor logs and staff changes.
- Signatures and identity come as optional extensions, called profiles, which require every call to be signed, bind signing keys to verified identities, and submit entries to a transparency log.
- CHAP works alongside MCP and A2A. MCP connects agents to tools and A2A connects agents to each other. CHAP records the work that agents share with people and services.

<p align="center">
  <img src="docs/img/hero-before-after.svg" alt="A customer asks how a refund was decided last month. Without CHAP there are six places to look, and none of them holds the reason. The model logs expired after 30 days, the support thread has only the final reply, the team chat has scrolled past, the tracker has no reason recorded, the webhook log's keys were rotated and the runbook is out of date. With CHAP, one call returns every step in order, from the customer's request in task.create and the agent's draft in task.complete to what a person changed and why in decide.override. The links between the entries are checked." width="100%">
</p>

## Concepts

CHAP is a set of calls that agents, people and their tools send to a coordinator, the service that runs a workspace. The coordinator checks each call against the workspace's rules, answers it, and records each accepted change in the workspace's audit log. The TypeScript and Python packages below are both coordinators, to embed in your process or run as a server.

| Term | What it is |
|---|---|
| Workspace | A named context for one body of work, with its members, its tasks and the profiles it uses |
| Participant | A member, named by a URI such as `human:alice@example.org` or `agent:triage`. A `group:` URI names a set of members |
| Task | A unit of work, assigned to a participant |
| Artefact | What a participant produces in a task, such as a draft, a decision or an override |
| Envelope | One call, as a JSON-RPC 2.0 message. Its `method` is the verb, such as `task.create` or `decide.approve` |
| Audit log | The ordered record of every change to the workspace. With the hash chain on, each entry carries the hash of the one before it |

A participant creates a task, completes it and sends the result for review (`task.create`, `task.complete`, `review.request`). A reviewer approves, rejects or overrides it (`decide.approve`, `decide.reject`, `decide.override`). Work moves to someone else by handoff or escalation (`handoff.propose`, `escalate.raise`), and `audit.read` returns the log.

Every coordinator implements Core (`core/1.0`), which covers workspaces, participants, tasks and the audit log. Everything else is an optional profile, named with its version. The `review/1.0` profile adds review requests and decisions. Others add quick questions to a person (`whisper/1.0`), group votes (`deliberation/1.0`), handoffs (`handoff/1.0`), pausing and rollback (`control/1.0`), routing (`routing/1.0`), shadow and trial modes (`modes/1.0`), signed calls (`security-signed/1.0`), verified identities (`identity-oidc/1.0`, `identity-vc/1.0`) and a transparency log (`audit-scitt/1.0`).

A workspace advertises the profiles it uses, and the coordinator refuses calls that belong to any other profile. [`core/SPEC.md`](./core/SPEC.md) fits Core on one page, [`profiles/PROFILES.md`](./profiles/PROFILES.md) lists the profiles, and [`GLOSSARY.md`](./GLOSSARY.md) defines every term.

## Install

| For | Run |
|---|---|
| TypeScript | `npm install @brightbeamai/chap-coordinator` |
| Python | `pip install chap-coordinator` |
| A new project with a review desk | `npx create-chap-app my-gate` |

Both coordinators implement Core and every profile, and a new workspace advertises `core/1.0` and `review/1.0` unless you name others. [`START_HERE.md`](./START_HERE.md) takes you from a clone of this repository to a first recorded decision with Python alone, and lists every other way in.

## The override envelope

The override envelope records a reviewer's change to an agent's output. The figure explains each field.

<p align="center">
  <img src="docs/img/override-anatomy.svg" alt="A decide.override call with a note beside each field. The task_id names the task under review, from says who decided, and logical_id says what the work is about and stays the same on every revision. The intent_preserved field is true when the person keeps what the agent decided. The diff is the change as an RFC 6902 JSON Patch, the rationale says why it was made, and the tags are words the team agreed, which can be counted." width="100%">
</p>

`intent_preserved` separates a refining override, which keeps the agent's decision and rewrites its wording, from a substituting one, which decides differently. `tags` come from a small vocabulary that a team agrees on and counts by later. [`ABOUT.md`](./ABOUT.md#the-override-envelope) says what these two fields can show you.

## Status

CHAP 0.3.6 is a public draft, made up of a small Core and optional profiles ([`SPECIFICATION.md`](./SPECIFICATION.md)). A fuzzer checks that its two reference coordinators, in TypeScript and Python, answer and log alike. Before 1.0 a minor release may break things, and its changelog lists each break with a migration. [`ABOUT.md`](./ABOUT.md#status) says what is built so far, and [`ROADMAP.md`](./ROADMAP.md) sets out the milestones to 1.0.

## Read this next

| Read | For |
|---|---|
| [`START_HERE.md`](./START_HERE.md) | A first recorded decision, and every other way in |
| [`docs/tour.md`](./docs/tour.md) | A 90-second tour, with a clip of one review and the code for each step in TypeScript and Python |
| [`IN_PRACTICE.md`](./IN_PRACTICE.md) | Illustrative scenarios, from a solo developer with Cursor to GMP-regulated manufacturing |
| [`course/`](./course/README.md) | Learn CHAP, a course in 26 short films with a program for each |
| [`examples/`](./examples/) | Ten worked examples, one for each kind of call, that you can run |
| [`workspaces/README.md`](./workspaces/README.md) | How to design a workspace for a job, with a tested design for each kind |
| [`ABOUT.md`](./ABOUT.md) | How teams adopt Core and the profiles, what an override can show, how CHAP works with MCP and A2A, the standards it reuses, the status and the repository's layout |
| [`SPECIFICATION.md`](./SPECIFICATION.md) | Core and every profile in one document |
| [`core/SPEC.md`](./core/SPEC.md) | Core on one page |
| [`profiles/PROFILES.md`](./profiles/PROFILES.md) | The optional profiles and how they combine |
| [`GLOSSARY.md`](./GLOSSARY.md) | Every term |
| [`IMPLEMENTATIONS.md`](./IMPLEMENTATIONS.md) | The coordinators, adapters and framework bridges, and how each is tested |
| [`packages/chap-analytics/`](./packages/chap-analytics/) | The audit log as pandas tables and charts |
| [`SECURITY.md`](./SECURITY.md) | The threat model and how to report a vulnerability |
| [`CHANGELOG.md`](./CHANGELOG.md) | What changed in each release |
| [`CONTRIBUTING.md`](./CONTRIBUTING.md) | How to contribute. [`GOVERNANCE.md`](./GOVERNANCE.md) says how the protocol evolves |
| [The technical report](https://arxiv.org/abs/2606.09751) | The architecture, the profile semantics and the threat model, with the scenarios as JSON traces |

## Cite

If you reference CHAP in academic or technical work, please cite the technical report.

<details>
<summary>BibTeX</summary>

```bibtex
@techreport{chap2026,
  author      = {Shahid, Arsalan and Suttie, Gordon and Black, Philip},
  title       = {Collaborative Human-Agent Protocol (CHAP): An open protocol for auditable, structured multi-human and multi-agent collaboration},
  institution = {Brightbeam AI},
  year        = {2026},
  type        = {Technical Report},
  number      = {arXiv:2606.09751},
  url         = {https://arxiv.org/abs/2606.09751}
}
```

</details>

---

The specification text (see LICENSE-SPEC.md) and the texts and pictures of the [course](./course/README.md#licence) are CC BY 4.0. Everything else is Apache 2.0. Anyone may implement CHAP, in any language and for any deployment.
