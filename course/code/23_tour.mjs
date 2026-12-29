/**
 * Film 23. Fourteen people and no beds: connect the agents you have
 *
 * Jules has three agents, made by three lots of people in three ways. None of them
 * has to be rebuilt. Each comes into the workspace by the door that it can use:
 *
 *   Rooms   can use tools, so it comes in through MCP          this file
 *   Route   talks to other agents, so it comes in through A2A   this file
 *   Crew    was built with LangGraph                            23_tour.py
 *
 * Whichever way they came in, they each have a name, and they are on the same log.
 *
 *     npm install
 *     node 23_tour.mjs
 */
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { InMemoryTransport } from "@modelcontextprotocol/sdk/inMemory.js";
import { Coordinator } from "@brightbeamai/chap-coordinator";
import { dispatchA2aMessage, makeChapAgentCard } from "@brightbeamai/chap-coordinator-a2a";
import { makeChapMcpServer } from "@brightbeamai/chap-coordinator-mcp";

const workspace = "wsp_tour";
const coordinator = new Coordinator();

let steps = 0, messages = 0;
const step = (text) => console.log(`\n${++steps}. ${text}`);

/** A CHAP call as it is, in JSON-RPC. This is what every door leads to. */
function call(from, method, params = {}) {
  const answer = coordinator.dispatch({
    jsonrpc: "2.0",
    id: `message-${++messages}`,
    method,
    params: { workspace, from, ...params },
  });
  if (answer.error) throw new Error(`${method}: ${answer.error.message}`);
  return answer.result;
}

step("One workspace. Jules and her three agents join it");
call("human:jules", "workspace.create", { profiles: ["core/1.0", "review/1.0", "whisper/1.0"] });
call("human:jules", "participant.join", { type: "human", role: "tour_manager" });
for (const name of ["route", "rooms", "crew"]) {
  call(`agent:${name}`, "participant.join", { type: "agent", role: "tour" });
}

step("Rooms comes in through MCP. To Rooms, the coordinator is one more set of tools");
const server = makeChapMcpServer(coordinator, { participant: "agent:rooms" });
const [oneEnd, otherEnd] = InMemoryTransport.createLinkedPair();   // stands in for a connection
await server.connect(oneEnd);
const roomsClient = new Client({ name: "rooms", version: "1.0.0" });
await roomsClient.connect(otherEnd);
const { tools } = await roomsClient.listTools();
console.log("  it finds", tools.length, "tools. One of them is", tools[3].name);

async function rooms(tool, args) {
  const answer = await roomsClient.callTool({
    name: `chap.${tool}`,
    arguments: { workspace, ...args },
  });
  return JSON.parse(answer.content[0].text);
}

step("Route comes in through A2A. To Route, the coordinator is one more agent to talk to");
const card = makeChapAgentCard({ baseUrl: "http://127.0.0.1:9090/" });
console.log("  its card lists", card.skills.length, "skills. One of them is", card.skills[3].id);

function route(skill, params) {
  const data = { skill: `chap.${skill}`, params: { workspace, ...params } };
  const message = {
    messageId: `message-${++messages}`,
    role: "user",
    parts: [{ kind: "data", data }],
  };
  return dispatchA2aMessage(coordinator, message, { participant: "agent:route" });
}

step("There is a strike, and Vienna becomes Graz. Jules says so once");
const move = { from: "Vienna", to: "Graz" };
const giveJob = (assignee) =>
  call("human:jules", "task.create", { assignee, kind: "move_show", input: move });
const lorries = giveJob("agent:route");
const beds = giveJob("agent:rooms");

step("Route turns the lorries round");
await route("task.complete", {
  task_id: lorries.task_id,
  output: { lorries: "turned round", arrive: "05:40" },
});

step("Rooms has a question first. Anything over 500 euros is for Jules to decide");
const question = await rooms("whisper.ask", {
  task_id: beds.task_id,
  to: ["human:jules"],
  question: "Cancelling Vienna costs 1,100 euros. Shall I?",
  options: [{ id: "yes", label: "Yes" }, { id: "no", label: "No" }],
  deadline_ms: 15 * 60 * 1000,
  default_if_lapsed: "no",
});
call("human:jules", "whisper.answer", { whisper_id: question.whisper_id, answer_option: "yes" });
await rooms("task.complete", {
  task_id: beds.task_id,
  output: { vienna: "cancelled", graz: "14 rooms" },
});

console.log("\nThe log");
for (const entry of call("human:jules", "audit.read").entries) {
  const { method, params } = entry.envelope;
  console.log(`  ${String(entry.seq).padStart(3)}  ${params.from.padEnd(13)} ${method}`);
}
await roomsClient.close();

// Try this
//
// - Print the names of all the tools that Rooms can see.
// - Which of these doors could your own agents use? Bring them in one at a time,
//   and begin with the one that keeps you awake.
