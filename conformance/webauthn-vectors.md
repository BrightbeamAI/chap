# WebAuthn signature vectors

`webauthn-vectors.json` is the shared fixture for WebAuthn signatures under
`security-signed/1.0` (`profiles/security-signed.md` §3). Both coordinator
test suites replay the same envelopes with deterministic ids and a
deterministic clock. `setup` creates a workspace that advertises
`security-signed/1.0` and joins two people, one with the vector's P-256
WebAuthn key and one with an Ed25519 key. The envelope under `accepted` is
signed with a WebAuthn assertion and takes effect. Each case under `refused`
fails one check and leaves the log as it was. It is answered with `error`,
which is `-32070` with the message the profile gives for that check.

`signature-altered`, `assertion-of-two-parts` and
`request-changed-after-signing` reuse the accepted assertion. The other
WebAuthn cases are signed afresh with the vector's key, so the check named is
the only one that fails. Among them are an assertion made in a cross-origin
frame or naming a `topOrigin`, authenticator data whose flags announce
attested credential data, extension data that is missing, data after the
counter with no extension flag, a backup state with no backup eligibility,
and client data nested past 64 levels.

The cases whose names begin `ed25519-` carry an `ed25519:` tag. In one the
tag names the WebAuthn key. In the others the member with the Ed25519 key
signs, and the tag spells a valid signature in base64url, without padding,
with whitespace, or with data after the padding.

`private_scalar_hex` is the WebAuthn key's private scalar, published so that
anyone can sign a further case. It is a test key and signs nothing else.
ECDSA signatures are randomised, so a case signed again differs in its
signature bytes and verifies the same way.

`conformance/test-vectors.md` §1a sets out the accepted assertion part by
part.
