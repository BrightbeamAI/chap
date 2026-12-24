/**
 * CHAP Core reference server, which one person can write in a weekend.
 *
 * It has the 7 Core methods, and the two calls that say who may join,
 * workspace.create and workspace.invite. State is in memory and the wire is
 * JSON-RPC over HTTP. There is no cryptography and there are no profiles.
 *
 * Run:  npm install && npm run start:demo
 * Test: bash ../../scripts/run-conformance.sh core
 *
 * For production, keep the state in a database, authenticate the callers
 * (a bearer token or mTLS), and add the profiles you need from
 * ../../profiles/.
 */

import { randomBytes } from "node:crypto";
import { createServer, IncomingMessage, ServerResponse } from "node:http";

// ============================================================
//   Types
// ============================================================

type ParticipantUri = string;
type WorkspaceId    = string;
type TaskId         = string;

interface Envelope {
  jsonrpc: "2.0";
  id?: string | number | null;
  method?: string;
  params?: Record<string, unknown>;
  result?: unknown;
  error?:  { code: number; message: string; data?: unknown };
}

interface Member {
  uri:    ParticipantUri;
  type:   "human" | "agent" | "service";
  role:   string;
  joined: string;
  display_name?: string;
  capabilities?: Record<string, unknown>;
}

type TaskState = "created" | "in_progress" | "completed" | "declined";

interface Task {
  id:       TaskId;
  kind:     string;
  state:    TaskState;
  assignee: ParticipantUri;
  delegator: ParticipantUri;
  input:    Record<string, unknown>;
  output?:  unknown;
  confidence?: number;
  deadline?: string;
  created_at: string;
  updated_at: string;
  history:   { ts: string; from: ParticipantUri; state: TaskState; note?: string }[];
}

/**
 * An accepted call is kept under `envelope`. A refused call that goes on the
 * log is kept under `request`, with its `outcome` (core/SPEC.md §3.2).
 */
type AuditEntry = { seq: number; arrived: string } & (
  | { envelope: Envelope; made?: { task_id: TaskId } }
  | { request: Envelope; outcome: { status: "refused"; code: number } }
);

interface Workspace {
  id:           WorkspaceId;
  created:      string;
  state:        "active" | "paused" | "closed";
  /** "invite" admits the first member and those an admin invites. */
  join_policy:  "open" | "invite";
  /** The role each invited participant joins in, where one was named. */
  invitations:  Map<ParticipantUri, { role?: string }>;
  /** Whether anyone has joined yet. The first member may be the admin. */
  joined:       boolean;
  members:      Map<ParticipantUri, Member>;
  tasks:        Map<TaskId, Task>;
  audit:        AuditEntry[];
  profiles:     string[];
}

// ============================================================
//   Error codes (JSON-RPC 2.0)
// ============================================================

const E = {
  PARSE:    -32700,
  REQUEST:  -32600,
  METHOD:   -32601,
  PARAMS:   -32602,
  INTERNAL: -32603,
  /** The caller is not a member, or lacks the role the call needs. */
  NOT_AUTHORISED: -32011,
} as const;

function err(code: number, message: string, data?: unknown) {
  return { code, message, ...(data !== undefined ? { data } : {}) };
}

// ============================================================
//   State (in-memory; replace for production)
// ============================================================

const workspaces = new Map<WorkspaceId, Workspace>();

function getWorkspace(id: string): Workspace | null {
  return workspaces.get(id) ?? null;
}

function ensureWorkspace(id: string): Workspace {
  let ws = workspaces.get(id);
  if (!ws) {
    ws = {
      id,
      created:  new Date().toISOString(),
      state:    "active",
      join_policy: "open",
      invitations: new Map(),
      joined:   false,
      members:  new Map(),
      tasks:    new Map(),
      audit:    [],
      profiles: ["core/1.0"],
    };
    workspaces.set(id, ws);
  }
  return ws;
}

function ulid(): string {
  // 48 bits of time, then 80 random bits, in Crockford's base 32.
  const letters = "0123456789ABCDEFGHJKMNPQRSTVWXYZ";
  const time = Array.from({ length: 10 }, (_, k) => letters[Math.floor(Date.now() / 32 ** (9 - k)) % 32]);
  return [...time, ...Array.from(randomBytes(16), (byte) => letters[byte % 32])].join("");
}

/** Record an accepted call. A `task.create` cannot hold the id of the task it made, so its entry names it. */
function recordAudit(ws: Workspace, env: Envelope, answer: unknown): void {
  ws.audit.push({
    seq: ws.audit.length,
    arrived: new Date().toISOString(),
    envelope: env,
    ...(env.method === "task.create" ? { made: { task_id: (answer as { task_id: TaskId }).task_id } } : {}),
  });
}

/**
 * Record a member's refused attempt at something it may not do. Malformed
 * calls and faults stay off the log, and so does a refused join, because its
 * sender is nobody the workspace knows (SPECIFICATION §10.1).
 */
function recordRefusal(ws: Workspace, env: Envelope, code: number): void {
  const from = env.params?.from;
  if (code !== E.NOT_AUTHORISED || env.method === "participant.join") return;
  if (typeof from !== "string" || !ws.members.has(from)) return;
  ws.audit.push({
    seq: ws.audit.length,
    arrived: new Date().toISOString(),
    request: env,
    outcome: { status: "refused", code },
  });
}

// ============================================================
//   Method handlers
// ============================================================

type Params = Record<string, unknown>;
type Handler = (p: Params) => { result?: unknown; error?: ReturnType<typeof err> };

function requireFields(p: Params, fields: string[]): string | null {
  for (const f of fields) {
    if (!(f in p)) return f;
  }
  return null;
}

/** Only a member acts in a workspace. Joining it and reading it are open. */
function requireMember(ws: Workspace, sender: unknown): ReturnType<typeof err> | null {
  return typeof sender === "string" && ws.members.has(sender)
    ? null
    : err(E.NOT_AUTHORISED, `Not a workspace member: ${sender}`);
}

/**
 * What is wrong with a participant's URI, type or role, if anything. The URI
 * starts with the type, so nobody joins as an agent under a person's name,
 * and only a person or a service holds the admin role (core/SPEC.md §4.2).
 */
function participantError(field: string, uri: unknown, type: unknown, role: unknown): ReturnType<typeof err> | null {
  if (typeof type !== "string" || !["human", "agent", "service", "group", "workspace"].includes(type)) {
    return err(E.PARAMS, "type must be human, agent, service, group or workspace");
  }
  if (typeof uri !== "string" || !uri.startsWith(`${type}:`)) {
    return err(E.PARAMS, `${field} must start with "${type}:" for type ${type}`);
  }
  if (type === "group" || type === "workspace") {
    return err(E.PARAMS, "group: and workspace: URIs name address scopes, which cannot join");
  }
  if (role === "admin" && type === "agent") {
    return err(E.PARAMS, "The admin role is held by a human or a service");
  }
  return null;
}

const handlers: Record<string, Handler> = {

  // ---- The two calls that say who may join (SPECIFICATION §6.3.3) ----

  "workspace.create": (p) => {
    const id = typeof p.workspace === "string" && p.workspace ? p.workspace : `wsp_${ulid()}`;
    if (getWorkspace(id)) return { error: err(E.PARAMS, `workspace already exists: ${id}`) };
    const policy = p.join_policy ?? "open";
    if (policy !== "open" && policy !== "invite") {
      return { error: err(E.PARAMS, "join_policy must be open or invite") };
    }
    const ws = ensureWorkspace(id);
    ws.join_policy = policy;
    return { result: { workspace: id, created: ws.created } };
  },

  "workspace.invite": (p) => {
    const missing = requireFields(p, ["workspace", "from", "uri", "type"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };

    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace: ${p.workspace}`) };
    const notMember = requireMember(ws, p.from);
    if (notMember) return { error: notMember };
    if (ws.members.get(p.from as string)!.role !== "admin") {
      return { error: err(E.NOT_AUTHORISED, "workspace.invite requires the admin role") };
    }
    const wrong = participantError("uri", p.uri, p.type, p.role);
    if (wrong) return { error: wrong };
    const uri = p.uri as string;
    if (ws.members.has(uri)) return { error: err(E.PARAMS, `${uri} is already a member`) };

    ws.invitations.set(uri, typeof p.role === "string" && p.role ? { role: p.role } : {});
    return { result: { invited: true, uri } };
  },

  // ---- The 7 Core methods (core/SPEC.md §4) ----

  "workspace.describe": (p) => {
    const missing = requireFields(p, ["workspace"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };

    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace: ${p.workspace}`) };

    return {
      result: {
        id:           ws.id,
        created:      ws.created,
        state:        ws.state,
        join_policy:  ws.join_policy,
        members:      Array.from(ws.members.values()),
        profiles:     ws.profiles,
        audit_count:  ws.audit.length,
      },
    };
  },

  "participant.join": (p) => {
    const missing = requireFields(p, ["workspace", "from", "type"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };

    const wrong = participantError("from", p.from, p.type, p.role);
    if (wrong) return { error: wrong };

    // The first join makes the workspace, unless workspace.create has.
    const ws  = ensureWorkspace(p.workspace as string);
    const uri = p.from as string;
    // A member that joins again keeps the role it has.
    if (ws.members.has(uri)) return { result: { joined: true, as: uri } };

    const asked      = typeof p.role === "string" && p.role ? p.role : undefined;
    const invitation = ws.invitations.get(uri);
    const first      = !ws.joined;
    const byInvite   = ws.join_policy === "invite";
    if (byInvite && !invitation && !(first && p.type !== "agent")) {
      return { error: err(E.NOT_AUTHORISED, `${uri} has no invitation to this workspace`) };
    }

    // A newcomer takes the role its invitation names, or else the one it asks
    // for. The admin role comes with an invitation, or with being first.
    let role = asked ?? "participant";
    if (invitation?.role !== undefined) {
      role = invitation.role;
    } else if (byInvite && first) {
      if (asked !== undefined && asked !== "admin") {
        return { error: err(E.PARAMS, "The first member of a workspace that admits by invitation is its admin") };
      }
      role = "admin";
    }
    if (asked === "admin" && (role !== "admin" || (!first && invitation?.role === undefined))) {
      return { error: err(E.NOT_AUTHORISED, "The admin role is granted by an admin") };
    }

    ws.joined = true;
    ws.invitations.delete(uri);
    ws.members.set(uri, {
      uri,
      type:   p.type as Member["type"],
      role,
      joined: new Date().toISOString(),
      display_name: p.display_name as string,
      capabilities: p.capabilities as Record<string, unknown>,
    });

    return { result: { joined: true, as: uri } };
  },

  "participant.leave": (p) => {
    const missing = requireFields(p, ["workspace", "from"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };

    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace: ${p.workspace}`) };
    const notMember = requireMember(ws, p.from);
    if (notMember) return { error: notMember };

    ws.members.delete(p.from as string);
    return { result: { left: true } };
  },

  "task.create": (p) => {
    const missing = requireFields(p, ["workspace", "from", "kind", "input"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };

    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace: ${p.workspace}`) };
    const notMember = requireMember(ws, p.from);
    if (notMember) return { error: notMember };

    const assignee = (p.assignee as string) ?? (p.to as string);
    if (!assignee) return { error: err(E.PARAMS, "Missing assignee or to") };

    if (!ws.members.has(assignee)) {
      return { error: err(E.PARAMS, `Assignee not in workspace: ${assignee}`) };
    }

    const id = `tsk_${ulid()}`;
    const now = new Date().toISOString();
    const task: Task = {
      id,
      kind:       p.kind as string,
      state:      "created",
      assignee,
      delegator:  p.from as string,
      input:      p.input as Record<string, unknown>,
      deadline:   p.deadline as string,
      created_at: now,
      updated_at: now,
      history: [{ ts: now, from: p.from as string, state: "created" }],
    };
    ws.tasks.set(id, task);

    return { result: { task_id: id, state: "created" } };
  },

  "task.update": (p) => {
    const missing = requireFields(p, ["workspace", "from", "task_id", "state"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };

    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace: ${p.workspace}`) };
    const notMember = requireMember(ws, p.from);
    if (notMember) return { error: notMember };

    const task = ws.tasks.get(p.task_id as string);
    if (!task) return { error: err(E.PARAMS, `Unknown task: ${p.task_id}`) };

    const newState = p.state as TaskState;

    // State-machine validation: only allow legal transitions
    const legal: Record<TaskState, TaskState[]> = {
      created:     ["in_progress", "declined"],
      in_progress: ["in_progress", "completed", "declined"],
      completed:   [],
      declined:    [],
    };
    if (!legal[task.state].includes(newState)) {
      return { error: err(E.PARAMS, `Illegal transition ${task.state} → ${newState}`) };
    }

    task.state      = newState;
    task.updated_at = new Date().toISOString();
    task.history.push({
      ts:    task.updated_at,
      from:  p.from as string,
      state: newState,
      note:  p.progress_note as string,
    });

    return { result: { state: newState } };
  },

  "task.complete": (p) => {
    const missing = requireFields(p, ["workspace", "from", "task_id", "output"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };

    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace: ${p.workspace}`) };
    const notMember = requireMember(ws, p.from);
    if (notMember) return { error: notMember };

    const task = ws.tasks.get(p.task_id as string);
    if (!task) return { error: err(E.PARAMS, `Unknown task: ${p.task_id}`) };

    // Completion is only legal from an active state; an allowlist prevents
    // reviving a terminal task (matches the reference coordinators).
    if (task.state !== "created" && task.state !== "in_progress") {
      return { error: err(E.PARAMS, `Cannot complete task in state: ${task.state}`) };
    }

    task.state      = "completed";
    task.output     = p.output;
    task.confidence = p.confidence as number;
    task.updated_at = new Date().toISOString();
    task.history.push({
      ts: task.updated_at,
      from: p.from as string,
      state: "completed",
    });

    return { result: { state: "completed" } };
  },

  "audit.read": (p) => {
    const missing = requireFields(p, ["workspace"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };

    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace: ${p.workspace}`) };

    const range  = (p.range  as { from_seq?: number; to_seq?: number }) ?? {};
    const filter = (p.filter as { method?: string; from?: string; task_id?: string; outcome?: string }) ?? {};
    if (filter.outcome != null && filter.outcome !== "accepted" && filter.outcome !== "refused") {
      return { error: err(E.PARAMS, "filter.outcome must be 'accepted' or 'refused'") };
    }

    const fromSeq = range.from_seq ?? 0;
    const toSeq   = range.to_seq   ?? ws.audit.length;

    const entries = ws.audit
      .slice(fromSeq, toSeq)
      .filter((e) => {
        // The other filters read the call, whichever field holds it.
        const refused = "request" in e;
        const call = refused ? e.request : e.envelope;
        if (filter.outcome && refused !== (filter.outcome === "refused")) return false;
        if (filter.method  && call.method !== filter.method) return false;
        if (filter.from    && call.params?.from !== filter.from) return false;
        if (filter.task_id && call.params?.task_id !== filter.task_id) return false;
        return true;
      });

    return {
      result: {
        entries,
        next_seq: Math.min(toSeq, ws.audit.length),
      },
    };
  },
};

// ============================================================
//   Dispatch
// ============================================================

function dispatch(env: Envelope): Envelope {
  // A body of null, a number or a list is valid JSON and no request; reading
  // its fields threw, and the server stopped.
  if (env === null || typeof env !== "object" || Array.isArray(env)
      || env.jsonrpc !== "2.0" || typeof env.method !== "string") {
    const id = env !== null && typeof env === "object" && !Array.isArray(env) ? env.id ?? null : null;
    return { jsonrpc: "2.0", id, error: err(E.REQUEST, "Invalid JSON-RPC 2.0 request") };
  }

  const handler = handlers[env.method];
  if (!handler) {
    return { jsonrpc: "2.0", id: env.id ?? null, error: err(E.METHOD, `Unknown method: ${env.method}`) };
  }

  try {
    const params = env.params ?? {};
    const out = handler(params);

    // Record every accepted call in its workspace, and a member's refused
    // attempt, except the reads. A log that grew when it was read would change
    // what the read reports (core/SPEC.md §3.2).
    const opened = (out.result as { workspace?: string } | undefined)?.workspace;
    const ws = getWorkspace((params.workspace as string) || opened || "");
    if (ws && env.method !== "workspace.describe" && env.method !== "audit.read") {
      if (out.error) recordRefusal(ws, env, out.error.code);
      else recordAudit(ws, env, out.result);
    }

    if (out.error) {
      return { jsonrpc: "2.0", id: env.id ?? null, error: out.error };
    }
    return { jsonrpc: "2.0", id: env.id ?? null, result: out.result };
  } catch (e) {
    // The caller learns only that the call failed: an exception's text can
    // name a path or another workspace's data. The operator sees it here.
    console.error(`chap core: ${env.method} failed with an internal error:`, e);
    return { jsonrpc: "2.0", id: env.id ?? null, error: err(E.INTERNAL, "Internal error") };
  }
}

// ============================================================
//   HTTP server
// ============================================================

const MAX_BODY_BYTES = 1_000_000;
const MAX_JSON_DEPTH = 64;

// dispatch/clone/canonicalise recurse, so an over-deep envelope is rejected
// before it reaches them.
function withinDepth(value: unknown, limit: number): boolean {
  const stack: Array<[unknown, number]> = [[value, 1]];
  while (stack.length) {
    const [node, depth] = stack.pop()!;
    if (depth > limit) return false;
    if (Array.isArray(node)) {
      for (const v of node) stack.push([v, depth + 1]);
    } else if (node !== null && typeof node === "object") {
      for (const v of Object.values(node as Record<string, unknown>)) stack.push([v, depth + 1]);
    }
  }
  return true;
}

function readBody(req: IncomingMessage): Promise<string> {
  return new Promise((resolve, reject) => {
    const chunks: Buffer[] = [];
    let size = 0;
    req.on("data", (c) => {
      size += c.length;
      if (size > MAX_BODY_BYTES) {
        reject(new Error("Body too large"));
        req.destroy();
        return;
      }
      chunks.push(c);
    });
    req.on("end",    () => resolve(Buffer.concat(chunks).toString("utf-8")));
    req.on("error",  reject);
  });
}

function reply(res: ServerResponse, status: number, body: unknown): void {
  res.statusCode = status;
  res.setHeader("Content-Type", "application/json");
  res.end(JSON.stringify(body));
}

/**
 * Why a request may not reach the coordinator, or undefined. A page whose
 * own name resolves to this address arrives with that name as its Host, so
 * the Host must be one of this server's names (421): its loopback names on
 * its port, the address it listens on, and any in CHAP_ALLOWED_HOSTS, for
 * a proxy in front. A browser sends a cross-site POST as text/plain without
 * asking first, so a request with an Origin comes from one of those names
 * (403) and a POST carries JSON (415).
 */
function httpRefusal(req: IncomingMessage): { status: number; message: string } | undefined {
  const port = req.socket.localPort;
  const names = new Set([`127.0.0.1:${port}`, `localhost:${port}`, `[::1]:${port}`,
                         `${process.env.CHAP_HOST ?? "127.0.0.1"}:${port}`.toLowerCase()]);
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
    return { status: 415, message: "POST /chap takes application/json" };
  }
  return undefined;
}

const server = createServer(async (req, res) => {
  const refused = httpRefusal(req);
  if (refused) return reply(res, refused.status, { error: refused.message });
  if (req.method !== "POST" || req.url !== "/chap") {
    return reply(res, 404, { error: "POST /chap" });
  }

  let env: Envelope;
  try {
    const raw = await readBody(req);
    env = JSON.parse(raw);
  } catch {
    return reply(res, 400, { jsonrpc: "2.0", id: null, error: err(E.PARSE, "Malformed JSON") });
  }
  if (!withinDepth(env, MAX_JSON_DEPTH)) {
    return reply(res, 400, { jsonrpc: "2.0", id: null, error: err(E.PARSE, "Envelope nesting too deep") });
  }

  const response = dispatch(env);
  reply(res, response.error ? 400 : 200, response);
});

const port = parseInt(process.env.PORT ?? "8080", 10);
const host = process.env.CHAP_HOST ?? "127.0.0.1";
if (!["127.0.0.1", "::1", "localhost"].includes(host)) {
  console.warn(`WARNING: binding to ${host} exposes an unauthenticated coordinator to the network. Use only on a trusted network.`);
}
server.listen(port, host, () => {
  console.log(`CHAP Core reference listening on http://localhost:${port}/chap`);
  console.log(`Try: curl -X POST http://localhost:${port}/chap -H 'Content-Type: application/json' \\`);
  console.log(`     -d '{"jsonrpc":"2.0","id":"1","method":"workspace.describe","params":{"workspace":"wsp_demo"}}'`);
});
