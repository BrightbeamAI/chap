// Text on a task comes from an agent, a service or whoever wrote to them. A
// character a reader cannot see is shown as a marker wherever the desk puts
// that text: the queue, the title, the input, the facts, the history, the
// activity and what the desk says of the task. The desk runs in jsdom
// against a live server.
import { test } from "node:test";
import assert from "node:assert/strict";
import { join } from "node:path";
import { createChapServer } from "../index.mjs";
import { makeClient } from "../desk/chap-client.mjs";
import { openDesk } from "./desk-harness.mjs";
import { AGENT, project } from "./helpers.mjs";

const HIDDEN = /[\p{Default_Ignorable_Code_Point}\p{Cf}\p{Zl}\p{Zp}\u2800\u00A0]/u;

test("an invisible character in a task's title, kind, input or note is a marker everywhere the desk shows it", async () => {
  const { dir } = await project();
  const chap = await createChapServer({ configPath: join(dir, "chap.config.json") });
  const { base } = await chap.listen({ port: 0, host: "127.0.0.1", log: () => {} });
  const agent = makeClient({ url: `${base}/chap`, workspace: "wsp_test", from: AGENT });
  const { task_id } = await agent.call("task.create", {
    kind: "refund\u200B", assignee: AGENT, review_required: true,
    input: { summary: "Refund of EUR \u202E001\u202C", account: "acc\u3164ount", "fie\u2060ld": "x", order: { ref: "A\u00AD1" }, tags: ["on\u200De"] },
  });
  await agent.call("task.update", { task_id, state: "in_progress", progress_note: "Looked\u200E up" });
  await agent.call("task.complete", { task_id, output: { body: "The refund is approved." } });
  const desk = await openDesk(base, { hash: `#task=${task_id}` });
  const markers = (selector) => [...desk.w.document.querySelectorAll(`${selector} .invisible`)].map((m) => m.textContent);
  const page = () => [...desk.w.document.querySelectorAll("*")]
    .flatMap((n) => [...n.attributes].map((a) => a.value).concat([...n.childNodes].filter((c) => c.nodeType === 3).map((c) => c.data)));
  try {
    assert.ok(await desk.until(() => markers("#r-input").length > 0 && !desk.$("approve").disabled));
    assert.deepEqual(markers("#queue .title"), ["⟨U+202E⟩", "⟨U+202C⟩"]);
    assert.deepEqual(markers("#r-title"), ["⟨U+202E⟩", "⟨U+202C⟩"]);
    assert.deepEqual(markers("#r-kind"), ["⟨U+200B⟩"]);
    assert.deepEqual(markers("#r-input dl"), ["⟨U+202E⟩", "⟨U+202C⟩", "⟨U+3164⟩", "⟨U+2060⟩", "⟨U+200D⟩"]);
    assert.deepEqual(markers("#r-input pre"), ["⟨U+00AD⟩"]);
    assert.deepEqual(markers("#r-history"), ["⟨U+200E⟩"]);
    assert.match(desk.$("r-input").querySelector(".alert").textContent, /Invisible characters/);

    // What the desk asks and says of the task.
    desk.key("a");
    await desk.settle(200);
    assert.deepEqual(markers("#confirm-body"), ["⟨U+202E⟩", "⟨U+202C⟩"]);
    desk.$("confirm-send").click();
    assert.ok(await desk.until(() => markers(".toast").length === 2));

    // The activity: a row's gist, its tooltip, and its JSON once it is opened.
    if (!desk.$("prompt").hidden) desk.$("prompt-close").click();
    desk.key("2");
    assert.ok(await desk.until(() => desk.w.document.querySelector("#activity .entry")));
    const row = [...desk.w.document.querySelectorAll("#activity .entry")].find((e) => /task\.create/.test(e.textContent));
    assert.match(row.querySelector(".gist").title, /⟨U\+202E⟩001⟨U\+202C⟩/);
    row.open = true;
    assert.ok(await desk.until(() => row.querySelector("pre.json .invisible")));

    assert.deepEqual(page().filter((t) => HIDDEN.test(t)), [], "none reaches the page as it is");
    assert.deepEqual(desk.errors, []);
  } finally {
    desk.close();
    await chap.close();
  }
});

test("while an artefact is edited, the desk says that the boxes do not show its invisible characters", async () => {
  const { dir } = await project();
  const chap = await createChapServer({ configPath: join(dir, "chap.config.json") });
  const { base } = await chap.listen({ port: 0, host: "127.0.0.1", log: () => {} });
  const agent = makeClient({ url: `${base}/chap`, workspace: "wsp_test", from: AGENT });
  const opened = {};
  for (const [name, output] of Object.entries({ message: { subject: "Refund", body: "EUR \u202E001" }, text: "EUR \u202E001", json: { amount: "EUR \u202E001" }, plain: { body: "EUR 100" } })) {
    const { task_id } = await agent.call("task.create", { kind: "draft", assignee: AGENT, input: {}, review_required: true });
    await agent.call("task.complete", { task_id, output });
    opened[name] = task_id;
  }
  try {
    for (const [name, task_id] of Object.entries(opened)) {
      const desk = await openDesk(base, { hash: `#task=${task_id}` });
      try {
        assert.ok(await desk.until(() => !desk.$("r-edit").hidden), name);
        desk.$("r-edit").click();
        assert.ok(await desk.until(() => desk.$("r-artefact").querySelector("textarea, input")), name);
        const said = desk.$("r-artefact").querySelector(".alert")?.textContent ?? "";
        if (name === "plain") assert.equal(said, "");
        else assert.match(said, /the boxes below do not show them/, name);
      } finally {
        desk.close();
      }
    }
  } finally {
    await chap.close();
  }
});
