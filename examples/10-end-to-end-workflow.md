# Example 10: End-to-end workflow

A customer's complaint runs through several of CHAP's profiles. A triage agent
drafts the reply and stops once to ask Alice a question. Alice reviews the
draft, warms its tone and suggests a goodwill credit, and two colleagues vote
on the credit. A second agent then issues it. One log holds all of it.

This example uses the calls from examples 01 to 09 and adds none. To send them
to a coordinator and see each answer, run this from a clone:

```bash
python examples/run.py 10
```

---

## 10.1 Who is in the workspace

| URI | Role |
|---|---|
| `human:alice@example.org` | reviewer |
| `human:bob@example.org` | senior reviewer |
| `human:carol@example.org` | finance approver |
| `agent:triage-bot#v3.2` | drafter |
| `agent:credit-issuer#v1.1` | issues credits |
| `service:support-policy@example.org` | follows the support team's policy |

A coordinator opens no tasks or votes by itself, so the policy service has
joined to do that.

<details>
<summary>The calls that set the workspace up</summary>

```json
[
  { "jsonrpc": "2.0", "id": "10-a", "method": "workspace.create",
    "params": { "workspace": "wsp_support_triage", "from": "human:alice@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:00.000Z",
      "profiles": ["core/1.0", "review/1.0", "whisper/1.0", "deliberation/1.0"], "mode": "production" } },
  { "jsonrpc": "2.0", "id": "10-b", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "human:alice@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:01.000Z",
      "type": "human", "role": "reviewer" } },
  { "jsonrpc": "2.0", "id": "10-c", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "human:bob@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:02.000Z",
      "type": "human", "role": "senior reviewer" } },
  { "jsonrpc": "2.0", "id": "10-d", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "human:carol@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:03.000Z",
      "type": "human", "role": "finance approver" } },
  { "jsonrpc": "2.0", "id": "10-e", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "agent:triage-bot#v3.2",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:04.000Z",
      "type": "agent", "role": "drafter" } },
  { "jsonrpc": "2.0", "id": "10-f", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "agent:credit-issuer#v1.1",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:05.000Z",
      "type": "agent", "role": "issues credits" } },
  { "jsonrpc": "2.0", "id": "10-g", "method": "participant.join",
    "params": { "workspace": "wsp_support_triage", "from": "service:support-policy@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T08:58:06.000Z",
      "type": "service", "role": "support policy" } }
]
```

</details>

The customer writes in ticket `INC-48910`:

> "I have been a customer for eight years. Today is the third time in two
> months an order has arrived broken. I would like a refund on this one, and
> frankly some acknowledgement that this is not working for me."

---

## 10.2 What happens

1. Alice gives the ticket to the triage agent with `task.create`, and asks for
   a review of what it writes.
2. The agent takes the task with `task.update`. It calls three tools over MCP
   to look up the order, the customer's history and the company's guidance.
   Those calls happen outside CHAP, and the draft names them.
3. The customer's last two broken orders were replaced, and this time they ask
   for a refund. The agent asks Alice which to offer, with a `whisper.ask` that
   gives her 90 seconds.
4. Alice answers with `whisper.answer`. She chooses the refund, for a customer
   of eight years with three broken orders.
5. The agent hands in its draft with `task.complete`, which opens the review.
6. Alice changes the draft with `decide.override`. She makes the apology
   warmer and suggests a goodwill credit of £75, which the agent had not
   proposed.
7. The support team may give £50 without asking. The policy service sees the
   larger sum and opens a vote for Bob and Carol with `deliberate.open`.
8. Bob comments with `deliberate.comment`. He supports the credit, and thinks
   the product team should hear about three failures in two months.
9. Bob and Carol both vote yea with `deliberate.vote`.
10. The policy service closes the vote with `deliberate.close`.
11. The credit is approved, so the service gives the credit agent a task to
    issue it. The task's `input` names the vote.
12. The credit agent takes the task, issues the credit through an MCP tool and
    records the transaction with `task.complete`.

The deployment sends the reply to the customer. CHAP has no part in the
sending.

<details>
<summary>The fourteen calls</summary>

```json
[
  { "jsonrpc": "2.0", "id": "10-1", "method": "task.create",
    "params": { "workspace": "wsp_support_triage", "from": "human:alice@example.org",
      "to": "agent:triage-bot#v3.2", "ts": "2026-05-17T09:05:00.000Z",
      "kind": "draft_response", "assignee": "agent:triage-bot#v3.2", "review_required": true,
      "input": { "ticket_id": "INC-48910", "order_id": "ORD-93021" }, "deadline": "2026-05-17T09:30:00Z" } },
  { "jsonrpc": "2.0", "id": "10-2", "method": "task.update",
    "params": { "workspace": "wsp_support_triage", "from": "agent:triage-bot#v3.2",
      "to": "human:alice@example.org", "ts": "2026-05-17T09:05:01.200Z",
      "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N", "state": "in_progress" } },
  { "jsonrpc": "2.0", "id": "10-3", "method": "whisper.ask",
    "params": { "workspace": "wsp_support_triage", "from": "agent:triage-bot#v3.2",
      "to": ["human:alice@example.org"], "ts": "2026-05-17T09:05:06.000Z", "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
      "question": "We replaced this customer's last two broken orders. This time they ask for a refund. Give it, or offer a replacement first?",
      "options": [
        { "id": "refund_as_asked", "label": "Give the refund" },
        { "id": "offer_replacement_first", "label": "Offer a replacement first" }
      ],
      "deadline_ms": 90000, "default_if_lapsed": "offer_replacement_first" } },
  { "jsonrpc": "2.0", "id": "10-4", "method": "whisper.answer",
    "params": { "workspace": "wsp_support_triage", "from": "human:alice@example.org",
      "to": "agent:triage-bot#v3.2", "ts": "2026-05-17T09:05:31.000Z",
      "whisper_id": "art_01HF7YAT02000KRVQKEBZ99Y1A", "answer_option": "refund_as_asked",
      "comment": "Eight years and three broken orders. Give the refund." } },
  { "jsonrpc": "2.0", "id": "10-5", "method": "task.complete",
    "params": { "workspace": "wsp_support_triage", "from": "agent:triage-bot#v3.2",
      "to": "human:alice@example.org", "ts": "2026-05-17T09:05:44.000Z", "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
      "output": {
        "body": "I am very sorry for the trouble with your order. This is the third problem you have had this year, and it is not the experience we want for you. I have refunded £148 for order ORD-93021, and you will see it on your card in three to five working days. You do not need to send anything back.",
        "citations": [
          { "kind": "mcp_tool_invocation", "server": "https://tools.example.org/orders", "tool": "lookup_order", "call_id": "call_7Q1" },
          { "kind": "mcp_tool_invocation", "server": "https://tools.example.org/customers", "tool": "history", "call_id": "call_7Q2" },
          { "kind": "mcp_tool_invocation", "server": "https://tools.example.org/knowledge", "tool": "search", "call_id": "call_7Q3" }
        ] },
      "confidence": "0.87" } },
  { "jsonrpc": "2.0", "id": "10-6", "method": "decide.override",
    "params": { "workspace": "wsp_support_triage", "from": "human:alice@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T09:09:12.000Z", "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N",
      "diff": [
        { "op": "replace", "path": "/body",
          "value": "I am very sorry. This is the third broken order you have had this year, and I can see why you feel this is not working for you. I have refunded £148 for order ORD-93021, and you will see it on your card in three to five working days. You do not need to send anything back. I have also asked for a credit to your account, to thank you for eight years with us." },
        { "op": "add", "path": "/suggested_credit", "value": { "amount": "75.00", "currency": "GBP" } }
      ],
      "rationale": "The customer asked us to acknowledge the pattern, and the draft only apologised for one order. A credit is fair after three.",
      "tags": ["tone-warmed", "goodwill-credit-suggested"], "intent_preserved": true } },
  { "jsonrpc": "2.0", "id": "10-7", "method": "deliberate.open",
    "params": { "workspace": "wsp_support_triage", "from": "service:support-policy@example.org",
      "to": ["human:bob@example.org", "human:carol@example.org"], "ts": "2026-05-17T09:09:13.000Z",
      "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N", "rule": "weighted_vote:2",
      "question": "Give a £75 goodwill credit on INC-48910? A customer of eight years has had three broken orders in two months, and the refund has been given." } },
  { "jsonrpc": "2.0", "id": "10-8", "method": "deliberate.comment",
    "params": { "workspace": "wsp_support_triage", "from": "human:bob@example.org",
      "to": "workspace:wsp_support_triage", "ts": "2026-05-17T09:14:40.000Z",
      "deliberation_id": "dlb_01HF7YAT040017HQF6WQYJKW2M",
      "comment": "The credit is reasonable. Three failures in two months is unusual, and the product team should see this." } },
  { "jsonrpc": "2.0", "id": "10-9", "method": "deliberate.vote",
    "params": { "workspace": "wsp_support_triage", "from": "human:bob@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T09:14:52.000Z",
      "deliberation_id": "dlb_01HF7YAT040017HQF6WQYJKW2M", "vote": "yea" } },
  { "jsonrpc": "2.0", "id": "10-10", "method": "deliberate.vote",
    "params": { "workspace": "wsp_support_triage", "from": "human:carol@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T09:20:05.000Z",
      "deliberation_id": "dlb_01HF7YAT040017HQF6WQYJKW2M", "vote": "yea" } },
  { "jsonrpc": "2.0", "id": "10-11", "method": "deliberate.close",
    "params": { "workspace": "wsp_support_triage", "from": "service:support-policy@example.org",
      "to": "service:coordinator@example.org", "ts": "2026-05-17T09:20:06.000Z",
      "deliberation_id": "dlb_01HF7YAT040017HQF6WQYJKW2M" } },
  { "jsonrpc": "2.0", "id": "10-12", "method": "task.create",
    "params": { "workspace": "wsp_support_triage", "from": "service:support-policy@example.org",
      "to": "agent:credit-issuer#v1.1", "ts": "2026-05-17T09:20:07.000Z",
      "kind": "issue_credit", "assignee": "agent:credit-issuer#v1.1",
      "input": { "ticket_id": "INC-48910", "amount": "75.00", "currency": "GBP",
        "approved_by": "dlb_01HF7YAT040017HQF6WQYJKW2M" } } },
  { "jsonrpc": "2.0", "id": "10-13", "method": "task.update",
    "params": { "workspace": "wsp_support_triage", "from": "agent:credit-issuer#v1.1",
      "to": "service:support-policy@example.org", "ts": "2026-05-17T09:20:08.000Z",
      "task_id": "tsk_01HF7YAT05001HE5B0KXY78V39", "state": "in_progress" } },
  { "jsonrpc": "2.0", "id": "10-14", "method": "task.complete",
    "params": { "workspace": "wsp_support_triage", "from": "agent:credit-issuer#v1.1",
      "to": "service:support-policy@example.org", "ts": "2026-05-17T09:20:11.000Z",
      "task_id": "tsk_01HF7YAT05001HE5B0KXY78V39",
      "output": { "transaction_id": "crd_5520", "amount": "75.00", "currency": "GBP",
        "citations": [
          { "kind": "mcp_tool_invocation", "server": "https://tools.example.org/credits", "tool": "issue", "call_id": "call_7Q9" }
        ] } } }
]
```

</details>

---

## 10.3 What the log holds

An auditor reads the log back, leaving out the seven entries that set the
workspace up:

```json
{
  "jsonrpc": "2.0",
  "id": "10-15",
  "method": "audit.read",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:auditor@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-06-02T10:00:00.000Z",
    "range": { "from_seq": 7 }
  }
}
```

The answer holds the fourteen calls whole. These parts say who did what, and
when. The entry of each `task.create` also names the task it made:

```json
{
  "result": {
    "entries": [
      { "seq": 7, "envelope": { "method": "task.create", "params": { "from": "human:alice@example.org", "ts": "2026-05-17T09:05:00.000Z" } },
        "made": { "task_id": "tsk_01HF7YAT010009WDVSQ5ZMMZ0N" } },
      { "seq": 8, "envelope": { "method": "task.update", "params": { "from": "agent:triage-bot#v3.2", "ts": "2026-05-17T09:05:01.200Z" } } },
      { "seq": 9, "envelope": { "method": "whisper.ask", "params": { "from": "agent:triage-bot#v3.2", "ts": "2026-05-17T09:05:06.000Z" } } },
      { "seq": 10, "envelope": { "method": "whisper.answer", "params": { "from": "human:alice@example.org", "ts": "2026-05-17T09:05:31.000Z" } } },
      { "seq": 11, "envelope": { "method": "task.complete", "params": { "from": "agent:triage-bot#v3.2", "ts": "2026-05-17T09:05:44.000Z" } } },
      { "seq": 12, "envelope": { "method": "decide.override", "params": { "from": "human:alice@example.org", "ts": "2026-05-17T09:09:12.000Z" } } },
      { "seq": 13, "envelope": { "method": "deliberate.open", "params": { "from": "service:support-policy@example.org", "ts": "2026-05-17T09:09:13.000Z" } } },
      { "seq": 14, "envelope": { "method": "deliberate.comment", "params": { "from": "human:bob@example.org", "ts": "2026-05-17T09:14:40.000Z" } } },
      { "seq": 15, "envelope": { "method": "deliberate.vote", "params": { "from": "human:bob@example.org", "ts": "2026-05-17T09:14:52.000Z" } } },
      { "seq": 16, "envelope": { "method": "deliberate.vote", "params": { "from": "human:carol@example.org", "ts": "2026-05-17T09:20:05.000Z" } } },
      { "seq": 17, "envelope": { "method": "deliberate.close", "params": { "from": "service:support-policy@example.org", "ts": "2026-05-17T09:20:06.000Z" } } },
      { "seq": 18, "envelope": { "method": "task.create", "params": { "from": "service:support-policy@example.org", "ts": "2026-05-17T09:20:07.000Z" } },
        "made": { "task_id": "tsk_01HF7YAT05001HE5B0KXY78V39" } },
      { "seq": 19, "envelope": { "method": "task.update", "params": { "from": "agent:credit-issuer#v1.1", "ts": "2026-05-17T09:20:08.000Z" } } },
      { "seq": 20, "envelope": { "method": "task.complete", "params": { "from": "agent:credit-issuer#v1.1", "ts": "2026-05-17T09:20:11.000Z" } } }
    ]
  }
}
```

They cover one ticket, three people, two agents, one override and one vote,
and they name the four MCP calls the agents made.

The log here has a hash chain, so the auditor also asks whether it still holds
together:

```json
{
  "jsonrpc": "2.0",
  "id": "10-16",
  "method": "audit.verify_chain",
  "params": {
    "workspace": "wsp_support_triage",
    "from": "human:auditor@example.org",
    "to": "service:coordinator@example.org",
    "ts": "2026-06-02T10:00:03.000Z"
  }
}
```

```json
{
  "result": {
    "status": "verified",
    "ok": true,
    "entries_total": 21,
    "entries_checked": 21,
    "entries_unchecked": 0
  }
}
```

Each entry still links to the one before. To be sure that none has gone from
the end, the auditor compares the chain's head with a copy kept outside the
coordinator ([SPECIFICATION.md §10.2](../SPECIFICATION.md#102-verification)).

---

## 10.4 What the example shows

A review led to a vote and then to a second task, all in one log, and both
agents named their MCP calls in the same way. Alice's edit needed no special
screen to be useful later, because its diff and tags could be read as soon as
she sent it.

Another support team would arrange its work differently. CHAP provides the
wire format, the identity model and the audit log, and your application
decides the steps. [`../workspaces/`](../workspaces/README.md) has tested
designs for eight kinds of workspace to start from.

---

## 10.5 Where to go from here

| To | Read |
|---|---|
| Implement CHAP | [`SPECIFICATION.md`](../SPECIFICATION.md) and [`reference/`](../reference/) |
| Combine it with other protocols | [`integrations/CHAP-with-MCP.md`](../integrations/CHAP-with-MCP.md), [`integrations/CHAP-with-A2A.md`](../integrations/CHAP-with-A2A.md) and [`integrations/CHAP-with-OIDC-OAuth2.md`](../integrations/CHAP-with-OIDC-OAuth2.md) |
| Deploy it | [`integrations/CHAP-deployment-patterns.md`](../integrations/CHAP-deployment-patterns.md) |
| Check your signer and chain against the expected outputs | [`conformance/test-vectors.md`](../conformance/test-vectors.md) |
| Propose a change to the protocol | [`CONTRIBUTING.md`](../CONTRIBUTING.md) |
