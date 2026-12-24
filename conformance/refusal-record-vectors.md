# Refusal-recording conformance vectors

A Coordinator records a member's refused call when it is a governed attempt,
and records no other refusal (SPECIFICATION §10.1).
`refusal-record-vectors.json` fixes which refusals reach the log and what
each entry holds. Both coordinator test suites replay the same envelopes
with deterministic ids and a deterministic clock. Each case sends one call
that is refused, and the suites compare the whole response, the length of
the log after it, the number of refusal entries on the log and the chain
head. Where the refusal is recorded, they also compare the last entry of the
log as text, so the order of its keys is pinned too.

A recorded refusal holds the call under `request`, with an `outcome` beside
it, and its chain link hashes `{"outcome": …, "request": …}`. The fixed chain
head pins those bytes. The Python suite also recomputes every head from the
entries with a canonicaliser written for the test, so the formula is checked
apart from either coordinator.

A case may carry `refused_setup`, a list of calls that are each refused.
They are sent after the first `refused_setup_at` setup envelopes, before the
rest of the setup runs. The signed cases carry a `sig` that neither
coordinator verifies, since the vectors do not require signatures and the
rules for a signed copy depend only on a signature being present.

These refusals are recorded, as examples of governed attempts:

- `control.pause` with `control/1.0` not advertised, where the gate refuses a
  privileged method with `-32601`.
- `decide.approve` by a member the review was not addressed to, `-32011`.
- `decide.approve` by the addressed reviewer with an artefact digest that does
  not match, `-32074` (CEP-001).
- `task.create` on a paused workspace, `-32063`.
- `whisper.answer` with an option that is an object, which is outside the
  option set, `-32022`. The message shows the option as JSON.
- An unsigned `decide.approve` identical to one refused and recorded
  earlier. An unsigned call is not compared with the log, so it is evaluated
  and refused again, and the second refusal is recorded too.

These refusals are not recorded, so a Coordinator that recorded every
refusal would fail:

- `whisper.ask` with `whisper/1.0` not advertised, where the gate refuses an
  ordinary method.
- A method that does not exist.
- `task.create` with invalid parameters, `-32602`.
- `control.pause` from a caller who is not a member.
- A method that does not exist, and a `task.create` with a number that is
  not an integer, each on a paused workspace. The request itself is checked
  before the pause, so they are refused `-32601` and `-32602`. The pause
  would have refused them `-32063`, which is recorded.
- A signed `decide.approve`, a copy of one refused and recorded earlier, sent
  after the review has been re-addressed to its sender. It is answered with
  the recorded refusal and `data.refused_at_seq`, and is neither evaluated nor
  recorded again.
- A signed copy of a `decide.approve` that took effect. It is refused
  `-32075` with `data.accepted_at_seq`, before anything else is evaluated.
  The refusal is not recorded, because its signer made the call once.

Run them:

```bash
npx tsx --test packages/coordinator/tests/refusal_record_vectors.test.ts
python -m pytest -q packages/coordinator-py/tests/test_refusal_record_vectors.py
```
