/**
 * An accepted call can make something that the coordinator gives an id. The
 * call cannot hold that id, so its entry on the log names it under `made`
 * (SPECIFICATION 10.1). The chain link covers the call alone, so a verifier
 * from before 0.3.7 still verifies the chain.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { Coordinator, linkHash, type AuditEntry, type CoordinatorOptions } from "../src/index.js";
import { SqliteStore } from "../src/storage/sqlite.js";

const PROFILES = ["core/1.0", "review/1.0", "whisper/1.0", "deliberation/1.0", "handoff/1.0",
  "control/1.0", "routing/1.0", "modes/1.0", "audit-scitt/1.0"];
const [ANA, BEN, BOT, OTHER] = ["human:ana", "human:ben", "agent:bot", "agent:other"];

function start(options: Partial<CoordinatorOptions> = {}) {
  const coord = new Coordinator({ enableChain: true, ...options });
  let n = 0;
  const send = (method: string, from: string, params: Record<string, unknown> = {}): any => {
    const answer = coord.dispatch({ jsonrpc: "2.0", id: String(++n), method, params: { workspace: "wsp_made", from, ...params } }) as any;
    assert.ok(answer.result, `${method}: ${JSON.stringify(answer.error)}`);
    return answer.result;
  };
  const entries = (): AuditEntry[] => send("audit.read", ANA).entries;
  return { coord, send, entries };
}

/** Makes one of everything the coordinator gives an id, and says which id each call was answered with. */
function makeEverything(send: ReturnType<typeof start>["send"]): Array<[method: string, made: Record<string, string>]> {
  send("workspace.create", ANA, { profiles: PROFILES });
  for (const [uri, type] of [[ANA, "human"], [BEN, "human"], [BOT, "agent"], [OTHER, "agent"]]) send("participant.join", uri!, { type });
  const made: Array<[string, Record<string, string>]> = [];
  const task = (mode = "production"): string => {
    const { task_id } = send("task.create", ANA, { assignee: BOT, kind: "draft", input: {}, mode, routing_hints: { criticality: "low" } });
    made.push(["task.create", { task_id }]);
    return task_id;
  };
  const reviewed = task("trial");
  send("task.complete", BOT, { task_id: reviewed, output: { body: "one" } });
  made.push(["decide.override", { artefact_id: send("decide.override", BEN, {
    task_id: reviewed, rationale: "It says two.", diff: [{ op: "replace", path: "/body", value: "two" }] }).override_artefact_id }]);
  const open = task();
  made.push(["whisper.ask", { whisper_id: send("whisper.ask", BOT, {
    to: [ANA], task_id: open, question: "Which one?", options: [{ id: "a", label: "A" }], deadline_ms: 60_000, default_if_lapsed: "a" }).whisper_id }]);
  made.push(["handoff.propose", { handoff_id: send("handoff.propose", BOT, { to: OTHER, tasks: [{ task_id: open }] }).handoff_id }]);
  made.push(["deliberate.open", { deliberation_id: send("deliberate.open", ANA, {
    to: [ANA, BEN], question: "Ship it?", rule: "all_approve" }).deliberation_id }]);
  made.push(["control.snapshot", { artefact_id: send("control.snapshot", ANA).snapshot_artefact_id }]);
  made.push(["task.route", { artefact_id: send("task.route", ANA, { task_id: open, candidates: [BOT, OTHER] }).decision_artefact }]);
  made.push(["review.depth", { artefact_id: send("review.depth", ANA, { task_id: open }).decision_artefact }]);
  made.push(["escalate.auto", { artefact_id: send("escalate.auto", ANA, { task_id: open }).decision_artefact }]);
  made.push(["control.supersede", { task_id: send("control.supersede", ANA, {
    task_id: open, reason: "Asked again.", successor_task: { kind: "draft", assignee: BOT, input: {} } }).new_task_id }]);
  const stuck = task();
  made.push(["escalate.raise", { task_id: send("escalate.raise", BOT, {
    original_task_id: stuck, reason: "Needs a person.", new_task: { kind: "draft", assignee: BEN, input: {} } }).new_task_id }]);
  return made;
}

test("an entry names what its call made, and no other entry has the field", () => {
  const { send, entries } = start();
  const made = makeEverything(send);
  const log = entries();
  assert.deepEqual(log.filter((e) => e.made).map((e) => [e.envelope!.method, e.made]), made);
  assert.equal(new Set(made.map(([method]) => method)).size, 11, "every method that makes something is here");
  for (const e of log) if (!e.made) assert.ok(!made.some(([method]) => method === e.envelope!.method), e.envelope!.method);
});

test("tasks finished in another order are still told apart", () => {
  const { send, entries } = start();
  send("workspace.create", ANA, { profiles: ["core/1.0"] });
  for (const uri of [ANA, BOT]) send("participant.join", uri, { type: uri.split(":")[0] });
  const ids = ["first", "second", "third"].map((title) => send("task.create", ANA, { assignee: BOT, kind: "draft", input: { title } }).task_id);
  for (const task_id of [...ids].reverse()) send("task.complete", BOT, { task_id, output: {} });
  const titles = new Map(entries().filter((e) => e.made).map((e) => [e.made!.task_id, (e.envelope!.params as any).input.title]));
  assert.deepEqual(ids.map((id) => titles.get(id)), ["first", "second", "third"]);
});

test("the chain link covers the call alone, so a verifier from before the field still verifies", () => {
  const { send, entries } = start();
  makeEverything(send);
  let head = `sha256:${"0".repeat(64)}`;
  for (const e of entries()) {
    assert.equal(e.prev_hash, head);
    head = linkHash(e.envelope, head);
  }
  assert.equal(send("audit.verify_chain", ANA).status, "verified");
  assert.equal(send("workspace.describe", ANA).evidence_head, head);
});

test("a repeated task.create made nothing, and adds no entry", () => {
  const { send, entries } = start();
  send("workspace.create", ANA, { profiles: ["core/1.0"] });
  for (const uri of [ANA, BOT]) send("participant.join", uri, { type: uri.split(":")[0] });
  const call = { assignee: BOT, kind: "draft", input: {}, idempotency_key: "once" };
  const { task_id } = send("task.create", ANA, call);
  assert.equal(send("task.create", ANA, call).task_id, task_id);
  assert.deepEqual(entries().filter((e) => e.made).map((e) => e.made), [{ task_id }]);
});

test("a store keeps the field, and a log from before it still loads and verifies", () => {
  const dir = mkdtempSync(join(tmpdir(), "chap-made-"));
  try {
    const path = join(dir, "chap.db");
    const first = start({ store: new SqliteStore(path) });
    makeEverything(first.send);
    const log = first.entries();
    const second = start({ store: new SqliteStore(path) });
    assert.deepEqual(second.entries(), log);

    const old = start();
    makeEverything(old.send);
    for (const e of old.coord.workspaces.get("wsp_made" as any)!.audit) delete e.made;
    assert.equal(old.send("audit.verify_chain", ANA).status, "verified");
    assert.ok(old.entries().every((e) => !("made" in e)));
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
