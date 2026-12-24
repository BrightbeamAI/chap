/**
 * Typed method facade tests.
 *
 * Verifies that:
 *   - `coord.api.workspace.create({...})` etc. work as drop-in replacements
 *     for the dispatch pattern.
 *   - Audit chain semantics are identical regardless of which API is used.
 *   - Dispatch errors surface as CoordinatorError exceptions with code and message.
 *   - The standalone `call()` helper works without going through the facade.
 */

import { test, describe } from "node:test";
import assert from "node:assert/strict";

import { Coordinator } from "../src/coordinator.js";
import { call, CoordinatorError } from "../src/api.js";

describe("typed facade - basic operations", () => {
  test("workspace.create returns workspace id", () => {
    const c = new Coordinator();
    const r = c.api.workspace.create({ workspace: "wsp_facade" });
    assert.equal(r.workspace, "wsp_facade");
  });

  test("participant.join + task.create + decide.override end-to-end", () => {
    const c = new Coordinator();
    c.api.workspace.create({
      workspace: "wsp_e2e",
      profiles: ["core/1.0", "review/1.0"],
    });
    c.api.participant.join({
      workspace: "wsp_e2e",
      from: "human:alice@example.org",
      type: "human",
    });
    c.api.participant.join({
      workspace: "wsp_e2e",
      from: "agent:bot#v1",
      type: "agent",
    });
    c.api.participant.join({
      workspace: "wsp_e2e",
      from: "human:reviewer@example.org",
      type: "human",
    });
    const { task_id } = c.api.task.create({
      workspace: "wsp_e2e",
      from: "human:alice@example.org",
      assignee: "agent:bot#v1",
      kind: "draft",
      input: { ticket: "TKT-1" },
    });
    c.api.task.complete({
      workspace: "wsp_e2e",
      from: "agent:bot#v1",
      task_id,
      output: { reply: "draft reply" },
    });
    c.api.review.request({
      workspace: "wsp_e2e",
      from: "agent:bot#v1",
      task_id,
      artefact: { reply: "draft reply" },
      to: "human:reviewer@example.org",
    });
    const ov = c.api.decide.override({
      workspace: "wsp_e2e",
      from: "human:reviewer@example.org",
      task_id,
      diff: [{ op: "replace", path: "/reply", value: "improved reply" }],
      rationale: "Improved tone.",
      tags: ["tone-warmed"],
    });
    assert.ok(ov.override_artefact_id);
    assert.equal(ov.state, "completed");
    const result = ov.applied as { reply: string };
    assert.equal(result.reply, "improved reply");
  });
});

describe("typed facade - audit chain equivalence", () => {
  test("dispatch and api produce equivalent audit entries", () => {
    // Path A: dispatch directly
    const c1 = new Coordinator({ deterministicIds: true, deterministicClock: true });
    c1.dispatch({
      jsonrpc: "2.0", id: "1",
      method: "workspace.create",
      params: { workspace: "wsp_path_a" },
    });
    c1.dispatch({
      jsonrpc: "2.0", id: "2",
      method: "participant.join",
      params: { workspace: "wsp_path_a", from: "human:me", type: "human" },
    });

    // Path B: typed facade
    const c2 = new Coordinator({ deterministicIds: true, deterministicClock: true });
    c2.api.workspace.create({ workspace: "wsp_path_b" });
    c2.api.participant.join({ workspace: "wsp_path_b", from: "human:me", type: "human" });

    // The audit entries should have matching methods/params (ids differ
    // because envelope.id is generated, but everything else aligns).
    const a = c1.workspaces.get("wsp_path_a")!.audit;
    const b = c2.workspaces.get("wsp_path_b")!.audit;
    assert.equal(a.length, b.length);
    for (let i = 0; i < a.length; i++) {
      assert.equal(a[i].envelope!.method, b[i].envelope!.method);
      const ap = (a[i].envelope!.params as Record<string, unknown>);
      const bp = (b[i].envelope!.params as Record<string, unknown>);
      // Workspace ids differ but other fields are identical.
      delete ap.workspace; delete bp.workspace;
      assert.deepEqual(ap, bp);
    }
  });
});

describe("typed facade - error handling", () => {
  test("unknown workspace throws CoordinatorError with code", () => {
    const c = new Coordinator();
    assert.throws(
      () => c.api.task.create({
        workspace: "wsp_nope",
        from: "human:me",
        kind: "draft",
        input: {},
      }),
      (e: unknown) => {
        assert.ok(e instanceof CoordinatorError);
        assert.equal((e as CoordinatorError).code, -32602); // PARAMS
        return true;
      },
    );
  });

  test("missing required field throws with field name", () => {
    const c = new Coordinator();
    c.api.workspace.create({ workspace: "wsp_e" });
    assert.throws(
      // @ts-expect-error - deliberately missing `type`
      () => c.api.participant.join({ workspace: "wsp_e", from: "human:x" }),
      /Missing field: type/,
    );
  });
});

describe("typed facade - the profiles", () => {
  // Compiled with the types and then run, so a parameter that the types name
  // and the coordinator refuses fails one or the other.
  const LEAD = "human:lead@example.org", REVIEWER = "human:reviewer@example.org", BOT = "agent:bot#v1";
  const w = "wsp_profiles";
  const open = () => {
    const c = new Coordinator();
    c.api.workspace.create({ workspace: w, mode: "production", profiles: [
      "core/1.0", "review/1.0", "whisper/1.0", "deliberation/1.0", "handoff/1.0", "control/1.0", "routing/1.0"] });
    c.api.participant.join({ workspace: w, from: LEAD, type: "human" });
    c.api.participant.join({ workspace: w, from: REVIEWER, type: "human" });
    c.api.participant.join({ workspace: w, from: BOT, type: "agent" });
    const { task_id } = c.api.task.create({ workspace: w, from: LEAD, assignee: BOT, kind: "draft", input: {} });
    return { c, task_id };
  };

  test("a review a reviewer cannot decide is escalated", () => {
    const { c, task_id } = open();
    c.api.review.request({ workspace: w, from: BOT, task_id, to: REVIEWER, artefact: { amount: "450.00" } });
    assert.ok(c.api.review.acknowledge({ workspace: w, from: REVIEWER, task_id }).acknowledged);
    assert.equal(c.api.abstain.declare({ workspace: w, from: REVIEWER, task_id, reason: "Above my limit.", category: "out_of_authority" }).state, "abstained");
    const next = c.api.escalate.raise({ workspace: w, from: REVIEWER, original_task_id: task_id, new_task: { assignee: LEAD } });
    assert.equal(next.escalated_from, task_id);
  });

  test("a question, a vote and a handoff", () => {
    const { c, task_id } = open();
    const asked = c.api.whisper.ask({ workspace: w, from: BOT, to: [LEAD], task_id, question: "Which?",
      options: [{ id: "a" }, { id: "b" }], deadline_ms: 60_000, default_if_lapsed: "a" });
    assert.equal(c.api.whisper.answer({ workspace: w, from: LEAD, whisper_id: asked.whisper_id, answer_option: "b" }).task_id, task_id);

    const { deliberation_id } = c.api.deliberate.open({ workspace: w, from: LEAD, to: [LEAD, REVIEWER], rule: "all_approve", question: "Ship it?" });
    c.api.deliberate.comment({ workspace: w, from: LEAD, deliberation_id, comment: "Ready." });
    for (const from of [LEAD, REVIEWER]) c.api.deliberate.vote({ workspace: w, from, deliberation_id, vote: "yea" });
    assert.equal(c.api.deliberate.close({ workspace: w, from: LEAD, deliberation_id }).outcome, "approved");

    const { handoff_id } = c.api.handoff.propose({ workspace: w, from: BOT, to: LEAD, tasks: [{ task_id, next_action: "Finish it." }] });
    assert.equal(c.api.handoff.accept({ workspace: w, from: LEAD, handoff_id }).assignee, LEAD);
  });

  test("control and routing", () => {
    const { c, task_id } = open();
    assert.equal(c.api.task.route({ workspace: w, from: LEAD, task_id, candidates: [BOT] }).selected, BOT);
    assert.ok(c.api.review.depth({ workspace: w, from: LEAD, task_id, artefact_routing_hints: { confidence: "0.9" } }).depth);
    assert.equal(c.api.escalate.auto({ workspace: w, from: LEAD, task_id }).escalate, false);

    const paused = c.api.control.pause({ workspace: w, from: LEAD, scope: "participant", participant_uri: BOT });
    assert.equal(paused.scope, "participant");
    c.api.control.resume({ workspace: w, from: LEAD, scope: "participant", participant_uri: BOT });
    const { snapshot_artefact_id } = c.api.control.snapshot({ workspace: w, from: LEAD, include: ["mode_ceiling"] });
    assert.equal(c.api.control.set_mode_ceiling({ workspace: w, from: LEAD, new_ceiling: "trial" }).mode_ceiling, "trial");
    assert.deepEqual(c.api.control.rollback({ workspace: w, from: LEAD, to_snapshot_artefact_id: snapshot_artefact_id }).restored, ["mode_ceiling"]);
    const { new_task_id } = c.api.control.supersede({ workspace: w, from: LEAD, task_id, successor_task: { kind: "draft", assignee: BOT } });
    assert.equal(c.api.control.cancel({ workspace: w, from: LEAD, task_id: new_task_id }).state, "cancelled");
  });

  test("the descriptor and the log", () => {
    const { c } = open();
    const d = c.api.workspace.describe({ workspace: w });
    assert.deepEqual([d.id, d.members.length, d.task_count], [w, 3, 1]);
    const { entries, next_seq } = c.api.audit.read({ workspace: w, range: { from_seq: 1 }, filter: { method: "participant.join" } });
    assert.deepEqual([entries.length, next_seq], [3, d.audit_count]);
  });
});

describe("typed facade - standalone call() helper", () => {
  test("call() works without the namespace facade", () => {
    const c = new Coordinator();
    const r = call(c, "workspace.create", { workspace: "wsp_call" });
    assert.equal(r.workspace, "wsp_call");
  });
});
