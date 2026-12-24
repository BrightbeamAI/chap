/**
 * The calls in examples/01 to 10 run on this reference as their pages show
 * them. The Python suite sends the same pages to its coordinator through
 * examples/run.py, which this file follows, so each page is true of both.
 * The five-minute start runs on the small Core server it tells people to start.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { readFileSync, readdirSync } from "node:fs";
import { createServer, type AddressInfo } from "node:net";
import { fileURLToPath } from "node:url";
import { Coordinator } from "../src/index.js";

type Json = any;
const DIR = new URL("../../../examples/", import.meta.url);
const PAGES = readdirSync(DIR).filter((f) => /^\d\d-.*\.md$/.test(f) && !f.startsWith("00")).sort();

/** An example that begins where another ends. */
const CARRIES_ON_FROM: Record<string, string> = { "03": "02" };

/** What the coordinator's clock decides, which a page shows as its story has it. */
const TIMES = new Set(["created", "joined", "arrived", "requested_at", "valid_from"]);

/** Each call of an example with the answer its page shows, where it shows one. */
function steps(number: string): Array<{ call: Json; shown?: Json }> {
  const before = CARRIES_ON_FROM[number];
  const out = before ? steps(before) : [];
  const page = readFileSync(new URL(PAGES.find((f) => f.startsWith(number))!, DIR), "utf8");
  for (const [, text] of page.matchAll(/^```json\n([\s\S]*?)^```$/gm)) {
    const value: Json = JSON.parse(text!);
    for (const block of Array.isArray(value) ? value : [value]) {
      if ("method" in block) out.push({ call: block });
      else if ("result" in block || "error" in block) out.at(-1)!.shown = block;
    }
  }
  return out;
}

/** Fails unless an answer holds everything the page shows of it, times aside. */
function agrees(shown: Json, answer: Json, at: string): void {
  if (Array.isArray(shown)) {
    assert.ok(Array.isArray(answer), at);
    assert.equal(answer.length, shown.length, `${at}: how many`);
    shown.forEach((s, i) => agrees(s, answer[i], `${at}[${i}]`));
  } else if (shown !== null && typeof shown === "object") {
    for (const [k, v] of Object.entries(shown)) {
      assert.ok(answer !== null && typeof answer === "object" && k in answer, `${at}.${k} is missing`);
      if (!TIMES.has(k)) agrees(v, answer[k], `${at}.${k}`);
    }
  } else {
    assert.equal(answer, shown, at);
  }
}

test("there are ten examples", () => assert.equal(PAGES.length, 10));

for (const page of PAGES) {
  test(`examples/${page}: every call gets the answer the page shows`, async () => {
    const coord = new Coordinator({ deterministicIds: true, deterministicClock: true, enableChain: true });
    for (const { call, shown } of steps(page.slice(0, 2))) {
      const answer = JSON.parse(JSON.stringify(await coord.dispatch(call)));
      const at = `${call.id} ${call.method}`;
      if (shown) agrees(shown, answer, at);
      else assert.ok(answer.result, `${at}: ${JSON.stringify(answer.error)}`);
    }
  });
}

/** A port nothing listens on. */
async function freePort(): Promise<number> {
  const probe = createServer().listen(0, "127.0.0.1");
  await new Promise((ready) => probe.once("listening", ready));
  const { port } = probe.address() as AddressInfo;
  await new Promise((closed) => probe.close(closed));
  return port;
}

test("examples/00-five-minute-start.md: every command gets an answer from the Core server", async (t) => {
  const page = readFileSync(new URL("00-five-minute-start.md", DIR), "utf8");
  const port = await freePort();
  const server = spawn(process.execPath, ["--import", "tsx", "reference/core/server.ts"],
    { cwd: fileURLToPath(new URL("..", DIR)), env: { ...process.env, PORT: String(port) }, stdio: ["ignore", "pipe", "inherit"] });
  t.after(() => server.kill());
  await new Promise((ready) => server.stdout.once("data", ready));

  // A body in double quotes escapes its quotes and holds the task's id as $TASK.
  let task = "";
  const answers: Json[] = [];
  for (const [, single, double] of page.matchAll(/^  -d (?:'([\s\S]*?)'|"([\s\S]*?[^\\])") \|/gm)) {
    const body = single ?? double!.replaceAll('\\"', '"').replaceAll("$TASK", task);
    const reply = await fetch(`http://127.0.0.1:${port}/chap`, { method: "POST", headers: { "content-type": "application/json" }, body });
    const answer: Json = await reply.json();
    assert.ok(answer.result, `${body}: ${JSON.stringify(answer.error)}`);
    task = answer.result.task_id ?? task;
    answers.push(answer);
  }
  assert.equal(answers.length, 7);
  assert.deepEqual(answers[0], JSON.parse(page.match(/^```json\n([\s\S]*?)^```$/m)![1]!));
  assert.deepEqual(answers[6].result.entries.map((e: Json) => e.envelope.method),
    ["participant.join", "participant.join", "task.create", "task.update", "task.complete"]);
});
