/**
 * The workspace designs in workspaces/, run on this reference.
 *
 * Each design's expected entries and chain head are compared with what the
 * run leaves. The Python suite reads the same files, so the same calls leave
 * the same log on both coordinators.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { Coordinator } from "../src/index.js";

type Json = any;
const DIR = join(dirname(fileURLToPath(import.meta.url)), "../../../workspaces");
const DESIGNS: Json[] = readdirSync(DIR).filter((f) => f.endsWith(".json")).sort()
  .map((f) => JSON.parse(readFileSync(join(DIR, f), "utf-8")));

/** Every call of a design in order, as workspaces/run.py makes them. */
function calls(d: Json): Json[] {
  const { workspace } = d.workspace;
  const { owner } = d.charter;
  const mode = d.workspace.mode_ceiling === "production" ? {} : { mode: "shadow" };
  return [
    { method: "workspace.create", params: { from: d.participants[0].uri, ...d.workspace } },
    ...d.participants.map(({ uri, ...rest }: Json) =>
      ({ method: "participant.join", params: { workspace, from: uri, ...rest } })),
    { method: "task.create", as: "charter", params: { workspace, from: owner, kind: "charter", assignee: owner, input: { workspace_kind: d.kind }, ...mode } },
    { method: "task.complete", params: { workspace, from: owner, task_id: "$charter.task_id", output: d.charter } },
    ...d.steps.map((s: Json) => ({ ...s, params: { workspace, from: s.who, ...s.params } })),
  ];
}

function fill(value: Json, results: Record<string, Json>): Json {
  if (typeof value === "string" && value.startsWith("$")) {
    const [name, field] = value.slice(1).split(".");
    return results[name!][field!];
  }
  if (Array.isArray(value)) return value.map((v) => fill(v, results));
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, fill(v, results)]));
  }
  return value;
}

test("there are designs to run", () => assert.ok(DESIGNS.length >= 8));

for (const design of DESIGNS) {
  test(`${design.kind}: the same calls leave the same log`, async () => {
    const coord = new Coordinator({ deterministicIds: true, deterministicClock: true, enableChain: true });
    const results: Record<string, Json> = {};
    let n = 0;
    for (const call of calls(design)) {
      const answer: Json = await coord.dispatch({
        jsonrpc: "2.0", id: String(++n), method: call.method, params: fill(call.params, results),
      } as Json);
      assert.equal(answer.error?.code, call.refused, `${n} ${call.method}: ${JSON.stringify(answer.error)}`);
      if (call.as) results[call.as] = answer.result;
    }
    const ws = coord.workspaces.get(design.workspace.workspace)!;
    assert.deepEqual({
      entries: ws.audit.length,
      refusals: ws.audit.filter((e) => e.outcome != null).length,
      evidence_head: ws.chain_head,
    }, design.expected);
  });
}
