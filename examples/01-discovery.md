# Example 01: Discovery

Alice looks after a workspace that triages customer support, and a new agent
is about to join it. She invites the agent and names the key it will use. The
agent joins and says what it can do, and Alice reads the workspace's
descriptor to check.

To send the calls on this page to a coordinator and see each answer, run this
from a clone:

```bash
python examples/run.py 01
```

---

## 1.1 Alice opens the workspace

Every CHAP message is a JSON-RPC 2.0 call. Its `params` name the workspace,
the sender, the recipient and the sender's time
([`core/SPEC.md` §2](../core/SPEC.md#2-the-wire-must)). Alice's client creates
the workspace and asks for invitations:

```json
{
  "jsonrpc": "2.0",
  "id": "01-1",
  "method": "workspace.create",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T08:58:00.000Z",
    "profiles": ["core/1.0", "review/1.0", "whisper/1.0"],
    "mode": "production",
    "join_policy": "invite"
  }
}
```

The first member of a workspace that admits by invitation becomes its admin,
so Alice joins next:

```json
{
  "jsonrpc": "2.0",
  "id": "01-2",
  "method": "participant.join",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T08:58:01.000Z",
    "type": "human",
    "display_name": "Alice"
  }
}
```

---

## 1.2 Alice invites the agent

The agent's owner has sent Alice the agent's public key. Her invitation names
the agent, the role it will have and that key:

```json
{
  "jsonrpc": "2.0",
  "id": "01-3",
  "method": "workspace.invite",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T08:59:12.000Z",
    "uri": "agent:triage-bot#v3.2",
    "type": "agent",
    "role": "drafter",
    "jwks": {
      "keys": [
        { "kty": "OKP", "crv": "Ed25519", "kid": "k-2026-05-17a",
          "x": "11qYAYKxCrfVS_7TyWQHOg7hcvPapiMlrwIaaPcHURo" }
      ]
    }
  }
}
```

```json
{
  "result": { "invited": true, "uri": "agent:triage-bot#v3.2" }
}
```

The answers on these pages leave out `jsonrpc` and `id`. A coordinator repeats
the call's `id` in its answer, so a client can match the two.

---

## 1.3 The agent joins

The agent joins with the same key, and says which kinds of work it can do and
which calls it expects to make:

```json
{
  "jsonrpc": "2.0",
  "id": "01-4",
  "method": "participant.join",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "agent:triage-bot#v3.2",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T09:00:00.012Z",
    "type": "agent",
    "display_name": "Support triage bot",
    "jwks": {
      "keys": [
        { "kty": "OKP", "crv": "Ed25519", "kid": "k-2026-05-17a",
          "x": "11qYAYKxCrfVS_7TyWQHOg7hcvPapiMlrwIaaPcHURo" }
      ]
    },
    "capabilities": {
      "kinds": ["draft_response", "classify_intent", "extract_entities"],
      "modes": ["shadow", "trial", "production"],
      "max_concurrent": 32,
      "tool_inventory": ["order-lookup", "shipping-status", "knowledge-base"]
    },
    "scopes": ["task.update", "task.complete", "whisper.ask"]
  }
}
```

```json
{
  "result": { "joined": true, "as": "agent:triage-bot#v3.2" }
}
```

The coordinator lets the agent in because Alice invited it and the key is the
one she named. It refuses a participant nobody invited:

```json
{
  "jsonrpc": "2.0",
  "id": "01-5",
  "method": "participant.join",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "agent:refund-bot",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T09:00:02.300Z",
    "type": "agent"
  }
}
```

```json
{
  "error": {
    "code": -32011,
    "message": "agent:refund-bot has no invitation to this workspace"
  }
}
```

---

## 1.4 Alice checks what joined

Alice reads the workspace's descriptor:

```json
{
  "jsonrpc": "2.0",
  "id": "01-6",
  "method": "workspace.describe",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:alice@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-05-17T09:00:05.412Z"
  }
}
```

The coordinator's answer includes these fields:

```json
{
  "result": {
    "id": "wsp_support_triage",
    "state": "active",
    "mode": "production",
    "mode_ceiling": "production",
    "join_policy": "invite",
    "review_rule": "any_one_approves",
    "max_envelope_bytes": 1048576,
    "profiles": ["core/1.0", "review/1.0", "whisper/1.0"],
    "members": [
      { "uri": "human:alice@example.org", "type": "human", "role": "admin",
        "display_name": "Alice", "joined": "2026-05-17T08:58:01.004Z" },
      {
        "uri": "agent:triage-bot#v3.2",
        "type": "agent",
        "role": "drafter",
        "display_name": "Support triage bot",
        "joined": "2026-05-17T09:00:00.019Z",
        "capabilities": {
          "kinds": ["draft_response", "classify_intent", "extract_entities"],
          "modes": ["shadow", "trial", "production"],
          "max_concurrent": 32,
          "tool_inventory": ["order-lookup", "shipping-status", "knowledge-base"]
        },
        "scopes": ["task.update", "task.complete", "whisper.ask"]
      }
    ],
    "audit_count": 4,
    "task_count": 0
  }
}
```

Capabilities and scopes are what the agent says about itself. The coordinator
records them and checks no call against them, so Alice reads them to decide
what work to send.

---

## What this gives you

Alice knows who is in the workspace, what the new agent says it can do, and
that it holds the key she was sent. The log has four entries, for the
workspace, her join, the invitation and the agent's join. A coordinator logs
neither reads nor refused joins.

The calls here are unsigned, so the agent's key is on record and unused. Where
a workspace has the
[`security-signed/1.0`](../profiles/security-signed.md) profile, each call
carries a signature and the coordinator checks it against the member's key.
The specification also describes `participant.announce` and
`participant.describe`
([SPECIFICATION.md §12.2](../SPECIFICATION.md#122-participant)), which no
coordinator has yet.

Continue with [`02-task-delegation.md`](./02-task-delegation.md), where the
agent gets its first task.
