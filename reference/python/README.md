# CHAP reference (Python)

This directory holds a minimal HTTP server, a demo client and an
override-analytics tool. They are built on the `chap-coordinator` Python
package, which implements CHAP Core and every profile.

## Install

From this directory, in a clone of the repository:

```bash
pip install -e ../../packages/coordinator-py
```

Signed envelopes (`security-signed/1.0`) need the `crypto` extra:

```bash
pip install -e "../../packages/coordinator-py[crypto]"
```

## Run

```bash
# Terminal 1: start the server
python server.py
# CHAP reference (Python) on http://127.0.0.1:8080/chap
# Profiles: core/1.0, review/1.0, whisper/1.0, deliberation/1.0,
#           handoff/1.0, control/1.0, routing/1.0, modes/1.0

# Terminal 2: run the demo client
python client.py
```

The client runs the workflow of `reference/core-plus-review/client.ts`. Two
participants join, one task is created, a person overrides the draft with a
diff, a rationale and tags, and the client reads the audit log.

## Analytics

After you have run the client or a real workload, aggregate the override
patterns:

```bash
python analyze_overrides.py wsp_support_triage
```

The tool prints a tag histogram, a breakdown by `intent_preserved` and the top
reviewers. The most common tags show what to revise next in the prompt, on the
evidence of the log.

## Conformance

The server speaks the same JSON-RPC 2.0 wire format as the TypeScript
reference. Run the conformance harness against it:

```bash
cd ../../conformance/harness
npx tsx harness.ts --url=http://127.0.0.1:8080/chap
```

## Server options

```bash
python server.py --port 9000             # custom port
python server.py --host 0.0.0.0          # listen on all interfaces
python server.py --core-only             # advertise only core + review
python server.py --require-signatures    # enforce security-signed/1.0
```

The server answers under `127.0.0.1`, `localhost` and `[::1]` on its port, and
under the `--host` it listens on. If a proxy in front forwards another name,
add that to `CHAP_ALLOWED_HOSTS`, a comma-separated list of `host:port` names.
A request under any other name is refused with 421, one from a page on another
origin with 403, and a POST that is not `application/json` with 415
(SPECIFICATION.md §14.3).
