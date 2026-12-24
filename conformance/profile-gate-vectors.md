# Profile dispatch-gate conformance vectors

A Coordinator refuses a method when the workspace does not advertise the
profile that owns it (SPECIFICATION §15.4). `profile-gate-vectors.json`
fixes the exact answers on both sides of that gate. Both coordinator test
suites replay the same envelopes with deterministic ids and a deterministic
clock, and compare the entire response.

In half of the cases the gate refuses the call, with one case each for
`control/1.0`, `whisper/1.0`, `routing/1.0` and `audit-scitt/1.0`. Each
answers `-32601` with the message a Coordinator that never implemented the
method would give, and carries `data: {"profile": …, "advertised": [...]}`.

In the other half the call passes the gate. The method's handler then
refuses three of the four, and these cases test that its refusal can be told
from the gate's:

- `control.pause` with `control/1.0` advertised reaches the handler and is
  refused `-32602 Unknown task`.
- `control.pause` with `control/1.1` advertised does the same, because the
  gate matches the profile name and a later minor version breaks nothing.
- `workspace.describe` answers with the descriptor. A read is never gated.
- `participant.revoke_key` reaches the handler and is refused `-32071` for an
  absent key. The key lifecycle belongs to Core, so an operator can respond
  to a compromised key whatever the workspace advertises.

Run them:

```bash
npx tsx --test packages/coordinator/tests/profile_gate_vectors.test.ts
python -m pytest -q packages/coordinator-py/tests/test_profile_gate_vectors.py
```
