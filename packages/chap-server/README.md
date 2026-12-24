# @brightbeamai/chap-server

This is the server a CHAP project runs. One process owns the coordinator and
its store and serves:

| Path | What it serves |
|---|---|
| `GET /` | The review desk, from this package's `desk/` |
| `POST /chap` | CHAP calls as JSON-RPC, for any agent or client |
| `GET /api/...` | What the desk reads, which is the open reviews, the tasks, a task's evidence, the members and their keys, the chain and its verification, the configuration and the server's health |
| `GET /analytics/...` | The pages `chap-analytics` wrote into the project's `analytics/` |
| `POST /mcp` | An MCP server over streamable HTTP for the project's agent, when `mcp` is on |

The Node.js projects `create-chap-app` makes depend on it, so `npm update`
brings a fix to the server and the desk to every one at once.

```bash
npm install @brightbeamai/chap-server
npx chap-server --config chap.config.json
```

## The project

A project is the directory that holds its `chap.config.json`. The server reads
the file, serves the project's `analytics/` and gives the directory's path to
the desk, which puts it in the commands it writes for an agent.

```json
{
  "workspace": "wsp_support",
  "profiles": ["core/1.0", "review/1.0"],
  "store": "./data/chap.db",
  "port": 8788,
  "humans": [{ "uri": "human:you@local", "display_name": "You", "role": "reviewer" }],
  "agent": { "uri": "agent:drafter", "display_name": "The drafter" },
  "mcp": false,
  "require_signatures": false,
  "chain": true
}
```

| Setting | What it does |
|---|---|
| `template` | The template and the `create-chap-app` release that wrote the project. `create-chap-app upgrade` reads it, and the server leaves it alone. |
| `profiles` | The profiles a new workspace advertises. A workspace already in the store keeps the ones it has. |
| `store` | A SQLite file, or `":memory:"` to keep nothing. A relative path is taken from the project's directory, wherever the server is started, and a leading `~` is the home directory. The server prints the path in full. |
| `require_signatures` | Who has to sign, `true`, `"humans"` or `false` (below). |
| `chain` | The hash chain over the log. `audit-scitt/1.0` turns it on too. |
| `mcp` | Serves `/mcp`, which acts as `agent.uri` with the tools the agent's work needs, `AGENT_MCP_TOOLS`. |
| `desk_signing` | What the desk signs with where signatures are required. See [The reviewer's key](#the-reviewers-key). |
| `notify` | Tells people that a review or a question waits. See [Telling people a review waits](#telling-people-a-review-waits). |
| `desk_url` | The desk's address in those notices, by default where the server listens. |
| `allowed_hosts` | Host names, with their ports, that the server answers to beside its loopback names, for a proxy or a Compose service. |
| `max_envelope_bytes` | The largest call accepted, 1 MiB by default. |
| `oidc` | `{ issuer, client_id }`, the OpenID provider people sign in with (`identity-oidc/1.0`). See [Signing people in](#signing-people-in). |
| `enrolment` | `false` turns off the code a [person's first join](#a-persons-first-join) needs. |
| `review` | `{ "rule": "quorum:2" }` sets the approvals a new workspace's reviews need. The default rule is `any_one_approves`. |
| `mode`, `mode_ceiling` | The mode of a task that names none, and the highest mode a task may take, which holds with `modes/1.0` or without it. |

Where `require_signatures` is `"humans"`, only an agent member may call
without a signature, so the desk signs for the person and `/mcp`, which acts
as the agent, needs no key. Under `true` every call after `participant.join`
is signed (`security-signed/1.0`), and under `false` none is.

An unsigned call is taken only from a member. So under `"humans"`, with `mcp`
on, the server joins the agent at its first call to `/mcp` or `/chap`. Where
the agent has a key file, in `keys/` or at the path `CHAP_AGENT_KEY` gives,
the server joins it with that public key, and an agent that also signs keeps
its key.

A workspace keeps the signature policy it was created with. Where the store
holds one made under other settings, the server says so at start, and
`/api/config` gives the policy it runs. The coordinator option
`signaturePolicy` carries `"humans"`, and a coordinator from before 0.3.5 has
no such policy and treats it as `true`.

Environment variables override the file:

| Variable | What it sets |
|---|---|
| `CHAP_CONFIG` | The configuration file to read |
| `PORT`, `CHAP_HOST`, `CHAP_DB_PATH` | The port, the host and the store |
| `CHAP_REQUIRE_SIGNATURES` | `require_signatures`, as `1`, `true`, `humans`, `0` or `false` |
| `CHAP_CHAIN`, `CHAP_MCP` | `chain` and `mcp`, on with `1` or `true` and off with anything else |
| `CHAP_DESK_SIGNING`, `CHAP_DESK_URL` | `desk_signing` and `desk_url` |
| `CHAP_ALLOWED_HOSTS` | Host names to add to `allowed_hosts`, comma separated |
| `CHAP_ENROLMENT_CODE` | The enrolment code |
| `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET` | The sign-in |

## What it refuses

The server answers only under host names it knows and gives any other a 421,
so a page that rebinds its name to this address gets nothing. It answers a
browser request from another origin with 403, a `POST /chap` that is not JSON
with 415, and a body more than 64 KiB over the envelope limit with 413. Before
the coordinator sees them, it refuses a call for another workspace (`-32602`)
and a join under a URI the configuration does not name (`-32011`).

Every answer carries the headers below, which the package exports as
`SECURITY_HEADERS`. It exports the analytics pages' policy as
`ANALYTICS_POLICY`.

```
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'
X-Frame-Options: DENY
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
```

The desk can run only its scripts and styles, and no page can frame it to take
a click or a key press on it. Another program writes the pages under
`/analytics/`, so they are served with
`Content-Security-Policy: sandbox allow-scripts; frame-ancestors 'none'`.
Their scripts run in a separate origin and cannot read what the desk keeps in
the browser, and a call they make to the server carries a foreign origin and
is refused.

## Where it listens

On the loopback address, the default, the server listens on 127.0.0.1 and ::1
at one port, and prints the desk at `http://localhost:<port>/`. The desk may
sign with a passkey, which WebAuthn ties to a domain name and never to an IP
address, so people open the desk at `localhost`. That name can resolve to
either address, so the server answers on both and leaves neither free for
another program. If the port is taken on either, the server stops and names
the address. On a wildcard address it prints the desk at `localhost` too, and
on any other host at that host.

## A person's first join

A person's first join holds their URI for good, with the key it carries. A
program that joined under it first, with a key it had made, could then approve
its work in that person's name. So where signatures are required and nobody
signs in at an identity provider, the first join of a person
`chap.config.json` names needs the enrolment code the server prints at start,
in the `x-chap-enrolment` header. Without it the join is refused with `-32011`
and `data.reason: "enrolment"`, before the coordinator sees it. The server
prints the code with the people still to join:

```
  enrol    7KQ2M-X9D4T: the code human:you@local joins with the first time, or open http://localhost:8788/#enrol=7KQ2M-X9D4T
```

The desk takes the code from `#enrol=` in its address, which it then clears,
or asks the person for it when a join is refused for want of it. A member's
later joins need no code, and neither does the agent's join.

The server makes a new code at each start, or takes `CHAP_ENROLMENT_CODE`, of
8 letters or digits at least, and keeps it beside the store in
`enrolment-code`, readable only by the user it runs as. The code gate's
commands start a server with `CHAP_ENROLMENT_QUIET=1`. It then prints where
the code is kept and leaves the code out of its log, which an agent reads.
`chapHandler` prints the code too, for a desk mounted in your application.

The code does not stop a program that runs as the person's user, such as a
coding agent with a shell, since that program can read the file and change
`chap.config.json`. To stop one, pin the reviewers' keys, as the code gate's
trust policy does, or run the agent as another user. `"enrolment": false`
turns the code off, for a deployment that authenticates joins another way.

## The reviewer's key

Under `security-signed/1.0` the desk signs what it sends in the reviewer's
name. `desk_signing` in `chap.config.json`, or `CHAP_DESK_SIGNING`, says with
what:

| Value | What the desk signs with |
|---|---|
| `"webauthn"` | A passkey. |
| `"browser-key"` | An Ed25519 key the desk makes in the browser as a key that cannot be exported, and keeps in IndexedDB for the desk's address. It signs without asking anyone. A configuration that names nothing gets this one, as before 0.3.5. |
| `"auto"` | A passkey where the browser has a built-in authenticator that verifies its user, such as Touch ID or Windows Hello, and the browser key otherwise, with a notice in the desk of what that key cannot protect against. The code gate and production templates ship with it. |

With a passkey, the browser's authenticator holds the private key and signs
only once it has verified the reviewer by a fingerprint, a face or a PIN, each
time. When the reviewer asks for one, the desk makes it and registers its
public key at `participant.join` as a P-256 JWK (`kty` EC, `alg` ES256). The
JWK's `webauthn` member names the relying party, which is the desk's host, and
the desk's origin as the one an assertion may come from. Each call is signed
with `navigator.credentials.get`, user verification required, over the SHA-256
of its canonical form without its `sig`, and carries the assertion in a
`webauthn:` tag, which the coordinator checks as a relying party does.

Each key is named by its RFC 7638 thumbprint, and the signing badge opens a
panel with its kind and whole fingerprint. A desk opened at 127.0.0.1 goes to
`localhost` when it needs a passkey. A reviewer whose URI the browser key
holds can move it to a passkey from the desk, with a `participant.rotate_key`
that the browser key signs.

To see whether the workspace holds its key for the reviewer, the desk reads
the members from `GET /api/members`, and joins only where the workspace does
not. A join under a URI that another key holds is refused with `-32011`, and
so is one under the URI of a member who joined with no key, since such a
member takes no key later. The desk then signs nothing and says which it was.
In a workspace made with signatures off, the configured people joined with no
key, so the desk can sign only on a new store. When a decision is refused
because the workspace has dropped its key (`-32070` to `-32072`), the desk
stops signing too. If an earlier desk kept a key in `localStorage`, the key
moves to IndexedDB on the first visit, under the id it was registered with.

For the log the desk reads `GET /api/chain?from_seq=&to_seq=`, and for its
verification `GET /api/chain/verify`. They run the coordinator's `audit.read`
and `audit.verify_chain` in the server's process. A read needs no signature,
so a passkey asks the reviewer only about calls sent in their name. Like the
rest of `/api/`, these paths answer whoever reaches the server, unless [people
sign in](#signing-people-in).

No page elsewhere can sign with the browser key, and a script that runs on the
desk's address cannot take it away. A program that runs as the reviewer's
user, such as a coding agent with a shell, can have the browser sign with it,
or copy it from the browser's files. Such a program cannot pass the check a
passkey makes for each signature. It can still put a request in front of the
reviewer, so a passkey prompt the reviewer did not expect is one to refuse.

## Signing people in

With `oidc` set, a person joins the workspace only with an ID token from its
issuer, for someone `chap.config.json` names, and the desk signs them in to
get one. Such a server is reached from other machines. Under `"humans"`, where
the agent's calls are unsigned, whoever reached `/chap` or `/mcp` could act as
the agent, so the server starts only with `"require_signatures": true`, on a
store created with both settings.

A sign-in takes four steps:

1. The desk sends the browser to the issuer with the authorisation code flow
   and PKCE (S256). The `nonce` is the RFC 7638 thumbprint of the key the desk
   signs with.
2. The issuer sends the browser back with a code, which the desk posts to
   `POST /api/oidc/token`.
3. The server redeems the code at the issuer's token endpoint, with the client
   secret where one is set, which never reaches the browser. It checks the ID
   token and its nonce, and answers with the token and the participant it is
   for.
4. The desk joins with the token and its key, and the coordinator binds the
   key the nonce names.

The server reads the issuer's discovery document, which must name the issuer
exactly, and the keys at its `jwks_uri`. It refuses an issuer that is not
`https`, unless the issuer is on this machine. It checks a token's signature
(RS256, ES256 or EdDSA), `iss`, `aud` (the client id, always required), `azp`,
`exp`, `nbf` and `sub`, and binds the token to a person. That is the person
whose entry in `humans` gives its subject as `oidc_sub` or, for an issuer that
knows CHAP, the one its `chap_participant_uri` names. A token for anyone else
is refused, and the desk shows who signed in, with the subject to add. The
coordinator records the join's token as its SHA-256.

Where people sign in, the read API (`/api/members`, `/api/reviews`,
`/api/tasks` and a task's evidence, `/api/chain` and its verification) and the
pages under `/analytics/` answer a person signed in at the desk, by the
`chap_session` cookie the sign-in sets or an ID token in
`Authorization: Bearer`. They also answer a member whose key signs the read,
and anyone else gets 401. A program signs a read with `signedRead` from
`@brightbeamai/chap-server/client`:

```js
import { signedRead, signerFromJwk } from "@brightbeamai/chap-server/client";

const signer = await signerFromJwk("agent:drafter", privateJwk);
const path = "/api/tasks";
const authorization = await signedRead(signer, { workspace: "wsp_support", from: "agent:drafter", path });
const tasks = await (await fetch(`http://localhost:8788${path}`, { headers: { authorization } })).json();
```

A signed read names its path and time, and holds for five minutes either side
of the server's clock. `/api/config` and `/api/health` answer everyone, so the
desk can find the issuer before anyone signs in.

For local runs, `chap-server dev-issuer` serves the whole flow on port 8793.
It signs in whoever the desk's `login_hint` names, with no question asked, so
it authenticates nobody, and its discovery document says so, as
`chap_development_issuer`. The desk then sends the participant's URI as the
hint, and `/api/config` marks the issuer `development`. The [production
template's README](../create-chap-app/templates/production/README.md) has a
recipe for a real provider.

## Taking up a review

The first time a review is opened for the reviewer in a round, the desk sends
`review.acknowledge`, so the log shows when they took it up as well as when
they decided it, and the review shows who has. Since a passkey asks for each
signature, a desk with one acknowledges only a review the reviewer opens from
the queue. When a coordinator from before 0.3.5 answers `-32601`, the desk
sends no more.

## Telling people a review waits

`notify` in `chap.config.json` tells people about a review or a question
addressed to them:

```json
"notify": { "console": true, "webhook": { "url": "https://hooks.example.org/chap", "secret": "..." } }
```

A notice goes out after each accepted `task.complete` or `review.request` that
leaves its task under review, and after each accepted `whisper.ask`. `console`
prints its summary and link, and `webhook` POSTs it as JSON:

```json
{ "event": "review.requested", "workspace": "wsp_support", "task_id": "tsk_01J...", "kind": "draft",
  "from": "agent:drafter", "to": ["human:you@local"],
  "summary": "agent:drafter asks human:you@local to review draft tsk_01J...",
  "link": "http://localhost:8788/#task=tsk_01J...", "seq": 7, "at": "2026-11-06T09:30:00.000Z" }
```

The notice of a question has `"event": "whisper.asked"` and the question's
`whisper_id`. The desk shows the task it is about, and the answer is a
`whisper.answer` call.

The POST carries `X-Chap-Signature: sha256=<hex>`, the HMAC-SHA256 of the body
under `secret`. Compute it yourself and compare the two, in constant time,
before you act on a notice. The link opens the desk at the task and grants
nothing, and the summary names the participants, the task's kind and its id,
and none of the agent's text. Where people reach the desk through a proxy,
`desk_url` puts the proxy's address in the link.

The server sends a notice once the call that caused it is answered. It drops
one that the webhook refuses, or does not take within ten seconds, and logs
the failure, naming the webhook by its origin alone.

## What the desk marks

An agent's text can hold a character a reader cannot see, or one that changes
how the text around it reads. The desk shows each as a marker naming its code
point, in the work under review and in every other text on the page, such as a
task's title and input, names, notes and notices. It marks every
default-ignorable code point (zero-width characters, the bidirectional
controls, the soft hyphen, the Hangul fillers, variation selectors, tag
characters), every format character, line and paragraph separators, control
characters other than a tab, spaces other than the ASCII space, and U+2800.

A character outside ASCII in a file name, a branch name or a changed line is
outlined, unless it is a Latin-1 letter or common punctuation such as curly
quotes, dashes and the euro sign. A warning above a diff lists the files whose
names or changed lines hold either kind, and one above any other artefact, or
above the task's input, says when it holds characters a reader cannot see. A
box to type in cannot show a marker, so the desk says that too while you edit.

## Mount the desk in your application

`chapHandler(options)` builds the coordinator from the configuration and gives
back a handler `(req, res, next)` for the request and response of Node's
`http`. `basePath` puts the desk, `/chap`, `/api/...`, `/analytics/...` and
`/mcp` under a prefix, so the application keeps the rest of its paths. The
desk's paths are relative, so any prefix works. A path the handler does not
serve goes to `next`, untouched by the host and origin checks.

On Node's `http`, the application answers what the handler passes on:

```js
import { createServer } from "node:http";
import { chapHandler } from "@brightbeamai/chap-server";

const chap = await chapHandler({ configPath: "chap.config.json", basePath: "/review" });
createServer((req, res) => chap(req, res, () => myApp(req, res))).listen(3000);
```

Express takes the prefix off the path itself:

```js
app.use("/review", await chapHandler({ configPath: "chap.config.json" }));
```

Fastify gives its raw request and response. The handler reads the body itself,
so these routes take no body parser:

```js
const chap = await chapHandler({ configPath: "chap.config.json", basePath: "/review" });
app.register(async (scope) => {
  scope.removeAllContentTypeParsers();
  scope.addContentTypeParser("*", (req, payload, done) => done(null));
  const desk = (req, reply) => { reply.hijack(); return chap(req.raw, reply.raw); };
  scope.all("/review", desk);
  scope.all("/review/*", desk);
});
```

`createChapServer(options)` gives back
`{ config, coord, handler, server, listen(), close() }`, for a process that
wants the coordinator beside the handler. Both functions take `config` (what
`loadConfig` returns) or `configPath`, `coordinator` to serve a coordinator
you made, and `basePath`. The desk's page sits at the prefix with a slash,
`/review/`, and a request for the prefix alone is sent there.

## The commands

```
chap-server [--config <file>]                   the server for a project
chap-server keys [--uri <uri>] [--config <file>]  the agent's signing key, in keys/ beside the config
chap-server dev-issuer [<port>]                 a development OIDC issuer on 8793, for tests and local runs only
```

`chap-server keys` writes an Ed25519 key as a JWK that only its owner can
read, prints the public half, which the agent registers at `participant.join`,
and writes the same key in OpenSSH's format for signing git commits. It never
overwrites a key file.

## Modules

| Import | What it holds |
|---|---|
| `@brightbeamai/chap-server` | `createChapServer`, `chapHandler`, `loadConfig`, `serve`, `isMain` and the pieces they are made of |
| `@brightbeamai/chap-server/client` | The desk's CHAP client, with `makeClient`, signing, `contentHash`, `canonicalize` and `jsonPatch`. It runs in a browser and under Node. |
| `@brightbeamai/chap-server/keys` | The agent's key file and its OpenSSH form |
| `@brightbeamai/chap-server/providers` | Model providers, one HTTP call each, and a scripted drafter |
| `@brightbeamai/chap-server/profiles-diff` | A workload under two profile sets, side by side |
| `@brightbeamai/chap-server/oidc` | The issuer's discovery document, the ID token check, and the binding of a token to a configured person, with no dependencies |
| `@brightbeamai/chap-server/dev-issuer` | A development OIDC issuer, with the authorisation code flow and PKCE, which authenticates nobody |
| `@brightbeamai/chap-server/desk/*` | The desk's modules |

## Licence

Apache-2.0
