/**
 * The playground's server, started as `npm start` starts it, with the scripted
 * agent: what the page reads from it, and what a reset leaves.
 */

import { test } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { TICKETS } from "../src/tickets.js";

type Task = { id: string; input: { ticket_id: string }; state: string; artefact_routing_hints?: Record<string, unknown> };
type Workspace = {
  created: string; mode: string; evidence_head: number; tasks: Task[];
  route_decisions: Array<{ task: string; decision_type: string; outcome: { escalate?: boolean } }>;
};

test("the page's data is complete, and a reset starts the workspace again", async () => {
  const dir = mkdtempSync(path.join(tmpdir(), "chap-playground-"));
  const server = spawn(process.execPath, ["--import", "tsx", fileURLToPath(new URL("../src/server.ts", import.meta.url))], {
    env: { ...process.env, PORT: "0", CHAP_DATA_DIR: dir, CHAP_MODEL_PROVIDER: "scripted" },
    stdio: ["ignore", "pipe", "inherit"],
  });
  try {
    const base = await new Promise<string>((resolve, reject) => {
      let said = "";
      server.stdout.on("data", (chunk) => {
        said += chunk;
        const at = said.match(/playground at (http:\/\/localhost:\d+)\//);
        if (at) resolve(at[1]);
      });
      server.on("exit", () => reject(new Error(`the server stopped: ${said}`)));
    });
    const drafted = async (since?: string): Promise<Workspace> => {
      for (let tries = 0; tries < 100; tries++) {
        const res = await fetch(`${base}/api/workspace`);
        const ws = (await res.json()) as Workspace;
        if (res.ok && ws.created !== since && ws.tasks.filter((t) => t.state === "review_requested").length >= TICKETS.length) return ws;
        await new Promise((r) => setTimeout(r, 50));
      }
      throw new Error("the bot did not draft every ticket");
    };
    const tickets = (ws: Workspace) => ws.tasks.map((t) => t.input.ticket_id).sort();
    const every = TICKETS.map((t) => t.id).sort();

    const first = await drafted();
    assert.deepEqual(tickets(first), every);
    assert.equal(first.mode, "trial");
    for (const task of first.tasks) {
      assert.match(String(task.artefact_routing_hints?.confidence), /^0\.\d+$/);
      assert.equal(task.artefact_routing_hints?.model_id, "scripted");
      assert.equal(first.route_decisions.filter((d) => d.task === task.id && d.decision_type === "escalate.auto").length, 1);
    }

    const reset = await fetch(`${base}/api/reset`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    assert.equal(reset.status, 200);
    const second = await drafted(first.created);
    assert.deepEqual(tickets(second), every);
    assert.equal(second.evidence_head, first.evidence_head);
    assert.ok(first.tasks.every((t) => !second.tasks.some((u) => u.id === t.id)));
  } finally {
    const stopped = new Promise((r) => server.once("exit", r));
    server.kill();
    await stopped;
    rmSync(dir, { recursive: true, force: true });
  }
});
