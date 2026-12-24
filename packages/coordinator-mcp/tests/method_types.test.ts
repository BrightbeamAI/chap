/**
 * The TypeScript types of a call's params name what the coordinator reads.
 *
 * packages/coordinator/src/methods.ts is written by hand, and up to 0.3.5 it
 * named parameters no coordinator takes: `escalate.raise` asked for a
 * `task_id`, and `deliberate.open` for `voters`. A call that followed the
 * types was refused. The MCP server's parameter tables are kept to what the
 * coordinators do, so the two are compared here.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import ts from "typescript";
import { SCHEMAS } from "../src/schemas.js";

const FILE = fileURLToPath(new URL("../../coordinator/src/methods.ts", import.meta.url));

/** What the types hold and the MCP tools leave out, with the reason. */
const TYPES_ONLY: Record<string, string[]> = {
  // Set by whoever runs the workspace, outside an assistant's conversation.
  "workspace.create": ["routing_policy_uri", "signature_policy", "step_up_window_sec", "min_acr"],
  // What a client joins with for itself; the MCP server joins nobody with keys.
  "participant.join": ["scopes", "capabilities", "jwks", "oidc_token", "vc_presentation"],
  // Kept in the log entry and read by nothing.
  "participant.leave": ["reason"],
  "decide.override": ["instance_id"],
  // An id of the caller's choosing. The tools take the coordinator's.
  "deliberate.open": ["deliberation_id"],
  "handoff.propose": ["handoff_id"],
  // Declared by the specification and refused (10.2).
  "audit.verify_chain": ["from_seq", "to_seq"],
};
/** Required by the tool and optional in the types, with the reason. */
const TOOL_REQUIRES: Record<string, string[]> = {
  "task.create": ["assignee"],              // `to` can name the assignee instead
  "audit.verify_receipt": ["workspace"],    // the receipt is checked alone
};
/** On every call (core/SPEC.md 2.2), so not listed per method. */
const EVERY_CALL = new Set(["workspace", "from", "to", "ts"]);

function paramTypes(): Map<string, Map<string, boolean>> {
  const program = ts.createProgram([FILE], {
    strict: true, target: ts.ScriptTarget.ES2022,
    module: ts.ModuleKind.NodeNext, moduleResolution: ts.ModuleResolutionKind.NodeNext,
  });
  const checker = program.getTypeChecker();
  const table = program.getSourceFile(FILE)!.statements
    .find((s): s is ts.InterfaceDeclaration => ts.isInterfaceDeclaration(s) && s.name.text === "MethodTable")!;
  const out = new Map<string, Map<string, boolean>>();
  for (const member of table.members) {
    const entry = (member as ts.PropertySignature).type as ts.TypeLiteralNode;
    const params = entry.members.find((m) => (m.name as ts.Identifier).text === "params")!;
    const type = checker.getTypeAtLocation((params as ts.PropertySignature).type!);
    out.set((member.name as ts.StringLiteral).text, new Map(checker.getPropertiesOfType(type)
      .map((p) => [p.name, !(p.flags & ts.SymbolFlags.Optional)])));
  }
  return out;
}

test("each method's params are the ones its MCP tool documents", () => {
  const types = paramTypes();
  assert.deepEqual([...types.keys()].map((m) => `chap.${m}`).sort(), Object.keys(SCHEMAS).sort());
  for (const [method, params] of types) {
    const schema = SCHEMAS[`chap.${method}`]!;
    const documented = Object.keys(schema.properties ?? {});
    const extra = [...params.keys()].filter((k) => !documented.includes(k) && !EVERY_CALL.has(k));
    assert.deepEqual(extra, TYPES_ONLY[method] ?? [], `${method}: in the types and not in the tool`);
    assert.deepEqual(documented.filter((k) => !params.has(k)), [], `${method}: in the tool and not in the types`);
    const required = schema.required ?? [];
    assert.deepEqual(required.filter((k) => params.get(k) === false && k !== "from"), TOOL_REQUIRES[method] ?? [],
      `${method}: required by the tool, optional in the types`);
    assert.deepEqual([...params].filter(([k, r]) => r && documented.includes(k) && !required.includes(k)).map(([k]) => k), [],
      `${method}: required by the types, optional in the tool`);
  }
});
