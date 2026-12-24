# Store vectors

`store-vectors.json` holds one workspace as each coordinator writes it to a
store, after the same calls. Both coordinators write the same audit entries,
and keep the workspace's objects in different shapes:

| | TypeScript | Python |
|---|---|---|
| A collection | a list | an object keyed by id |
| A field with no value | left out | `null` |
| A history entry's sender | `from` | `from_` |
| The fields that belong to one kind of route decision | at the top, beside `kind` | in `extra` |

Several of the calls give a param as null, which gives it no value. The
TypeScript coordinator leaves such a field out of the store, and reads a
null as a field left out, so a restart on the store it wrote changes
nothing. A whisper's `default_if_lapsed` is the exception. It is required,
and null is the default a lapse applies and records, so both coordinators
keep it.

Each coordinator restores either shape. Both test suites replay `envelopes`
with deterministic ids, a deterministic clock and the chain on, and check
that the snapshot they reach is the vector for their language. They then
restore the vector of the other language, and check that it gives the same
state and carries on alike. The work's author is refused the review, a
person's approval completes it, and the chain heads agree. Each suite also
restarts on the store it wrote and holds what it held, and lapses the
whispers of either vector to the same entries, the null default included.

The differential fuzzer makes the same check both ways on every seed. Each
coordinator opens the SQLite file the other wrote and projects the state it
holds (`conformance/differential/README.md`).
