# About this repository

The [README](./README.md) explains the concepts and helps you decide whether CHAP is for you. This page is the reference that goes with it.

## Contents

- [The shape of CHAP](#the-shape-of-chap)
- [The override envelope](#the-override-envelope)
- [Where CHAP sits in the stack](#where-chap-sits-in-the-stack)
- [Reading the log back](#reading-the-log-back)
- [Standards CHAP reuses](#standards-chap-reuses)
- [What CHAP leaves to other tools and to you](#what-chap-leaves-to-other-tools-and-to-you)
- [Status](#status)
- [Conformance](#conformance)
- [Reading paths](#reading-paths)
- [Repository layout](#repository-layout)
- [Getting involved](#getting-involved)
- [Licence](#licence)

## The shape of CHAP

CHAP has two layers. You start with Core and add profiles as the work needs them.

```
┌───────────────────────────────────────────────────────────────────┐
│                          PROFILES                                  │
│  (optional, layered, composable; pick what your workflow needs)    │
│                                                                    │
│  security-signed · audit-scitt · identity-oidc · identity-vc       │
│  review · whisper · deliberation · modes · routing · handoff       │
│  control                                                           │
└───────────────────────────────────────────────────────────────────┘
┌───────────────────────────────────────────────────────────────────┐
│                            CORE                                    │
│  workspace · participant · task · audit                            │
│  JSON-RPC 2.0 envelope · TLS · small spec, weekend-implementable   │
└───────────────────────────────────────────────────────────────────┘
```

A deployment of Core alone is useful, although it does not meet a [conformance level](#conformance). Teams commonly adopt CHAP in this order:

1. Core, for the shared workspace and the audit log.
2. `review/1.0`, so that people can approve, reject or override an agent's output, and each override becomes structured data.
3. `modes/1.0`, once more than one version of an agent is running. The shadow, trial and production labels then become gates.
4. `identity-oidc/1.0`, when people need a verified identity and a bearer token is too weak.
5. `security-signed/1.0` and `audit-scitt/1.0`, when work crosses a trust boundary (a regulator, a customer dispute, a contractual audit) and approvals need to be non-repudiable.

Each profile depends on Core alone, so you can switch on the ones you need and leave the rest. [`profiles/PROFILES.md`](./profiles/PROFILES.md) is the full catalogue, and [`SPECIFICATION.md`](./SPECIFICATION.md) combines Core and every profile in one reference.

## The override envelope

A reviewer who changes an agent's output sends the override envelope, `decide.override`. It carries the change as an RFC 6902 JSON Patch, who made the change, the reason and the tags. The [README](./README.md#the-override-envelope) shows each field annotated. Two fields matter most when you analyse a log.

- `intent_preserved` tells a refining override, where the person kept the agent's decision and rewrote its wording, from a substituting one, where the person decided differently. The two point to different fixes. Many refining overrides around one policy clause point to the agent's retrieval. Many substituting ones point to an ambiguous policy, or to the context the agent was given.
- `tags` come from a small vocabulary that your team agrees on. Three months on, counting them shows which prompts need work and which paths the bot keeps getting wrong.

[`profiles/review.md`](./profiles/review.md) §3.3 has the full definition.

## Where CHAP sits in the stack

CHAP works alongside two other open protocols for agents, MCP and A2A, and each carries a different exchange.

| Protocol | What it carries |
|---|---|
| [MCP](https://modelcontextprotocol.io) | Agents talking to tools |
| [A2A](https://a2a-protocol.org) | Agents talking to agents |
| CHAP | People, agents and services working together in a shared, auditable workspace |

When an agent in a CHAP workspace calls an MCP tool to do its job, it records the call as a `citation` in its artefact, with a hash of the input and a hash of the output. The audit log then refers to the MCP transcript without copying it, and anyone who holds the transcript can check it against the hashes. See [`integrations/CHAP-with-MCP.md`](./integrations/CHAP-with-MCP.md).

When work crosses an organisational boundary, the remote A2A peer appears in the workspace as a `service:bridge…` participant. The bridge signs CHAP envelopes on the peer's behalf, and the A2A traffic stays outside CHAP. See [`integrations/CHAP-with-A2A.md`](./integrations/CHAP-with-A2A.md).

Both coordinator packages have helpers that build a citation from an MCP call or an A2A exchange. They are `wrapMcpToolCall` and `wrapA2aMessageExchange` in TypeScript, and in Python `wrap_mcp_tool_call` and `wrap_a2a_message_exchange` from `chap_coordinator.transports.wrap`.

A coordinator can also present itself as an MCP server or an A2A agent, with CHAP's methods as tools or skills. Claude Desktop, Cursor, Claude Code or any orchestrator that speaks A2A can then drive a workspace directly. The adapters are [`packages/coordinator-mcp/`](./packages/coordinator-mcp/) and [`packages/coordinator-a2a/`](./packages/coordinator-a2a/), and reference servers to run are under [`reference/mcp-server-{ts,py}/`](./reference/) and [`reference/a2a-server-{ts,py}/`](./reference/). Five-minute walkthroughs cover [Claude Desktop](./examples/drive-chap-from-claude-desktop.md) and [an A2A orchestrator](./examples/drive-chap-from-an-a2a-orchestrator.md).

Five small Python packages connect the point where an agent framework waits for a person to CHAP's `review` and `decide` methods. The person's approval, edit or denial is then logged as `decide.approve`, `decide.override` or `decide.reject`. The bridges are [`chap-langgraph`](./packages/chap-langgraph/) for LangGraph, [`chap-pydantic-ai`](./packages/chap-pydantic-ai/) for Pydantic AI, [`chap-ag2`](./packages/chap-ag2/) for AG2 / AutoGen, [`chap-llama-index`](./packages/chap-llama-index/) for LlamaIndex Workflows and [`chap-google-adk`](./packages/chap-google-adk/) for Google ADK. Each comes with examples and tests, and its framework is an optional dependency.

## Reading the log back

[`chap-analytics`](./packages/chap-analytics/) (`pip install chap-analytics`) loads a whole log into documented pandas tables of overrides, decisions, reviewers, whispers and handoffs. It reads a SQLite file, a JSON export, a live coordinator or the result of an `audit.read`. A [notebook](./packages/chap-analytics/examples/chap_analytics_walkthrough.ipynb) works through a week of review data, and [`ANALYTICS_ROADMAP.md`](./ANALYTICS_ROADMAP.md) describes the planned work.

For a quick look, the repository also has an override analyser in TypeScript and in Python. It groups a workspace's overrides by tag, intent and reviewer, and [`docs/tour.md`](./docs/tour.md#3-two-months-in) shows its report.

## Standards CHAP reuses

CHAP uses an existing standard wherever there is one. At the level of the protocol it adds its Core methods, the shape of the override envelope and the model that binds profiles to a workspace.

| Need                       | Standard                                          |
|----------------------------|---------------------------------------------------|
| Envelope                   | JSON-RPC 2.0                                      |
| Canonical bytes            | RFC 8785 (JCS)                                    |
| Override diff              | RFC 6902 (JSON Patch)                             |
| A person's identity        | OIDC + `cnf.jwk` (RFC 7800) or DPoP (RFC 9449)    |
| Richer identity            | W3C Verifiable Credentials 2.0                    |
| Service identity           | SPIFFE / SPIRE                                    |
| Transparency log           | IETF SCITT architecture (RFC 9943), COSE (RFC 9052) |
| Federation                 | ActivityPub (a possible mapping, which no profile defines) |
| Provisioning               | SCIM 2.0 (a possible mapping, which no profile defines) |
| Conformance attestations   | in-toto                                           |

[`RELATIONSHIP-TO-OTHER-STANDARDS.md`](./RELATIONSHIP-TO-OTHER-STANDARDS.md) has the full mapping, with the reasons for it.

## What CHAP leaves to other tools and to you

Build your agents with LangGraph, AutoGen, CrewAI or a framework of your choice, and use CHAP to connect them with people. For durable workflow execution use Temporal, Airflow or Argo, and let CHAP record what happened. Identity comes from OIDC, OAuth 2.0 and W3C Verifiable Credentials, the transparency log behind `audit-scitt/1.0` is IETF SCITT, and every envelope is JSON-RPC 2.0. Anyone may implement CHAP, since the specification text is CC BY 4.0 and the code Apache 2.0.

Four decisions stay with the people who deploy CHAP.

- Whether artefacts carry typed claims, arguments or the schemes of a particular field is for deployments and profiles to decide.
- `produced_at` is the only time CHAP defines for an artefact. Validity windows, effectivity intervals and the gap between the time a statement is about and the time it was made belong in the artefact's content or in a profile.
- `routing_hints.confidence` is what the model said, and CHAP does not interpret it.
- CHAP produces a verifiable record. The organisation that deploys it determines whether that record is sufficient evidence under a given audit or conformity regime.

What CHAP does define is a small set of verbs that teams otherwise rebuild in each application when they put people and agents on the same work. They are delegate, accept, decline, complete, review, approve, override, abstain, escalate, whisper, hand off, pause and resume. Because the verbs are standard, tools work together, audits move between systems, and corrections arrive as structured data that a team can learn from.

## Status

CHAP 0.3.6 is a public draft.

- Two reference coordinators, in TypeScript at [`packages/coordinator/`](./packages/coordinator/) and Python at [`packages/coordinator-py/`](./packages/coordinator-py/), implement the same methods, and a differential fuzzer checks that they answer and log alike. The conformance harness covers Core and `review/1.0`, and runs against both coordinators and a standalone TypeScript server.
- CHAP is stable enough for experiments and early production pilots, after you have read the known limitations in [`SECURITY.md`](./SECURITY.md) §8. A deployment that needs strict guarantees of stability should wait for 1.0.
- Neither reference coordinator meets a conformance level. Minimal needs `participant.describe`, and Recommended needs `capture.append` and `audit.verify`, all of which are specified and not yet built. Milestone 0.4 replaces the levels with conformance by profile.
- Before 1.0 a minor release may break things, and its changelog lists each break with a migration. From 1.0 the specification follows Semantic Versioning ([`ROADMAP.md`, Version numbers](./ROADMAP.md#version-numbers)).
- Core changes more slowly than the profiles, whose methods and fields you should expect to change.

[`SPECIFICATION.md`](./SPECIFICATION.md#status-of-this-document) has the full statement of status.

## Conformance

[`SPECIFICATION.md`](./SPECIFICATION.md#17-conformance) §17 defines two conformance levels in 0.3, Minimal and Recommended, and plans a third, Full. An implementation of every Core method and the message format does not reach Minimal, which also needs Ed25519 signing, the hash-chained log, `participant.describe` and three `review/1.0` methods. Full needs an interoperability run against an independently authored implementation, and the two reference coordinators share their authors. When you attest, say exactly what you implement and which harness tests pass.

A common base for production deployments is Core, `review/1.0` and `modes/1.0`. The harness can write an [in-toto attestation](https://github.com/in-toto/attestation) (`--attest`). See [`conformance/conformance-checklist.md`](./conformance/conformance-checklist.md) and [`conformance/test-vectors.md`](./conformance/test-vectors.md).

## Reading paths

| If you want to | Read, in this order |
|---|---|
| Decide whether CHAP fits | [`README.md`](./README.md), [`IN_PRACTICE.md`](./IN_PRACTICE.md), [`HANDBOOK.md`](./HANDBOOK.md), [`FAQ.md`](./FAQ.md) |
| Learn CHAP from the beginning | [`course/README.md`](./course/README.md), a course in 26 short films with a program for each |
| Find your use case | [`IN_PRACTICE.md`](./IN_PRACTICE.md), with twelve worked scenarios |
| Design a workspace for a job | [`workspaces/README.md`](./workspaces/README.md), with a tested design for each kind |
| Start a project on your agent | `npx create-chap-app` ([`packages/create-chap-app/`](./packages/create-chap-app/)), which gives you a desk, one profile setting and `diff-profiles`, then [`docs/profile-explorer.md`](./docs/profile-explorer.md) for what each profile changes |
| Govern a coding agent's commits | The code gate template, where changes are reviewed as diffs, commits are signed and carry their evidence, `verify.mjs` checks them in CI, and insights show what reviewers correct |
| See it run | [`START_HERE.md`](./START_HERE.md) (one command and a real decision), [`docs/tour.md`](./docs/tour.md) (the 90-second tour, with its code), [`demo/index.html`](./demo/index.html) (static, works offline), [`reference/playground/`](./reference/playground/) (TypeScript, with two people and an agent), [`reference/python/`](./reference/python/) (Python, with every profile) |
| Implement CHAP in TypeScript | [`core/SPEC.md`](./core/SPEC.md), [`packages/coordinator/`](./packages/coordinator/), then [`reference/core/`](./reference/core/) (minimal Core, small enough for a weekend) or [`reference/core-plus-review/`](./reference/core-plus-review/) (Core and review) |
| Implement CHAP in Python | [`core/SPEC.md`](./core/SPEC.md), [`packages/coordinator-py/`](./packages/coordinator-py/), [`reference/python/`](./reference/python/) |
| Add a profile | [`profiles/PROFILES.md`](./profiles/PROFILES.md), then the document of that profile |
| Review the design | [`ARCHITECTURE.md`](./ARCHITECTURE.md), [`SECURITY.md`](./SECURITY.md), [`RELATIONSHIP-TO-OTHER-STANDARDS.md`](./RELATIONSHIP-TO-OTHER-STANDARDS.md) |
| Operate CHAP in production | [`HANDBOOK.md`](./HANDBOOK.md), [`integrations/CHAP-deployment-patterns.md`](./integrations/CHAP-deployment-patterns.md) |
| Use CHAP with MCP or A2A | [`integrations/CHAP-with-MCP.md`](./integrations/CHAP-with-MCP.md), [`integrations/CHAP-with-A2A.md`](./integrations/CHAP-with-A2A.md) |
| Verify conformance | [`conformance/conformance-checklist.md`](./conformance/conformance-checklist.md), [`conformance/test-vectors.md`](./conformance/test-vectors.md) |
| Look up a term | [`GLOSSARY.md`](./GLOSSARY.md) |
| Contribute | [`CONTRIBUTING.md`](./CONTRIBUTING.md), [`GOVERNANCE.md`](./GOVERNANCE.md) |

## Repository layout

The repository holds documents at the top level, the specifications with their schemas, code you can run, and supporting material such as integration guides, examples and diagrams. The tree leaves out build and packaging files.

```
chap/
│
├── README.md                            Landing page.
├── START_HERE.md                        One command to a first recorded decision.
├── ABOUT.md                             You are here.
├── IN_PRACTICE.md                       Twelve illustrative scenarios.
├── HANDBOOK.md                          Operating CHAP in production.
├── FAQ.md                               Common questions.
├── GLOSSARY.md                          Term reference.
├── ROADMAP.md                           The milestones to 1.0.
├── ANALYTICS_ROADMAP.md                 Planned work on chap-analytics.
│
├── SPECIFICATION.md                     Combined Core + every profile, single doc.
├── ARCHITECTURE.md                      Design rationale.
├── SECURITY.md                          Threat model.
├── RELATIONSHIP-TO-OTHER-STANDARDS.md   How CHAP reuses JSON-RPC, OIDC, SCITT, etc.
│
├── CONTRIBUTING.md                      How to contribute.
├── GOVERNANCE.md                        How the protocol evolves (the CEP process).
├── CODE_OF_CONDUCT.md                   Contributor Covenant 2.1.
├── CHANGELOG.md                         What changed in each release.
├── RELEASE_NOTES_0.3.0.md               Upgrading to 0.3.0.
├── MAINTAINERS.md                       Who reviews what.
├── IMPLEMENTATIONS.md                   Known implementations and their conformance.
├── CITATION.cff                         How to cite CHAP.
├── LICENSE                              Apache 2.0, for every file LICENSE-SPEC.md does not list.
├── LICENSE-SPEC.md                      CC BY 4.0, for the specification text.
│
├── course/                              Learn CHAP: 26 short films, with a program for each.
│   ├── README.md                        The films, in order, and how to run the programs.
│   ├── COURSE.md                        Where each film happens, and what is true in it.
│   └── code/                            The programs, and what each of them prints.
│
├── workspaces/                          How to design a workspace for a job.
│   ├── README.md                        The guide.
│   ├── *.json                           A tested design for each kind of workspace.
│   └── run.py                           Runs a design and prints what it records.
│
├── core/
│   └── SPEC.md                          Core specification: seven methods.
│
├── profiles/                            Optional, composable extensions.
│   ├── PROFILES.md                      Catalogue and composition rules.
│   ├── review.md                        Approve / reject / override.
│   ├── modes.md                         Shadow / trial / production gates.
│   ├── handoff.md                       Shift handoff with context.
│   ├── routing.md                       Criticality and risk hints.
│   ├── deliberation.md                  Multi-reviewer voting.
│   ├── whisper.md                       Typed clarifying questions.
│   ├── control.md                       Pause, resume, supersede.
│   ├── identity-oidc.md                 OIDC-bound participants.
│   ├── identity-vc.md                   W3C Verifiable Credentials.
│   ├── security-signed.md               Non-repudiable approvals.
│   └── audit-scitt.md                   Transparency-log anchored audit.
│
├── schemas/                             JSON Schemas.
│   ├── core/                            Envelope, workspace, participant, task (normative).
│   ├── profiles/                        Audit entry, method catalogue, routing (normative).
│   └── workspaces/                      The format of a workspace design.
│
├── reference/                           Reference implementations.
│   ├── core/                            TypeScript: minimal Core, weekend-buildable.
│   ├── core-plus-review/                TypeScript: Core + review/1.0 + override analyser.
│   ├── playground/                      TypeScript: runnable demo with two people and an agent.
│   ├── python/                          Python: HTTP server + demo client + analytics.
│   ├── mcp-server-ts/                   MCP stdio server (TS) wrapping a Coordinator.
│   ├── mcp-server-py/                   MCP stdio server (Python) wrapping a Coordinator.
│   ├── a2a-server-ts/                   A2A HTTP server (TS, Express).
│   └── a2a-server-py/                   A2A HTTP server (Python, Starlette).
│
├── packages/
│   ├── coordinator/                     @brightbeamai/chap-coordinator (TypeScript): protocol as a library.
│   ├── coordinator-py/                  chap-coordinator (Python): Core + every profile.
│   ├── coordinator-mcp/                 @brightbeamai/chap-coordinator-mcp: MCP transport adapter.
│   ├── coordinator-a2a/                 @brightbeamai/chap-coordinator-a2a: A2A transport adapter.
│   ├── chap-server/                     @brightbeamai/chap-server: a coordinator with a review desk.
│   ├── chap-code-gate/                  @brightbeamai/chap-code-gate: a person reviews each change a coding agent makes.
│   ├── chap-langgraph/                  Bridge for LangGraph (Python).
│   ├── chap-pydantic-ai/                Bridge for Pydantic AI (Python).
│   ├── chap-ag2/                        Bridge for AG2 / AutoGen (Python).
│   ├── chap-llama-index/                Bridge for LlamaIndex Workflows (Python).
│   ├── chap-google-adk/                 Bridge for Google ADK (Python).
│   ├── chap-analytics/                  Reads logs back as tables and charts (Python).
│   └── create-chap-app/                 npx create-chap-app: project templates, the code gate first, with a desk and diff-profiles.
│
├── conformance/                         Test suite for implementers.
│   ├── conformance-checklist.md
│   ├── test-vectors.md
│   ├── *-vectors.json, *-vectors.md     Shared inputs with their expected outputs.
│   ├── differential/                    Fuzzer that compares the two coordinators.
│   └── harness/                         Runnable harness, in-toto attestations.
│
├── integrations/                        Composing with adjacent standards.
│   ├── CHAP-with-MCP.md
│   ├── CHAP-with-A2A.md
│   ├── CHAP-with-OIDC-OAuth2.md
│   ├── CHAP-with-TRACE.md
│   └── CHAP-deployment-patterns.md
│
├── examples/                            Ten worked examples, and run.py, which sends their calls.
│   ├── 00-five-minute-start.md
│   ├── 01-discovery.md
│   ├── 02-task-delegation.md
│   ├── 03-review-and-approve.md
│   ├── 04-abstain-and-escalate.md
│   ├── 05-override-capture.md
│   ├── 06-whisper-prompt.md
│   ├── 07-handoff-shift-change.md
│   ├── 08-multi-human-deliberation.md
│   ├── 09-pause-resume-rollback.md
│   ├── 10-end-to-end-workflow.md
│   ├── drive-chap-from-claude-desktop.md
│   └── drive-chap-from-an-a2a-orchestrator.md
│
├── start-here/                          The runnable starter: review desk and helper.
│
├── scenarios/                           Runnable domain narratives on Core.
│
├── ceps/                                CHAP Enhancement Proposals.
│
├── demo/                                Static single-file HTML walkthrough.
│   └── index.html
│
├── docs/                                Supporting pages and assets for the docs.
│   ├── tour.md                          The 90-second tour: the clip, and its code in TypeScript and Python.
│   ├── profile-explorer.md              What each profile changes, run through the templates.
│   ├── img/                             Figures and clips used in the docs.
│   └── casts/                           Scripts that draw them.
│
├── tools/                               A viewer that shows an audit log and checks its chain.
│
└── scripts/                             Checks and generators the build runs.
```

## Getting involved

CHAP is developed in the open, and issues, discussions and proposed changes are welcome.

- Use the issue tracker to report an ambiguity in the specification, a bug in a schema or an interoperability problem. [`CONTRIBUTING.md`](./CONTRIBUTING.md) says how.
- A substantive change goes through the CHAP Enhancement Proposal (CEP) process that [`GOVERNANCE.md`](./GOVERNANCE.md) describes.
- To implement the protocol, start from the reference implementations in [`reference/`](./reference/) and run the conformance suite to validate your work.
- To disclose a security problem, follow the coordinated disclosure procedure in [`SECURITY.md`](./SECURITY.md).

## Licence

The specification text listed in `LICENSE-SPEC.md` and the texts and pictures of the [course](./course/README.md#licence) are under CC BY 4.0. Everything else, including all code, is under [Apache 2.0](./LICENSE). A written royalty-free patent commitment is planned for milestone 0.5.
