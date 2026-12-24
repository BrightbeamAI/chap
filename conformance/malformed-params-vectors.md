# Malformed-params conformance vectors

`malformed-params-vectors.json` holds calls whose params have the wrong type
or shape, each with the answer both coordinators give. The differential
fuzzer (`differential/fuzz.py`) found every case. It sends each method a
param that is missing, null or of another type, and compares the two
coordinators' answers, and their state, after every call.

Each case once divided the two coordinators, in one of three ways:

- One refused the call and the other failed on it. Python could not look a
  list or an object up in a dict, and raised, where TypeScript's Map found
  nothing and refused the call. Some Python handlers changed state and then
  raised, so the change stayed and the call was not recorded.
- They read one value differently. JavaScript reads `[]` and `{}` as true
  and Python reads them as false, so `request_revision: []` asked for a
  revision in one and declined the task in the other. `Number()` and
  `float()` each read strings the other refuses.
- They worded one refusal differently. A value written into a message reads
  as `undefined` in one language and `None` in the other, or as
  `[object Object]` and `{'a': 1}`.

Each case replays `setup` with deterministic ids and a deterministic clock,
sends one envelope and expects `response`. A case under `refused` changes
nothing but the log, where a refusal marked `recorded` adds its entry
(SPECIFICATION §10.1) and the rest add none. A case under `accepted` first
sends the calls in `before`, if it has any. Each `note` says how the two
disagreed.

Run them:

```bash
npx tsx --test packages/coordinator/tests/malformed_params_vectors.test.ts
python -m pytest -q packages/coordinator-py/tests/test_malformed_params_vectors.py
```
