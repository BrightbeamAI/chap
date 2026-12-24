# Governance

> This document describes the structure CHAP intends for standards-track
> promotion. No Steering Committee or Working Group exists yet. Today the
> maintainers listed in [MAINTAINERS.md](./MAINTAINERS.md) review and merge
> changes and run releases, and protocol decisions rest with the maintainer
> named there. Where the two documents differ, MAINTAINERS.md describes
> current practice.

The Collaborative Human-Agent Protocol evolves under the rules below. They are
part of CHAP, and section 8 says how to amend them.

---

## 1. Charter

CHAP exists to standardise the verbs that people, agents and services use to
collaborate on shared work, in a way that composes with
[MCP](https://modelcontextprotocol.io) and [A2A](https://a2a.dev).

Its scope is the wire format, methods, profile catalogue, schemas and
conformance criteria. Agent frameworks, workflow engines, UI conventions and
business policy are out of scope.

Five principles apply, in order of priority:

1. Core stays minimal, and adding to it requires an extraordinary case.
2. A new profile must explicitly justify not using an existing standard (see
   [`RELATIONSHIP-TO-OTHER-STANDARDS.md`](./RELATIONSHIP-TO-OTHER-STANDARDS.md)).
3. No change is accepted that would only work in one vendor's stack.
4. A breaking change comes with a migration and is listed under "Breaking" in
   the changelog. From 1.0, a breaking change to a
   [Stable](./ROADMAP.md#how-parts-of-chap-mature) part takes a new major
   version.
5. Specifications, schemas, reference code, conformance suites, meeting notes
   and decision records are all public by default.

---

## 2. Roles

### 2.1 Editors

The Editors maintain the specification text, schemas and reference
implementation. They merge approved changes, run releases and moderate the
discussion forum. There are typically two or three Editors at any time.

The Steering Committee appoints Editors for renewable twelve-month terms, and
`MAINTAINERS.md` lists the current ones.

Editors implement consensus, and they do not make protocol decisions alone.

### 2.2 Steering Committee

Five to nine people sit on the Steering Committee, drawn from organisations
that ship production CHAP deployments or implementations. The Committee
ratifies major decisions, appoints Editors, manages intellectual-property
rights (IPR) and the licence, and acts as the final arbiter on disputes.

The existing Committee nominates people for its seats, and a majority vote
confirms them. At least three seats MUST be filled by people not employed by
the largest contributor organisation, so that no single party can unilaterally
direct the protocol.

### 2.3 Working Groups

Specific topic areas (security, audit, identity and profiles) may form Working
Groups, each with a separate meeting schedule and mailing list. Working Groups
propose changes and make recommendations, and they do not ratify.

### 2.4 Contributors

Anyone who files an issue, opens a pull request or takes part in discussion is
a contributor. The barrier to entry is low, and the bar for changes accepted
into the specification is high.

---

## 3. Change process

Every substantive change follows this lifecycle. Each step has a clear output
and a clear decision-maker.

```
  Idea           Discussion       Proposal         Implementation     Adoption
   │                 │               │                   │               │
   ▼                 ▼               ▼                   ▼               ▼
  Issue ──────► Discussion ────► CEP draft ────► Reference impl ────► Spec merge
              (any forum)     (CHAP Enhancement
                                 Proposal)
```

### 3.1 Issues

Any contributor may file an issue describing a problem, an ambiguity or a
feature request. An Editor triages issues weekly and labels each one:

- `clarification` where the specification text needs refining, with no
  semantic change.
- `bug` where the specification says something that does not work in practice.
- `enhancement-proposal` for a substantive addition, which needs a CEP.

### 3.2 CEP: CHAP Enhancement Proposal

A CEP is a structured document that proposes a substantive change, with these
sections:

| Section            | Content                                              |
|--------------------|------------------------------------------------------|
| Title              | `CEP-N: short title`                                 |
| Status             | Draft / Active / Accepted / Rejected / Withdrawn     |
| Author(s)          | Names and affiliations                               |
| Abstract           | One paragraph                                        |
| Motivation         | Why this matters and what problem it solves          |
| Specification      | Concrete wire-level details                          |
| Compatibility      | What breaks and how to migrate                       |
| Reference impl     | Link to a working implementation                     |
| Rationale          | Why this design was chosen over the alternatives     |
| Existing standards | What existing standard, if any, this maps to         |
| Security           | Threats introduced, mitigated or unchanged           |
| Open questions     | Known unresolved items                               |

Submit a CEP as a pull request that adds `ceps/CEP-NNN.md`. An Editor assigns
the number and triages the proposal.

### 3.3 Discussion period

Every CEP enters a public discussion period of at least fourteen days, during
which anyone may comment. If there is a relevant Working Group, it meets at
least once. The Steering Committee tracks the discussion and does not decide.
After the discussion the author revises the CEP and marks it Active.

### 3.4 Reference-implementation requirement

No CEP can be Accepted without a working reference implementation that passes
the conformance tests for the relevant profile. This requirement is not
negotiable, and speculative specification text is not accepted.

The implementation may live in [`reference/`](./reference/) for a change to
Core, or in any contributor's repository, linked from the CEP, for a change to
a profile.

### 3.5 Acceptance

Each kind of change has a threshold:

- One Editor approves an editorial change or a clarification.
- A change to Core needs a super-majority (≥ ⅔) of the Steering Committee with
  no veto, after a thirty-day public-comment period.
- A new profile needs a simple majority of the Steering Committee with no
  veto, after a fourteen-day public-comment period.
- A profile revision needs a simple majority of the Working Group that owns
  the profile, or of the Steering Committee where there is none, after a
  seven-day public-comment period.

Steering Committee decisions are public, recorded with vote tallies and signed
by the chair.

### 3.6 Rejection and withdrawal

A rejected CEP remains in the repository with the status Rejected and a brief
rationale, so that the same proposal is not litigated again. A fresh CEP on
the same topic requires new arguments.

The author of a CEP may withdraw it at any time.

---

## 4. Versioning

[ROADMAP.md, section "Version numbers"](./ROADMAP.md#version-numbers), sets
the rules. Three of them apply before 1.0:

- A minor release may break things. The changelog lists each breaking change
  under a "Breaking" heading, with a migration.
- A patch release brings an implementation into line with the specification or
  corrects documentation. A change to what the specification requires is a
  minor release.
- Every package carries the same version, which starts with the specification's
  minor version.

From 1.0, the specification follows
[Semantic Versioning 2.0](https://semver.org), and profiles and packages have
separate version numbers.

A workspace lists the profiles it serves, with their versions, in the
`profiles` field of `workspace.describe`.

---

## 5. Intellectual property and licensing

### 5.1 Specification licence

The CHAP specification text is licensed under Creative Commons Attribution 4.0
(CC BY 4.0), and [LICENSE-SPEC.md](./LICENSE-SPEC.md) lists the files that are
specification text. Anyone can implement, redistribute or extend CHAP without
permission.

### 5.2 Code licence

Reference implementations and conformance code are licensed under the
[Apache License 2.0](./LICENSE), which includes an explicit patent grant.

### 5.3 Contribution terms

By submitting a pull request, a contributor agrees that the contribution is
licensed under the same terms as the file being modified. Those terms are CC
BY 4.0 for the specification text listed in LICENSE-SPEC.md and Apache 2.0 for
every other file. For substantive changes the Editors may request a Developer
Certificate of Origin (DCO) sign-off.

### 5.4 Patents

The Steering Committee commits to CHAP being implementable royalty-free.
Contributors implicitly grant a patent licence for any patents that read on
their contributions, under the Apache 2.0 patent grant for code and a similar
good-faith commitment for specification text. A formal IPR policy mirrors the
W3C Royalty-Free Patent Policy in spirit.

---

## 6. Disputes

When two contributors disagree on a substantive technical point:

1. They discuss it in the open and treat the disagreement as technical input.
2. If it is still unresolved after fourteen days, the relevant Working Group,
   or the Editors where there is none, issues a non-binding recommendation.
3. If it is still unresolved after another fourteen days, the Steering
   Committee makes a binding decision by majority vote.
4. A contributor who feels a decision was made in bad faith may request an
   open review by the full Steering Committee at its next scheduled meeting.
   The review is recorded publicly.

Disputes about conduct follow the enforcement process in
[`CODE_OF_CONDUCT.md`](./CODE_OF_CONDUCT.md).

---

## 7. Forks

CHAP is a public draft licensed under CC BY 4.0 and Apache 2.0, and anyone may
fork it. Three constraints apply if you do:

1. Use a name clearly distinct from CHAP.
2. Do not claim conformance with CHAP unless you pass the conformance suite.
3. Submit changes back upstream if they should be part of CHAP.

---

## 8. Amending this document

A change to this document goes through the CEP process like any other
substantive change, with two additional requirements:

- The public-comment period is twenty-one days, against the usual fourteen or
  thirty.
- Acceptance requires explicit super-majority approval from the Steering
  Committee.
