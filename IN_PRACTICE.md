# CHAP in practice

These twelve situations show where teams reach for CHAP, from one person on a side project to manufacturing regulated under good manufacturing practice (GMP). The people, companies and figures in them are illustrative. If one of them looks like your week, start there.

CHAP defines what is recorded and how the records link together. You still pick the model, write the prompts, design the routing rules, interpret what your regulator asks, and judge whether a person's review was good enough.

The code samples call a coordinator in process, through the `@brightbeamai/chap-coordinator` package for Node.js or the `chap-coordinator` package for Python. The envelopes are the same over HTTP, and the reference servers send `application/json`, so any HTTP client works. The ids in the samples are short so that they are easy to read. A coordinator makes task ids such as `tsk_01HZ9YWQ7K3X8M2V4N6P8R0T2A`.

`audit.read` filters on `method`, `from`, `task_id` and `outcome`, and your code filters on anything else. Every entry holds `seq` and `arrived`. An accepted call is under `envelope` and, from 0.3.0, a refused one is under `request` with its `outcome`. When the chain is on, the entry also holds `prev_hash`. From 0.3.7 the entry of a call that made a task, or anything else with an id, names it under `made`, as `{ "task_id": "tsk_..." }` for a `task.create`.

In an older log the times often say which task a `task.create` made. The first ten characters after `tsk_` hold the millisecond the task was made in, as Crockford base32, and that millisecond falls between the `arrived` of the entry before the call and the `arrived` of the entry after it. Tasks made within the same millisecond cannot be told apart this way. [`chap-analytics`](./packages/chap-analytics/) reads a log both ways and marks the tasks it cannot be sure of.

## Contents

Small teams:
1. [The solo dev who cannot remember what they overrode](#1-the-solo-dev-who-cannot-remember-what-they-overrode)
2. [Marketing copy with one drafter and one editor](#2-marketing-copy-with-one-drafter-and-one-editor)
3. [The indie founder, the inbox, and the angry customer](#3-the-indie-founder-the-inbox-and-the-angry-customer)

Mid-size teams:
4. [Support ops at 03:00](#4-support-ops-at-0300)
5. [Sixty engineers and a code-review bot they do not trust the same way](#5-sixty-engineers-and-a-code-review-bot-they-do-not-trust-the-same-way)
6. [A junior, a partner, and a contract that ships tonight](#6-a-junior-a-partner-and-a-contract-that-ships-tonight)
7. [A Trust and Safety queue that answers to three auditors](#7-a-trust-and-safety-queue-that-answers-to-three-auditors)
8. [The creative shop and the client who "never approved that"](#8-the-creative-shop-and-the-client-who-never-approved-that)
9. [The internal Q&A bot that keeps getting the same thing wrong](#9-the-internal-qa-bot-that-keeps-getting-the-same-thing-wrong)

Regulated and enterprise:
10. [A pressure drop on the fill-finish line](#10-a-pressure-drop-on-the-fill-finish-line)
11. [Motor claims and the bereavement that changes everything](#11-motor-claims-and-the-bereavement-that-changes-everything)
12. [Five years on, the regulator asks](#12-five-years-on-the-regulator-asks)

---

## 1. The solo dev who cannot remember what they overrode

You ship to GitHub, and Cursor reviews every pull request. You accept most of its suggestions, reject some and rewrite a few. Three months in you have a vague sense that the bot is "pretty good", but you could not tell a friend which things it gets wrong.

Run a coordinator on your laptop, with SQLite underneath. The smallest setup is a few lines of Node.js.

```ts
import { Coordinator } from "@brightbeamai/chap-coordinator";
import { SqliteStore } from "@brightbeamai/chap-coordinator/storage/sqlite";

const coord = new Coordinator({ store: new SqliteStore("./chap.db") });
coord.dispatch({
  jsonrpc: "2.0", id: "init",
  method: "workspace.create",
  params: { workspace: "wsp_my_reviews", profiles: ["core/1.0", "review/1.0"] }
});
coord.dispatch({
  jsonrpc: "2.0", id: "j1",
  method: "participant.join",
  params: { workspace: "wsp_my_reviews", from: "human:me@local", type: "human", role: "owner" }
});
coord.dispatch({
  jsonrpc: "2.0", id: "j2",
  method: "participant.join",
  params: { workspace: "wsp_my_reviews", from: "agent:cursor@local", type: "agent", role: "reviewer" }
});
```

Then call the coordinator from the script that handles your pull requests. When Cursor produces a review, record it as the output of a task that Cursor's agent did, and open a CHAP review on that output, as the [90-second tour](./docs/tour.md) does. The agent sends these calls because whoever does the work cannot also approve it.

```ts
const created = coord.dispatch({
  jsonrpc: "2.0", id: nextId(),
  method: "task.create",
  params: {
    workspace: "wsp_my_reviews",
    from: "human:me@local",
    kind: "code_review",
    assignee: "agent:cursor@local",
    input: { pr_id: "PR-482" }
  }
});
const taskId = created.result.task_id;

coord.dispatch({
  jsonrpc: "2.0", id: nextId(),
  method: "task.complete",
  params: {
    workspace: "wsp_my_reviews",
    from: "agent:cursor@local",
    task_id: taskId,
    output: cursorReview  // whatever Cursor returned
  }
});

coord.dispatch({
  jsonrpc: "2.0", id: nextId(),
  method: "review.request",
  params: {
    workspace: "wsp_my_reviews",
    from: "agent:cursor@local",
    task_id: taskId,
    artefact: cursorReview,
    to: "human:me@local"
  }
});
```

When you reject what Cursor wrote, your script sends a `decide.reject` with a comment and tags. When you edit it before merging, your script sends a `decide.override` with the diff and a one-line rationale.

```json
{
  "method": "decide.override",
  "params": {
    "workspace": "wsp_my_reviews",
    "task_id": "tsk_pr_482",
    "from": "human:me@local",
    "logical_id": "lgl_pr_482_review",
    "intent_preserved": true,
    "diff": [
      { "op": "replace", "path": "/comments/0/severity",
        "value": "info" }
    ],
    "rationale": "The bot flags an unused parameter on every event handler. Our handlers follow a framework signature, so this is a false positive.",
    "tags": ["false-positive", "framework-pattern-misread"]
  }
}
```

Two months in, you run the override analyser.

```bash
$ npx tsx reference/core-plus-review/analyze-overrides.ts --db ./chap.db wsp_my_reviews

  Override report for wsp_my_reviews

Total overrides:  47

┌─ Tag frequency ───────────────────────────────────────────┐
│  false-positive            ██████████████████  31 (66.0%)
│  framework-pattern-misread █████████████·····  22 (46.8%)
│  cosmetic-pref             █████·············   8 (17.0%)
└──────────────────────────────────────────────────────────┘
...
```

Your next prompt for Cursor can name the framework pattern that the bot keeps misreading.

## 2. Marketing copy with one drafter and one editor

At an early-stage company one person drafts the long copy, and another edits and approves it. They have added an agent that turns the client's brief into a first draft, which the drafter refines and the editor signs off before it ships.

The agent's drafts are fine, and some weeks better than fine. The editor still makes the same kinds of edit, softening corporate openers, turning passive sentences round and cutting one cliché in particular. Every Friday the team retunes the agent's prompt from what they remember of the week.

With Core and `review/1.0`, every brief is a task and the agent's first draft is an artefact. Each revision the editor makes is an override, with tags picked from a short list.

```json
{
  "method": "decide.override",
  "params": {
    "workspace": "wsp_marketing",
    "task_id": "tsk_brief_acme_q3_2026",
    "from": "human:editor@studio.com",
    "logical_id": "lgl_brief_acme_q3_2026",
    "intent_preserved": true,
    "diff": [
      { "op": "replace", "path": "/sections/0/text",
        "value": "We help teams ship faster. Here's how." }
    ],
    "rationale": "Opener was generic corporate boilerplate.",
    "tags": ["opener-rewritten", "tone-corporate-to-warm"]
  }
}
```

The team agrees on the tags. A few are enough for a query on the audit log to show what the editor keeps changing.

After two months of normal work, the tag histogram shows `opener-rewritten` at 62 percent. The next prompt bans three opener patterns by name, and a month later the team can see in the log that the cliché count has dropped.

`modes/1.0` is useful here too. The agent works in `trial`, where every output is reviewed, until the spread of tags looks stable. When it does, the team decides to move the agent to `production`, where the editor checks a sample.

## 3. The indie founder, the inbox, and the angry customer

You run a small SaaS company. Support grew until you could not read every ticket, so you put a triage agent in front of the inbox. It drafts a response, and you approve, edit or escalate it. The plumbing is a webhook, the OpenAI API and Linear.

Six weeks in, a customer files a chargeback over a refund policy that they say your bot got wrong. You can find the customer's email and your final reply. OpenAI kept the bot's draft in its logs for thirty days, and you have rotated your keys since. You never wrote down why you accepted the draft, and you are not entirely sure you remember.

With CHAP, every ticket runs through a coordinator. The bot's draft, your approval or edit, and the final response are entries in the log, and with the hash chain on, each carries a `prev_hash` that links it to the one before. When the chargeback arrives, you read the entries for that ticket.

```ts
const audit = await coord.dispatch({
  jsonrpc: "2.0", id: "a1",
  method: "audit.read",
  params: {
    workspace: "wsp_support",
    filter: { task_id: "tsk_ticket_chargeback_8821" }
  }
});

for (const entry of audit.result.entries) {
  // A refused attempt is held under `request`, with an `outcome` beside it.
  const call = entry.envelope ?? entry.request;
  const refused = entry.outcome ? ` (refused ${entry.outcome.code})` : "";
  console.log(`[${entry.arrived}] ${call.method}${refused}`);
  console.log(`  from: ${call.params.from}`);
  console.log(`  ${JSON.stringify(call.params).slice(0, 120)}`);
}
```

The output shows the agent's draft, your approval and the final reply, in the order they happened. The log also shows that you approved six other tickets where the bot quoted the same wrong policy. You change the agent's retrieval so that it consults the policy document, and the next ticket is correct.

Six months later you hire a contractor. `workspace.describe` lists the members and profiles and gives the routing policy's URI (`routing_policy_uri`), and the rest of your policy lives with your deployment. The contractor learns how you work from the audit log, which shows what you keep overriding.

## 4. Support ops at 03:00

A mid-size SaaS company has around forty support staff across three time zones. Tier-1 staff clear the queue with responses that an AI agent has drafted, tier-2 specialists handle escalations, and a senior reviewer approves any refund over $500. The team uses Zendesk for tickets, Slack for everything else, and a drafting agent built in house.

At 03:00 in EMEA a shift lead takes over from the APAC team. Slack holds a 200-message thread about the night, with updates that have scrolled out of sight and a pinned message that says "see Linear for blockers". The blockers in Linear refer to Zendesk tickets, which the lead has to look up. After twenty minutes the lead has the picture, but still does not know which overnight refunds were approved against the policy that went live yesterday afternoon.

In CHAP, the APAC lead's last act of the shift is one envelope.

```json
{
  "method": "handoff.propose",
  "params": {
    "workspace": "wsp_support",
    "from": "human:apac.lead@acme.com",
    "to": "group:emea-shift",
    "handoff_id": "hnd_apac_emea_0517",
    "tasks": [
      { "task_id": "tsk_ticket_8821" },
      { "task_id": "tsk_ticket_8847" },
      { "task_id": "tsk_ticket_8903" }
    ],
    "summary": "8821 waits for the customer and needs nothing from you. 8847 went to legal at about 23:00 and they have it. Do not approve 8903 as it stands, because agent v2.4 quoted yesterday's shipping policy. We used the wrong-policy-quoted tag three times this shift, so I think the agent has not picked up the new policy. Engineering knows."
  }
}
```

The EMEA lead reads the handoff and starts work.

```ts
const shiftStart = "2026-05-17T02:00:00.000Z";  // ISO 8601, compared as text

// Find the handoffs proposed to the EMEA shift group
const proposals = coord.dispatch({
  jsonrpc: "2.0", id: "q1",
  method: "audit.read",
  params: {
    workspace: "wsp_support",
    filter: { method: "handoff.propose", outcome: "accepted" }
  }
});

for (const p of proposals.result.entries) {
  const { to, tasks, handoff_id } = p.envelope.params;
  if (to !== "group:emea-shift" || p.arrived < shiftStart) continue;

  for (const { task_id } of tasks) {
    // Every call that named the task by id: drafts, reviews, decisions.
    const history = coord.dispatch({
      jsonrpc: "2.0", id: nextId(),
      method: "audit.read",
      params: { workspace: "wsp_support", filter: { task_id, outcome: "accepted" } }
    });
    const latest = history.result.entries.at(-1);
    if (!latest) continue;
    console.log(`${task_id}: ${latest.envelope.method} at ${latest.arrived}`);
  }

  // Take the queue: the coordinator reassigns every task in the handoff.
  coord.dispatch({
    jsonrpc: "2.0", id: nextId(),
    method: "handoff.accept",
    params: { workspace: "wsp_support", from: "human:emea.lead@acme.com", handoff_id }
  });
}
```

When the EMEA lead accepts, the coordinator reassigns all three tasks. The note stays in the audit log, in the `handoff.propose` entry that lists the task ids, where it cannot scroll away or expire. The lead knows which ticket to leave alone, which one to chase engineering about, and which one is fine.

Three more profiles suit this team. `routing/1.0` uses the size of the refund and the risk tier to decide which tickets need senior eyes. `deliberation/1.0` puts a refund over $2000 to a vote of two reviewers. `whisper/1.0` lets the agent stop mid-draft and ask a tier-1 colleague "refund or replacement?". Most teams already do all this, across four tools and one Slack channel. In one log, a complaint that took ten minutes to investigate takes thirty seconds.

## 5. Sixty engineers and a code-review bot they do not trust the same way

A Series B startup has sixty engineers in four squads, and an AI bot (Greptile, Cursor's review feature or something in-house) reviews every pull request. Squad A loves it, and Squad B has muted it. One Wednesday the security squad asks whether the bot ever flagged a real security issue that somebody dismissed. Nobody can say, because a dismissal leaves no trace.

With CHAP a dismissal is a `decide.reject`, which carries a comment and tags.

```json
{
  "method": "decide.reject",
  "params": {
    "workspace": "wsp_eng_reviews",
    "task_id": "tsk_pr_review_12482",
    "from": "human:alice@acme.com",
    "comment": "Flagged SQL injection on line 47. Query is parameter-bound through sqlx; bot misread the template string interpolation.",
    "tags": ["security-flag", "false-positive"]
  }
}
```

Once a quarter the security squad queries the log, here in TypeScript.

```ts
const dismissals = coord.dispatch({
  jsonrpc: "2.0", id: "sec-q1",
  method: "audit.read",
  params: {
    workspace: "wsp_eng_reviews",
    filter: { method: "decide.reject", outcome: "accepted" }
  }
});

// Dates and tags are filtered client-side.
const byTag = {};
for (const e of dismissals.result.entries) {
  if (e.arrived < "2026-01-01T00:00:00Z" || e.arrived >= "2026-04-01T00:00:00Z") continue;
  const tags = e.envelope.params.tags ?? [];
  if (!tags.includes("security-flag")) continue;
  for (const tag of tags.filter(t => t !== "security-flag")) {
    byTag[tag] = (byTag[tag] || 0) + 1;
  }
}
console.log(byTag);
// { 'false-positive': 28, 'accepted-risk-tracked-in-jira': 3, ... }
```

Two profiles do most of the work. Under `audit-scitt/1.0`, a call to `audit.submit_to_scitt` hands a statement for each entry to a transparency service that the deployment connects. The security squad can then check the history of dismissals without asking engineering for write access to its tools. Under `modes/1.0`, security-sensitive work stays in `trial`, where every task is reviewed, and everything else runs in `production`.

One quarter's review counts 4,212 comments flagged for security and 31 dismissals, 28 of them tagged `false-positive` and 3 tagged `accepted-risk-tracked-in-jira`. The security squad has evidence for its audit. The bot's prompts are tuned against the false positives, and Squad B starts using the bot again because it is getting noticeably better.

## 6. A junior, a partner, and a contract that ships tonight

A junior associate, at a small law firm or in a company's legal team, does the first review of a master services agreement (MSA) with an AI assistant. The assistant flags clauses against the firm's template and suggests adjustments, and the junior approves a redlined version. Non-standard terms go to a partner.

At 18:00 on a Tuesday, with the MSA due out by 21:00, the junior approves what looks like a standard liability cap. The partner catches it in review at 19:30. Acme Corp is a Tier-A client, and Tier-A clients have a cap structure that is not negotiable, which the junior did not recognise. The partner rewrites the clause.

```json
{
  "method": "decide.override",
  "params": {
    "workspace": "wsp_legal_review",
    "task_id": "tsk_msa_acme_corp",
    "from": "human:smith.j@firm.com",
    "logical_id": "lgl_msa_acme_corp",
    "intent_preserved": false,
    "diff": [
      { "op": "replace", "path": "/clauses/liability/cap",
        "value": "24_months_fees" },
      { "op": "add", "path": "/clauses/liability/carve_outs",
        "value": "IP-indemnity-uncapped" }
    ],
    "rationale": "Acme is Tier-A; the 12-month cap shouldn't have left juniors' desks. Updating to the Tier-A structure. This is an escalation miss, junior should have flagged when they saw the client name.",
    "tags": ["liability-cap-modified", "tier-a-client", "junior-escalation-miss"],
    "policy_refs": ["firm.contract-policy.v3#tier-a-clients"]
  }
}
```

The override carries `intent_preserved: false` because the partner replaced the junior's decision with a different one. Over a quarter, the count of `junior-escalation-miss` tags shows the firm which juniors need training.

```ts
const overrides = coord.dispatch({
  jsonrpc: "2.0", id: "tr-q1",
  method: "audit.read",
  params: {
    workspace: "wsp_legal_review",
    filter: { method: "decide.override", outcome: "accepted" }
  }
});

// Tags and dates are filtered client-side.
const misses = overrides.result.entries.filter(e =>
  e.arrived >= lastQuarterStart &&
  (e.envelope.params.tags ?? []).includes("junior-escalation-miss"));

// Group by junior to see who needs training. The junior's sign-off is
// the review.request that sent the redline to the partner.
const byJunior = new Map();
for (const e of misses) {
  const requests = coord.dispatch({
    jsonrpc: "2.0", id: nextId(),
    method: "audit.read",
    params: {
      workspace: "wsp_legal_review",
      filter: { method: "review.request", task_id: e.envelope.params.task_id, outcome: "accepted" }
    }
  });
  const junior = requests.result.entries[0].envelope.params.from;
  byJunior.set(junior, (byJunior.get(junior) || 0) + 1);
}
```

The partner's right to approve a Tier-A change rests on bar admission and partnership in the firm, which are credentials that bodies outside the workspace issue. Under the verifiable-credentials profile (`identity-vc/1.0`), a verifier the firm supplies checks them when the partner calls `participant.join`, and the join entry records a digest of what was presented. Decisions carry no credential, so a later reader of the log ties the override to the partner's join entry.

## 7. A Trust and Safety queue that answers to three auditors

On a community platform with ten million users, an AI classifier triages each reported post as hate, harassment, child sexual abuse material (CSAM) or violence. A person then decides whether to leave the post up, take it down, escalate it to law enforcement or remove the user from the platform.

Three groups ask for the record of those decisions. Regulators, under the EU Digital Services Act (DSA) and the UK Online Safety Act, require statements of reasons for takedowns and meaningful review by a person on the harder calls. Law enforcement sends subpoenas for the histories of particular users. Creators appeal takedowns through an internal process that needs the original decision.

Today three logging pipelines serve them and do not quite agree. The DSA pipeline logs the policy cited and the reviewer, the law enforcement pipeline logs the user, the content hash and the legal hold, and the appeals pipeline logs the reviewer's free-text reasoning. When something contentious happens, reconciling them is somebody's full-time job.

A CHAP workspace replaces the three pipelines with one log. A takedown decision looks like this.

```json
{
  "method": "decide.approve",
  "params": {
    "workspace": "wsp_ts",
    "task_id": "tsk_report_19204821",
    "from": "human:reviewer.j@platform.com",
    "comment": "Targeted harassment of a named person. It matches s.3.2, and three other accounts reported the same user this week.",
    "tags": ["harassment", "targeted", "pattern-of-behaviour"],
    "decision": "take-down",
    "policy_refs": ["community.guidelines.v18#harassment", "DSA.art.16"]
  }
}
```

`decide.approve` has no field for the decision or the policies. A coordinator keeps the fields it does not know in the log entry, so the platform adds these two for the readers of its log.

The DSA statement of reasons is then a template filled in from the log.

```ts
function generateDSAStatement(taskId: string): string {
  const chain = coord.dispatch({
    jsonrpc: "2.0", id: nextId(),
    method: "audit.read",
    params: { workspace: "wsp_ts", filter: { task_id: taskId, outcome: "accepted" } }
  });
  const entries = chain.result.entries;

  const approval = entries.find(e => e.envelope.method === "decide.approve");
  const decision = approval.envelope.params;
  // The classifier's output is the artefact its review.request carried.
  const classification = entries.find(
    e => e.envelope.method === "review.request"
  ).envelope.params.artefact;

  return `
Statement of Reasons (DSA Article 17)
=====================================
Content removed under: ${decision.policy_refs.join(", ")}
Decision date: ${approval.arrived}
Classification: ${classification.category}
Confidence: ${classification.confidence}
Human review: ${decision.from}
Reasoning: ${decision.comment}
Appeal: respond within 14 days at ...
`;
}
```

The response to a subpoena is the slice of the log that concerns the user, and an appeal refers to the original `decide.approve`. When the regulator audits a quarter later, `audit.read` returns the full log.

Regulators want evidence that a third party can check, so `audit-scitt/1.0` matters most here. It switches the hash chain on, and `audit.submit_to_scitt` hands a statement for each entry to a transparency service that the platform connects, whose receipts a third party can check without trusting the platform. High-stakes calls, such as removing a high-profile user, go to a panel of two reviewers and a supervisor under `deliberation/1.0`. New versions of the classifier come in under `modes/1.0`, in shadow, then trial, then production.

## 8. The creative shop and the client who "never approved that"

A creative agency of fifteen people uses AI for first drafts of copy, for images and for video storyboards. Several people review each piece before it goes to the client, and nothing goes ahead until the client approves.

Six months later the campaign is running and the client's new chief marketing officer (CMO) is furious. This is not the tagline they signed off, the CMO says, and they never approved this version.

The agency has the original brief in a Slack thread from May, the internal revisions in Figma comments from June, and the version that went to the client in an email from July. A reply two days later says "looks great let's go". It came from the CMO's predecessor, who left the company in September, and nobody can find the version the new CMO means.

Under `security-signed/1.0` and `identity-oidc/1.0`, the client signs the approval with a key bound to their OIDC identity. The approval carries `approved_artefact_digest`, the digest of the final artefact, and the coordinator refuses the approval if that digest does not match the artefact under review. Anyone who holds the client's public key from a source outside the agency can check the signature. The log shows which version was approved, by which named person, when, and against which brief.

On the client's side, the signing flow looks like this, simplified.

```ts
// Client receives a "please approve" link to the review.
// They click through, see the final artefact, click Approve.
// The browser signs the approval with the OIDC-bound key.

import { canonicalize, signEnvelope } from "@brightbeamai/chap-coordinator";

const envelope = {
  jsonrpc: "2.0", id: nextId(),
  method: "decide.approve",
  params: {
    workspace: "wsp_agency_acme_q4",
    task_id: "tsk_campaign_q4_launch",
    from: "human:cmo@client.example",
    ts: new Date().toISOString(),
    // SHA-256 over the JCS form of the artefact the client saw. The
    // coordinator refuses the approval if another one is under review.
    approved_artefact_digest: "sha256:7f8e9d0c..."
  }
};

// signEnvelope(canonical bytes, private key, kid) returns "ed25519:<kid>:<base64>".
const sig = signEnvelope(canonicalize(envelope), clientPrivateKey, clientKid);
await fetch(coordinatorUrl, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ ...envelope, sig })
});
```

When the new CMO disputes the tagline, the agency reads the log. The signed approval carries the artefact's digest, and if one character of the artefact changes, its digest stops matching the one the client signed. Overrides from the internal reviews carry tags (`tone`, `imagery`, `factual-correction`, `client-preference`), and over time these show which AI tools suit which kinds of work.

## 9. The internal Q&A bot that keeps getting the same thing wrong

At a company of 500 people, a Q&A bot answers employees' questions about benefits, IT, expense policies and internal tools, using retrieval over the company's documents (RAG). It answers around 70 percent of them, and escalates the other 30 percent to experts in HR, on the IT helpdesk or in finance.

The experts have no easy way to feed corrections back into the bot, so they answer the employee by email and move on. The bot keeps making the same mistakes. Nobody records which expert validated which answer, and new employees ask the same questions next quarter.

With `whisper/1.0`, the bot can ask the experts a typed question when it is uncertain, with a default for when no one answers.

```json
{
  "method": "whisper.ask",
  "params": {
    "workspace": "wsp_hr_questions",
    "task_id": "tsk_employee_q_8821",
    "from": "agent:hr-bot",
    "to": ["group:hr-team"],
    "question": "Employee is asking about parental-leave eligibility for adoption. Policy doc doesn't explicitly say. Do we treat adoption same as biological?",
    "options": [{"id": "yes-same"}, {"id": "no-different"}, {"id": "needs-case-by-case"}],
    "default_if_lapsed": "needs-case-by-case",
    "deadline_ms": 600000
  }
}
```

An HR partner taps `yes-same` in thirty seconds, which sends a `whisper.answer` with `answer_option: "yes-same"`. The bot reads the answer from that entry.

```ts
// Inside the agent's run loop
const asked = coord.dispatch({
  jsonrpc: "2.0", id: nextId(),
  method: "whisper.ask",
  params: { /* as above */ }
});
const whisperId = asked.result.whisper_id;

// Later: the answer is the whisper.answer entry for this whisper.
const answers = coord.dispatch({
  jsonrpc: "2.0", id: nextId(),
  method: "audit.read",
  params: {
    workspace: "wsp_hr_questions",
    filter: { method: "whisper.answer", task_id: "tsk_employee_q_8821", outcome: "accepted" }
  }
});
const answer = answers.result.entries
  .map(e => e.envelope.params)
  .find(p => p.whisper_id === whisperId);

if (answer) {
  // answer.answer_option is the chosen option id, e.g. "yes-same".
  // Record it in our policy KB so we don't ask again next time.
  await pushToKB({
    question_class: "parental-leave-adoption",
    policy_ref: "hr.parental-leave.v3#adoption-eligibility",
    answer: answer.answer_option
  });
}
```

If nobody answers within `deadline_ms`, the lapse check that the deployment runs (`checkWhisperLapses` in TypeScript, `check_whisper_lapses` in Python) records a `notify.message` entry that carries the default. An answer is in the log as a `whisper.answer` entry, and the bot copies it into its knowledge base, so the next time the question comes up it quotes the policy directly.

`review/1.0` handles the rest. When the bot does answer a tricky question, the experts spot-check it and override with a rationale. The team uses the collected overrides in the next training cycle.

## 10. A pressure drop on the fill-finish line

At 03:14 on a Sunday, a predictive-maintenance agent flags a deviation at a biopharmaceutical site regulated under GMP. It monitors an isolator, iso-3, on a fill-finish line, where a medicine is filled into vials and sealed. Differential pressure there dropped to 8.2 millibar, against a minimum of 10.0, for six minutes during batch BX-48219.

What happens next involves Annex 11 (computerised systems), Annex 1 (sterile manufacture), ICH Q9 (quality risk management) and ICH Q10 (evidence for management review). The inspector, arriving possibly six months later, will ask whether the batch should have been released, by whom, on what evidence and under which procedure.

Today the answer lives in four systems. The historian (AVEVA PI) has the pressure trace, the quality management system (Veeva Vault) has the deviation record, the site's daily management board (iObeya) has the shift leader's note, and the batch record is somewhere between SAP and a printed paper file. An inspector who says "walk me through batch BX-48219" gets a presentation assembled from all four.

A site that uses CHAP has the whole story in one log, which opens with the agent's flag.

```json
{
  "method": "task.create",
  "params": {
    "workspace": "wsp_site_fill_finish_b3",
    "from": "agent:pdm-isolator-monitor#v2.4",
    "kind": "deviation_review",
    "assignee": "human:shift.lead@biopharma.com",
    "input": {
      "kind": "deviation_flag",
      "logical_id": "lgl_dev_2026_05_17_B3_001",
      "subject": "Isolator iso-3 dP below threshold during batch BX-48219",
      "evidence": {
        "historian_tag": "PI:ISO3.DP",
        "window": ["2026-05-17T03:14:00Z", "2026-05-17T03:20:00Z"],
        "value_min": "8.2",
        "threshold": "10.0"
      }
    },
    "routing_hints": {
      "criticality": "high",
      "risk_tier": "GMP-batch-affecting"
    },
    "policy_refs": ["GMP.Annex-1.s.4", "site-procedure.fill-finish.v12"]
  }
}
```

Eight hours later, after an investigation, the qualified person (QP) signs the release.

```json
{
  "method": "decide.approve",
  "params": {
    "workspace": "wsp_site_fill_finish_b3",
    "task_id": "tsk_qp_release_BX_48219",
    "from": "human:qp.tanaka@biopharma.com",
    "comment": "Deviation investigated. The cause was a brief HVAC pressure imbalance, and the product was not affected. CAPA-2026-0419 covers the HVAC tuning. Batch released under Annex 1 s.4.30.",
    "logical_id": "lgl_batch_BX_48219_disposition",
    "signature_meaning": "qp_release",
    "policy_refs": ["GMP.Annex-1.s.4.30"]
  }
}
```

When the inspector visits in October, the site can show the receipt a transparency service issued for that entry under `audit-scitt/1.0`, and the inspector checks it with that service, independently of the site. The compliance officer prepares with a single query.

```python
from chap_coordinator import Coordinator
from chap_coordinator.storage.sqlite import SqliteStore

coord = Coordinator(store=SqliteStore("./site.db"))  # the site's store

# Pull the story for batch BX-48219; logical_id is filtered client-side
entries = coord.dispatch({
    "jsonrpc": "2.0", "id": "q1", "method": "audit.read",
    "params": {
        "workspace": "wsp_site_fill_finish_b3",
        "from": "human:compliance@site.example",
    },
})["result"]["entries"]

for entry in entries:
    call = entry.get("envelope") or entry["request"]
    params = call["params"]
    if params.get("logical_id") != "lgl_batch_BX_48219_disposition":
        continue
    print(entry["arrived"], call["method"], params["from"], entry.get("outcome", ""))
    if call["method"] == "decide.approve" and params.get("signature_meaning") == "qp_release":
        print(f"  QP's note: {params['comment']}")
```

Eight profiles work together here, each for something the site already has to do.

| Profile | What the site uses it for |
|---|---|
| `review/1.0` | Reviewing the deviation and starting a corrective and preventive action (CAPA) |
| `modes/1.0` | Moving the maintenance agent from shadow to production |
| `control/1.0` | Recording each raise of the mode ceiling. A workspace's mode is fixed at creation until `workspace.set_mode` is built |
| `identity-vc/1.0` | Checking the QP's status, which is a regulatory credential |
| `security-signed/1.0` | Signatures on a par with handwritten ones, as Annex 11 expects |
| `audit-scitt/1.0` | Statements that a transparency service registers and the inspector can check |
| `deliberation/1.0` | CAPA decisions that several parties make |
| `handoff/1.0` | Handing over a shift with the context of the batch |

## 11. Motor claims and the bereavement that changes everything

A UK motor insurer is regulated by the Financial Conduct Authority (FCA) and subject to the Consumer Duty. An AI agent takes the first notification of each loss, drafts coverage assessments and recommends settlements. People approve everything that a customer sees.

A claimant calls about a side-impact collision the previous Saturday, and mentions in passing that they were driving to their mother's funeral when it happened. The agent's intake module flags the disclosure as a sign of vulnerability.

The regulator wants evidence that a person gave the case a meaningful review before any decision affected the customer, and that the vulnerability was factored into the outcome. If the customer ever complains, the Financial Ombudsman Service wants the same. The UK's Senior Managers and Certification Regime (SMCR), or Ireland's equivalent (IAF/SEAR), asks which named individual was accountable.

The agent's task envelope carries what the routing needs.

```json
{
  "method": "task.create",
  "params": {
    "workspace": "wsp_motor_claims_uk",
    "kind": "fnol_triage",
    "from": "agent:fnol-triage-bot#v3.2",
    "assignee": "human:harper.s@insurer.com",
    "input": {
      "claim_ref": "MTR-2026-198421",
      "vulnerability_flags": ["recent_bereavement_in_household"]
    },
    "routing_hints": {
      "criticality": "high",
      "risk_tier": "consumer-duty-vulnerable",
      "max_review_lapse_hours": 4
    },
    "policy_refs": ["FCA.PS22-9", "internal.vulnerability-policy.v4"]
  }
}
```

The vulnerability flag sends the file to a senior handler within four hours, whatever the size of the claim. In the AI's draft assessment she notices two scratches on the rear bumper classed as new damage, and she remembers from a previous claim that this make of car often arrives with cosmetic blemishes from transport. She also reads about the customer's circumstances, and decides that the £200 goodwill payment described in the firm's vulnerability policy is appropriate.

```json
{
  "method": "decide.override",
  "params": {
    "workspace": "wsp_motor_claims_uk",
    "task_id": "tsk_settlement_MTR-2026-198421",
    "from": "human:harper.s@insurer.com",
    "logical_id": "lgl_claim_MTR-2026-198421",
    "intent_preserved": true,
    "diff": [
      { "op": "replace", "path": "/settlement/amount", "value": 4800 },
      { "op": "add", "path": "/settlement/goodwill",
        "value": { "amount": 200, "reason": "bereavement_acknowledgement" } }
    ],
    "rationale": "The customer told us of a recent bereavement during the intake call, so I applied the vulnerability policy. The scratches the AI found on the rear bumper look older than the collision and are common on this model, so I took them out of the estimate. The net change is £600.",
    "tags": ["vulnerability-policy-applied", "ai-damage-misclassified", "fair-outcome-adjustment"],
    "policy_refs": ["FCA.PS22-9.fair-outcome", "internal.vulnerability-policy.v4#bereavement"]
  }
}
```

A year later a complaint about a different customer reaches the Ombudsman, and the regulator, as it routinely does, samples nearby files for context. The team prepares its evidence by reading the log.

```python
from datetime import datetime

# coord is the insurer's coordinator, opened on its store as in §10
entries = coord.dispatch({
    "jsonrpc": "2.0", "id": "q2", "method": "audit.read",
    "params": {"workspace": "wsp_motor_claims_uk",
               "filter": {"outcome": "accepted"}},
})["result"]["entries"]

def about_claim(entry):
    params = entry["envelope"]["params"]
    return (params.get("logical_id") == "lgl_claim_MTR-2026-198421"
            or (params.get("input") or {}).get("claim_ref") == "MTR-2026-198421")

def arrived(entry):
    return datetime.fromisoformat(entry["arrived"].replace("Z", "+00:00"))

# Show that meaningful review happened, with timing
chain = [e for e in entries if about_claim(e)]
trigger = next(e for e in chain if e["envelope"]["method"] == "task.create")
review = next(e for e in chain if e["envelope"]["method"] == "decide.override")
override = review["envelope"]["params"]
print(f"Vulnerability flag at: {trigger['arrived']}")
print(f"Senior handler decision at: {review['arrived']}")
print(f"Lapse: {arrived(review) - arrived(trigger)}")  # well under 4 hours
print(f"Handler: {override['from']}")
print(f"Policy applied: {override['policy_refs']}")
print(f"Rationale: {override['rationale']}")
```

## 12. Five years on, the regulator asks

Advisors at a wealth management firm use an AI assistant to draft suitability assessments, retirement projections and rebalancing recommendations. The firm is subject to SOX-404 (US), IAF/SEAR (Ireland) or SMCR (UK), regimes that make individuals personally accountable for the advice given to customers.

The person who holds the CF1, PCF or SMF24 role, depending on the regime, carries that accountability. To reconstruct a piece of advice today, they go back through the CRM, the planning tool, the agent's transcript, the email to the client and the PDF report. In an inspection, the advisor's defence depends on showing exactly what they reviewed, what the AI suggested, and what they changed and why, across years.

With CHAP, every piece of advice is a task and the AI's proposal is an artefact. The advisor signs her approval, or her override, with a key bound to her OIDC identity. The call names the version of the firm's advice rubric in effect at the time.

```json
{
  "method": "decide.approve",
  "params": {
    "workspace": "wsp_advice",
    "task_id": "tsk_rebalance_advice_client_4821",
    "from": "human:advisor.lee@firm.com",
    "approved_artefact_digest": "sha256:9f2c41d07e5b86a3c1f04d92b7e8a65032cd19f7480be6a5d3172c9e4fb8a016",
    "comment": "The client is still building up savings. The target allocation matches the risk profile we assessed in November 2025, and nothing material has changed since. I accept the proposal as drafted.",
    "logical_id": "lgl_client_4821_advice_q2_2026",
    "signature_meaning": "advice_authorised",
    "policy_refs": ["firm.advice-policy.v8", "MiFID-II.suitability"],
    "executable_expertise_version": "advice-rubric-v3.2",
    "advisor_credential": "vc:CF1#advisor.lee@firm.com"
  }
}
```

Five years later the advisor is inspected, and the compliance team replays the log.

```python
# coord is the firm's coordinator, opened on its store as in §10
entries = coord.dispatch({
    "jsonrpc": "2.0", "id": "q3", "method": "audit.read",
    "params": {
        "workspace": "wsp_advice",
        "filter": {"method": "decide.approve",
                   "from": "human:advisor.lee@firm.com",
                   "outcome": "accepted"},
    },
})["result"]["entries"]

# Keep the advice approvals inside the inspection window, client-side
audit = [e for e in entries
         if e["envelope"]["params"].get("signature_meaning") == "advice_authorised"
         and "2021-01-01" <= e["arrived"] < "2026-01-01"]

# Group by rubric version to show continuity of the control across the period
rubric_versions = {}
for e in audit:
    v = e["envelope"]["params"]["executable_expertise_version"]
    rubric_versions.setdefault(v, []).append(e)

for v, group in sorted(rubric_versions.items()):
    first = min(e["arrived"] for e in group)
    last = max(e["arrived"] for e in group)
    print(f"{v}: {len(group)} approvals, active {first} -> {last}")

# SOX-404 asks whether the control worked throughout the period. The rubric
# versions show that it was in use the whole time, and the transparency
# service's receipts show that the registered entries have not changed.
```

Under `identity-vc/1.0`, a verifier that the firm supplies checks the advisor's regulatory status, a credential the regulator issues, when she joins the workspace. Under `audit-scitt/1.0`, the firm calls `audit.submit_to_scitt` to hand a statement for each entry to an external transparency service, so the inspector can check what was registered without trusting the firm's systems. The recorded `control.set_mode_ceiling` calls show when the AI assistant's tasks were allowed into production.

---

## What the twelve situations share

The same few mechanisms keep coming back. People correct an agent's work in an override that carries the diff and the reason. An agent asks a question with a default for when nobody answers. One shift hands its work to the next with the context attached, and someone outside the system can verify a signed approval.

Every team here already does these things, in chat threads, ticket comments, email subject lines and spreadsheets. CHAP gives them one place to put that work and one format for it.

The fill-finish line and the wealth management firm run on the same calls as the solo developer, and use more of them, with stronger signatures, longer retention and more demanding readers. [`profiles/PROFILES.md`](./profiles/PROFILES.md) shows what you can add.
