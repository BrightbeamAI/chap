# CHAP conformance test vectors

An implementation can check its signing, canonicalisation and
evidence-chain code against the inputs and outputs on this page. Anyone
with an Ed25519 and a SHA-256 library can regenerate the values.

The vectors cover:

1. Ed25519 signing, against RFC 8032 test vector 1, and a WebAuthn
   assertion that signs a request (§1a).
2. JCS canonicalisation of a sample CHAP envelope.
3. Review and audit behaviour, with the harness vectors `rv-09` to `rv-13`
   (§2a, §2c) and the `audit-scitt/1.0` vectors `av-01` to `av-05` (§2b).
4. Linkage of an evidence chain that both reference coordinators record
   (§3).

An implementation that matches the signing, canonicalisation and chain
vectors has a conformant cryptographic core.
[SPECIFICATION.md §17](../SPECIFICATION.md#17-conformance) describes the
conformance levels (Minimal, Recommended and the planned Full), and
[`conformance-checklist.md`](./conformance-checklist.md) holds the
checklist for each profile.

---

## 1. Ed25519 signing (RFC 8032 test vector 1)

This is the canonical Ed25519 test vector, and any correct
implementation MUST produce the listed signature.

```
SEED (private key seed, 32 bytes, hex):
  9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60

EXPECTED PUBLIC KEY (32 bytes, hex):
  d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a

MESSAGE TO SIGN: empty (0 bytes)

EXPECTED SIGNATURE (64 bytes, hex):
  e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b
```

CHAP encodes the signature in base64 and puts the algorithm and the key
id in front of it:

```
ed25519:test-vector-rfc8032:5VZDAMNgrHKQhuLMgG6CioSHfx645dl02HPgZSJJAVVfuIIVkKM7rMYeOXAc+bRr0lv18FlbviRlUUFDjnoQCw==
```

Your implementation conforms on this vector if the base64 in its
`ed25519:` tag decodes to the 64-byte signature above.

---

## 1a. WebAuthn assertion (ES256)

A key held by a browser's authenticator signs a request through WebAuthn
(`profiles/security-signed.md` §3). The vector uses this P-256 key, whose
private scalar is included so that anyone can sign the vector again:

```
PRIVATE SCALAR (hex):
  d634211b7a9f6c56f2fc88c363d7d47734b65aca3f4f5c0f433d34a0104192aa

JWK:
  {"kty": "EC", "crv": "P-256", "x": "CsYhYX2_Jqr0OdRW5ufv9GCHGOW14IP5YTd1Rn0aSWs", "y": "mi1Ydg9HoewqMjlM5wdMOCpW3sO2VHyhLT16qifo8sw", "alg": "ES256", "use": "sig", "webauthn": {"rp_id": "example.org", "origins": ["https://desk.example.org"]}, "kid": "-LdUidQD8kFF7ZtXCIeH_nSbH1gCzBDCGTwjM9uDwu8"}
```

The `kid` is the key's RFC 7638 thumbprint. The request is the
`task.create` under `accepted` in
[`webauthn-vectors.json`](./webauthn-vectors.json). Its challenge is the
base64url SHA-256 of the JCS form of the request without `sig`:

```
EUZDL93TLwGVPMpRVRvqEtJdEWarVRIJU4xoX2lFgXA
```

The authenticator returns this assertion:

```
authenticatorData (hex):
  bfabc37432958b063360d3ad6461c9c4735ae7f8edd46592a5e0f01452b2e4b50500000001

clientDataJSON:
  {"type":"webauthn.get","challenge":"EUZDL93TLwGVPMpRVRvqEtJdEWarVRIJU4xoX2lFgXA","origin":"https://desk.example.org","crossOrigin":false}

signature (DER, hex):
  3045022100e6daadfddf79831ada5415de7a164bd76908b0979539cd4b3ee6672ceb27e6f30220021ea28ae059eace0807ed45bc022e01c8f9ed61bcae758c75f99a256e424e0d
```

The tag carries the three parts, each unpadded base64url, after the key's
`kid`:

```
webauthn:-LdUidQD8kFF7ZtXCIeH_nSbH1gCzBDCGTwjM9uDwu8:v6vDdDKViwYzYNOtZGHJxHNa5_jt1GWSpeDwFFKy5LUFAAAAAQ.eyJ0eXBlIjoid2ViYXV0aG4uZ2V0IiwiY2hhbGxlbmdlIjoiRVVaREw5M1RMd0dWUE1wUlZSdnFFdEpkRVdhclZSSUpVNHhvWDJsRmdYQSIsIm9yaWdpbiI6Imh0dHBzOi8vZGVzay5leGFtcGxlLm9yZyIsImNyb3NzT3JpZ2luIjpmYWxzZX0.MEUCIQDm2q3933mDGtpUFd56FkvXaQiwl5U5zUs-5mcs6yfm8wIgAh6iiuBZ6s4IB-1FvAIuAcj57WG8rnWMdfmaJW5CTg0
```

A conformant Coordinator that requires signatures accepts the request, and
answers each case under `refused` in the same file with that case's
`-32070` message. The cases cover each check, a request changed after it
was signed, a `webauthn:` tag naming an Ed25519 key, and `ed25519:` tags
that name the WebAuthn key or encode a valid signature another way.

---

## 2. JCS canonicalisation

Ed25519 signs bytes, and one JSON object can be written as many different
byte strings. CHAP therefore signs and hashes one form of it, the JCS form
(RFC 8785), under these rules:

- Keys are sorted lexicographically, by UTF-16 code unit, at every
  nesting level.
- There is no insignificant whitespace.
- The text is encoded as UTF-8.
- Strings use minimal JSON escaping.
- Numbers are integers within the safe-integer range. Any other number is
  refused, so a fractional value travels as a decimal string
  (SPECIFICATION.md §5.2). `canonical-number-vectors.json` holds
  machine-readable cases.
- The signature is removed before canonicalisation for signing and put
  back afterwards. Both coordinators carry it in a top-level `sig`, and
  the envelope of SPECIFICATION.md §4.1, which the sample follows, in
  `evidence.sig`.

### Sample envelope

```json
{
  "chap": "0.2",
  "id": "01HZ9YWQ7K3X8M2V4N6P8R0T2A",
  "ts": "2026-05-17T09:00:00.000Z",
  "workspace": "wsp_test",
  "from": "human:alice@example.org",
  "to": "service:coordinator@example.org",
  "type": "notification",
  "method": "participant.heartbeat",
  "params": { "load": "0.42", "status": "ready" },
  "evidence": { "prev_hash": "sha256:0000000000000000000000000000000000000000000000000000000000000000" }
}
```

### Expected canonical form (exact bytes)

```
{"chap":"0.2","evidence":{"prev_hash":"sha256:0000000000000000000000000000000000000000000000000000000000000000"},"from":"human:alice@example.org","id":"01HZ9YWQ7K3X8M2V4N6P8R0T2A","method":"participant.heartbeat","params":{"load":"0.42","status":"ready"},"to":"service:coordinator@example.org","ts":"2026-05-17T09:00:00.000Z","type":"notification","workspace":"wsp_test"}
```

### Expected SHA-256 of the canonical bytes

```
sha256:d07ac6c9ca7a88ac8578b342ac9845875750e298b613f1cef768bece1a8faf51
```

A JCS implementation that produces those exact bytes and that exact hash
conforms on canonicalisation. If the hash differs and the bytes look
almost right, check these in order:

1. The order of the keys at every nesting level, especially in `evidence`
   and `params`.
2. Whitespace, of which there must be none.
3. The value of `load`, which is the string `"0.42"`, copied byte for byte.
   A JSON number `0.42` has no CHAP canonical form, and a Coordinator
   refuses a call that carries one with `-32602`.
4. The signature field, `evidence.sig` here, which must be absent during
   canonicalisation.

---

## 2a. Refusals that must leave state untouched

Four vectors cover the artefact digest, the open-review guard and the
reviewer set a required review is addressed to. `rv-09` checks that a
matching digest approves as normal. The other three check that a refused
call changes nothing, which is easy to get wrong in a handler that acts
before it refuses.

| Vector  | Sends                                                        | Expects                                   |
|---------|--------------------------------------------------------------|-------------------------------------------|
| `rv-09` | `decide.approve` with `approved_artefact_digest` equal to `sha256:` + SHA-256 over the JCS form of the artefact under review | approval proceeds, task `completed`       |
| `rv-10` | the same with a digest of different content                   | `-32074`, no decision takes effect, and the review stays open, so the reviewer can decide afterwards |
| `rv-11` | `review.request` on an open review carrying different content  | `-32014`, and then the identical artefact returns `amended: true` |
| `rv-12` | `task.complete` on a `review_required` task, then `decide.approve` from another agent | the completion opens a review, the agent's decision is refused with `-32011`, and a person the review was addressed to completes it |

`rv-10` decides again after the refusal, which catches a Coordinator that
let the refused decision take effect or closed the review.

---

## 2b. Verification coverage (`audit-scitt/1.0`)

Five vectors fix what `audit.verify_chain` may call a pass. A Coordinator
that did not evaluate part of the log has to say so, and an implementation
can easily report a pass with a smaller count beside it.

| Vector  | Sends                                                        | Expects                                   |
|---------|--------------------------------------------------------------|-------------------------------------------|
| `av-01` | `audit.verify_chain` on a workspace chained from creation     | `status: "verified"`, `ok: true`, `entries_unchecked: 0` |
| `av-02` | the same after `workspace.set_profiles` added `audit-scitt/1.0` to a workspace with existing entries | `status: "not_evaluated"`, `ok: false`, `reason: "unchained_prefix"`, `entries_unchecked` equal to the entries written before the enabling call |
| `av-03` | the same on a workspace that never enabled chaining           | `-32602`, a refusal that carries no verdict |
| `av-04` | the same after tampering with a covered entry                 | an error, because tampering is never downgraded to `not_evaluated` |
| `av-05` | `audit.verify_chain` with `from_seq` or `to_seq`              | `-32602`, because a narrowing range is refused and never widened to the whole log |

`av-02` matters most. `ok` must be `false` even though every covered entry
replayed cleanly, because the question was about the whole log. In every
verdict `entries_checked` plus `entries_unchecked` must equal
`entries_total`, and `ok` must be `true` only when `status` is `verified`.

The harness runs Core and `review/1.0` against reference servers that do
not enable `audit-scitt/1.0`, so unit tests in both coordinators cover
these five. `av-01`, `av-02`, `av-04` and `av-05` are in
`verify_coverage.test.ts` and `test_verify_coverage.py`, and `av-03` is in
`verify_chain_unchained.test.ts` and `test_verify_chain_unchained.py`. The
two coordinators answer them identically.

---

## 2c. Refused calls on the log

A Coordinator records a member's refused call under `request`, with an
`outcome`, and leaves a non-member's off the log (SPECIFICATION §10.1).
`refusal-record-vectors.json` pins the recorded entries and chain heads for
the two coordinator packages. Over HTTP, one harness vector reads back the
refusals of `rv-07` and `rv-08`:

| Vector  | Sends                                                        | Expects                                   |
|---------|--------------------------------------------------------------|-------------------------------------------|
| `rv-13` | `audit.read` with `filter: {task_id, outcome: "refused"}` for the task of `rv-07` and `rv-08` | one entry, with the `decide.approve` of the member the review did not name under `request`, no `envelope`, and `outcome` `{"status": "refused", "code": -32011}`. The non-member's attempt is absent |

---

## 3. Evidence-chain linkage

The chain is a sequence of entries. Each entry carries the chain head as it
stood before that entry, and the new head is the SHA-256 of the entry's
canonical record followed by that previous head.

```
entry[N].prev_hash = head before entry N   (sha256:0*64 for the first entry)
head after entry N = sha256( JCS(record[N]) || entry[N].prev_hash )
```

For an accepted call, `record[N]` is the envelope exactly as received, `id`
and any top-level `sig` included, except that a `participant.join` holds
the digest of any credential it carried (SPECIFICATION §5.4). For a recorded
refusal (SPECIFICATION §10.1), it is the object
`{"outcome": …, "request": …}`, and `refusal-record-vectors.json` pins
worked examples. An entry's `seq`, `arrived` and `made` are not part of the
record.

Every digest is `sha256:` followed by 64 lowercase hex characters.
`JCS(record[N])` is the canonical serialisation of the record, and
`prev_hash` is appended as its full UTF-8 string, prefix included. The
first chained entry, which SPECIFICATION §10.1 calls the genesis entry,
carries `sha256:` followed by 64 zeros as its `prev_hash`.

Both coordinators record the chain below for three accepted calls, the
`workspace.create` that makes a workspace with `audit-scitt/1.0` and two
`participant.join` calls. Each record is shown in its canonical form.

### Entry 0 (seq = 0)

```
record    = {"id":"req-1","jsonrpc":"2.0","method":"workspace.create","params":{"from":"human:alice@example.org","profiles":["core/1.0","audit-scitt/1.0"],"to":"service:coordinator@example.org","ts":"2026-05-17T09:00:00.000Z","workspace":"wsp_test"}}
prev_hash = sha256:0000000000000000000000000000000000000000000000000000000000000000

→ head after entry 0:
  sha256:110153f2ff7df935174bab8ddfe48a303920bec27deca0e55647cdacf3c0ea97
```

### Entry 1 (seq = 1)

```
record    = {"id":"req-2","jsonrpc":"2.0","method":"participant.join","params":{"from":"human:alice@example.org","to":"service:coordinator@example.org","ts":"2026-05-17T09:00:01.000Z","type":"human","workspace":"wsp_test"}}
prev_hash = sha256:110153f2ff7df935174bab8ddfe48a303920bec27deca0e55647cdacf3c0ea97

→ head after entry 1:
  sha256:77e0e38d2006c83645a1c8cb12abb401c4e109320fcf7b94a94753113e0cb19d
```

### Entry 2 (seq = 2)

```
record    = {"id":"req-3","jsonrpc":"2.0","method":"participant.join","params":{"from":"agent:triage-bot","to":"service:coordinator@example.org","ts":"2026-05-17T09:00:02.000Z","type":"agent","workspace":"wsp_test"}}
prev_hash = sha256:77e0e38d2006c83645a1c8cb12abb401c4e109320fcf7b94a94753113e0cb19d

→ head after entry 2 (the chain head, published as evidence_head):
  sha256:5d9e95b79b484be957f462d23ea61febcfa124146f3acae2e194878c0a750699
```

### Verification recipe

Check that the first chained entry's `prev_hash` is the zero head. Then,
for each i ≥ 1:

```
expected_prev_hash_at_i = sha256( JCS(record[i-1]) + entry[i-1].prev_hash )
assert entry[i].prev_hash == expected_prev_hash_at_i
```

Finally, the head after the last entry must equal the workspace's
`evidence_head`. A chain walker that reports the values above has verified
the linkage.

---

## 4. Reproducing these vectors

This short Python script regenerates §3:

```python
import hashlib

def h(s: str) -> str:
    return "sha256:" + hashlib.sha256(s.encode()).hexdigest()

# The canonical (JCS) form of each recorded envelope, as in section 3.
records = [
    '{"id":"req-1","jsonrpc":"2.0","method":"workspace.create","params":{"from":"human:alice@example.org","profiles":["core/1.0","audit-scitt/1.0"],"to":"service:coordinator@example.org","ts":"2026-05-17T09:00:00.000Z","workspace":"wsp_test"}}',
    '{"id":"req-2","jsonrpc":"2.0","method":"participant.join","params":{"from":"human:alice@example.org","to":"service:coordinator@example.org","ts":"2026-05-17T09:00:01.000Z","type":"human","workspace":"wsp_test"}}',
    '{"id":"req-3","jsonrpc":"2.0","method":"participant.join","params":{"from":"agent:triage-bot","to":"service:coordinator@example.org","ts":"2026-05-17T09:00:02.000Z","type":"agent","workspace":"wsp_test"}}',
]

prev = "sha256:" + "0" * 64  # the zero head
for seq, record in enumerate(records):
    head = h(record + prev)  # JCS(record) || prev_hash, as UTF-8
    print(f"seq {seq}: prev_hash {prev}")
    print(f"       head      {head}")
    prev = head
```

The script prints the heads in §3. An implementation that arrives at the
same heads has the hashing and linkage rules right.

---

## 5. What these vectors do not cover

These vectors check the cryptographic and structural primitives. They
cannot show that a Coordinator:

- enforces method-role authorisation
- handles step-up authentication correctly
- behaves correctly under concurrent writes
- enforces the mode ceiling and its policies end to end

Integration tests against a running deployment check those behaviours, and
the self-attestation template in
[`conformance-checklist.md`](./conformance-checklist.md) covers them.
