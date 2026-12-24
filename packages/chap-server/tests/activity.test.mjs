// The desk's activity finds the entries about a task by the task's id. The
// call that made the task does not hold the id, so its entry names it under
// `made`. The desk runs in jsdom against a live server.
import { test } from "node:test";
import assert from "node:assert/strict";
import { join } from "node:path";
import { createChapServer } from "../index.mjs";
import { makeClient } from "../desk/chap-client.mjs";
import { openDesk } from "./desk-harness.mjs";
import { AGENT, project } from "./helpers.mjs";

test("a task's id finds the call that made the task as well as the calls on it", async () => {
  const { dir } = await project();
  const chap = await createChapServer({ configPath: join(dir, "chap.config.json") });
  const { base } = await chap.listen({ port: 0, host: "127.0.0.1", log: () => {} });
  const agent = makeClient({ url: `${base}/chap`, workspace: "wsp_test", from: AGENT });
  const tasks = [];
  for (const summary of ["First", "Second"]) {
    const { task_id } = await agent.call("task.create", { kind: "draft", assignee: AGENT, input: { summary } });
    tasks.push(task_id);
  }
  for (const task_id of tasks) await agent.call("task.update", { task_id, state: "in_progress" });
  const desk = await openDesk(base);
  try {
    desk.key("2");
    assert.ok(await desk.until(() => desk.w.document.querySelector("#activity .entry")));
    const rows = () => [...desk.w.document.querySelectorAll("#activity .entry")]
      .map((row) => [row.querySelector(".method").textContent, row.querySelector(".gist").textContent, row.querySelector(".who").title]);
    for (const [i, summary] of ["First", "Second"].entries()) {
      desk.$("act-filter").value = tasks[i];
      desk.$("act-filter").dispatchEvent(new desk.w.Event("input"));
      assert.deepEqual(rows(), [["task.update", "", tasks[i]], ["task.create", summary, tasks[i]]]);
    }
    assert.deepEqual(desk.errors, []);
  } finally {
    desk.close();
    await chap.close();
  }
});
