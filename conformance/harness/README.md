# CHAP conformance harness

The harness runs the canonical CHAP test vectors against any CHAP endpoint
and reports which pass. It can also write an in-toto-compatible attestation
of the run.

## What it tests

The Core tests are mandatory. They check that the endpoint:

- refuses malformed JSON, a body that is not JSON-RPC, JSON that is no
  request (`null`, a number, a list) and an unknown method
- refuses, without reading it, a call that is not `application/json`, comes
  from another origin or names another host
- answers the seven Core methods (`workspace.describe`, `participant.join`,
  `participant.leave`, `task.create`, `task.update`, `task.complete` and
  `audit.read`)
- refuses illegal state transitions
- applies the `audit.read` filters
- refuses to assign a task to a non-member
- refuses a join by an address scope, one whose `type` its `from` URI does
  not name, one that claims the admin role, and one without the invitation a
  workspace asks for, which the test sets up with `workspace.create` and
  `workspace.invite`

The `review/1.0` tests are optional. Among other things they check that:

- `review.request` moves the task to `review_requested`
- `decide.override` applies the RFC 6902 JSON Patch and produces an override
  artefact, and the audit log keeps the diff, rationale, tags and policy_refs
- `abstain.declare` moves the task to `abstained` with a category
- `decide.reject` with `request_revision: true` returns the task to
  `in_progress`
- a required review opened by `task.complete` is addressed to people, and
  another agent can neither be added to it nor decide it
- the authors of the work, its assignee and its completer, cannot add
  themselves to a required review or decide any review of the work, a
  broadcast one included
- a task that holds a review completes only through a decision, so
  `task.update` cannot complete it and `task.complete` opens a new round
- a signed call that took effect is answered with `-32075` when it is sent
  again, and the copy is not recorded
- `review.acknowledge` is recorded once a round from a reviewer, and refused
  where no review is open, from the work's author, and a second time
- a member's refused decision is recorded on the log under `request`, with
  its `outcome`, and a non-member's is not

## Usage

```bash
npm install

# Test localhost (default   assumes a server on :8080)
npm test

# Test a remote endpoint
tsx harness.ts --url=https://my-chap.example.org/chap

# Core only (no profile tests)
tsx harness.ts --core-only

# Produce an in-toto conformance attestation
tsx harness.ts --attest > attestation.json
```

## Exit codes

| Code | Meaning                                       |
|------|-----------------------------------------------|
| `0`  | All selected tests passed.                    |
| `1`  | One or more tests failed.                     |
| `2`  | Harness error (network, invalid arguments).   |

## Attestation format

`--attest` prints a JSON document in the
[in-toto Statement format](https://github.com/in-toto/attestation/blob/main/spec/v1.0/statement.md),
whether the tests pass or fail:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [{ "name": "...", "digest": { "sha256": "..." } }],
  "predicateType": "https://chap.dev/conformance/v1",
  "predicate": {
    "timestamp": "2026-05-17T12:34:56Z",
    "passed": true,
    "profiles_attested": ["core/1.0", "review/1.0"],
    "tests": [...]
  }
}
```

The subject is the endpoint's URL with a digest of zeros. Put your
implementation's name and digest there, and add `checklist_uri` if you have
filled in the
[checklist](../conformance-checklist.md#sample-attestation-envelope). Then sign
the attestation (for example with
[`cosign`](https://github.com/sigstore/cosign)), and publish it as proof of
conformance.

## What this does not cover

The harness tests that an implementation behaves on the wire as the
protocol requires. It does not test:

- performance under a real workload
- security beyond the correctness of the protocol
- the cryptography of each profile, which needs long-lived test keys (see
  [`../test-vectors.md`](../test-vectors.md))

Production implementations should also run load tests, security reviews and
operational validation.
