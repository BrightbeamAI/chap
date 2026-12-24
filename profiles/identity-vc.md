# Profile: `identity-vc`

**Profile id:** `identity-vc/1.0` · **Depends on:** Core · **Pairs with:** `security-signed`

A clinician may have to show that a medical board has registered them. An
employer's sign-in cannot vouch for that, and a credential from the board
can. This profile binds participant identities to
[W3C Verifiable Credentials 2.0](https://www.w3.org/TR/vc-data-model-2.0/)
(VCs). Use it when identity claims are richer, or cross more organisations,
than OIDC tokens conveniently express, as with regulated professions,
cross-organisation credentials and supply-chain attestations.

CHAP introduces no identity protocol. This profile is the recommended way
to use W3C VCs with CHAP.

---

## 1. Standards reused

| Need                  | Standard                                                                |
|-----------------------|-------------------------------------------------------------------------|
| Credential format     | [W3C Verifiable Credentials Data Model 2.0](https://www.w3.org/TR/vc-data-model-2.0/) |
| Identifier            | [W3C Decentralized Identifiers (DIDs) 1.0](https://www.w3.org/TR/did-core/) |
| Presentation          | W3C Verifiable Presentations                                            |
| Suite for proofs      | Data Integrity Proofs, such as eddsa-rdfc-2022 and ecdsa-rdfc-2019      |

---

## 2. When to use VC over OIDC

| You need…                                                  | Use            |
|------------------------------------------------------------|----------------|
| Standard "who is this user in our IdP" identity            | `identity-oidc` |
| An attested professional or regulatory role, such as clinician | `identity-vc`   |
| A credential issued by a party other than the user's employer | `identity-vc`   |
| Cross-organisation identity with no shared IdP             | `identity-vc`   |
| Selective disclosure of credential fields                  | `identity-vc`   |

OIDC and VC can coexist in the same workspace, where some participants
present OIDC tokens and others present VCs.

---

## 3. The binding flow

```
Client (browser/app) generates Ed25519 keypair K
   │
   ▼
Client constructs a Verifiable Presentation containing one or more VCs,
       signed with K (proof of possession) plus the issuer's signatures
   │
   ▼
Client → Coordinator: participant.join with vc_presentation = VP
   │
   ▼
Deployment's verifier: checks issuer signatures, VC schema, holder
       binding; resolves the DID; returns pub(K) as cnf_jwk
   │
   ▼
Coordinator pins cnf_jwk as the participant's CHAP signing key
   │
   ▼
Client → Coordinator: CHAP messages signed with K (security-signed profile)
```

The Verifiable Presentation (VP) is the analogue of the OIDC ID token. The
deployment's verifier checks the VP, and the Coordinator pins the key the
verifier returns.

A Coordinator configured with a verifier (`verifyVc`, or `verify_vc` in
Python) adds this profile to every workspace it creates. A Coordinator with
none refuses a `workspace.create` or `workspace.set_profiles` naming the
profile (`-32602`). Once advertised, the profile is never removed
(`-32011`), so a workspace that says its people are verified keeps
verifying them (SPECIFICATION §6.5).

Where a verifier is configured and the workspace advertises this profile,
a join of type `human` MUST carry a `vc_presentation`, and is refused with
`-32410` otherwise. Where `identity-oidc/1.0` also applies, either a token
or a presentation will do. The Coordinator records the join with
`vc_presentation` replaced by `sha256:` and the hex SHA-256 of its JCS
form, so a presentation never reaches the chain.

---

## 4. Sample VP

```json
{
  "@context": ["https://www.w3.org/ns/credentials/v2"],
  "type":     ["VerifiablePresentation"],
  "holder":   "did:example:alice",
  "verifiableCredential": [
    {
      "@context": ["https://www.w3.org/ns/credentials/v2"],
      "type":      ["VerifiableCredential", "ProfessionalRoleCredential"],
      "issuer":    "did:example:medical-board",
      "validFrom": "2025-01-01T00:00:00Z",
      "credentialSubject": {
        "id":              "did:example:alice",
        "role":            "registered-clinician",
        "registrationNo":  "RC-2025-00481",
        "specialty":       "internal-medicine"
      },
      "proof": { "...": "issuer's data-integrity proof" }
    }
  ],
  "proof": {
    "type":              "DataIntegrityProof",
    "cryptosuite":       "eddsa-rdfc-2022",
    "verificationMethod": "did:example:alice#key-1",
    "proofPurpose":      "authentication",
    "challenge":         "<CHAP nonce>",
    "domain":            "chap-coordinator.example.org",
    "proofValue":        "..."
  }
}
```

The presentation's `proof` binds the holder to the CHAP signing key, which
`verificationMethod` identifies, and its challenge and domain prevent
replay. The deployment's verifier resolves the DID and returns the key as
`cnf_jwk`, which the Coordinator pins under its `kid` or, where it has none,
its RFC 7638 thumbprint.

Every key in the join's `jwks` MUST be the key `cnf_jwk` names, the same
`kid` and thumbprint, and a join bringing any other is refused with
`-32411`, "The join's keys are not the key the presentation binds". A
presentation that binds no key admits none that the join brings, so a new
person's join that carries `jwks` with such a presentation is refused with
`-32411`, unless an invitation pins those keys (SPECIFICATION §6.3.3).

A join under the name of an existing member is accepted with a presentation
only when the presentation's holder is the member's recorded holder. Any
other such join, including one for a member with no recorded holder, is
refused with `-32411`, and nothing about the member changes.

---

## 5. Participant URI

When `identity-vc` is in use, a Participant URI MAY use a DID authority:

```
human:alice@example.org      # OIDC-bound (typical)
human:did:example:alice      # DID-bound (VC)
```

The Coordinator does not compare the `vc_holder` it records with the
Participant URI. A deployment that needs a person's URI tied to the holder
admits people by invitation (`join_policy: "invite"`, SPECIFICATION
§6.3.3), or gives its verifier the URI out of band to check.

---

## 6. Selective disclosure

W3C VC supports selective disclosure (SD-JWT, BBS+). CHAP can carry
either:

- A full credential, with all claims visible.
- A selectively disclosed presentation, with only the claims the holder
  chose to reveal.

The Coordinator MAY require specific claims to be disclosed for specific
roles, such as "clinician role requires `registrationNo` to be disclosed".
A requirement like that is policy, which the protocol leaves to the
deployment.

---

## 7. Revocation

VCs use the standard W3C status mechanisms:

- Bitstring Status List, the W3C Recommendation that replaced StatusList2021
- An issuer-side revocation registry

The deployment's verifier checks the credential's status at presentation
time. The Coordinator SHOULD re-check periodically for long-lived sessions,
and a revoked credential MUST result in the participant being removed from
the workspace. Neither reference Coordinator does either yet (milestone
0.6).

---

## 8. Error codes

| Code      | Meaning                                                |
|-----------|--------------------------------------------------------|
| `-32410`  | The VP's signature failed verification, or a person's join carries no presentation where this profile applies (§3). |
| `-32411`  | Holder binding failed. A join under an existing member's name presents another holder, or the member has no recorded holder (§4). Or the join brings a key the presentation does not bind. |
| `-32412`  | The VC has been revoked.                               |
| `-32413`  | This workspace does not recognise the credential schema. |

This profile describes two further conditions that neither reference
implementation has built yet, so no code is assigned to them. One is an
issuer the workspace does not trust, and the other is a required credential
claim that was not disclosed. An implementation that meets either today
rejects the presentation as invalid (`-32410`). Assigning codes is left to
a revision of this profile.

Both reference Coordinators return `-32410` whenever the deployment's
verifier rejects a presentation, and `-32411` for the holder rule in §4 and
for a join's keys that the presentation does not bind.
`-32412` and `-32413` are allocated for the verifier's specific failures,
and neither Coordinator returns them today.

---

## 9. References

- [W3C Verifiable Credentials Data Model 2.0](https://www.w3.org/TR/vc-data-model-2.0/)
- [W3C DIDs 1.0](https://www.w3.org/TR/did-core/)
- [W3C VC Data Integrity 1.0](https://www.w3.org/TR/vc-data-integrity/)
- [IETF SD-JWT](https://datatracker.ietf.org/doc/draft-ietf-oauth-selective-disclosure-jwt/)

---

## 10. Composition notes

- With `security-signed`, the VP's `verificationMethod` binds the CHAP
  signing key.
- With `audit-scitt`, the issuer of a SCITT statement is the `issuer`
  parameter of `audit.submit_to_scitt`, which can be the holder's DID.
- With `identity-oidc`, the two profiles coexist, and the trust model
  decides which one suits each participant.
