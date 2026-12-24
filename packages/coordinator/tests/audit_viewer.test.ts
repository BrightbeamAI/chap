/**
 * tools/audit-viewer.html checks a log's hash chain in the browser, and its
 * verdict is the one audit.verify_chain gives for the same log.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import vm from "node:vm";
import { Coordinator } from "../src/index.js";
import { canonicalize } from "../src/canonical.js";

const PAGE = readFileSync(new URL("../../../tools/audit-viewer.html", import.meta.url), "utf8");
const [CHECK, REST] = [...PAGE.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g)].map((m) => m[1]);

interface Checked {
  status: "none" | "broken" | "not_evaluated" | "verified";
  checked: number; unchecked: number; from: number | null; problems: string[]; headChecked: boolean;
}
type Entry = Record<string, any>;

const page = vm.runInNewContext(`${CHECK}
  ({ canonicalize, sha256, checkChain })`, { TextEncoder }) as {
  canonicalize: (v: unknown) => string;
  sha256: (text: string) => string;
  checkChain: (entries: Entry[], head?: string | null) => Checked;
};

/** The words the page shows, from the second script with the page left out. */
const words = vm.runInNewContext(
  `${/function chainVerdict[\s\S]*?\n}\n/.exec(REST)![0]} chainVerdict`,
) as (result: Checked, audit: Entry[]) => { colour: string; lines: string[] };

const copy = <T>(v: T): T => JSON.parse(JSON.stringify(v)) as T;

/** A log with an accepted call of each kind the check reads, and one refusal. */
function reviewed() {
  const coord = new Coordinator({ enableChain: true, defaultProfiles: ["core/1.0", "review/1.0"] });
  const send = (method: string, from: string, params: Record<string, unknown> = {}) =>
    coord.dispatch({ jsonrpc: "2.0", id: `${method}-${coord.workspaces.get("w")?.audit.length ?? 0}`, method,
      params: { workspace: "w", from, ...params } }) as { result?: Record<string, any>; error?: { code: number } };
  send("workspace.create", "human:lead@example.org");
  send("participant.join", "human:lead@example.org", { type: "human", role: "reviewer" });
  send("participant.join", "agent:drafter@example.org", { type: "agent" });
  const { task_id } = send("task.create", "human:lead@example.org",
    { kind: "reply", assignee: "agent:drafter@example.org", review_required: true, input: { subject: "Café, naïve, 😀" } }).result!;
  send("task.complete", "agent:drafter@example.org", { task_id, output: { body: "Draft" }, reviewers: ["human:lead@example.org"] });
  // An agent that decides on its own work is refused, and the refusal is on the log.
  assert.ok(send("decide.approve", "agent:drafter@example.org", { task_id }).error);
  send("decide.override", "human:lead@example.org",
    { task_id, diff: [{ op: "replace", path: "/body", value: "Better" }], rationale: "Clearer", tags: ["tone"] });
  const [ws] = copy(coord.snapshot()) as Entry[];
  return { coord, audit: ws.audit as Entry[], head: ws.chain_head as string };
}

test("the page's SHA-256 is SHA-256", () => {
  for (const text of ["", "abc", "a".repeat(55), "a".repeat(56), "a".repeat(64), "é😀".repeat(1000)]) {
    assert.equal(page.sha256(text), "sha256:" + createHash("sha256").update(text, "utf8").digest("hex"));
  }
});

test("the page writes the canonical JSON the coordinator hashes, and refuses what it refuses", () => {
  const value = { b: [1, -0, 2 ** 53 - 1, null, true], a: { "é": "\u2028\n\"", "😀": "x", z: "" }, "\ue000": 1, "\u{10000}": 2 };
  assert.equal(page.canonicalize(value), canonicalize(value).toString());
  for (const bad of [0.5, 2 ** 53, { a: "\ud800" }]) {
    assert.throws(() => page.canonicalize(bad));
    assert.throws(() => canonicalize(bad));
  }
});

test("a whole log with its head is verified, with the refusals it records", () => {
  const { coord, audit, head } = reviewed();
  assert.ok(audit.some((e) => e.outcome), "the log records the refused decision");
  const verdict = coord.dispatch({ jsonrpc: "2.0", id: "v", method: "audit.verify_chain", params: { workspace: "w" } }) as Entry;
  const checked = page.checkChain(audit, head);
  assert.deepEqual([checked.status, checked.checked], [verdict.result.status, verdict.result.entries_checked]);
  assert.deepEqual(copy(words(checked, audit)), { colour: "good", lines: [`All ${audit.length} entries match the chain.`] });
});

test("without the head, the page says the last entry is not vouched for", () => {
  const { audit } = reviewed();
  const checked = page.checkChain(audit);
  assert.equal(checked.status, "verified");
  assert.match(words(checked, audit).lines[1], /no chain head/);
});

test("every change to a log is found, and the page says where", () => {
  const { audit, head } = reviewed();
  const last = audit.length - 1;
  const refusal = audit.findIndex((e) => e.outcome);
  const changes: Array<[string, (log: Entry[]) => void, RegExp]> = [
    ["an edited call", (log) => { log[3].envelope.params.kind = "other"; }, /the link at seq 4 does not match/],
    ["an edited last call", (log) => { log[last].envelope.params.rationale = "None"; }, /the last entry does not match the chain head/],
    ["an edited refusal", (log) => { log[refusal].outcome.code = -32000; }, new RegExp(`the link at seq ${refusal + 1} `)],
    ["a refusal moved under envelope", (log) => { log[refusal].envelope = log[refusal].request; }, new RegExp(`the entry at seq ${refusal} is malformed`)],
    ["a removed entry", (log) => { log.splice(3, 1); }, /seq 4 follows seq 2/],
    ["a removed last entry", (log) => { log.pop(); }, /the last entry does not match the chain head/],
    ["a removed link", (log) => { delete log[3].prev_hash; }, /the link at seq 3 does not match/],
  ];
  for (const [name, change, said] of changes) {
    const log = copy(audit);
    change(log);
    const checked = page.checkChain(log, head);
    assert.equal(checked.status, "broken", name);
    assert.match(checked.problems.join("; "), said, name);
    assert.ok(checked.problems.length <= 2, `${name}: ${checked.problems.join("; ")}`);
    assert.equal(words(checked, log).colour, "bad", name);
  }
});

test("entries written before the chain was on are named as not checked", () => {
  const coord = new Coordinator({ defaultProfiles: ["core/1.0"] });
  const send = (method: string, params: Record<string, unknown>) =>
    coord.dispatch({ jsonrpc: "2.0", id: method, method, params: { workspace: "w", from: "human:lead@example.org", ...params } });
  send("workspace.create", {});
  send("participant.join", { type: "human", role: "admin" });
  const before = copy(coord.snapshot()) as Entry[];
  assert.equal(page.checkChain(before[0].audit, before[0].chain_head).status, "none");
  send("workspace.set_profiles", { profiles: ["core/1.0", "audit-scitt/1.0"] });
  send("task.create", { kind: "note", assignee: "human:lead@example.org", input: {} });
  const [ws] = copy(coord.snapshot()) as Entry[];
  const checked = page.checkChain(ws.audit, ws.chain_head);
  const verdict = coord.dispatch({ jsonrpc: "2.0", id: "v", method: "audit.verify_chain", params: { workspace: "w" } }) as Entry;
  assert.deepEqual([checked.status, checked.checked, checked.unchecked, checked.from],
    [verdict.result.status, verdict.result.entries_checked, verdict.result.entries_unchecked, verdict.result.checked_from_seq]);
  assert.match(words(checked, ws.audit).lines[0], /before carry no link and (was|were) not checked/);
});

test("a file that begins part-way through the log says so", () => {
  const { audit, head } = reviewed();
  const part = audit.slice(3);
  const checked = page.checkChain(part, head);
  assert.equal(checked.status, "verified");
  assert.match(words(checked, part).lines[1], /begins at seq 3\. The entries before it were not checked/);
});
