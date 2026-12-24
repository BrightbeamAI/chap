// A link to a review opens that review. A notice carries one, and the desk
// it opens may have older reviews waiting.
import { test } from "node:test";
import assert from "node:assert/strict";
import { join } from "node:path";
import { createChapServer } from "../index.mjs";
import { makeClient } from "../desk/chap-client.mjs";
import { openDesk } from "./desk-harness.mjs";
import { AGENT, project } from "./helpers.mjs";

test("a link opens the review it names, and the one waiting longest where it names none", async () => {
  const { dir } = await project();
  const chap = await createChapServer({ configPath: join(dir, "chap.config.json") });
  const { base } = await chap.listen({ port: 0, host: "127.0.0.1", log: () => {} });
  const agent = makeClient({ url: `${base}/chap`, workspace: "wsp_test", from: AGENT });
  const ids = [];
  for (const summary of ["first", "second", "third"]) {
    const { task_id } = await agent.call("task.create", { kind: "draft", assignee: AGENT, input: { summary }, review_required: true });
    await agent.call("task.complete", { task_id, output: { body: summary } });
    ids.push(task_id);
  }
  try {
    for (const [hash, title] of [[`#task=${ids[1]}`, "second"], [`#task=${ids[2]}`, "third"], ["", "first"], ["#task=tsk_unknown", "first"]]) {
      const desk = await openDesk(base, { hash });
      try {
        assert.ok(await desk.until(() => !desk.$("approve").disabled), hash);
        assert.equal(desk.text("r-title"), title, hash);
        assert.match(desk.w.location.hash, new RegExp(`task=${ids[["first", "second", "third"].indexOf(title)]}`), "the address names the review on show");
        assert.equal(desk.w.document.querySelector("#queue .item.selected").dataset.id, ids[["first", "second", "third"].indexOf(title)]);
      } finally {
        desk.close();
      }
    }
  } finally {
    await chap.close();
  }
});
