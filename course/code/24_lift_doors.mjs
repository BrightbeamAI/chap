/**
 * Film 24. One second: a gate in front of your code
 *
 * An AI agent changed a five to a one, all the tests passed, and the doors of a
 * lift shut on a woman in a wheelchair. Now there is a gate in front of that code.
 * Git itself turns a change down until two people have approved it, and one of
 * them is Ben, who has been mending lifts for thirty-four years.
 *
 * The program makes a small repository in a temporary folder, puts the gate in
 * front of it, and plays the story through. Farah and Ben would decide on a page in
 * the browser. Here the program stands in for them.
 *
 *     npm install
 *     node 24_lift_doors.mjs
 */
import { execFile } from "node:child_process";
import { mkdir, mkdtemp, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { promisify } from "node:util";
import {
  agentClient, contentHash, describeChange, propose, reviewerClient,
} from "@brightbeamai/chap-code-gate/gate";
import { installHooks } from "@brightbeamai/chap-code-gate/install-hooks";
import { loadConfig, makeCoordinator, makeServer } from "@brightbeamai/chap-server";
import { generateSigner } from "@brightbeamai/chap-server/client";
import { generateKeyFile } from "@brightbeamai/chap-server/keys";

let steps = 0;
const step = (text) => console.log(`\n${++steps}. ${text}`);

const folder = await mkdtemp(join(tmpdir(), "lift-"));
const repo = join(folder, "lift");                  // the software of the lift
const gateFolder = join(folder, "doors-gate");      // the gate, beside it
const configFile = join(gateFolder, "chap.config.json");
await mkdir(repo);
await mkdir(gateFolder);

const env = { ...process.env, CHAP_CONFIG: configFile, CHAP_NO_BROWSER: "1" };
const run = promisify(execFile);
const git = async (...args) => (await run("git", args, { cwd: repo, env })).stdout.trim();

/** Commit everything that has changed, and print what git makes of it. */
async function commit(message) {
  await git("add", "-A");
  try {
    await git("commit", "-q", "-m", message);
    console.log("  committed");
  } catch (why) {
    console.log("  git says:", why.stderr.split("\n")[0]);
  }
}

// ---------------------------------------------------------------------------------
step("The software of the lift. The doors stay open for five seconds");

/** What is in lift.py. */
const doors = (seconds, more = "") => `# How the lift behaves.
DOOR_OPEN_SECONDS = ${seconds}
${more}`;
await git("init", "-q", "-b", "main");
await git("config", "user.name", "Farah");
await git("config", "user.email", "farah@lifts.example");
await git("config", "commit.gpgsign", "false");
await writeFile(join(repo, "lift.py"), doors(5));
await commit("How the lift behaves");

// ---------------------------------------------------------------------------------
step("A gate for the code that runs the doors. It takes two people");

await writeFile(configFile, JSON.stringify({
  workspace: "wsp_lift_doors",
  profiles: ["core/1.0", "review/1.0", "modes/1.0", "control/1.0",
    "security-signed/1.0", "audit-scitt/1.0"],
  mode: "trial",                                    // nothing goes in without a person
  mode_ceiling: "trial",
  humans: [
    { uri: "human:farah", display_name: "Farah", email: "farah@lifts.example", role: "reviewer" },
    { uri: "human:ben", display_name: "Ben", email: "ben@lifts.example", role: "reviewer" },
  ],
  agent: { uri: "agent:coder", display_name: "Coder", role: "drafter" },
  review: { rule: "all_approve" },                  // both of them have to say yes
  require_signatures: "humans",
  chain: true,
  store: ":memory:",
  port: 8797,
}, null, 2));

process.env.CHAP_ENROLMENT_CODE = "LIFT-DOORS";     // what a person types the first time they come
const config = await loadConfig(configFile);
const server = await makeServer(config, await makeCoordinator(config));
await new Promise((ready) => server.listen(config.port, "127.0.0.1", ready));
await installHooks(repo, { gateDir: gateFolder, log: () => {} });

const base = `http://127.0.0.1:${config.port}`;
const gate = { dir: gateFolder, config, base, url: `${base}/chap` };
const coderKey = await generateKeyFile(config.agent.uri, join(gateFolder, "keys"));
const coder = await agentClient(gate, { keyPath: coderKey.path });

/** Coder asks for a change to go in. It proposes exactly what is in the folder now. */
async function ask(summary) {
  const change = await describeChange(repo, { summary, drafted_by: "Coder" });
  return (await propose(coder, change, { gate })).task_id;
}

/** Somebody who reviews. A decision is signed, and it names exactly what they were shown. */
async function reviewer(name) {
  const uri = `human:${name}`;
  const me = reviewerClient(gate, uri, await generateSigner(uri), process.env.CHAP_ENROLMENT_CODE);
  await me.call("participant.join", {
    type: "human", role: "reviewer", jwks: { keys: [me.signer.publicJwk] },
  });
  return async function decide(method, taskId, words = {}) {
    const { reviews } = await (await fetch(`${base}/api/reviews?reviewer=${uri}`)).json();
    const shown = reviews.find((review) => review.task_id === taskId);
    if (!shown) return console.log("  nobody is waiting for that decision any more");
    return me.call(method, {
      task_id: taskId,
      approved_artefact_digest: await contentHash(shown.artefact),
      round: await contentHash(shown.submission.envelope),
      ...words,
    });
  };
}
const farah = await reviewer("farah");
const ben = await reviewer("ben");
console.log("  Farah and Ben can review, and Coder can propose");

// ---------------------------------------------------------------------------------
step("Somebody says the lift is slow, so Coder turns the five into a one");
await writeFile(join(repo, "lift.py"), doors(1));
await commit("Make the lift quicker");

step("Coder has to ask first. Ben reads the change, and says no");
const quicker = await ask("Make the lift quicker");
await ben("decide.reject", quicker, {
  comment: "One second isn't long enough for a wheelchair, or a pram, or my mother.",
  request_revision: false,
});
const task = await (await fetch(`${base}/api/tasks/${quicker}`)).json();
console.log("  the change is", task.state);

// ---------------------------------------------------------------------------------
step("Coder leaves the doors alone, has the lift wait downstairs, and adds a test");
await writeFile(join(repo, "lift.py"), doors(5, 'WAIT_AT_GROUND_FROM = "18:00"\n'));
await writeFile(join(repo, "test_doors.py"), `from lift import DOOR_OPEN_SECONDS


def test_doors_stay_open():
    # Ben: one second isn't long enough for a wheelchair, or a pram, or my mother.
    assert DOOR_OPEN_SECONDS >= 5
`);
const waits = await ask("Wait on the ground floor in the evenings");

step("Farah says yes. That is one of two");
await farah("decide.approve", waits);
await commit("Wait on the ground floor in the evenings");

step("Ben says yes as well");
await ben("decide.approve", waits, { comment: "That's fine. It'll be there when they come out." });
await commit("Wait on the ground floor in the evenings");

step("If somebody wonders in three years why that number is a five, they can look it up");
const lastCommit = await git("log", "-1", "--format=%B");
for (const line of lastCommit.split("\n")) console.log(`  ${line}`.trimEnd());

server.close();
await rm(folder, { recursive: true, force: true });

// Try this
//
// - Change "all_approve" to "any_one_approves". Farah's yes is enough then, and the
//   change goes in before Ben has seen it.
// - Go through your own code and find the places where a number turns into something
//   that happens to a person. Those are the ones that need a gate, and a Ben.
