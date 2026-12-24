# Contributing to CHAP

The Collaborative Human-Agent Protocol (CHAP) is intended to be an open,
vendor-neutral standard. Contributions of any size are welcome, from a typo
fix or a clearer example to a test vector, a transport binding or a
substantive proposal for the next draft.

> The Editors named below are the maintainers listed in
> [MAINTAINERS.md](./MAINTAINERS.md), which describes how decisions are made
> today. No working group is active yet.

---

## Local development

The repository is an npm workspace. After cloning it, run:

```bash
# Install everything (TS workspace + Python packages).
npm install
pip install -e packages/coordinator-py
pip install -e packages/chap-langgraph

# Build the TS packages in dependency order (required before typecheck
# in any downstream package, because each package's exports map points
# at dist/).
npm run build

# Then any of these from the repo root:
npm test                                     # all TS test suites
npm run typecheck                            # all TS packages
npm run check:schemas                        # method-catalogue drift
python3 -m pytest packages/coordinator-py/   # Python reference
python3 -m pytest packages/chap-langgraph/   # langgraph bridge

python3 -m unittest discover -s start-here/tests   # the starter
node --test start-here/tests/render.test.mjs       # the reviewer surface
```

The starter in `start-here/` is tested with `unittest`, and the Python
packages with pytest. [`START_HERE.md`](./START_HERE.md) promises a new
developer that Python 3.10 and a clone are the only prerequisites, and tests
that needed a `pip install` would break that promise.

Each TypeScript package publishes from `dist/`, so a package that depends on
another through a local `file:` link needs the other's `dist/` to exist.
`npm run build` from the repository root builds them in the right order.
Before a package is published, its `prepublishOnly` script runs the typecheck,
tests and build, and the coordinator's checks the schemas first.

---

## 1. Ways to contribute

| Kind                              | Process                                                |
|-----------------------------------|--------------------------------------------------------|
| Typo or editorial fix             | Pull request directly                                  |
| New worked example                | Pull request directly                                  |
| New transport binding             | CEP (see below)                                        |
| New method or namespace           | CEP (see below)                                        |
| Breaking change to envelope or identity | CEP and working-group review                     |
| Security-sensitive change         | See [SECURITY.md](./SECURITY.md), and do not open a public issue |
| New conformance test vector       | Pull request directly                                  |
| New integration document          | Pull request directly                                  |

---

## 2. Proposal format: CHAP Enhancement Proposals (CEPs)

For a substantive change, write a proposal with:

1. A title and a one-sentence summary.
2. The motivation, with the problem it solves and who is asking.
3. The detailed design, with wire-level specifics, schema deltas and error
   codes.
4. Backwards compatibility, with what breaks and the migration path.
5. Security considerations, with the impact on threats and on key handling.
6. The alternatives, with the reason this design was chosen over them.
7. Open questions.

Submit the CEP as a pull request that adds `ceps/CEP-NNN.md`, and an Editor
assigns the number. [`ceps/CEP-001.md`](./ceps/CEP-001.md) is a worked
example. [`GOVERNANCE.md`](./GOVERNANCE.md) defines the required sections in
§3.2 and sets the comment periods in §3.3 and §3.5.

Proposals are reviewed in a public forum and require rough consensus of the
working group before they merge into a draft.

---

## 3. What is in scope

These are in scope:

- The wire format and its evolution.
- The identity and signing model.
- The method catalogue and error codes.
- Transport bindings.
- Composition with MCP, A2A, OIDC and other open standards.
- Reference implementations in additional languages.
- Conformance tests, test vectors and interoperability tooling.
- Deployment patterns and worked examples.

These are out of scope:

- Extensions specific to a vendor or a product. Vendors are welcome to layer
  other protocols on top of CHAP, but the core specification will not encode
  vendor-specific semantics.
- UI conventions. CHAP defines a wire format and a method catalogue, and no
  user interface.
- Business processes. CHAP supplies the mechanism and leaves policy to the
  organisations that use it.

---

## 4. Style

In specification prose:

- Use the RFC 2119 terms (MUST, SHOULD, MAY, MUST NOT, SHOULD NOT) in
  normative sections only. Avoid them in tutorials and explanatory material.
- Write in the active voice. "The coordinator verifies the signature" is
  better than "the signature is verified by the coordinator".
- Show a wire example whenever you introduce a new field or method.
- Keep examples vendor-neutral. Use `example.org`, `example.com`, generic role
  names (`reviewer`, `triage-agent`) and scenarios that are recognisable
  without being proprietary.

In reference code:

- Treat the TypeScript and Python coordinators as peers. A change in behaviour
  goes into both.
- Write pure functions where possible. Side effects belong in transport and
  storage adapters.
- Depend on nothing beyond a JCS library, an Ed25519 library and a JSON Schema
  validator. Adding a dependency requires justification.

Write a diagram as a Mermaid block in the page that uses it, and start it with
the theme block of the diagrams in [ARCHITECTURE.md](./ARCHITECTURE.md), which
stays legible at presentation scale and on a dark page. The figures and clips
in `docs/img` are drawn by the scripts in `docs/casts`. To change one, change
its script and run it.

---

## 5. Versioning and releases

Version numbers follow
[ROADMAP.md, section "Version numbers"](./ROADMAP.md#version-numbers). Before
1.0, a minor release may break things, and a patch release only brings an
implementation into line with the specification or corrects documentation.

If your change breaks an existing client or a stored log, say so in
[CHANGELOG.md](./CHANGELOG.md) under "Unreleased", with a migration. The
change ships in the next minor release, which lists it under "Breaking".

Releases are tagged `vX.Y.Z`. Every package carries that version, and CI
checks each place it is written with `scripts/check-versions.mjs`. To prepare
a release, run `node scripts/check-versions.mjs --set X.Y.Z`, then `node
packages/create-chap-app/scripts/released-copies.mjs`, which records the files
the last release's templates wrote so that `create-chap-app upgrade` can
recognise them.

[ROADMAP.md](./ROADMAP.md#what-10-promises) sets out what 1.0 requires. Until
a CEP settles the number in milestone 0.5, 1.0 needs at least three
independent, interoperable implementations that pass the conformance tests.

---

## 6. Code of conduct

This project follows the code of conduct in
[CODE_OF_CONDUCT.md](./CODE_OF_CONDUCT.md), which is adapted from the
Contributor Covenant 2.1 and says how to report a problem. Be kind, assume
good faith and disagree on the technical merits. Personal attacks, harassment
and vendor promotion are not welcome.

---

## 7. Licensing of contributions

CHAP has two licences. The specification text, listed in
[LICENSE-SPEC.md](./LICENSE-SPEC.md), is licensed under Creative Commons
Attribution 4.0 (CC BY 4.0). Everything else, including all code, is licensed
under the Apache License, Version 2.0 (see [LICENSE](./LICENSE)).

By contributing, you agree that your contribution is licensed under the
licence of the file it changes. The list in LICENSE-SPEC.md also decides the
licence of a new file. A new file in `profiles/` or `ceps/`, or a new
`conformance/*-vectors.md` file, is specification text, and any other new file
is under Apache 2.0.

If your contribution includes code or text under another licence, say so in
the pull request, name the licence and the source, and check that the licence
is compatible with that of the file the material joins.

For a substantive change, the maintainers may ask for a Developer Certificate
of Origin sign-off ([GOVERNANCE.md](./GOVERNANCE.md) §5.3).
