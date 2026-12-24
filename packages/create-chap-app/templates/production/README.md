# __PROJECT_NAME__

This project runs the profiles CHAP's Handbook gives for a typical production
deployment, `core/1.0`, `review/1.0`, `modes/1.0`, `identity-oidc/1.0` and
`security-signed/1.0`, with the hash chain on. One coordinator process owns a
SQLite store on a volume and refuses every unsigned call except a
participant's join. An agent runs as a second process with a separate key,
drafts a message for each row of `messages.csv`, and waits for your decision.

You decide in the review desk, a page the coordinator serves, which signs your
decisions with a passkey where the browser has one. With an OpenID provider
configured, you sign in at the provider first.

## Run it

Without Docker:

```
npm install
npm run keys        # the agent's Ed25519 key, written to keys/
npm start           # the coordinator, the desk and POST /chap on port 8790
npm run agent       # in a second terminal: drafts, submits, waits
```

Open the desk at the address on the `enrol` line `npm start` prints,
<http://localhost:8790/> with the enrolment code after `#enrol=`. The desk
joins you with a [signing key made in your browser](#the-reviewers-key) and
lists the drafts waiting for you. Your first join needs the code, and the desk
asks for it where the address lacks it, so a program that cannot read the
server's console or `data/` cannot join under your name before you do. Once
people [sign in at a provider](#signing-in-with-oidc), the sign-in does that
job and the server prints no code.

Press **Approve as written** on a draft, or **Edit** it and approve your
version, or **Reject** it. The agent writes an approved message to
`outbox/<task_id>.json`, and a rejected one nowhere. Press **Request changes**
with a note, and the agent drafts again with your note and submits the new
draft. Until you have joined, the agent holds each draft and says so once,
since a review with nobody to address it to is refused. Each row of
`messages.csv` carries an idempotency key made from its content, so a
restarted agent finds the tasks it opened before and opens no duplicates.

With Docker Compose:

```
npm install
npm run keys
docker compose up --build
```

The image runs Node 24 and installs what `package-lock.json` pins, with
`npm ci`. The `npm install` before it writes that file, so commit it to keep
every later build on the same versions. The coordinator keeps its store in
`./data`, the agent reads its key from `./keys` and writes to `./outbox`, and
the desk is at the same address. The agent reaches the coordinator by its
service name, which `CHAP_ALLOWED_HOSTS` in the Compose file tells the
coordinator to answer to.

Both containers run as the `node` user. The project ships `data/`, `outbox/`
and `analytics/`, each holding an empty `.gitkeep`, so the directories exist
and belong to you before the first `docker compose up` mounts them, in a fresh
clone too, and the containers can write to them.
`docker compose run --rm agent node agent.mjs --once` runs the agent for the
rows in `messages.csv` and exits once each is decided.

The environment names the model the agent drafts with. `ANTHROPIC_API_KEY`
selects the Anthropic Messages API, `OPENAI_API_KEY` the OpenAI Responses API
and `OLLAMA_URL` a local model, and `CHAP_MODEL_PROVIDER` chooses one by name.
With none set, the agent drafts from the brief with no model and says so on
its console. To put your messages through review, add rows to `messages.csv`
with `to`, `subject` and `brief`, one message per row.

## The agent's key

`npm run keys` generates an Ed25519 keypair and writes the private key as a
JWK to `keys/`, in a file named after the agent's URI and readable by its
owner only. It never overwrites a key file. The agent registers the public
half at `participant.join`, which the coordinator accepts unsigned, and signs
every later call. A re-join cannot change a member's key, so a new key takes a
`participant.rotate_key` signed with the old one, or a new participant URI.

## The reviewer's key

Under `security-signed/1.0` the desk signs your decisions in the browser. With
`"desk_signing": "auto"`, the setting here, it signs with a passkey where the
browser has an authenticator built in that verifies you, such as Touch ID or
Windows Hello. The authenticator holds the private key and asks for your
fingerprint, face or PIN for each signature, so nothing signs in your name
without you. The desk makes the passkey when you ask it to, at
`http://localhost:8790/`, since no passkey can be made for an IP address, and
registers its public key at `participant.join`.

Where the browser has no such authenticator, the desk makes an Ed25519 key
that cannot be exported and keeps it in IndexedDB for the desk's address. A
program running as you on this machine, an agent with a shell included, can
have the browser sign with that key, or copy it from the browser's files, and
the desk says so in a notice. `"webauthn"` asks for a passkey always, a
security key or a phone included, and `"browser-key"` for the key kept in the
browser. chap-server's README says how each signs.

Each key's id is its RFC 7638 thumbprint, and the signing badge opens a panel
with its kind and whole fingerprint. The desk joins you only while the
workspace does not hold this key for you. Without a provider, a join under a
URI another key holds is refused (`-32011`), and the desk then signs nothing
and says so. A desk from before 0.3.5 kept the key in `localStorage`, at
`127.0.0.1`. Open the desk there, and it moves the key into IndexedDB under
the id it was registered with and goes on signing with it.

Run an agent with a shell as another user, in a container or in a sandbox all
the same, and refuse a passkey prompt you did not expect. Clearing the
browser's storage loses a browser key. Where people sign in at a provider,
signing in again binds a new one. Without a provider you then need a new
participant URI, or a `participant.rotate_key` signed with the old key before
it is cleared.

## Signing in with OIDC

With an issuer set, people sign in at the desk, and a person joins the
workspace only with an ID token from that issuer, for someone
`chap.config.json` names. The workspace then advertises `identity-oidc/1.0`.
Without an issuer the profile is left out, and the console says so, because
the coordinator refuses a workspace that advertises a check it does not make.
Name the issuer in `chap.config.json`:

```json
"oidc": { "issuer": "https://login.example.org", "client_id": "chap-desk" }
```

You can set `OIDC_ISSUER` and `OIDC_CLIENT_ID` in the environment too, which
the Compose file passes on. A sign-in then goes like this:

1. The desk sends you to the issuer with the authorisation code flow and PKCE
   (S256), and with a `nonce` that is the RFC 7638 thumbprint of the key the
   desk signs with, your passkey or the browser key.
2. The issuer sends you back to the desk with a code. The server redeems the
   code at the issuer's token endpoint, checks the ID token, and gives it to
   the desk.
3. The desk joins you with the token and that key. The coordinator binds the
   key whose thumbprint is the token's nonce, so the key is yours because your
   sign-in names it. It records the token's SHA-256 and keeps no copy of the
   token.

The server reads the issuer's discovery document,
`<issuer>/.well-known/openid-configuration`, which must name the issuer
exactly, and the keys at its `jwks_uri`. A token must be signed with RS256,
ES256 or EdDSA by one of those keys, carry the issuer as `iss`, be issued to
the client id (`aud`, and `azp` where it names one), be inside its validity
window and name a subject.

The token must also be for a person `chap.config.json` names. That is the
person whose entry gives the token's subject as `oidc_sub`, or the one its
`chap_participant_uri` names, for an issuer that puts the participant's URI in
its tokens. An account at the provider is not by itself a way in. The first
time you sign in, the desk shows the subject the issuer gave you, to add to
your entry in `humans`:

```json
"humans": [{ "uri": "human:you@example.org", "display_name": "You", "role": "reviewer", "oidc_sub": "248289761001" }]
```

Once a provider is set, the read API gives what the workspace holds only to a
person signed in at the desk, or to a member whose key signs the read, as
`agent.mjs` and `doctor.mjs` do, and answers anyone else with 401. A store
made before the provider was set asks nobody for a token, so the server does
not start on it. Move `data/` aside, and the server starts a new store that
asks for one.

A person's join with no token, or with a token that fails a check, is refused
with `-32403`. A join whose token is for someone other than the join names, or
whose token's nonce names another key, is refused with `-32404`. A key
rotation at the issuer costs one refused join, because the server fetches the
keys again when a token names one it does not have.

### Register the desk at the provider

The desk signs people in as a client you register at the provider:

- Give the client the redirect URI people open the desk at,
  `http://localhost:8790/` on this machine, or the `https://` address your
  proxy serves it at.
- Make it a public client, with PKCE (S256), and the `openid` and `email`
  scopes.
- Leave it without a client secret. Where a provider gives a web redirect only
  to a client with a secret, set the secret as `OIDC_CLIENT_SECRET`. The
  server sends it with the code, and the browser never sees it.

Two providers' documentation adds this:

- Google's issuer is `https://accounts.google.com`. For a desk on this
  machine, register a "Desktop app" client. Google takes a loopback redirect
  on any port, and the client secret it gives such a client is optional at the
  token endpoint. For a desk at an `https://` address, register a "Web
  application" client with the redirect URI, and set its secret as
  `OIDC_CLIENT_SECRET`. Google writes its issuer into a token as
  `https://accounts.google.com` or `accounts.google.com`, and the server takes
  either.
- Microsoft Entra ID gives each tenant an issuer,
  `https://login.microsoftonline.com/<tenant id>/v2.0`. Use your tenant's,
  since the server checks it against the discovery document exactly. Register
  the redirect URI under "Mobile and desktop applications", a public client,
  where `http://localhost` is accepted whatever its port, or under "Web" with
  a client secret. The server redeems the code, and Entra takes a single-page
  application's code from the browser alone, so that platform does not work
  here.

For local runs, `npx chap-server dev-issuer` starts a development issuer on
port 8793 and prints the two settings. It signs in whoever the desk asks it
to, so it authenticates nobody, and its discovery document and console say so.
`tests/production.test.mjs` runs the path against it, from the sign-in to a
call signed with the key the sign-in bound.

## doctor

```
npm run doctor
```

The command connects to `CHAP_URL` (default `http://127.0.0.1:8790/chap`) and
prints one line per check, marked `ok`, `FAIL` or `skip`. It exits non-zero
when any check fails. Run it with the same `CHAP_DB_PATH` as the coordinator,
since the store check reads the file the coordinator writes. It checks that:

- the server answers `/api/health`
- `/api/config` says signatures are required, the chain is on, and the
  profiles include `security-signed/1.0`, and `identity-oidc/1.0` when an
  issuer is set
- an unsigned `decide.approve` in the reviewer's name is refused with `-32070`
- `workspace.describe`, signed as the agent with the key file, advertises the
  profiles the coordinator enforces and publishes a chain head
- `audit.verify_chain` answers `verified` with `ok: true`
- the coordinator reports a persistent store, and the store file exists and
  changes after a call (skipped with a note when `CHAP_DB_PATH` is `:memory:`)
- with an issuer set, a person's join with no token, and one with a garbage
  token, are each refused with `-32403`
- with the development issuer, a token for the reviewer whose nonce names
  another key than the join brings binds nothing. The join is refused with
  `-32404`, and the reviewer's keys stay as they were. This check needs the
  reviewer to have signed in at the desk, and is skipped with a real provider.

## The desk, insights and analytics

The desk has three views. Review shows each artefact by its shape, with
buttons to approve it, request changes, reject it, or edit it and approve your
version. The first time a review is opened for you in a round, or with a
passkey the first time you open it yourself, the desk records that you have
taken it up (`review.acknowledge`), and the review shows who has.

Activity reads the log with what each call did. Insights shows how often the
agent's work was accepted as written, edited, sent back and rejected, the time
to a first decision, and your notes and rationales, each linked to its task.
`j` and `k` move through the queue, `a` approves once you confirm, `r` takes
you to the note to request changes, `x` rejects with the note you wrote, and
`?` lists the keys.

`npm run analytics` goes further with `chap-analytics`, which reads a CHAP log
into documented tables. From the store under `data/` it writes an interactive
report, the evaluation cases and a refinement page with the corrections ranked
to `analytics/`, which the desk links from Insights. It needs Python 3.10 or
later and `pip install "chap-analytics>=0.2.6"`. `--watch 300` keeps the pages
current.

## What each profile changes here

- `core/1.0` gives the workspace, the members, the tasks and the log they are
  recorded in.
- `review/1.0` has a draft wait for a decision. The agent cannot approve its
  work (`-32011`), and an edit at the desk is recorded as an override with its
  patch and rationale.
- `modes/1.0` runs the workspace in trial mode, so every task requires review
  whatever the agent asks for. The ceiling is `trial` as well, so a task that
  asks for `production` is refused (`-32040`). The ceiling is enforced on
  every workspace, and the profile adds the trial rule.
- `identity-oidc/1.0` lets a person join only with an ID token from the issuer
  (`-32403`, `-32404`), and makes the key the token's nonce names their
  signing key.
- `security-signed/1.0` checks the signature on a call against the sender's
  registered key, and refuses the call when it does not verify (`-32070`).
  `"require_signatures": true` in `chap.config.json`, the default here, has
  every call after the join signed, the agent's among them. Once people sign
  in at a provider the server refuses to start with anything less, since it is
  then reached from other machines. Under `"humans"`, which leaves an agent's
  calls unsigned, whoever reaches `/chap` could act as the agent.

The chain is on through the coordinator's option, so `audit.verify_chain`
checks it and `workspace.describe` publishes its head, without
`audit-scitt/1.0` in the profile list.

## diff-profiles

```
npm run diff-profiles -- --against core/1.0,review/1.0
```

This runs the same workload under the configured profiles and under the set
given, in-process and with no model, and prints each call with its outcome
under both. The rows marked `differs` are what the profiles change.
`identity-oidc/1.0` is left out of the comparison, because the workload
presents no token and a workspace cannot advertise the profile without a
verifier. The tests cover what that profile changes.

## Upgrading

`npx create-chap-app@latest upgrade` in this directory brings the project up
to the latest release. The CHAP packages move forward, and a file or a script
the template ships is replaced only where it is still as a release wrote it.
Every file kept because it differs is named, `--diff` shows how, and
`--dry-run` changes nothing.

## What the deployment supplies

- TLS in front of the coordinator, on every production transport
  (SPECIFICATION.md section 15.1). The coordinator answers under its host
  names only, so put the name the proxy passes in `allowed_hosts` in
  `chap.config.json` or in `CHAP_ALLOWED_HOSTS`. It refuses a browser request
  from another origin.
- An OpenID provider people sign in at, registered as above. Without one, the
  read API under `/api/` serves every task, the members and the log to whoever
  reaches it, so put a login in front.
- Delivery beyond a webhook, and showing shadow-mode output only to its
  observers. `notify` in `chap.config.json` prints a line and POSTs a notice,
  signed with HMAC-SHA256, to a webhook when a review opens or a question is
  asked, with `desk_url` for the address reviewers reach the desk at. The
  receiver turns the notice into a message they read (chap-server's README
  shows it).
- More than one coordinator process, where one is too few. Processes that
  share this SQLite store take turns on each workspace (SPECIFICATION.md
  section 10.3). On failover, start a standby from the store.
- A chain head kept where the coordinator's operator cannot change it, as a
  SCITT receipt or a head published elsewhere, since whoever can write to the
  store can rewrite the log and recompute the chain (SECURITY.md).
- Rate limits and timeouts for each participant.

## Tests

`npm test` runs the whole path in-process on an in-memory store, with the
development issuer for the OIDC part. The tests and `diff-profiles` script the
decisions, and the project itself never does.
