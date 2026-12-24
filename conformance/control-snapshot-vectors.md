# Canonical control.snapshot conformance vectors

`control-snapshot-vectors.json` fixes the exact answer to `control.snapshot`
in each of its cases (issue #148). Both coordinator test suites replay the
same envelopes with deterministic ids, a deterministic clock and the audit
chain on, and compare the entire response, content hash included, and the
chain head with the file. Nothing is normalised first, so a missing field or
a different nesting fails.

The cases cover the default selection, each slice alone, all five slices
together, Unicode labels, omitted empty fields, excluded cancelled tasks and
the few fields kept of a member or a task. The projections were checked
independently, and the hashes as SHA-256 over compact UTF-8 JSON with sorted
keys, which is canonical here because every object key is ASCII and every
number is a safe integer.

Run the vectors and the snapshot lifecycle tests:

```bash
npx tsx --test packages/coordinator/tests/snapshot_conformance.test.ts
python -m pytest -q packages/coordinator-py/tests/test_snapshot_conformance.py
```

The usual test commands of both packages run these files too. The lifecycle
tests cover every terminal task state, a response kept apart from live
state, a rollback followed by another change, a restart on the store, and
records from older stores. The differential fuzzer also sends snapshots and
rollbacks. An empty `include` is refused with `-32602`, as is an empty
`what_to_restore` on `control.rollback`, and the `control_empty_list` tests
cover both.
