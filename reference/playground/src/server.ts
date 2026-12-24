/**
 * Playground server.
 *
 * Routes:
 *   GET  /                   → static UI (role picker → role UIs)
 *   GET  /playground.js
 *   GET  /playground.css
 *   POST /rpc                → JSON-RPC endpoint (the real CHAP wire)
 *   GET  /events?participant=<uri>
 *                            → Server-Sent Events stream of envelopes
 *                              relevant to this participant
 *   GET  /api/workspace      → convenience: current workspace state
 *   GET  /api/audit?from_seq → convenience: audit entries
 *   GET  /api/tickets        → the ticket catalogue (for demo display)
 *   POST /api/reset          → wipe state, restart bot processing
 *   GET  /api/health         → model provider probe + workspace counts
 */

import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { readFile } from "node:fs/promises";
import type { AddressInfo } from "node:net";
import { fileURLToPath } from "node:url";
import path from "node:path";

import {
  Coordinator,
  E,
  type Envelope,
  MemoryStore,
  rpcError,
} from "@brightbeamai/chap-coordinator";
import { makePlaygroundPolicies } from "./policies.js";

import { makeFileStateStore } from "./state-store.js";
import {
  BOT_URI,
  probeProvider,
  processAllTickets,
  draftResponse,
} from "./ollama-agent.js";
import { TICKETS } from "./tickets.js";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

const PORT          = parseInt(process.env.PORT ?? "7777", 10);
const HOST          = process.env.CHAP_HOST ?? "127.0.0.1";
const WORKSPACE_ID  = "wsp_techcorp_support";
const MAYA_URI      = "human:maya@local";
const SAM_URI       = "human:sam@local";
const PUBLIC_DIR    = path.join(__dirname, "public");
const DATA_DIR      = process.env.CHAP_DATA_DIR ?? path.join(__dirname, "..", "data");

// ============================================================
//   Coordinator + state
// ============================================================

const memory = new MemoryStore();

const coord = new Coordinator({
  ...makePlaygroundPolicies(SAM_URI),
  // Each entry carries the hash of the one before it, as the page says.
  enableChain: true,
  store: memory,
  onAutoEscalate: (task, to) => {
    console.log(`[routing] auto-escalated task ${task.id} to ${to}`);
  },
});

const store = makeFileStateStore(coord, DATA_DIR);

// Stops the bot when a reset starts its work again.
let drafting = new AbortController();

// ============================================================
//   SSE fan-out: per-participant subscriber lists
// ============================================================

const sseClients = new Map<string, Set<ServerResponse>>();

function sseSubscribe(uri: string, res: ServerResponse): () => void {
  let set = sseClients.get(uri);
  if (!set) { set = new Set(); sseClients.set(uri, set); }
  set.add(res);
  return () => {
    set!.delete(res);
    if (set!.size === 0) sseClients.delete(uri);
  };
}

function sseBroadcast(uri: string, data: unknown) {
  const set = sseClients.get(uri);
  if (!set) return;
  const payload = `data: ${JSON.stringify(data)}\n\n`;
  for (const res of set) {
    try { res.write(payload); } catch { /* client gone */ }
  }
}

// Wire the coordinator's audit listener to SSE fan-out + persistence.
coord.onAudit((ws, entry) => {
  // Decide which participants care about this entry.
  // Simple rule: anything in this workspace is broadcast to all
  // currently-connected SSE clients of any participant in this
  // workspace. Real systems would filter by addressing; this is a
  // demo with 2 humans + 1 bot.
  for (const uri of sseClients.keys()) {
    // The message keeps the entry's own shape: an accepted call under
    // `envelope`, and a refused attempt under `request` with its `outcome`.
    const call = entry.outcome ? { request: entry.request, outcome: entry.outcome } : { envelope: entry.envelope };
    sseBroadcast(uri, { kind: "audit", seq: entry.seq, ...call, ts: entry.arrived });
  }
  // Persist asynchronously; if it fails we log but don't break dispatch.
  store.save().catch((e) => console.warn("state-store: save failed", e));
});

// ============================================================
//   Workspace bootstrap
// ============================================================

async function bootstrap(): Promise<void> {
  await store.load();
  const existing = coord.getWorkspace(WORKSPACE_ID);
  if (existing) {
    console.log(`[boot] loaded workspace ${WORKSPACE_ID} (audit length ${existing.audit.length})`);
    return;
  }

  // Fresh workspace.
  coord.dispatch({
    jsonrpc: "2.0", id: "boot-1", method: "workspace.create",
    params: {
      workspace: WORKSPACE_ID,
      profiles: ["core/1.0", "review/1.0", "routing/1.0"],
    },
  });

  // Join the three participants.
  coord.dispatch({
    jsonrpc: "2.0", id: "boot-2", method: "participant.join",
    params: { workspace: WORKSPACE_ID, from: MAYA_URI, type: "human", role: "front-line", display_name: "Maya" },
  });
  coord.dispatch({
    jsonrpc: "2.0", id: "boot-3", method: "participant.join",
    params: { workspace: WORKSPACE_ID, from: SAM_URI, type: "human", role: "senior", display_name: "Sam" },
  });
  coord.dispatch({
    jsonrpc: "2.0", id: "boot-4", method: "participant.join",
    params: { workspace: WORKSPACE_ID, from: BOT_URI, type: "agent", role: "drafter", display_name: "Triage Bot" },
  });
  // The coordinator service submits tasks on the bot's behalf; it must be a
  // member now that task.create enforces a membership floor.
  coord.dispatch({
    jsonrpc: "2.0", id: "boot-5", method: "participant.join",
    params: { workspace: WORKSPACE_ID, from: "service:coord@local", type: "service", role: "coordinator", display_name: "Coordinator" },
  });

  // Kick off the bot processing every ticket. This runs in the
  // background so the server can start serving immediately.
  void runBotProcessing();
}

async function runBotProcessing(): Promise<void> {
  const probe = await probeProvider();
  if (!probe.ok) {
    console.warn(`[bot] model not available: ${probe.detail}`);
    console.warn(`[bot] Tickets will not be drafted. Fix the provider, or unset it to use the scripted agent, then POST /api/reset.`);
    return;
  }
  console.log(`[bot] drafting ${TICKETS.length} tickets with ${probe.detail}`);
  try {
    await processAllTickets(coord, WORKSPACE_ID, TICKETS, MAYA_URI, {
      drafter: draftResponse,
      signal: drafting.signal,
      onProgress: (i, total) => console.log(`[bot] ${i}/${total} tickets drafted`),
    });
  } catch (e) {
    console.error("[bot] processing failed:", e);
  }
}

// ============================================================
//   HTTP request handling
// ============================================================

const MIME: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".js":   "application/javascript; charset=utf-8",
  ".css":  "text/css; charset=utf-8",
  ".svg":  "image/svg+xml",
  ".json": "application/json; charset=utf-8",
};

async function serveStatic(res: ServerResponse, fileName: string): Promise<void> {
  try {
    // Prevent directory traversal.
    const safe = fileName.replace(/\.\./g, "").replace(/^\/+/, "");
    const full = path.join(PUBLIC_DIR, safe || "index.html");
    const buf  = await readFile(full);
    const ext  = path.extname(full).toLowerCase();
    res.statusCode = 200;
    res.setHeader("Content-Type", MIME[ext] ?? "application/octet-stream");
    res.setHeader("Cache-Control", "no-cache");
    res.end(buf);
  } catch {
    res.statusCode = 404;
    res.end("Not found");
  }
}

function readBody(req: IncomingMessage): Promise<string> {
  return new Promise((resolve, reject) => {
    const chunks: Buffer[] = [];
    req.on("data",  (c: Buffer) => chunks.push(c));
    req.on("end",   () => resolve(Buffer.concat(chunks).toString("utf-8")));
    req.on("error", reject);
  });
}

// No Access-Control-Allow-Origin header is sent.
function jsonReply(res: ServerResponse, status: number, body: unknown): void {
  res.statusCode = status;
  res.setHeader("Content-Type", "application/json");
  res.end(JSON.stringify(body));
}

/**
 * Why a request may not reach the playground, or undefined. A page whose
 * own name resolves to this address arrives with that name as its Host, so
 * the Host must be one of this server's names (421): its loopback names on
 * its port, the address it listens on, and any in CHAP_ALLOWED_HOSTS, for
 * a proxy in front. The playground's pages come from this server, and a
 * browser sends a cross-site text/plain or form POST without asking first,
 * so a request with an Origin comes from one of those names (403) and a
 * POST carries JSON (415).
 */
function httpRefusal(req: IncomingMessage): { status: number; message: string } | undefined {
  const port = req.socket.localPort;
  const names = new Set([`127.0.0.1:${port}`, `localhost:${port}`, `[::1]:${port}`, `${HOST}:${port}`.toLowerCase()]);
  for (const name of (process.env.CHAP_ALLOWED_HOSTS ?? "").split(",")) {
    if (name.trim()) names.add(name.trim().toLowerCase());
  }
  if (!names.has((req.headers.host ?? "").toLowerCase())) {
    return { status: 421, message: "unknown host; set CHAP_ALLOWED_HOSTS to serve under another name" };
  }
  const origin = req.headers.origin;
  if (origin !== undefined) {
    let from: string | undefined;
    try { from = new URL(origin).host.toLowerCase(); } catch { from = undefined; }
    if (from === undefined || !names.has(from)) return { status: 403, message: "cross-origin requests are refused" };
  }
  if (req.method === "POST" && !(req.headers["content-type"] ?? "").toLowerCase().startsWith("application/json")) {
    return { status: 415, message: "a POST takes application/json" };
  }
  return undefined;
}

const server = createServer(async (req, res) => {
  const refused = httpRefusal(req);
  if (refused) return jsonReply(res, refused.status, { error: refused.message });
  let url: URL;
  try {
    url = new URL(req.url ?? "/", `http://${req.headers.host}`);
  } catch {
    res.statusCode = 400;
    res.setHeader("Content-Type", "application/json");
    res.end(JSON.stringify({ error: "malformed URL" }));
    return;
  }
  const pathname = url.pathname;

  // SSE event stream
  if (req.method === "GET" && pathname === "/events") {
    const participant = url.searchParams.get("participant") ?? "anonymous";
    res.statusCode = 200;
    res.setHeader("Content-Type", "text/event-stream");
    res.setHeader("Cache-Control", "no-cache");
    res.setHeader("Connection", "keep-alive");
    res.write(`: connected as ${participant}\n\n`);
    // Heartbeat to keep proxies happy.
    const hb = setInterval(() => { try { res.write(": hb\n\n"); } catch {} }, 20000);
    const unsub = sseSubscribe(participant, res);
    req.on("close", () => { unsub(); clearInterval(hb); });
    return;
  }

  // JSON-RPC endpoint. the real CHAP wire
  if (req.method === "POST" && pathname === "/rpc") {
    let env: Envelope;
    try {
      env = JSON.parse(await readBody(req));
    } catch {
      return jsonReply(res, 400, { jsonrpc: "2.0", id: null, error: rpcError(E.PARSE, "Malformed JSON") });
    }
    const response = coord.dispatch(env);
    return jsonReply(res, response.error ? 400 : 200, response);
  }

  // Convenience: workspace state
  if (req.method === "GET" && pathname === "/api/workspace") {
    const ws = coord.getWorkspace(WORKSPACE_ID);
    if (!ws) return jsonReply(res, 404, { error: "workspace not found" });
    // The hints a draft came with are on the log, in the call that handed it in.
    const hints = new Map(ws.audit
      .filter((e) => e.envelope?.method === "task.complete")
      .map((e) => [e.envelope!.params!.task_id, e.envelope!.params!.routing_hints]));
    return jsonReply(res, 200, {
      id: ws.id,
      created: ws.created,
      state: ws.state,
      mode: ws.mode,
      profiles: ws.profiles,
      members: Array.from(ws.members.values()),
      evidence_head: ws.audit.length,
      tasks: Array.from(ws.tasks.values(), (t) => ({ ...t, artefact_routing_hints: hints.get(t.id) })),
      overrides: Array.from(ws.overrides.values()),
      route_decisions: Array.from(ws.route_decisions.values()),
    });
  }

  // Convenience: audit log (paginated)
  if (req.method === "GET" && pathname === "/api/audit") {
    const fromSeq = parseInt(url.searchParams.get("from_seq") ?? "0", 10);
    const limit   = parseInt(url.searchParams.get("limit")    ?? "200", 10);
    const ws = coord.getWorkspace(WORKSPACE_ID);
    if (!ws) return jsonReply(res, 404, { error: "workspace not found" });
    return jsonReply(res, 200, {
      from_seq: fromSeq,
      evidence_head: ws.audit.length,
      entries: ws.audit.slice(fromSeq, fromSeq + limit),
    });
  }

  // Ticket catalogue (for demo display)
  if (req.method === "GET" && pathname === "/api/tickets") {
    return jsonReply(res, 200, { tickets: TICKETS });
  }

  // Reset
  if (req.method === "POST" && pathname === "/api/reset") {
    drafting.abort();
    drafting = new AbortController();
    // The workspace is in the coordinator, in its store and in the file.
    memory.delete(WORKSPACE_ID);
    coord.restore([]);
    await store.reset();
    await bootstrap();
    return jsonReply(res, 200, { ok: true });
  }

  // Health
  if (req.method === "GET" && pathname === "/api/health") {
    const probe = await probeProvider();
    const ws = coord.getWorkspace(WORKSPACE_ID);
    return jsonReply(res, 200, {
      model: probe,
      // Kept for readers of the older field name.
      ollama: { ok: probe.ok, detail: probe.detail },
      workspace: ws ? { id: ws.id, members: ws.members.size, tasks: ws.tasks.size, audit_head: ws.audit.length } : null,
    });
  }

  // Static files
  if (req.method === "GET") {
    return serveStatic(res, pathname);
  }

  jsonReply(res, 405, { error: "method not allowed" });
});

if (!["127.0.0.1", "::1", "localhost"].includes(HOST)) {
  console.warn(`WARNING: binding to ${HOST} exposes an unauthenticated playground to the network. Use only on a trusted network.`);
}

bootstrap().then(() => {
  server.listen(PORT, HOST, () => {
    const { port } = server.address() as AddressInfo;
    console.log(`CHAP playground at http://localhost:${port}/`);
    console.log(`  JSON-RPC wire: POST http://localhost:${port}/rpc`);
    console.log(`  SSE stream:    GET  http://localhost:${port}/events?participant=<uri>`);
    console.log(`  Open one tab as Maya, another as Sam.`);
  });
});
