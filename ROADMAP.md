# CHAP roadmap

CHAP, the Collaborative Human-Agent Protocol, is how people, AI agents and
services share work in a workspace. Each task, draft, review, correction and
decision becomes an entry in the workspace's audit log, and anyone with access
to the log can read it later.

CHAP is open source and is developed in the open. This page says where it
stands, what version 1.0 will promise the people who build on it, and what has
to happen first. Anyone can comment on an item, propose another or build one.
[How to take part](#how-to-take-part) says how.

![The road to CHAP 1.0. Version 0.2 is released. A person stands on 0.3, which is in progress, and says which release is current. 0.4, 0.5, 0.6, 0.7 and a release candidate come before 1.0.](docs/img/roadmap-road-to-1.0.svg)

The milestones happen in the order shown, and each one finishes when its
checks pass. The maintainers review this page at every release and record each
change in the changelog. A change to [what 1.0 promises](#what-10-promises)
goes through a CHAP Enhancement Proposal (CEP), which is the written proposal,
discussion and decision behind a change to the protocol. The
[glossary](./GLOSSARY.md) defines the other terms.

| Milestone | Goal | Finished when |
|---|---|---|
| [0.3](#03-the-documents-match-the-code) | Every document describes what CHAP does today. | The governance documents describe the process in use, CEP-001 is accepted and the first CEPs for 0.4 are open. |
| [0.4](#04-one-message-format-and-one-audit-chain) | One description of the messages, a version on every request and one audit chain. | The decisions are written down, built into both coordinators and tested. |
| [0.5](#05-every-part-says-how-settled-it-is) | Every part of CHAP carries a maturity level, and Core has one list of methods. | Every part carries a level, and every method is built or marked Draft. |
| [0.6](#06-who-may-join-and-act) | A workspace decides who joins it and what they may do, and its log can be taken elsewhere. | Both coordinators enforce the rules, and a log exported by either verifies with the other's verifier. |
| [0.7](#07-tested-from-outside) | Anyone can test an implementation, and an outside reviewer has checked the security. | Someone outside Brightbeam has run the test kit, and the review has reported. |
| [1.0-rc](#10-rc-freeze-and-verify) | No new features, and a fixed period of testing. | The period ends with no breaking change and every release blocker closed. |
| [1.0](#10-release) | Every promise on this page is kept. | Every promise's test passes. |

## Where CHAP stands today

The current release is 0.3.5. CHAP has two reference coordinators, one in
TypeScript and one in Python. A coordinator is the service that runs
workspaces. It checks each call and keeps the log. A fuzzer sends both the
same generated calls, and the build fails if their answers or their logs
differ. The generated calls include signed ones.

A single catalogue says which profile owns each method, and a workspace serves
the methods of the profiles it advertises. The
[`conformance/`](./conformance/) folder holds test vectors, which are fixed
inputs with their expected outputs, and a harness that runs the shared tests
against a live server.

With the hash chain switched on, each entry carries a hash of the one before
it. A change to an earlier entry then shows up when the log is checked against
a chain head kept outside the coordinator. A member's refused attempt at a
governed action, such as approving a review addressed to someone else, is on
the log too and is marked as refused.

A coordinator can act as a server for the Model Context Protocol (MCP), so AI
agents can use CHAP as a set of tools, and as an agent in the Agent2Agent
protocol (A2A), so other agents can work with it. Python bridges bring in
decisions that people make in LangGraph, Pydantic AI, LlamaIndex, AG2 and
Google ADK. `chap-server` gives reviewers a desk, `chap-code-gate` puts every
commit a coding agent makes in front of a person, and `chap-analytics` reads
logs back as tables, ledgers and charts.

From 0.3.6, [`workspaces/`](./workspaces/) holds a guide to designing a
workspace for a job, with a design for each kind of workspace that runs on
both coordinators.

[CEP-001](./ceps/CEP-001.md), written with the EMILIA Protocol project, lets a
review decision carry a digest of the content it settles. The coordinator
checks the digest, so the log shows exactly what the person approved. Both
coordinators implement it. People outside Brightbeam have also contributed
fixes and integration notes.

### What still needs work

| Gap | What it means today | Milestone |
|---|---|---|
| The governance documents describe bodies that have not formed | GOVERNANCE.md gives decisions to a steering committee and working groups that do not exist yet, and lets only that committee amend the document. | 0.3 |
| Two descriptions of the messages | core/SPEC.md describes the JSON-RPC messages both coordinators send. Parts of SPECIFICATION.md describe a different message shape. | 0.4 |
| No protocol version on requests | A client cannot ask which revision a coordinator speaks, and the log does not say which rules applied to an entry. | 0.4 |
| The chain is optional and covers part of an entry | A profile or an option switches the chain on. An entry's sequence number and arrival time sit outside the hash. | 0.4 |
| The log does not name the task a call made | An entry for `task.create` holds the call that was sent. The id the coordinator gave the task appears in later entries only, so a reader has to work out which task each call made. ([#202](https://github.com/BrightbeamAI/chap/issues/202)) | 0.4 |
| Conformance levels that nobody can meet | The levels in SPECIFICATION.md §17 require methods that are specified and still unbuilt. | 0.4 |
| The format of participant names is unsettled | CHAP names participants with URIs such as `human:alice@example.org`. The `service` prefix is registered as a URI scheme for another purpose, and [RFC 7595](https://www.rfc-editor.org/rfc/rfc7595) discourages general-purpose names. | 0.4 |
| Two lists of Core methods | core/SPEC.md and the catalogue list different methods as Core. | 0.5 |
| No maturity labels | Every profile name ends in `/1.0`, and none says how stable it is. | 0.5 |
| A new profile cannot be tried in the open | A workspace may advertise only the profiles in the catalogue. | 0.5 |
| Safe retries cover one method | `task.create` is the one method that takes an idempotency key. A client that retries another call after a timeout cannot tell whether the first attempt took effect. | 0.5 |
| An asynchronous store can lose a call it was given | A failed write to a synchronous store is answered as failed. With an asynchronous store the call has been answered already. | 0.5 |
| No written patent commitment | GOVERNANCE.md §5.4 says that CHAP should be implementable royalty-free. The patent policy it refers to has yet to be written. | 0.5 |
| Specified methods still unbuilt | Closing a workspace, exporting a log and redacting an entry have no implementation yet. | Decided in 0.5, closed in 0.6 |
| Joining is open by default | A workspace can ask for invitations, and only an admin grants the admin role. Without `join_policy: "invite"` anyone may join, and the coordinators do not enforce most of the permission scopes the specification names. | 0.6 |
| A refusal does not prove who sent the call | It names the member the call claimed to come from. | 0.6 |
| One organisation maintains CHAP | Every maintainer works for Brightbeam. | 0.6 |
| Testing covers part of the protocol | The fuzzer leaves out modes and the SCITT profile. The harness covers Core and review, and runs against servers built on both coordinators. | Starts in 0.4, closed in 0.7 |
| One team wrote every implementation | Both coordinators and every package come from Brightbeam. | Starts in 0.7, closed at 1.0-rc |
| No outside security review yet | The code for canonical JSON, signing, the chain, admission and keys has had no external review. | Reviewed in 0.7, closed at 1.0-rc |
| Known security limits | Anyone who can read the log can read its content. Ed25519 signatures would not withstand a future quantum computer. A key revoked in one workspace stays valid in others unless the deployment passes the revocation on. | After 1.0, as Draft profiles |

## Workspaces

Different jobs need different kinds of workspace, and
[the guide](./workspaces/README.md) describes the kinds met so far. Writing
its designs showed what people already do with the methods CHAP has, and where
the protocol falls short.

CHAP adds to Core only in an extraordinary case and reuses what exists before
it adds a profile. Each need below was put to that test, and none of them calls
for a new profile today. People can meet every one with the methods CHAP has,
most often through a task with an agreed `kind`. All but one also point at a
small change to something that is already in the protocol. Every row is open.
If your work shows that one needs more than this, say so on an issue labelled
`track:workspaces`, or write the CEP.

| What a workspace needs | How to do it today | What the protocol may still need | Milestone |
|---|---|---|---|
| To say who may do what | The owner records a charter as a task of kind `charter`. | The coordinator could check each decision against the roles a charter names. This belongs with the rules on who may join and act. | 0.6 |
| To let an agent work with fewer checks as its record grows | A reviewed task of kind `licence`, which the program that hands out the work reads. | A mode ceiling for one agent and one kind of task, in the `modes` profile, so the coordinator enforces what people agreed. | 0.5 |
| To carry a decision out in another system once | An approval that names the exact content, a task under an idempotency key, and a result that reports what the other system shows. | An approval that expires, in the `review` profile. | 0.5 |
| To learn later whether a decision was right | A task of kind `outcome` that names the task it tests. | One standard way for an entry to refer to another, and the task's id in the entry that made it. | 0.4 |
| To keep what has been judged | A task of kind `judgement`, a vote, or the reason given with a decision. | Nothing so far. A store of judgements is a program that reads the log. | |
| To try a change on past work | A workspace with a `shadow` ceiling, whose tasks name the entries they replay. | A workspace opened from an exported log, once 0.6 gives logs a format for export. | 0.7 |
| To show another organisation part of a log | The `audit-scitt` profile, with a receipt for each entry. | Checkpoints that prove a chosen entry is in the log without showing the rest. This belongs with the export format. | 0.6 |

The guide's designs grow with these changes. When 0.5 lets a workspace
advertise a profile that is still being tried, a design can switch it on, and
its users can say how it went before the profile is accepted.

## What 1.0 promises

CHAP 1.0 is a set of promises to the people who build on CHAP, run it and
audit it. Each promise comes with a check, and 1.0 ships when every check
passes.

| | Promise | How it is checked |
|---|---|---|
| 1 | The specification describes the messages. One description covers the message format, the audit entry and the chain formula, and it matches what the coordinators produce. | The build validates recorded traffic from both coordinators, the harness and the fuzzer against the published schemas. |
| 2 | Every request says which CHAP it speaks. A coordinator refuses a version outside its range and lists the versions it supports. The log keeps the declaration, so it shows which rules applied to each entry. | Kit tests cover the declaration, the refusal and the way a client finds the versions. |
| 3 | Stable parts keep their contract for all of 1.x. Core, every Stable profile and every Stable binding keep their methods, parameters, results, error codes and states. A Stable part can be deprecated with a migration path and at least twelve months' notice, and removed only in 2.0. A part with an active security risk and no fix can be removed after ninety days' notice. | A build step compares each release with the one before and fails on a breaking change that is not marked. The previous release's kit runs against the new release. |
| 4 | Every requirement has a test. Each MUST, SHOULD or similar requirement in Core and the Stable profiles maps to a kit test, or to a recorded reason why it cannot be tested. | The traceability files are complete, and the kit report shows the coverage of each section. |
| 5 | Implementations written apart work together. Coordinators from separate teams pass the kit for Core and the review profile, and at least one team is outside Brightbeam. A log exported by any of them verifies with the others' verifiers. | The kit reports and a recorded interoperability run are public. |
| 6 | Someone independent has checked the security claims. The review covers canonical JSON, signing, the chain, admission and authorisation, key rotation and revocation, patches and restoring from storage. | A report or summary is public. Every high or critical finding is fixed, and every other finding is fixed or published with a mitigation. |
| 7 | The governance documents describe how decisions are made. Maintainers come from at least two organisations. From 0.4, every change to Core or a Stable profile has an accepted CEP, apart from editorial changes. | MAINTAINERS.md, the CEP index, the decision records and the licence files agree. |
| 8 | The specification and the code ship together, with a kit release, a changelog and migration notes under one tag. | The build enforces a release checklist. |

The promise covers Core and every Stable profile and binding. A profile at
Candidate or Draft can ship beside 1.0 and keep maturing. HTTP is the binding
the kit tests for 1.0. The MCP and A2A bindings can reach Stable once the kit
runs over them, and the WebSocket, server-sent events and message broker
bindings stay Draft until both coordinators implement them. The framework
bridges and `chap-analytics` keep separate version numbers and say which
specification versions they read.

## The milestones

### 0.3: The documents match the code

Every document describes what CHAP does today.

What is left is the process around the documents. The maintainers rewrite
GOVERNANCE.md and CONTRIBUTING.md to describe how decisions are made now.
GOVERNANCE.md §8 lets only a steering committee amend it, and none has formed,
so the rewrite is adopted once, through a CEP with the twenty-one-day comment
period §8 sets.

- [x] 0.3.0 is tagged and published, and its changelog lists every breaking
      change with a migration.
- [x] The documents agree with the coordinators, apart from the gaps that
      later milestones close.
- [x] SECURITY.md is the one threat model the specification points to.
- [x] The `audit-scitt` profile cites the SCITT architecture, RFC 9943.
- [x] The A2A adapters implement A2A 1.0, planned for 0.5 and shipped in
      0.3.5.
- [x] A guide to workspaces has a design for each kind, tested on both
      coordinators.
- [ ] GOVERNANCE.md and CONTRIBUTING.md describe the process in use.
- [ ] CEP-001 is accepted.
- [ ] The CEPs for the message format, versioning and the chain are open for
      comment.
- [ ] The external security reviewer and the funding for the review are
      agreed.

### 0.4: One message format and one audit chain

The message format is settled, every request carries a version, and the chain
covers a whole entry.

- One CEP adopts the JSON-RPC 2.0 form that core/SPEC.md §2 describes across
  the whole specification. It covers requests and responses, the CHAP fields
  inside `params`, the signature and request ids. A new schema describes the
  format, and the build checks recorded traffic against it.
- The same CEP sets one rule for choosing a signing key. A coordinator judges
  revocation and expiry by its clock, and uses the sender's timestamp only to
  choose the key. The CEP also gives each kind of error an HTTP status and
  says which errors a client may safely retry.
- A coordinator that skips a parameter it does not know can leave a caller
  believing something was checked. The CEP chooses between refusing every
  unknown parameter and letting a sender mark the ones a coordinator must
  understand.
- Each request declares its protocol version, as requests in MCP do. A refusal
  lists the versions a coordinator supports, and `workspace.describe` reports
  them. Until 1.0 a request with no declaration is served under the
  workspace's version. From 1.0 the declaration is required.
- A CEP decides whether every workspace keeps a chain from its first entry as
  part of Core, and what the hash covers. The entry gains the ids that the
  coordinator gave to what the call made
  ([#202](https://github.com/BrightbeamAI/chap/issues/202)), and a standard
  way to refer to another entry. If the formula changes, each entry records
  which formula applies to it, so logs written under earlier versions keep
  verifying.
- The format of participant names is settled, because every stored log carries
  it.
- SPECIFICATION.md §9.2.1 lets an artefact's `instance_id` come from its content
  hash or equal the artefact's `id`, and a reader cannot tell which it is
  holding. The release keeps one of the two.
- A conformance claim names the specification version, Core, the profiles and
  the kit version, and attaches the kit's report. This replaces the levels in
  SPECIFICATION.md §17.
- A build step compares the catalogue, schemas and error tables with the last
  release and fails on a breaking change the changelog does not list. Each
  release measures how fast entries are added and verified.
- The implementer's guide starts, and the maintainers approach people who
  might build a second coordinator.

Finished when

- [ ] The CEPs on the message format, versioning and the chain are accepted,
      and the format of participant names is decided.
- [ ] The specification and core/SPEC.md describe what the coordinators do,
      and the message schema validates all harness and fuzzer traffic from
      both.
- [ ] Both coordinators record and check the version declaration, and the kit
      tests it.
- [ ] The entry for a call names what the call made.
- [ ] Logs stored under 0.2 and 0.3, refusal entries included, verify with the
      0.4 coordinators from their first chained entry.
- [x] The harness runs against both coordinator packages.
- [ ] The breaking-change check and the release checklist run in the build.

### 0.5: Every part says how settled it is

Each method, profile, binding and error code carries a maturity level, and
Core has one list of methods.

- A CEP sets out five maturity levels, what it takes to move between them, a
  twelve-month deprecation period and naming rules for profiles written
  outside this repository. See
  [How parts of CHAP mature](#how-parts-of-chap-mature).
- A workspace can advertise a profile that is still being tried, under a name
  that says so, when its operator switches this on.
- core/SPEC.md and the catalogue agree on a single list of Core methods. The
  catalogue grows to produce the specification's method tables and the
  parameter types in both coordinators.
- One CEP decides each method that is specified and still unbuilt. Methods for
  admission, key discovery, export, checkpoints, redaction or closing a
  workspace stay as Draft until they are built. The rest are removed unless
  someone shows a deployment that needs one.
- Every method that changes state accepts an idempotency key, so a client can
  retry after a timeout and get one result.
- A CEP decides whether a coordinator must store a call before it answers.
  Storage gains tests for crashes and restarts.
- The `modes` profile gains a ceiling for one agent and one kind of task, and
  the `review` profile an approval that expires, if the discussion under
  [Workspaces](#workspaces) bears them out.
- The milestone decides whether 1.0 delivers notifications or leaves delivery
  to each deployment.
- A written royalty-free patent commitment is in place before outside
  implementers commit to building.
- A CEP settles how many independent implementations 1.0 needs.
  CONTRIBUTING.md asks for three today.

Finished when

- [ ] The CEPs on stability, on unbuilt methods and on independent
      implementations are accepted.
- [ ] Every catalogue entry, profile, binding and error-code range carries a
      level, and the build fails on one without.
- [ ] core/SPEC.md and the catalogue give the same list of Core methods.
- [ ] The catalogue produces the specification's method tables and both
      coordinators' parameter types.
- [ ] Every method is built in both coordinators or marked Draft.
- [ ] The decisions on retries, storage and notifications are built in both
      coordinators.
- [ ] The patent commitment is published.

### 0.6: Who may join and act

A workspace decides who joins it, in which role and what they may do, and its
log can be taken to another coordinator and checked there.

- A CEP defines who may join a workspace and who grants roles, how a
  participant's name binds to an authenticated caller or to a signature, and
  the permission each method needs. It decides how far the coordinator
  enforces a charter.
- The same CEP limits how fast one member can add refusals and says what a
  refusal proves once names bind to authenticated callers.
- Logs gain an export format that carries the entries and the key history a
  verifier needs, checkpoints that can prove one entry without showing the
  others, a way to find the keys of live participants, and an offline
  verifier in each implementation.
- A CEP says how redaction works alongside verification, and what personal
  data participant names and reviewers' reasons carry.
- The fuzzer sends copies of signed calls already on the log.
- A written path leads from contributor to maintainer, and a maintainer from a
  second organisation joins, chosen for sustained contribution.

Finished when

- [ ] The admission CEP is accepted.
- [ ] Admission and authorisation work the same way in both coordinators, with
      tests.
- [ ] Every method kept in 0.5 is built in both coordinators, with kit tests.
- [ ] A log exported by either coordinator verifies with the other's offline
      verifier, redacted entries included.
- [ ] A maintainer from a second organisation has joined.

### 0.7: Tested from outside

Anyone can test an implementation, someone outside Brightbeam has done so, and
an external review has checked the security.

- The harness becomes a packaged kit that tests any CHAP endpoint over HTTP,
  writes a machine-readable report and carries the specification's version.
  Runs over MCP and A2A follow.
- Each requirement maps to a kit test or to a recorded exclusion with its
  reason, in the format MCP uses for its conformance tests. Core and the
  `review`, `security-signed` and `control` profiles come first.
- The build compares both coordinators' canonical JSON with at least one
  independent implementation of RFC 8785.
- Fuzzing extends to the message parser, to `modes` and to the SCITT profile,
  with property-based tests for canonical JSON, patches and the state
  machines.
- The external security review runs on the code that 0.6 completes, so its
  findings arrive before the feature freeze.
- Someone who has never read the reference code tries the implementer's guide.
- Clients from one implementation drive a coordinator from another at the
  first interoperability event, and each verifies the logs the others export.
- A rehearsal can open from an exported log.
- CHAP's reviews and questions are mapped to the A2A extension for requests to
  people and to AG-UI interrupts. This work runs beside the milestone and
  leaves its checks unchanged.

Finished when

- [ ] Traceability covers Core and the `review`, `security-signed` and
      `control` profiles in full, and the kit reports full coverage for them
      against both coordinators.
- [ ] Canonical JSON matches the independent implementation on every shared
      test vector.
- [ ] The fuzzer covers `modes` and the SCITT profile.
- [ ] At least one implementer outside Brightbeam has run the kit and
      published the report.
- [ ] The first interoperability event has run and its results are public.
- [ ] The security review has delivered its findings.

### 1.0-rc: Freeze and verify

From the first release candidate, only fixes and clarifications land in Core
and the profiles proposed as Stable. The reviewer checks the fixes to the
security findings, a second interoperability event runs, and a verification
period of at least sixty days tests the whole. Its length and its checks are
published with the first release candidate.

Finished when

- [ ] The independent implementations that 0.5 asks for pass the kit for Core
      and the review profile, and logs verify across implementations.
- [ ] The security review is complete, with no high or critical finding open.
- [ ] Every issue labelled `1.0-blocker` is closed.
- [ ] The verification period has run its full length with no breaking change.
- [ ] Maintainers come from at least two organisations, and a succession plan
      says what happens when one steps down.
- [ ] The decision on CHAP's long-term home is published.

### 1.0: Release

1.0 ships when every check under [What 1.0 promises](#what-10-promises)
passes. One tag carries the specification, the schemas, both coordinators, the
kit, the traceability report, migration notes from 0.x and the summary of the
security review.

### After 1.0

Minor releases add profiles, and move a Candidate to Stable after one minor
release at Candidate. Draft profiles for encrypted log content,
quantum-resistant signatures and key revocation across workspaces follow, with
a WebSocket binding in both coordinators. The SCITT profile moves up once it
adopts SCRAPI, the transparency service API from the Internet Engineering Task
Force (IETF), and has run against transparency services from more than one
operator. An Internet-Draft could describe the audit chain and its SCITT
mapping, if IETF review would help adopters.

## How parts of CHAP mature

![The five maturity levels in order, which are Draft, Candidate, Stable, Deprecated and Removed, with what it takes to move from each level to the next.](docs/img/roadmap-maturity-levels.svg)

Every method, profile, binding and error code carries one of five levels. A
parameter takes its method's level unless its schema says otherwise.

| Level | What it means | What can change |
|---|---|---|
| Draft | Proposed, and possibly built. | Anything, through a CEP, in any minor release. A Draft part can be removed. |
| Candidate | Design complete, built in both coordinators and covered by the kit. | Breaking changes through a CEP only, listed under "Breaking" in the changelog. |
| Stable | Covered by the 1.x promise. | Additions only. |
| Deprecated | Still works, with a published migration path. | Removal after at least twelve months. A Stable part is removed only in a major release, apart from the security exception in promise 3. |
| Removed | Gone from the current revision, and documented in the last revision that had it. | Nothing. |

A part moves from Draft to Candidate with an accepted CEP, a build in both
coordinators, a kit test or recorded exclusion for every requirement, and a
complete profile document.

It moves from Candidate to Stable after one full release cycle with no
breaking change, complete kit coverage, and use outside Brightbeam by an
implementation or by a deployment that reports back. For 1.0 that cycle is the
release candidate period. A part that affects security also needs the external
review.

Deprecation takes a CEP that names the part, the reason, the migration path and
the earliest removal. The catalogue, the specification and a public register
of deprecations then say so. Any replacement reaches Stable before the part it
replaces is deprecated.

These levels are proposals for 1.0, and milestone 0.5 decides each one.

| Part | Proposed level at 1.0 | Condition |
|---|---|---|
| Core | Stable | Required for 1.0. Its method list is settled in 0.5. |
| HTTP binding | Stable | The binding the kit tests for 1.0. |
| `review/1.0` | Stable | Required for 1.0, after CEP-001 is accepted. |
| `security-signed/1.0` | Stable | The integrity claims rest on it. |
| `control/1.0` | Stable | Traceability complete at 0.7 and no behaviour change during the release candidate. Candidate otherwise. |
| `handoff/1.0`, `whisper/1.0`, `deliberation/1.0`, `modes/1.0`, `routing/1.0` | Candidate | Traceability complete before the first release candidate. Draft otherwise. |
| `audit-scitt/1.0` | Draft | Waits for SCRAPI to be published. |
| `identity-oidc/1.0`, `identity-vc/1.0` | Draft | The coordinators offer verification hooks, and each deployment supplies the verifier. |

## Version numbers

### Before 1.0

- A minor release (0.3, 0.4 and so on) may break things. Its changelog lists
  every breaking change under a "Breaking" heading with a migration.
- A patch release brings an implementation into line with the specification
  or corrects documentation. A change to what the specification requires is a
  minor release.
- Every package carries the same version. It starts with the specification's
  minor version, so packages 0.3.x implement specification 0.3.

### From 1.0

- The specification follows Semantic Versioning. 1.x releases add, and 2.0
  removes.
- Profiles have separate version numbers. A workspace advertises profile
  versions, and the profile gate matches the major version. A workspace
  advertising `review/1.1` therefore serves a client written for `review/1.0`.
- A breaking change to a Stable profile takes a new major version, such as
  `review/2.0`. A workspace can advertise it beside `review/1.x` while clients
  move across.
- Packages have separate version numbers, and each package states the
  specification versions it implements.
- Security and defect fixes land on the latest 1.x minor release.

## Tracks of work

The work runs in seven tracks. Each roadmap issue carries a track label, so you
can follow the parts you care about.

![Seven tracks of work, which are workspaces, protocol, engineering, conformance, security, governance and ecosystem, with the main piece of work for each from 0.3 to the release candidate.](docs/img/roadmap-tracks.svg)

| Track | What it looks after |
|---|---|
| `track:workspaces` | Designs for the workspaces people run, and what those designs need from the protocol. |
| `track:protocol` | New capability arrives as a profile at Draft, and an addition to Core makes its case in a CEP. Logs written under earlier versions keep verifying. |
| `track:engineering` | Each specification release ships with its packages and a kit release under one tag. The adapters follow MCP and A2A as they move, and stored logs carry across versions with every entry intact. |
| `track:conformance` | Every conformance claim cites a kit report, and traceability files tie each requirement to a test. |
| `track:security` | One threat model carries the specification's version. Private reporting continues, advisories follow fixes, and fixes land on the latest minor release. |
| `track:governance` | The governance documents describe the process the maintainers follow, and the maintainer team grows beyond one organisation. |
| `track:ecosystem` | CHAP works alongside MCP, A2A, AG-UI and SCITT. |

## How decisions are made

![How a change becomes part of CHAP. Raise it, write a CEP, discuss it during the comment period, build it and pass the conformance tests, decide with the reasons on record, then release it with a changelog and migration notes.](docs/img/roadmap-how-a-change-lands.svg)

Protocol decisions rest with the maintainer named for them in MAINTAINERS.md.
From 0.4, a change to the message format, a method, a profile, a maturity level
or a deprecation needs a CEP, and an editorial change needs one maintainer's
approval. Comment periods last fourteen days for a change to Core and seven for
a change to a profile. GOVERNANCE.md sets thirty days for a change to Core
today. A CEP can be accepted only after a working implementation passes the
conformance tests. A security fix may ship first and be recorded in a CEP
afterwards. Every CEP, accepted or rejected, keeps its decision and its
reasons.

A working group forms once a topic draws contributors from more than one
organisation. The steering committee forms once at least three organisations
ship implementations or run CHAP in production. Until then the maintainers
publish each decision with its reasons, as GOVERNANCE.md asks of the committee.

CHAP stays open source whoever hosts it. It can stay in the Brightbeam
organisation under this governance, or join a vendor-neutral foundation with
Brightbeam as one of its maintainers. The decision is published with the
release candidate.

## Where CHAP fits

![Where CHAP fits. A coordinator runs workspaces and keeps their logs. AI agents and tools reach it through MCP, other agents through A2A, five agent frameworks through Python bridges, and people and front ends over HTTP. chap-analytics reads the log, and transparency services register SCITT statements for its entries.](docs/img/roadmap-where-chap-fits.svg)

CHAP records the work that agents share with people and services. It sits
beside the protocols that agents already use.

| Protocol | How CHAP works with it | What comes next |
|---|---|---|
| [MCP](https://modelcontextprotocol.io/specification/2026-07-28) | A coordinator can run as an MCP server, so an agent opens tasks, asks for reviews and reads the log as tools. It answers the 2026-07-28 revision and the handshake versions before it. | CHAP's version declaration follows MCP's, so a client that speaks both handles versions the same way. |
| [A2A](https://a2a-protocol.org/latest/specification/) | A coordinator can run as an A2A 1.0 agent. | A2A is trying an [extension](https://github.com/a2aproject/experimental-ext-elicitation) through which an agent asks a person for input. CHAP's reviews and questions are requests of that kind with a recorded decision, and 0.7 maps them to it. |
| [AG-UI](https://docs.ag-ui.com/concepts/interrupts) | Nothing yet. | AG-UI 1.0 defines interrupts for front ends. The mapping in 0.7 lets a front end raise a CHAP decision and send back the answer. |
| [SCITT](https://www.rfc-editor.org/rfc/rfc9943) | The `audit-scitt` profile builds a statement for each entry and hands it to a transparency service through a hook that each deployment supplies. | [SCRAPI](https://datatracker.ietf.org/doc/draft-ietf-scitt-scrapi/), the transparency service API, is approved and waiting to be published. The profile adopts it once it is. |
| Agent payments | Nothing yet. AP2 (the Agent Payments Protocol) and Verifiable Intent define signed credentials for what a user authorised an agent to do in a payment. | A note compares them with a signed CHAP decision once CEP-001 is accepted. |

CHAP also takes practices from other projects. Its deprecation period and
traceability format come from MCP, its maturity levels from OpenTelemetry, and
its verification period from CloudEvents. After A2A's 1.0 release two of its
SDKs wrote different canonical JSON for the same document
([a2aproject/A2A#2122](https://github.com/a2aproject/A2A/issues/2122)), and
that is one reason CHAP will check its canonical JSON against an independent
implementation.

## Open questions

The table gives the maintainers' current leaning and the milestone that settles
each question. Each is decided through a CEP, open for comment like any other.

| Question | Current leaning | Settled in |
|---|---|---|
| Should every workspace keep a hash-linked chain as part of Core? | Yes, from the first entry, with the hash covering the whole entry under a versioned formula. The cost is one hash for each entry. | 0.4 |
| Where does a request declare its version? | Inside `params`, so the log records it. An HTTP header may repeat it, and the `params` value decides. | 0.4 |
| How should a coordinator treat a parameter it does not know? | The sender lists the parameters a coordinator must understand, as the `crit` header does in JSON Web Signatures ([RFC 7515](https://www.rfc-editor.org/rfc/rfc7515#section-4.1.11)). | 0.4 |
| Which of the needs under [Workspaces](#workspaces) call for a change to the protocol? | Small changes to what exists, and no new profile. | 0.4 to 0.6 |
| How many independent implementations does 1.0 need? | Two coordinators written separately, with the two reference coordinators counting as one, and a verifier written outside Brightbeam. CONTRIBUTING.md asks for three today. | 0.5 |
| Who may join a workspace, and in which role? | An admin grants any role above the default, joining stops creating workspaces, and a participant's name binds to the authenticated caller or to a signature. | 0.6 |
| Where should CHAP live in the long term? | A vendor-neutral foundation, with Brightbeam as one of its maintainers. | 1.0-rc |
| Should CHAP keep its name? | Review the name before any IETF submission or move to a foundation. CHAP is also the name of an older network authentication protocol, [RFC 1994](https://www.rfc-editor.org/rfc/rfc1994). | 1.0-rc |

## How to take part

- Bring a workspace you run. Open an issue labelled `track:workspaces` with the
  job it is for and what CHAP made hard, or send its design.
- Comment on a CEP, or write one. Proposals within the current milestone are
  reviewed first.
- Pick up an issue. GitHub milestones hold the work, the track labels sort it,
  and `1.0-blocker` marks what the release depends on.
- Build an implementation in any language. Run the conformance harness against
  it, then add it to [IMPLEMENTATIONS.md](./IMPLEMENTATIONS.md) with the
  report.
- Join an interoperability event from milestone 0.7.
- Report a security issue privately, as [SECURITY.md](./SECURITY.md)
  describes.
