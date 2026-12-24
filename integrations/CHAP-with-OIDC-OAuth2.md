# CHAP + OIDC / OAuth 2.0

A reviewer opens the desk, signs in with the account they use for the rest of
their work, and approves a draft. CHAP then has to know who that person is and
which key signs for them. In CHAP 0.3.5 the answers come from OpenID Connect
(OIDC) and OAuth 2.0. The desk that a `create-chap-app` server runs signs the
person in at the organisation's OpenID provider, and the coordinator checks
the provider's ID token when the person joins, under the `identity-oidc/1.0`
profile.

CHAP works with any identity provider. It needs each participant who signs to
hold a signing key the workspace knows, and OIDC is how a person proves who
they are when that key is registered.

| Concern | How 0.3.5 answers it |
|---|---|
| Who is this person? | An ID token from the workspace's OpenID provider, checked at `participant.join`. |
| Which participant URI is theirs? | The one the token's `chap_participant_uri` names, or the one whose invitation gives the token's subject as `oidc_sub`. |
| Which key signs for them? | The key the token attests, which is its `cnf.jwk` or the key whose RFC 7638 thumbprint is its `nonce`. |
| Is a sign-in fresh enough for a privileged call? | `auth_time` against the workspace's step-up window, where the coordinator enforces step-up. |
| How do agents and services sign? | With keys they register when they join. Under the `"humans"` signature policy an agent member may call unsigned. |
| What may a member do? | What the workspace's rules let its role and type do. The token says who someone is, and grants nothing. |

---

## 1. A person signs in at the desk

The desk uses the authorisation code flow with PKCE (RFC 7636). It asks the
provider for a `nonce` that is the RFC 7638 thumbprint of the key it signs
with, so the ID token attests that key. The server redeems the code, and the
browser never does:

```mermaid
%%{init: {
  "theme": "base",
  "themeVariables": {
    "fontSize": "18px",
    "fontFamily": "Arial, Helvetica",
    "primaryColor": "#FFFFFF",
    "primaryTextColor": "#1A1A1C",
    "primaryBorderColor": "#1A1A1C",
    "lineColor": "#8A8580",
    "edgeLabelBackground": "#FFF8F2",
    "actorBkg": "#1A1A1C",
    "actorTextColor": "#FFFFFF",
    "actorBorder": "#1A1A1C",
    "actorLineColor": "#8A8580",
    "signalColor": "#1A1A1C",
    "signalTextColor": "#1A1A1C",
    "sequenceNumberColor": "#FFFFFF",
    "labelTextColor": "#1A1A1C",
    "noteBkgColor": "#FFE3D5",
    "noteTextColor": "#1A1A1C",
    "noteBorderColor": "#EA4700"
  }
}}%%
sequenceDiagram
    autonumber
    participant U as Person
    participant D as Desk (browser)
    participant S as CHAP server
    participant IdP as OpenID provider
    participant C as Coordinator

    rect rgb(255, 248, 242)
      D->>D: hold key K: a passkey, or a key kept in the browser
      D->>IdP: authorisation request: response_type=code,<br/>scope=openid email, state,<br/>code_challenge (S256), nonce = thumbprint(K)
      IdP->>U: authenticate (password, MFA, ...)
      IdP-->>D: redirect back with code and state
      D->>S: POST /api/oidc/token: code, code_verifier, nonce
      S->>IdP: token endpoint: code, code_verifier<br/>(and the client secret, where one is set)
      IdP-->>S: ID token
      S->>S: check the token, its nonce,<br/>and that it is for someone the config names
      S-->>D: the ID token
      D->>C: participant.join: type human,<br/>oidc_token, jwks = [pub(K)]
      C->>C: verify the token, check the URI,<br/>bind the key whose thumbprint is the nonce
      D->>C: each decision, signed with K
    end
```

1. The desk holds a signing key. Where `desk_signing` is `auto`, as in the
   production template, that is a passkey if the browser has one that verifies
   its user, and otherwise a key kept in the browser. Every key's `kid` is its
   RFC 7638 thumbprint.
2. The desk sends the browser to the provider's authorisation endpoint with
   `response_type=code`, the `openid` and `email` scopes, a `state`, a PKCE
   `code_challenge` (S256) and the key's thumbprint as the `nonce`. A
   thumbprint is SHA-256 over the key's required members, `{crv, kty, x}` for
   an Ed25519 key and `{crv, kty, x, y}` for a P-256 one, in base64url with no
   padding.
3. The provider sends the browser back with a code, which the desk posts to
   its server (`POST /api/oidc/token`) with the PKCE verifier and the nonce.
   The server redeems the code at the provider's token endpoint, with the
   client secret where the deployment has one, and the browser never sees the
   secret. It then checks the ID token as the join will, holds its nonce to
   the one the desk asked for, and gives the token to the desk.
4. The desk joins the person with the token and the key. The coordinator
   verifies the token, checks that it names this participant, and registers
   the key the token attests.

How to register the desk as a client at a provider, with notes for Google and
Microsoft Entra ID, is in the [production template's
README](../packages/create-chap-app/templates/production/README.md).

---

## 2. What the token binds

An ID token for the desk carries claims like these:

```json
{
  "iss": "https://login.example.org",
  "sub": "248289761001",
  "aud": "chap-desk",
  "exp": 1793433600,
  "auth_time": 1793430000,
  "acr": "urn:example:authn:mfa",
  "nonce": "kVhL2b8m4JpI8nQf3tq1jTq3wW8RcQ1hYbD0w2bKj5E",
  "email": "alice@example.org",
  "chap_participant_uri": "human:alice@example.org"
}
```

The server checks each token. It reads the provider's discovery document,
`<issuer>/.well-known/openid-configuration`, which must name the issuer
exactly, and the keys the provider publishes (`jwks_uri`). It accepts a JWT
signed with RS256, ES256 or EdDSA by one of those keys. The token has to carry
the issuer as `iss`, be issued to the desk's client id (`aud`, and `azp` where
it names one), be inside its validity window and name a subject. A token that
names a key the provider does not publish is refused, and the server fetches
the keys again for the next join, so a rotation at the provider costs one
refused join.

A token joins a person only as the participant it names, in one of two ways:

- `chap_participant_uri` names the participant. A provider that knows CHAP
  puts it in its tokens.
- The token's subject is the `oidc_sub` of an invitation to the workspace. A
  `create-chap-app` server gives each person in `chap.config.json` their
  `oidc_sub` the same way.

A token that names no one the workspace expects is refused, so an account at
the provider is not by itself a way in. When a token is for another
participant than the join's `from`, the join is refused with `-32404`. When a
person's join brings no token, or one that fails a check, it is refused with
`-32403`.

The token also binds the key it attests, and the join's keys must match it:

- A token with a `cnf.jwk` (RFC 7800) binds that key, under its thumbprint
  where it has no `kid`.
- A token with no `cnf.jwk` binds the one key of the join whose thumbprint is
  the token's `nonce`. The desk's sign-in attests its key this way, since a
  provider does not put a client's key in its tokens.

A join whose keys do not match what the token attests is refused, and a person
verified by a token never has a key registered on their word alone.

The log records the join with the token replaced by `sha256:` and the hex
SHA-256 of its UTF-8 bytes, so it never holds the token or the personal data
in it.

---

## 3. Signing a call

A signed call carries a top-level `sig`. For an Ed25519 key it is
`ed25519:<kid>:<signature>`, with the signature in base64 over the JCS
canonical form (RFC 8785) of the envelope without its `sig`:

```typescript
const canonical = canonicalize(envelopeWithoutSig);          // JCS
envelope.sig = `ed25519:${kid}:${base64(ed25519.sign(key, canonical))}`;
```

A passkey signs through WebAuthn, with the base64url SHA-256 of the same
canonical bytes as the challenge, and the tag
`webauthn:<kid>:<authenticatorData>.<clientDataJSON>.<signature>`. The
coordinator checks the signature against the key the `kid` names, which has to
be registered to `from` and still in force. It refuses a bad signature with
`-32070`, an unknown or rotated key with `-32071` and a revoked one with
`-32072`.

The workspace's signature policy says which calls must be signed. Under
`"all"` every call is signed, and under `"humans"` every call but those of
agent members. `participant.join` and `workspace.create` are exempt.

---

## 4. Step-up authentication

A coordinator can hold people to a fresh sign-in for privileged methods, which
are every `control.*` method, `workspace.set_profiles`, `workspace.invite`,
`participant.rotate_key` and `participant.revoke_key`. Step-up is enforced
where `enforceStepUp` is set (`enforce_step_up` in Python). A privileged call
from a person, or from any member bound to an OIDC subject, is then refused
with `-32402` when the `auth_time` of their latest verified token is missing
or older than the workspace's `step_up_window_sec`. That window is five
minutes by default, and `workspace.describe` publishes it. Where the workspace
sets a `min_acr`, the call is refused too when the token's `acr` differs from
it.

A person renews `auth_time` by signing in again and joining with the new
token. The `create-chap-app` servers do not turn step-up on.

---

## 5. Agents and services

Agents and services have no person at a browser, so they do not sign in as
above. Each signs with a key it registers when it joins, and the production
template gives its agent a key file. Under the `"humans"` signature policy an
agent member may call unsigned, and a service signs.

Where a deployment provisions workload keys from its identity infrastructure,
as a SPIFFE SVID or a certificate from a private CA, the join registers the
resulting key like any other. CHAP does not read those credentials.

---

## 6. What a member may do

The token says who a person is, and the workspace decides what they may do. A
member's rights come from their type and role under the coordinator's rules.
Only a person decides a task that requires review, nobody decides work they
authored, and the `admin` role is open only to the workspace's first member
and to those an admin's invitation names. No claim in a token grants a role.

---

## 7. Key rotation and loss

`participant.rotate_key` registers a new key, in a call signed with the old
one. The old key stays in the member's key history, so the calls it signed can
still be checked, and the coordinator refuses any new call signed with it.

`participant.revoke_key` ends a key. A member may revoke a key they hold, and
an admin anyone's. Its revocation is on the log, and the calls it signed
before then still verify.

A person who loses their only key, such as a browser key whose storage was
cleared, cannot sign the rotation. They sign in again with a new key, and the
join adds it to their membership because the token is for the same subject.
The lost key stays in force until they or an admin revoke it.

---

## 8. Signing out

The coordinator keeps no session, and a key stays the member's until it is
rotated or revoked, whatever happens at the provider. On the desk there is no
sign-out, and its server takes the ID token for reads, from a cookie, until
the token expires. A person who loses trust in a device revokes the key it
holds.

---

## 9. Personal data and the audit chain

The log records each call under the participant's URI, with the key's id and
the signature. With a person's membership the coordinator keeps their OIDC
subject, which `workspace.describe` reports, and the token's `auth_time` and
`acr`. Nothing else from the token is kept, and matching a URI to a person's
details is left to the deployment's records.

---

## 10. Recap

| Question | Answer in 0.3.5 |
|---|---|
| How does CHAP know who a person is? | An ID token from the workspace's OpenID provider, checked at `participant.join`. |
| How does the desk sign them in? | The authorisation code flow with PKCE, in which the server redeems the code. |
| Which key is theirs? | The token's `cnf.jwk`, or the join's key whose RFC 7638 thumbprint is the token's `nonce`. |
| Which URI is theirs? | The token's `chap_participant_uri`, or the one whose invitation gives the token's subject as `oidc_sub`. |
| Where does the key live? | In the desk, as a passkey or a key kept in the browser. |
| How do privileged calls require a fresh sign-in? | `auth_time` against `step_up_window_sec`, where step-up is enforced. |
| How do agents and services sign? | With keys they register when they join. |
| What is on the chain? | URIs, public keys and signatures, and a join's token as its hash. |
| How is a key rotated? | `participant.rotate_key`, signed with the old key. |
| What if a key is lost or compromised? | `participant.revoke_key` ends it, and a new sign-in binds a new key. |
