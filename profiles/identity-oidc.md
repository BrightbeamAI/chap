# Profile: `identity-oidc`

**Profile id:** `identity-oidc/1.0` · **Depends on:** Core · **Pairs with:** `security-signed`

A person signs in with the identity provider their organisation already
uses, and joins the workspace with the OIDC ID token it issues. This
profile binds the participant to that token, and binds the person's CHAP
signing key (advertised in `security-signed`) to the session through the
token's `cnf.jwk` claim (RFC 7800).

CHAP introduces no identity protocol. This profile is the recommended way
to use OIDC with CHAP, and a deployment is free to use any OIDC flow that
produces a token suitable for the bindings below.

---

## 1. Standards reused (no reinvention)

| Need                       | Standard                                                                                          |
|----------------------------|---------------------------------------------------------------------------------------------------|
| Authentication             | [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)                  |
| Token-to-key binding       | [RFC 7800 `cnf.jwk`](https://datatracker.ietf.org/doc/html/rfc7800)                               |
| Step-up authentication     | OIDC `prompt=login`, `acr_values`, `auth_time`                                                    |
| Scope                      | OIDC / OAuth 2.0 scopes                                                                           |
| Discovery                  | OIDC Discovery / JWKS                                                                             |

---

## 2. The binding flow

```
Client (browser/app) generates Ed25519 keypair K
   │
   ▼
Client → IdP: OIDC authn request with cnf.jwk = pub(K)
   │
   ▼
IdP authenticates user (password, MFA, …)
   │
   ▼
IdP → Client: ID token containing cnf.jwk = pub(K), auth_time = T0
   │
   ▼
Client → Coordinator: participant.join with oidc_token = ID token
   │
   ▼
Coordinator: deployment's verifier checks the token; Coordinator pins cnf.jwk
   │
   ▼
Client → Coordinator: CHAP messages signed with K (security-signed profile)
```

The client generates the keypair locally, and the private half never leaves
the client, which sends the public half to the identity provider (IdP) in
the `cnf.jwk` request parameter, or its equivalent in the flow the IdP
supports. The IdP echoes the key back inside the ID token, and the
Coordinator pins it.

The client presents the ID token as `oidc_token` on `participant.join`, and
the deployment's verifier (`verifyOidcToken`, or `verify_oidc_token` in
Python) checks its signature, expiry and audience and returns the claims.
When the verifier rejects a token, the join is refused with `-32403`. The
Coordinator keeps `sub`, `auth_time` and `acr`, and pins `cnf.jwk` as the
participant's key, under its `kid` or, where it has none, its RFC 7638
thumbprint. It keeps `auth_time` in whole seconds, rounded down, and takes
a value that is not a finite number, `true` included, as no `auth_time`.

An identity provider that cannot put the key in `cnf.jwk` can still attest
it through the nonce. The client asks for the token with `nonce` set to the
key's RFC 7638 thumbprint (SHA-256 over `{crv, kty, x}` for an OKP key, or
`{crv, kty, x, y}` for an EC key, base64url without padding), and joins
with the key in `jwks`. Where the verified claims carry a nonce and no
`cnf.jwk`, the Coordinator pins the join's key whose thumbprint the nonce
is.

A token that carries `cnf.jwk` or a nonce names the one key its holder
signs with. Every key in the join's `jwks` MUST be that key, the same `kid`
and thumbprint, and a join bringing any other is refused with `-32404`,
"The join's keys are not the key the token binds". A token that names no
key admits none that the join brings, so a new person's join that carries
`jwks` with such a token is refused with `-32404`, unless an invitation
pins those keys (SPECIFICATION §6.3.3). Whoever takes a token from its
holder therefore cannot use it to register a different key.

Where a verifier is configured and the workspace advertises this profile, a
join of type `human` MUST carry an `oidc_token`, and is refused with
`-32403` otherwise. A person who joined with no token would sit unverified
in a workspace that says its people are verified. Where `identity-vc/1.0`
also applies, either a token or a presentation will do. Agents and services
join without a token.

Once advertised, the profile is never removed. A `workspace.set_profiles`
that leaves it out is refused with `-32011`, and one that adds it where no
verifier is configured is refused with `-32602` (SPECIFICATION §6.5).

A token binds only to the participant it belongs to:

- Where the token carries `chap_participant_uri`, it MUST equal the join's
  `from`.
- The token names a new member of type `human`. Either the token's
  `chap_participant_uri` is the join's `from`, or an admin's invitation for
  that URI names the token's `sub` as `oidc_sub` (SPECIFICATION §6.3.3). A
  provider vouches for its user, and only the token or an invitation says
  which participant that user is. Without this rule any user of the
  provider could take any name not yet taken.
- A join under the name of an existing member is accepted with a token only
  when the token's `sub` is the member's recorded subject. For a member
  with no recorded subject, the token's `chap_participant_uri` MUST name the
  member.

Any other join with a token is refused with `-32404`, and nothing about the
member changes. A join under an existing member's name that binds no key
and brings only keys the member does not hold is refused with `-32011`
(SPECIFICATION §6.3.2). The Coordinator compares `sub` alone, so a verifier
that accepts more than one issuer returns a `sub` unique across them, for
instance prefixed with `iss`.

The Coordinator records the `participant.join` call with `oidc_token`
replaced by `sha256:` and the hex SHA-256 of the token's UTF-8 bytes. The
token therefore never reaches the chain, where `audit.read` would return it
to any reader, and its holder can still match it to the entry.

---

## 3. Token shape

A CHAP-aware OIDC ID token looks like this:

```json
{
  "iss": "https://idp.example.org",
  "sub": "user-7f3c2a8e",
  "aud": "chap-coordinator-prod",
  "iat": 1747476000,
  "exp": 1747479600,
  "auth_time": 1747476000,
  "acr": "urn:example:authn:mfa",

  "email": "alice@example.org",
  "chap_participant_uri": "human:alice@example.org",

  "cnf": {
    "jwk": { "kty": "OKP", "crv": "Ed25519", "kid": "k-…", "x": "…" }
  }
}
```

CHAP binding requires `iss`, `aud`, `exp`, `sub`, `auth_time`, the signing
key in `cnf.jwk` or its thumbprint in `nonce` (SPECIFICATION §5.4), and
either `chap_participant_uri` or a Coordinator-side mapping from `sub` to a
CHAP URI. An admin's invitation naming the token's `sub` is such a mapping,
and a verifier can add `chap_participant_uri` to the claims it returns. A
person's first join whose token carries neither is refused with `-32404`,
and an agent's or a service's binds the token's `sub` to whatever `from` the
join names.

A token that binds no key verifies the person and gives them none to sign
with. A person's first join with such a token is refused with `-32404` where
it also brings keys that no invitation pins.

---

## 4. Step-up authentication

Where the Coordinator enforces step-up (`enforceStepUp`, or
`enforce_step_up` in Python), people and OIDC-bound members need a fresh
`auth_time`, from a recent sign-in, to call `control.*`,
`workspace.set_profiles`, `workspace.invite`, `participant.rotate_key` or
`participant.revoke_key`. A workspace created with `min_acr` also requires
the token's `acr` to equal it. The default window is 5 minutes, and the
workspace's descriptor publishes the value configured.

```
auth_time_age = now() - id_token.auth_time
if (privileged_method && auth_time_age > workspace.step_up_window_sec):
    return error(-32402, "step_up_required", { window_sec: ... })
```

The client recovers by presenting a fresh token with `participant.join` and
retrying the call. It usually gets that token with `prompt=login` at the
IdP. A member with no recorded subject can present a token only if the
token's `chap_participant_uri` names the member (§2). A member's refusal
with `-32402` is recorded (SPECIFICATION §10.1).

---

## 5. Scope and role

OIDC scopes do not directly map to CHAP roles. The pattern is:

1. The OIDC scope authorises the bearer to be a CHAP participant.
2. The workspace's policy decides what that participant can do.

One mapping might be:

```
OIDC scope            CHAP role        Permitted methods
─────────────────────────────────────────────────────────
chap.user              reviewer        decide.*, abstain.*, escalate.*
chap.user              drafter         task.*, message.*
chap.admin             admin           control.*, workspace.*
chap.audit             auditor         audit.* (read-only)
```

The mapping is specific to each deployment and lives in the workspace
policy file. The protocol provides only the hooks.

---

## 6. Service authentication

Agents and services, with nobody at a keyboard, authenticate in one of
these ways:

| Option                       | When                                                |
|------------------------------|------------------------------------------------------|
| SPIFFE SVID                  | Service mesh (recommended)                          |
| OAuth 2.0 client credentials | Direct API access                                   |
| mTLS with private CA         | Inside an organisation's network                    |

In all three, the workload's identity binds to its CHAP signing key through
the same `cnf.jwk` mechanism.

---

## 7. Logout

When a person logs out, the client sends `participant.leave`:

```json
{
  "method": "participant.leave",
  "params": {
    "workspace": "wsp_demo",
    "from":      "human:alice@example.org",
    "to":        "service:coordinator@example.org",
    "ts":        "2026-05-17T17:00:00Z",
    "reason":    "logout"
  }
}
```

The client SHOULD additionally discard the local private key on logout. The
Coordinator records the leave in the audit log, and declines further
messages purporting to come from the participant with the discarded key.

---

## 8. Error codes

| Code      | Meaning                                                  |
|-----------|----------------------------------------------------------|
| `-32402`  | Step-up authentication is required.                      |
| `-32403`  | The ID token is invalid (signature, expiry or audience), or a person's join carries no token where this profile applies (§2). |
| `-32404`  | The token does not bind to this participant. It names another participant, or no participant where a person joins for the first time and no invitation names its `sub`. Or a join under an existing member's name carries a token that is not for that member. Or the join brings a key the token does not bind (§2, §3). |
| `-32405`  | A required OIDC scope is not present. Allocated, and neither reference Coordinator returns it. |

---

## 9. References

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
- [RFC 7800. Proof-of-Possession Key Semantics for JWTs](https://datatracker.ietf.org/doc/html/rfc7800)
- [SPIFFE](https://spiffe.io), for service-to-service identity

---

## 10. Composition notes

- With `security-signed`, the OIDC binding pins which Ed25519 key the
  participant signs with.
- With `audit-scitt`, the issuer of a SCITT statement is the `issuer`
  parameter of `audit.submit_to_scitt`.
- With `control`, step-up is the gate for privileged operations.
