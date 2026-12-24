# Differential conformance fuzzer

CHAP has two reference coordinators, one in Python and one in TypeScript,
and the same calls must produce byte-identical results in both. The vectors
in `../canonical-number-vectors.json` and `../json-patch-vectors.json` check
that on hand-written cases. The fuzzer checks it on random ones, and on
whole sequences of envelopes.

## What it does

For each seed, `fuzz.py`:

1. Drives the Python reference (`chap_coordinator`) with a random sequence of
   calls, and records the concrete envelopes it sends. The coordinator mints
   the ids, so the sequence cannot be written in advance. Most calls are
   legal for the state the workspace is in. A share are calls the state
   refuses, and another share is malformed, with a param missing, null or of
   another type, for every method, or an envelope that is not a call at all.
   The seeds take five configurations by turns:

   | Configuration | What it sets up |
   |---|---|
   | `plain` | No signatures are checked. |
   | `signed` | The workspace advertises `security-signed/1.0`. Members sign with real Ed25519 keys, and rotate and revoke them. A share of the calls is unsigned, does not verify, names a kid the sender does not hold, or is signed with another member's key. |
   | `humans` | The same, under the signature policy `"humans"`. |
   | `oidc` | Signed, with a stub token verifier and a stub credential verifier in both references, and step-up enforced. People join with tokens that name them or another participant, and that bind their key, another key or none. |
   | `invite` | The workspace admits by invitation, and both references let only members read. |

   Every configuration meets the admin's `workspace.invite`, newcomers and
   address scopes joining, reviews opened on a null artefact or none and
   amended, and digits outside ASCII in review rules and patch paths.
2. Replays that exact sequence into the TypeScript reference (`replay.ts`) in
   a subprocess. The calls do not go over HTTP, so no serialisation layer
   masks or invents a difference.
3. Asserts that the two agree on every response, on the state each holds
   after every call, and on the audit-chain head. The chain head alone is not
   enough, because its hash covers the requests, and a response that differs,
   in the shape of an artefact for example, leaves it unchanged. The state is
   compared as a projection both sides produce, `project()` in `fuzz.py` and
   in `replay.ts`, so a handler that changes state and then refuses shows up
   even when both answers agree. The projections keep every null a client
   sent and every null the log holds. They leave out a null only in a field
   of the coordinators' records, which both read as a field left out, and
   keep a whisper's `default_if_lapsed`, whose null is a value. An answer of
   `-32603` from either reference fails the seed, because that code means a
   fault in the coordinator and every refusal has another.
4. Replays the sequence into both references again, each on a SQLite file,
   restarts each on its file, lapses every pending whisper and restarts each
   again. Each call writes only what it changed, so this checks that nothing
   was missed. A coordinator restarted on the file holds what the one that
   wrote it held, and the two files hold the same audit entries, those the
   lapses wrote after the restart included. Each reference then opens the
   file the other wrote, and must hold there what it holds on the file it
   wrote.
5. Replays the sequence into both references once more, each as two
   coordinators that share one SQLite file and take the calls between them.
   The store fails a share of the writes, reloads and version reads. Now and
   then the second coordinator takes the next call after the first has
   checked the store and before it writes. Both references must give every
   call the same answer, `-32603` with `data: {reason: "store"}` included,
   give `-32603` for nothing else, and leave files that hold the same entries
   and read as the same state.

Runs are reproducible. With deterministic ids and a deterministic clock, the
seed, the step count and the configuration determine a run, so a failing seed
reproduces its sequence exactly and the seeds are the regression corpus.

## Running

```bash
python conformance/differential/fuzz.py --seeds 200     # sweep seeds 0..199
python conformance/differential/fuzz.py --seed 42       # one seed
python conformance/differential/fuzz.py --seeds 50 --steps 60
python conformance/differential/fuzz.py --seeds 20 --config signed   # one configuration
python conformance/differential/fuzz.py --first 100 --seeds 50       # seeds 100..149
```

The fuzzer needs `npx tsx` on the path and `chap_coordinator` installed with
its crypto extra (`pip install -e 'packages/coordinator-py[crypto]'`),
because the signed configurations sign with real keys. CI runs a small fixed
set of seeds in the cross-language conformance job. Run a larger `--seeds`
sweep locally and nightly.

A failure prints the seed, the envelope index and the two responses, states
or chain heads that differ, which is enough to reproduce and minimise it by
hand. `--stats` prints how many calls of each method were sent and accepted.

Issue [#124](https://github.com/BrightbeamAI/chap/issues/124) tracks the
fuzzer.

## Snapshot coverage

The fuzzer sends `control.snapshot` with `include` omitted, empty or naming
slices, and later `control.rollback` with `what_to_restore` the same way.
Both coordinators refuse the empty lists (#152), and an empty
`accepted_task_ids` on `handoff.accept` (#151). The shared
[`control-snapshot-vectors.json`](../control-snapshot-vectors.json) fixtures
also pin exact wire responses, projections and hashes.
