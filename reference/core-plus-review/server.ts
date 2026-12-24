/**
 * CHAP Core + Review reference server.
 *
 * Implements the 7 Core methods, workspace.create and workspace.invite, and
 * the review-profile methods: review.request, review.acknowledge,
 * decide.approve, decide.reject, decide.override, abstain.declare and
 * escalate.raise.
 *
 * decide.override carries an RFC 6902 JSON Patch, with a rationale, tags and
 * policy_refs, so a reader can learn from what reviewers change.
 *
 * In-memory state, plain HTTP + JSON-RPC 2.0. No external deps beyond
 * Node 22+ built-ins. ~500 lines.
 */

import { createServer, IncomingMessage, ServerResponse } from "node:http";
import { pathToFileURL } from "node:url";
import { createHash, randomBytes } from "node:crypto";

// ============================================================
//   Types
// ============================================================

type ParticipantUri = string;
type WorkspaceId    = string;
type TaskId         = string;
type ArtefactId     = string;

interface Envelope {
  jsonrpc: "2.0";
  id?: string | number;
  method?: string;
  params?: Record<string, unknown>;
  result?: unknown;
  error?:  { code: number; message: string; data?: unknown };
}

interface Member {
  uri:    ParticipantUri;
  type:   "human" | "agent" | "service" | "group" | "workspace";
  role:   string;
  joined: string;
  display_name?: string;
  capabilities?: Record<string, unknown>;
}

type TaskState =
  | "created"
  | "in_progress"
  | "review_requested"
  | "completed"
  | "declined"
  | "abstained"
  | "escalated"
  | "superseded";

interface JsonPatchOp {
  op: "add" | "replace" | "remove" | "copy" | "move" | "test";
  path: string;
  value?: unknown;
  from?: string;
}

interface OverrideArtefact {
  id:                ArtefactId;
  task_id:           TaskId;
  reviewer:          ParticipantUri;
  based_on_artefact: unknown;       // The draft being overridden
  diff:              JsonPatchOp[]; // RFC 6902
  result:            unknown;       // The diff applied to the draft
  rationale:         string;
  tags:              string[];
  policy_refs:       string[];
  ts:                string;
  // CHAP 0.2.1 - optional artefact-identity fields (SPEC §9.2.1, §9.4).
  // logical_id: durable handle for the thing the artefact is about,
  //             shared across revisions/overrides/supersessions.
  // instance_id: stable handle for this specific version; when present,
  //              must equal content_hash or be derived from it.
  // intent_preserved: when based_on carries a logical_id, true means
  //                   the override refines the same underlying decision;
  //                   false means a different decision substituted.
  logical_id?:       string;
  instance_id?:      string;
  intent_preserved?: boolean;
}

interface Task {
  id:         TaskId;
  kind:       string;
  state:      TaskState;
  assignee:   ParticipantUri;
  delegator:  ParticipantUri;
  input:      Record<string, unknown>;
  output?:    unknown;
  confidence?: number;
  deadline?:  string;
  created_at: string;
  updated_at: string;
  /** review/1.0: completion opens a review instead of completing. */
  review_required?: boolean;
  /** The artefact under review, set when a review is opened. */
  pending_artefact?: unknown;
  review?: {
    requested_at: string;
    requested_to: ParticipantUri[];
    rule:         string;
    deadline?:    string;
    /** The assignee, then the completer: who made the work, and may not decide it. */
    authors:      ParticipantUri[];
    /** The reviewers who have said they began this round (review.acknowledge). */
    acknowledgements: { reviewer: ParticipantUri; ts: string }[];
    decisions:    {
      reviewer: ParticipantUri;
      kind:     "approve" | "reject" | "override" | "abstain";
      ts:       string;
      comment?: string;
      tags?:    string[];
      override_artefact_id?: ArtefactId;
      abstain_category?: string;
    }[];
  };
  history:    { ts: string; from: ParticipantUri; state: TaskState; note?: string }[];
  supersedes?: TaskId;
}

/**
 * An accepted call is held under `envelope`. A refused call that is recorded
 * (SPECIFICATION §10.1) is held under `request`, with its `outcome`.
 */
interface AuditEntry {
  seq:       number;
  arrived:   string;
  envelope?: Envelope;
  /** The id of what an accepted call made, which the call cannot hold (SPECIFICATION 10.1). */
  made?:     { task_id?: string; artefact_id?: string };
  request?:  Envelope;
  outcome?:  { status: "refused"; code: number };
}

interface Workspace {
  id:        WorkspaceId;
  created:   string;
  state:     "active" | "paused" | "closed";
  members:   Map<ParticipantUri, Member>;
  tasks:     Map<TaskId, Task>;
  overrides: Map<ArtefactId, OverrideArtefact>;
  audit:     AuditEntry[];
  profiles:  string[];
  /** Whether anyone has joined: only the first member may take the admin role (SPECIFICATION 6.3). */
  joined:    boolean;
  /** Who may join: anyone, or only an invited participant and the first member (SPECIFICATION 6.3.3). */
  join_policy: "open" | "invite";
  /** Invitations not yet taken up, by the URI each admits. */
  invitations: Map<ParticipantUri, { type: string; role?: string }>;
  /** Signed calls on the log by what their senders signed, with the seq each took, for SPECIFICATION 10.1. */
  signed:    { refused: Map<string, { seq: number; code: number }>; accepted: Map<string, number> };
}

// ============================================================
//   Error codes
// ============================================================

const E = {
  PARSE:    -32700,
  REQUEST:  -32600,
  METHOD:   -32601,
  PARAMS:   -32602,
  INTERNAL: -32603,
  // review-profile codes
  NOT_REVIEWABLE:   -32010,
  NOT_AUTHORISED:   -32011,
  PATCH_FAILED:     -32012,
  REVIEW_LAPSED:    -32013,
  REVIEW_ALREADY_OPEN: -32014,
  // security-signed codes used by review decisions (CEP-001) and signed copies
  SIG_ARTEFACT_DIGEST_MISMATCH: -32074,
  SIG_ALREADY_ACCEPTED:         -32075,
} as const;

/**
 * JCS canonicalisation and the `sha256:<hex>` content digest, implemented
 * locally: this server is a from-scratch reference and deliberately shares no
 * code with the packages, which is what makes it useful as an interop check.
 */
function jcs(value: unknown): string {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return "[" + value.map(jcs).join(",") + "]";
  const keys = Object.keys(value as Record<string, unknown>).sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
  return "{" + keys.map(k => JSON.stringify(k) + ":" + jcs((value as Record<string, unknown>)[k])).join(",") + "}";
}

function contentDigest(value: unknown): string {
  return "sha256:" + createHash("sha256").update(jcs(value), "utf-8").digest("hex");
}

/** CEP-001: an optional digest binds a decision to the artefact under review. */
function checkArtefactDigest(p: Params, task: any): ReturnType<typeof err> | null {
  const declared = p.approved_artefact_digest;
  if (declared === undefined || declared === null) return null;
  if (typeof declared !== "string") {
    return err(E.PARAMS, "approved_artefact_digest must be a string");
  }
  if (task.pending_artefact === undefined) {
    return err(E.PARAMS, "No artefact under review to bind a digest to");
  }
  const actual = contentDigest(task.pending_artefact);
  if (declared !== actual) {
    return err(E.SIG_ARTEFACT_DIGEST_MISMATCH,
      "approved_artefact_digest does not match the artefact under review",
      { declared, actual });
  }
  return null;
}

function err(code: number, message: string, data?: unknown) {
  return { code, message, ...(data !== undefined ? { data } : {}) };
}

// ============================================================
//   Minimal RFC 6902 JSON Patch - apply
// ============================================================

// Rejected in every JSON Pointer segment: these enable prototype pollution.
const DANGEROUS_KEYS = new Set(["__proto__", "constructor", "prototype"]);

export function applyJsonPatch(doc: unknown, ops: JsonPatchOp[]): unknown {
  // Deep-clone the document to avoid mutating the original.
  const target = JSON.parse(JSON.stringify(doc));

  for (const op of ops) {
    const parts = op.path.split("/").slice(1).map((p) =>
      p.replace(/~1/g, "/").replace(/~0/g, "~")
    );
    if (parts.length === 0) {
      throw new Error(`Cannot operate on root path`);
    }
    for (const seg of parts) {
      if (DANGEROUS_KEYS.has(seg)) {
        throw new Error(`Refusing unsafe path segment ${JSON.stringify(seg)}`);
      }
    }

    let parent: any = target;
    for (let i = 0; i < parts.length - 1; i++) {
      const key = Array.isArray(parent) ? parseInt(parts[i], 10) : parts[i];
      // hasOwnProperty, not `=== undefined`: an inherited property (e.g. via a
      // crafted path) must not be treated as a traversable node.
      if (!Object.prototype.hasOwnProperty.call(parent, key)) {
        throw new Error(`Path not found: ${op.path}`);
      }
      parent = parent[key];
    }

    const lastKey = Array.isArray(parent)
      ? parseInt(parts[parts.length - 1], 10)
      : parts[parts.length - 1];

    switch (op.op) {
      case "add":
      case "replace":
        parent[lastKey] = op.value;
        break;
      case "remove":
        if (Array.isArray(parent)) parent.splice(lastKey as number, 1);
        else delete parent[lastKey];
        break;
      default:
        throw new Error(`Unsupported op for this teaching reference: ${op.op}`);
    }
  }

  return target;
}

// ============================================================
//   State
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
      created:   new Date().toISOString(),
      state:     "active",
      members:   new Map(),
      tasks:     new Map(),
      overrides: new Map(),
      audit:     [],
      profiles:  ["core/1.0", "review/1.0"],
      joined:    false,
      join_policy: "open",
      invitations: new Map(),
      signed:    { refused: new Map(), accepted: new Map() },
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

// Reads are never recorded: a log that grew when read would change what the
// read reports (core/SPEC.md §3.2). Neither are their refusals.
const READ_ONLY = new Set(["workspace.describe", "audit.read"]);

// The refusals SPECIFICATION §10.1 leaves off the log. This server has no
// profile gate, so -32601 only ever means a method it does not implement.
const UNRECORDED_CODES = new Set<number>([
  E.PARSE, E.REQUEST, E.METHOD, E.PARAMS, E.INTERNAL,
  -32070, -32071, -32072, -32073, E.SIG_ALREADY_ACCEPTED,
]);

/** A call carrying a top-level signature. This server does not verify it. */
function isSigned(env: Envelope): boolean {
  return typeof (env as { sig?: unknown }).sig === "string";
}

/** What a signed call's sender signed: the call without its `sig`. */
function signedDigest(env: Envelope): string {
  const signed: Record<string, unknown> = { ...env };
  delete signed.sig;
  return contentDigest(signed);
}

/** What an accepted call made, read from its answer. */
function madeBy(method: string, answer: Record<string, unknown>): AuditEntry["made"] {
  if (method === "task.create") return { task_id: answer.task_id as string };
  if (method === "escalate.raise") return { task_id: answer.new_task_id as string };
  if (method === "decide.override") return { artefact_id: answer.override_artefact_id as string };
  return undefined;
}

function recordAudit(ws: Workspace, env: Envelope, answer: unknown): void {
  const seq = ws.audit.length;
  const made = madeBy(env.method as string, answer as Record<string, unknown>);
  ws.audit.push({
    seq,
    arrived:  new Date().toISOString(),
    envelope: env,
    ...(made ? { made } : {}),
  });
  if (isSigned(env)) ws.signed.accepted.set(signedDigest(env), seq);
}

/**
 * Record a refused call when it is a governed attempt: its sender is a member
 * of the workspace, and its refusal is not one §10.1 leaves off the log.
 * participant.join is the bootstrap method, so its refusals are not recorded,
 * and neither is a signed copy of a call already on the log.
 */
function recordRefusal(ws: Workspace, env: Envelope, error: { code: number }): void {
  if (!Number.isInteger(error.code) || UNRECORDED_CODES.has(error.code)) return;
  if (env.method === "participant.join") return;
  const from = (env.params as Params).from;
  if (typeof from !== "string" || !ws.members.has(from)) return;
  const digest = isSigned(env) ? signedDigest(env) : undefined;
  if (digest && (ws.signed.refused.has(digest) || ws.signed.accepted.has(digest))) return;
  const seq = ws.audit.length;
  ws.audit.push({
    seq,
    arrived: new Date().toISOString(),
    request: env,
    outcome: { status: "refused", code: error.code },
  });
  if (digest) ws.signed.refused.set(digest, { seq, code: error.code });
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

// Authorisation preconditions (SPECIFICATION.md S6.3.1, profiles/review.md).
// The actor (`from`) of every method other than workspace.create,
// participant.join and the reads MUST be a joined member; for review
// decisions it MUST also be an addressed reviewer.
function requireMember(ws: Workspace, sender: unknown): ReturnType<typeof err> | null {
  if (typeof sender !== "string") {
    return err(E.NOT_AUTHORISED, "Not a workspace member: from is not a participant URI");
  }
  if (!ws.members.has(sender as ParticipantUri)) {
    return err(E.NOT_AUTHORISED, `Not a workspace member: ${sender}`);
  }
  return null;
}

/** Who made the work: the assignee, then whoever completed it, once each. */
function authorsOf(task: Task, completer: unknown): ParticipantUri[] {
  return typeof completer === "string" && completer !== task.assignee ? [task.assignee, completer] : [task.assignee];
}

/** The sender of the task's latest completion, if it has one. */
function lastCompleter(task: Task): ParticipantUri | undefined {
  return [...task.history].reverse().find((h) => h.state === "completed")?.from;
}

// The authors of the work cannot decide it, and a task that requires review
// is decided by a person (profiles/review.md §3.2).
function requireReviewer(ws: Workspace, task: Task, sender: unknown): ReturnType<typeof err> | null {
  const review = task.review;
  if (!review) return null;
  if (typeof sender === "string" && review.authors.includes(sender)) {
    return err(E.NOT_AUTHORISED, "The author of the work under review cannot decide it");
  }
  if (task.review_required && ws.members.get(sender as string)?.type !== "human") {
    return err(E.NOT_AUTHORISED, `This task requires a person's review: ${String(sender)} is not a human member`);
  }
  if (!review.requested_to || review.requested_to.length === 0) return null;
  // workspace:/group: scoped reviewers mean "any member"; membership floor suffices.
  if (review.requested_to.some((r) => typeof r === "string" && (r.startsWith("workspace:") || r.startsWith("group:")))) {
    return null;
  }
  if (typeof sender !== "string" || !review.requested_to.includes(sender as ParticipantUri)) {
    return err(E.NOT_AUTHORISED, `Not an addressed reviewer for this task: ${String(sender)}`);
  }
  return null;
}

const handlers: Record<string, Handler> = {

  // -------- Core --------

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

  "workspace.describe": (p) => {
    const missing = requireFields(p, ["workspace"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };
    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace: ${p.workspace}`) };
    return {
      result: {
        id:          ws.id,
        created:     ws.created,
        state:       ws.state,
        join_policy: ws.join_policy,
        members:     Array.from(ws.members.values()),
        profiles:    ws.profiles,
        audit_count: ws.audit.length,
        task_count:  ws.tasks.size,
        override_count: ws.overrides.size,
      },
    };
  },

  "participant.join": (p) => {
    const missing = requireFields(p, ["workspace", "from", "type"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };
    // SPECIFICATION 5.1: one of five types, named by the scheme of the URI.
    const type = p.type;
    if (typeof type !== "string" || !["human", "agent", "service", "group", "workspace"].includes(type)) {
      return { error: err(E.PARAMS, "type must be human, agent, service, group or workspace") };
    }
    if (typeof p.from !== "string" || !p.from.startsWith(`${type}:`)) {
      return { error: err(E.PARAMS, `from must start with "${type}:" for type ${type}`) };
    }
    if (type === "group" || type === "workspace") {
      return { error: err(E.PARAMS, "group: and workspace: URIs name address scopes, which cannot join") };
    }
    // SPECIFICATION 6.3: the admin role is granted, never claimed. Only a
    // person or a service holds it, and only the first member may name it.
    if (p.role === "admin" && type !== "human" && type !== "service") {
      return { error: err(E.PARAMS, "The admin role is held by a human or a service") };
    }
    const ws = ensureWorkspace(p.workspace as string);
    const uri  = p.from as string;
    // A member joining again keeps what it joined with (SPECIFICATION 6.3.2).
    if (ws.members.has(uri)) return { result: { joined: true, as: uri } };
    // A newcomer takes the role its invitation names, else the one it asks
    // for; the admin role comes from an invitation or with being first.
    const invitation = ws.invitations.get(uri);
    const first = !ws.joined;
    let role = typeof p.role === "string" && p.role ? p.role : "participant";
    if (ws.join_policy === "invite" && !invitation && !(first && (type === "human" || type === "service"))) {
      return { error: err(E.NOT_AUTHORISED, `${uri} has no invitation to this workspace`) };
    }
    if (invitation?.role !== undefined) {
      if (p.role === "admin" && invitation.role !== "admin") {
        return { error: err(E.NOT_AUTHORISED, "The admin role is granted by an admin") };
      }
      role = invitation.role;
    } else if (first && ws.join_policy === "invite") {
      if (typeof p.role === "string" && p.role && p.role !== "admin") {
        return { error: err(E.PARAMS, "The first member of a workspace that admits by invitation is its admin") };
      }
      role = "admin";
    } else if (p.role === "admin" && !first) {
      return { error: err(E.NOT_AUTHORISED, "The admin role is granted by an admin") };
    }
    ws.joined = true;
    ws.invitations.delete(uri);
    ws.members.set(uri, {
      uri,
      type:         p.type as Member["type"],
      role,
      joined:       new Date().toISOString(),
      display_name: p.display_name as string,
      capabilities: p.capabilities as Record<string, unknown>,
    });
    return { result: { joined: true, as: uri } };
  },

  // SPECIFICATION 6.3.3, without keys: this server holds none, so an
  // invitation records the type and role a participant who is not yet a
  // member joins with.
  "workspace.invite": (p) => {
    const missing = requireFields(p, ["workspace", "from", "uri", "type"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };
    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, "Unknown workspace") };
    const notMember = requireMember(ws, p.from);
    if (notMember) return { error: notMember };
    if (ws.members.get(p.from as string)!.role !== "admin") {
      return { error: err(E.NOT_AUTHORISED, "workspace.invite requires the admin role") };
    }
    const type = p.type;
    if (typeof type !== "string" || !["human", "agent", "service", "group", "workspace"].includes(type)) {
      return { error: err(E.PARAMS, "type must be human, agent, service, group or workspace") };
    }
    if (typeof p.uri !== "string" || !p.uri.startsWith(`${type}:`)) {
      return { error: err(E.PARAMS, `uri must start with "${type}:" for type ${type}`) };
    }
    if (type === "group" || type === "workspace") {
      return { error: err(E.PARAMS, "group: and workspace: URIs name address scopes, which cannot join") };
    }
    if (p.role === "admin" && type !== "human" && type !== "service") {
      return { error: err(E.PARAMS, "The admin role is held by a human or a service") };
    }
    if (ws.members.has(p.uri)) return { error: err(E.PARAMS, `${p.uri} is already a member`) };
    ws.invitations.set(p.uri, { type, ...(typeof p.role === "string" && p.role ? { role: p.role } : {}) });
    return { result: { invited: true, uri: p.uri } };
  },

  "participant.leave": (p) => {
    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace`) };
    const notMember = requireMember(ws, p.from);
    if (notMember) return { error: notMember };
    ws.members.delete(p.from as string);
    return { result: { left: true } };
  },

  "task.create": (p) => {
    const missing = requireFields(p, ["workspace", "from", "kind", "input"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };
    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace`) };
    const notMember = requireMember(ws, p.from);
    if (notMember) return { error: notMember };

    const assignee = (p.assignee as string) ?? (p.to as string);
    if (!assignee || !ws.members.has(assignee)) {
      return { error: err(E.PARAMS, `Assignee not in workspace`) };
    }

    const id = `tsk_${ulid()}`;
    const now = new Date().toISOString();
    ws.tasks.set(id, {
      id, kind: p.kind as string, state: "created",
      assignee, delegator: p.from as string,
      input: p.input as Record<string, unknown>,
      deadline: p.deadline as string,
      created_at: now, updated_at: now,
      review_required: p.review_required === undefined ? undefined : !!p.review_required,
      history: [{ ts: now, from: p.from as string, state: "created" }],
    });
    return { result: { task_id: id, state: "created" } };
  },

  "task.update": (p) => {
    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace`) };
    const notMember = requireMember(ws, p.from);
    if (notMember) return { error: notMember };
    const task = ws.tasks.get(p.task_id as string);
    if (!task) return { error: err(E.PARAMS, `Unknown task`) };

    const newState = p.state as TaskState;
    const legal: Partial<Record<TaskState, TaskState[]>> = {
      created:          ["in_progress", "declined"],
      in_progress:      ["in_progress", "completed", "declined"],
      review_requested: ["in_progress"],
    };
    if (!legal[task.state]?.includes(newState)) {
      return { error: err(E.PARAMS, `Illegal transition ${task.state} → ${newState}`) };
    }
    // task.complete opens a review, and does not complete, when one is
    // required or when the task holds a review already. task.update reaches
    // the same state by another route and carries no output, so completing
    // here would record a finished task with nothing reviewed and no decision
    // on the chain.
    if (newState === "completed" && task.review_required) {
      return { error: err(E.PARAMS,
        "This task requires review. Submit the output with task.complete, which opens the review; a reviewer decision completes it.") };
    }
    if (newState === "completed" && task.review) {
      return { error: err(E.PARAMS,
        "This task holds a review. Submit the output with task.complete, which opens a new round; a reviewer decision completes it.") };
    }
    // A review once opened is decided: only its authors take the work back,
    // and a review no decision closed is not declined around.
    if (task.state === "review_requested" && !task.review!.authors.includes(p.from as string)) {
      return { error: err(E.NOT_AUTHORISED, "Only the authors of the work under review take it back from review") };
    }
    if (newState === "declined" && task.review && !task.review.decisions.some((d) => d.kind === "reject")) {
      return { error: err(E.PARAMS, "This task holds a review no decision has closed; a reviewer's decision ends it") };
    }

    task.state      = newState;
    task.updated_at = new Date().toISOString();
    task.history.push({
      ts: task.updated_at, from: p.from as string, state: newState,
      note: p.progress_note as string,
    });
    return { result: { state: newState } };
  },

  "task.complete": (p) => {
    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace`) };
    const notMember = requireMember(ws, p.from);
    if (notMember) return { error: notMember };
    const task = ws.tasks.get(p.task_id as string);
    if (!task) return { error: err(E.PARAMS, `Unknown task`) };

    // Completion is only legal from an active state; an allowlist prevents
    // reviving a terminal task (matches the reference coordinators).
    if (task.state !== "created" && task.state !== "in_progress") {
      return { error: err(E.PARAMS, `Cannot complete task in state: ${task.state}`) };
    }
    // The assignee does the work a person reviews.
    if (task.review_required && p.from !== task.assignee) {
      return { error: err(E.NOT_AUTHORISED, "Only the assignee completes a task that requires review") };
    }

    // review/1.0 S3.1: task.complete on a task whose review is required opens a
    // review implicitly rather than completing. The submitted output becomes the
    // artefact under review; only a reviewer decision then takes the task to
    // completed. Without this a review_required task reaches completed with
    // unreviewed output and no decision recorded.
    if (task.review_required || task.review) {
      const now = new Date().toISOString();
      const authors = authorsOf(task, p.from);
      let note = "review required; opened on task.complete";
      if (!task.review) {
        // review_required means a person has to see this. The producer must
        // not satisfy its own review, and neither must another agent, so the
        // implicit review is addressed to the human members other than the
        // authors. With none, the completion is refused: a review no person
        // can decide would never close.
        const eligible = [...ws.members.entries()]
          .filter(([uri, member]) => !authors.includes(uri) && member.type === "human")
          .map(([uri]) => uri);
        if (eligible.length === 0) {
          return { error: err(E.NOT_AUTHORISED,
            "Task requires review but has no eligible human reviewer " +
            "(needs a human member other than its assignee and completer)") };
        }
        task.review = { requested_at: now, requested_to: eligible,
                        rule: "any_one_approves", decisions: [], authors, acknowledgements: [] };
      } else {
        // A task that holds a review completes only through a decision: the
        // completion opens a new round with no decisions, the same rule, and
        // the reviewers less the authors of the new artefact.
        const reviewers = task.review.requested_to.filter((r) => !authors.includes(r)
          && !(task.review_required && ws.members.has(r) && ws.members.get(r)!.type !== "human"));
        if (reviewers.length === 0) {
          return { error: err(E.NOT_AUTHORISED,
            "No reviewer of this task remains once the authors of the work are left out") };
        }
        task.review = { ...task.review, requested_at: now, requested_to: reviewers, decisions: [], authors,
                        acknowledgements: [] };
        note = "a new round of the review; opened on task.complete";
      }
      task.pending_artefact = p.output;
      task.state      = "review_requested";
      task.updated_at = now;
      task.history.push({ ts: now, from: p.from as string, state: "review_requested", note });
      return { result: { state: "review_requested", review_id: task.id } };
    }

    task.output     = p.output;
    task.confidence = p.confidence as number;
    task.state      = "completed";
    task.updated_at = new Date().toISOString();
    task.history.push({ ts: task.updated_at, from: p.from as string, state: "completed" });
    return { result: { state: "completed" } };
  },

  "audit.read": (p) => {
    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace`) };

    const range  = (p.range  as { from_seq?: number; to_seq?: number }) ?? {};
    const filter = (p.filter as { method?: string; from?: string; task_id?: string; outcome?: string }) ?? {};
    if (filter.outcome != null && filter.outcome !== "accepted" && filter.outcome !== "refused") {
      return { error: err(E.PARAMS, "filter.outcome must be 'accepted' or 'refused'") };
    }
    const fromSeq = range.from_seq ?? 0;
    const toSeq   = range.to_seq   ?? ws.audit.length;

    // The other filters read the call an entry records, accepted or refused.
    const entries = ws.audit
      .slice(fromSeq, toSeq)
      .filter((e) => {
        const call = (e.envelope ?? e.request) as Envelope;
        const params = call.params as Params | undefined;
        if (filter.outcome === "accepted" && e.outcome) return false;
        if (filter.outcome === "refused" && !e.outcome) return false;
        if (filter.method && call.method !== filter.method) return false;
        if (filter.from && params?.from !== filter.from) return false;
        if (filter.task_id && params?.task_id !== filter.task_id) return false;
        return true;
      });

    return { result: { entries, next_seq: Math.min(toSeq, ws.audit.length) } };
  },

  // -------- Review profile --------

  "review.request": (p) => {
    const missing = requireFields(p, ["workspace", "from", "task_id", "artefact"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };
    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace`) };
    const notMember = requireMember(ws, p.from);
    if (notMember) return { error: notMember };

    const task = ws.tasks.get(p.task_id as string);
    if (!task) return { error: err(E.PARAMS, `Unknown task`) };

    // A review cannot revive stopped work or step around a pause.
    if (["cancelled", "superseded", "paused"].includes(task.state)) {
      return { error: err(E.NOT_REVIEWABLE, `Cannot request review for task in state: ${task.state}`) };
    }

    const reviewers = Array.isArray(p.to) ? (p.to as string[]) : [p.to as string];
    const declaredRule = p.rule as string | undefined;
    const rule = declaredRule ?? "any_one_approves";

    // CEP-001: an open review may be widened, not swapped underneath.
    const open = task.state === "review_requested" ? task.review : undefined;
    if (open) {
      if (contentDigest(task.pending_artefact) !== contentDigest(p.artefact)) {
        return { error: err(E.REVIEW_ALREADY_OPEN,
          "A review is already open on this task with different content. " +
          "Decide, abstain, escalate or cancel it before requesting review of a new artefact.") };
      }
      // Only a rule the caller actually supplied can be a change.
      if (declaredRule !== undefined && declaredRule !== open.rule) {
        return { error: err(E.REVIEW_ALREADY_OPEN,
          `Cannot change the decision rule of an open review (currently ${open.rule})`) };
      }
    }
    // A review the task requires names people other than the authors of the
    // work, whether it opens the review or widens it.
    const authors = open ? open.authors : authorsOf(task, lastCompleter(task));
    if (task.review_required) {
      // The work's authors do not choose its reviewers, and each is named.
      if (authors.includes(p.from as string)) {
        return { error: err(E.NOT_AUTHORISED, "The author of the work under review cannot request its review") };
      }
      const scope = reviewers.find((r) => typeof r === "string" && (r.startsWith("workspace:") || r.startsWith("group:")));
      if (scope !== undefined) {
        return { error: err(E.PARAMS, `A review that requires a person names its reviewers, and ${scope} is an address scope`) };
      }
      for (const r of reviewers) {
        if (authors.includes(r)) {
          return { error: err(E.NOT_AUTHORISED, `The author of the work under review cannot review it: ${r}`) };
        }
        const member = ws.members.get(r);
        if (member && member.type !== "human") {
          return { error: err(E.NOT_AUTHORISED, `This task requires a person's review: ${r} is not a human member`) };
        }
      }
    }
    if (open) {
      for (const r of reviewers) {
        if (!open.requested_to.includes(r)) open.requested_to.push(r);
      }
      if (p.deadline !== undefined) open.deadline = p.deadline as string;
      task.updated_at = new Date().toISOString();
      return { result: { state: "review_requested", review_id: task.id, amended: true,
                         requested_to: [...open.requested_to] } };
    }

    task.state = "review_requested";
    task.updated_at = new Date().toISOString();
    task.review = {
      requested_at: task.updated_at,
      requested_to: reviewers,
      rule,
      deadline:     p.deadline as string,
      decisions:    [],
      authors,
      acknowledgements: [],
    };
    task.history.push({ ts: task.updated_at, from: p.from as string, state: "review_requested" });
    // Stash artefact on the task for diff base lookup
    task.pending_artefact = p.artefact;
    return { result: { state: "review_requested", review_id: task.id } };
  },

  // A reviewer says they have begun the open review (review/1.0 §3.6). It
  // is recorded and decides nothing.
  "review.acknowledge": (p) => {
    const missing = requireFields(p, ["workspace", "from", "task_id"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };
    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace`) };
    const notMember = requireMember(ws, p.from);
    if (notMember) return { error: notMember };
    const task = ws.tasks.get(p.task_id as string);
    if (!task) return { error: err(E.PARAMS, `Unknown task`) };
    if (task.state !== "review_requested") {
      return { error: err(E.NOT_REVIEWABLE, `Task not awaiting review: ${task.state}`) };
    }
    const notReviewer = requireReviewer(ws, task, p.from);
    if (notReviewer) return { error: notReviewer };
    const review = task.review!;
    if (review.acknowledgements.some((a) => a.reviewer === p.from)) {
      return { error: err(E.PARAMS, "Already acknowledged in this round") };
    }
    review.acknowledgements.push({ reviewer: p.from as string, ts: new Date().toISOString() });
    return { result: { acknowledged: true, requested_at: review.requested_at } };
  },

  "decide.approve": (p) => {
    return decide(p, "approve");
  },

  "decide.reject": (p) => {
    return decide(p, "reject");
  },

  "decide.override": (p) => {
    const missing = requireFields(p, ["workspace", "from", "task_id", "diff", "rationale"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };
    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace`) };
    const notMember = requireMember(ws, p.from);
    if (notMember) return { error: notMember };
    const task = ws.tasks.get(p.task_id as string);
    if (!task) return { error: err(E.PARAMS, `Unknown task`) };
    if (task.state !== "review_requested") {
      return { error: err(E.NOT_REVIEWABLE, `Task not awaiting review: ${task.state}`) };
    }
    const notReviewer = requireReviewer(ws, task, p.from);
    if (notReviewer) return { error: notReviewer };
    const digestError = checkArtefactDigest(p, task);
    if (digestError) return { error: digestError };

    const baseArtefact = p.based_on_artefact ?? task.pending_artefact;
    if (baseArtefact === undefined) {
      return { error: err(E.PARAMS, `No base artefact for override`) };
    }

    const diff = p.diff as JsonPatchOp[];
    let applied: unknown;
    try {
      applied = applyJsonPatch(baseArtefact, diff);
    } catch (e) {
      return { error: err(E.PATCH_FAILED, (e as Error).message) };
    }

    const artefactId = `art_${ulid()}`;
    const override: OverrideArtefact = {
      id:                artefactId,
      task_id:           task.id,
      reviewer:          p.from as string,
      based_on_artefact: baseArtefact,
      diff,
      result:            applied,
      rationale:         p.rationale as string,
      tags:              (p.tags as string[]) ?? [],
      policy_refs:       (p.policy_refs as string[]) ?? [],
      ts:                new Date().toISOString(),
      // CHAP 0.2.1 - pass through optional identity / intent fields if present.
      // The reference does not synthesise these; clients that want
      // version-graph projection should send them, in which case the
      // override should carry the same logical_id as the based_on
      // artefact and set intent_preserved explicitly.
      ...(p.logical_id       !== undefined ? { logical_id:       p.logical_id       as string  } : {}),
      ...(p.instance_id      !== undefined ? { instance_id:      p.instance_id      as string  } : {}),
      ...(p.intent_preserved !== undefined ? { intent_preserved: p.intent_preserved as boolean } : {}),
    };
    ws.overrides.set(artefactId, override);

    task.review!.decisions.push({
      reviewer: p.from as string,
      kind:     "override",
      ts:       override.ts,
      tags:     override.tags,
      override_artefact_id: artefactId,
    });
    task.output = applied;
    task.state = "completed";
    task.updated_at = override.ts;
    task.history.push({ ts: override.ts, from: p.from as string, state: "completed", note: "override applied" });

    return { result: { state: "completed", override_artefact_id: artefactId, applied } };
  },

  "abstain.declare": (p) => {
    const missing = requireFields(p, ["workspace", "from", "task_id", "reason"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };
    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace`) };
    const notMember = requireMember(ws, p.from);
    if (notMember) return { error: notMember };
    const task = ws.tasks.get(p.task_id as string);
    if (!task) return { error: err(E.PARAMS, `Unknown task`) };
    if (task.state !== "review_requested") {
      return { error: err(E.NOT_REVIEWABLE, `Task not awaiting review: ${task.state}`) };
    }
    const notReviewer = requireReviewer(ws, task, p.from);
    if (notReviewer) return { error: notReviewer };

    const now = new Date().toISOString();
    task.review!.decisions.push({
      reviewer: p.from as string,
      kind:     "abstain",
      ts:       now,
      comment:  p.reason as string,
      abstain_category: (p.category as string) ?? "other",
    });
    task.state = "abstained";
    task.updated_at = now;
    task.history.push({ ts: now, from: p.from as string, state: "abstained", note: p.reason as string });
    return { result: { state: "abstained" } };
  },

  "escalate.raise": (p) => {
    const missing = requireFields(p, ["workspace", "from", "original_task_id", "new_task"]);
    if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };
    const ws = getWorkspace(p.workspace as string);
    if (!ws) return { error: err(E.PARAMS, `Unknown workspace`) };
    const notMember = requireMember(ws, p.from);
    if (notMember) return { error: notMember };
    const orig = ws.tasks.get(p.original_task_id as string);
    if (!orig) return { error: err(E.PARAMS, `Unknown original task`) };

    const nt = p.new_task as Record<string, unknown>;
    const assignee = nt.assignee as string;
    if (!assignee || !ws.members.has(assignee)) {
      return { error: err(E.PARAMS, `Escalation assignee not in workspace`) };
    }

    const newId = `tsk_${ulid()}`;
    const now = new Date().toISOString();
    ws.tasks.set(newId, {
      id: newId, kind: nt.kind as string, state: "created",
      assignee, delegator: p.from as string,
      input: (nt.input as Record<string, unknown>) ?? {},
      created_at: now, updated_at: now,
      supersedes: orig.id,
      // Escalating hands the work on and keeps its review: the successor
      // requires review when the original did or held a review, as in both
      // coordinators.
      ...(orig.review_required || orig.review ? { review_required: true } : {}),
      history: [{ ts: now, from: p.from as string, state: "created", note: `escalated from ${orig.id}` }],
    });
    orig.state = "escalated";
    orig.updated_at = now;
    orig.history.push({ ts: now, from: p.from as string, state: "escalated", note: `→ ${newId}` });

    return { result: { new_task_id: newId, escalated_from: orig.id } };
  },
};

function decide(p: Params, kind: "approve" | "reject"): { result?: unknown; error?: ReturnType<typeof err> } {
  const missing = requireFields(p, ["workspace", "from", "task_id"]);
  if (missing) return { error: err(E.PARAMS, `Missing field: ${missing}`) };
  const ws = getWorkspace(p.workspace as string);
  if (!ws) return { error: err(E.PARAMS, `Unknown workspace`) };
  const notMember = requireMember(ws, p.from);
  if (notMember) return { error: notMember };
  const task = ws.tasks.get(p.task_id as string);
  if (!task) return { error: err(E.PARAMS, `Unknown task`) };
  if (task.state !== "review_requested") {
    return { error: err(E.NOT_REVIEWABLE, `Task not awaiting review: ${task.state}`) };
  }
  const notReviewer = requireReviewer(ws, task, p.from);
  if (notReviewer) return { error: notReviewer };
  const digestError = checkArtefactDigest(p, task);
  if (digestError) return { error: digestError };

  const now = new Date().toISOString();
  task.review!.decisions.push({
    reviewer: p.from as string,
    kind,
    ts:       now,
    comment:  p.comment as string,
    tags:     (p.tags as string[]) ?? [],
  });
  if (kind === "approve") {
    task.output = task.pending_artefact;
    task.state  = "completed";
  } else {
    if (p.request_revision) task.state = "in_progress";
    else task.state = "declined";
  }
  task.updated_at = now;
  task.history.push({ ts: now, from: p.from as string, state: task.state });
  return { result: { state: task.state } };
}

// ============================================================
//   Dispatch
// ============================================================

// Exported so the tests can drive the method surface directly, the same way
// patch.test.ts drives applyJsonPatch, without standing up an HTTP listener.
export function dispatch(env: Envelope): Envelope {
  // A body of null, a number or a list is valid JSON and no request; reading
  // its fields threw, and the server stopped.
  if (env === null || typeof env !== "object" || Array.isArray(env)
      || env.jsonrpc !== "2.0" || typeof env.method !== "string") {
    const id = env !== null && typeof env === "object" && !Array.isArray(env) ? env.id ?? null : null;
    return { jsonrpc: "2.0", id: id as any, error: err(E.REQUEST, "Invalid JSON-RPC 2.0 request") };
  }
  const handler = handlers[env.method];
  if (!handler) {
    return { jsonrpc: "2.0", id: env.id ?? null as any, error: err(E.METHOD, `Unknown method: ${env.method}`) };
  }
  try {
    const params = env.params ?? {};
    const wsId = params.workspace as string;
    // SPECIFICATION §10.1: a signed copy of a recorded refusal is answered
    // with that refusal, and a signed copy of an accepted call is refused
    // with -32075; neither is evaluated or recorded again.
    const signed = wsId && isSigned(env) ? getWorkspace(wsId)?.signed : undefined;
    const prior = signed?.refused.get(signedDigest(env));
    if (prior) {
      return { jsonrpc: "2.0", id: env.id ?? null as any, error: err(prior.code,
        `Refused at seq ${prior.seq}; a refused request is not evaluated again`,
        { refused_at_seq: prior.seq }) };
    }
    const accepted = signed?.accepted.get(signedDigest(env));
    if (accepted !== undefined) {
      return { jsonrpc: "2.0", id: env.id ?? null as any, error: err(E.SIG_ALREADY_ACCEPTED,
        `Accepted at seq ${accepted}; a signed request takes effect once`,
        { accepted_at_seq: accepted }) };
    }
    const out = handler(params);
    if (wsId && !READ_ONLY.has(env.method)) {
      const ws = getWorkspace(wsId);
      if (ws && !out.error) recordAudit(ws, env, out.result);
      else if (ws && out.error) recordRefusal(ws, env, out.error);
    }
    if (out.error) return { jsonrpc: "2.0", id: env.id ?? null as any, error: out.error };
    return { jsonrpc: "2.0", id: env.id ?? null as any, result: out.result };
  } catch (e) {
    // The caller learns only that the call failed: an exception's text can
    // name a path or another workspace's data. The operator sees it here.
    console.error(`chap core-plus-review: ${env.method} failed with an internal error:`, e);
    return { jsonrpc: "2.0", id: env.id ?? null as any, error: err(E.INTERNAL, "Internal error") };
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
    req.on("end",   () => resolve(Buffer.concat(chunks).toString("utf-8")));
    req.on("error", reject);
  });
}

// No Access-Control-Allow-Origin header is sent.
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
export function httpRefusal(req: IncomingMessage): { status: number; message: string } | undefined {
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

// Only start listening when run directly (tsx server.ts), not when the module
// is imported -- e.g. by the patch test, which exercises applyJsonPatch alone.
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const port = parseInt(process.env.PORT ?? "8080", 10);
  const host = process.env.CHAP_HOST ?? "127.0.0.1";
  if (!["127.0.0.1", "::1", "localhost"].includes(host)) {
    console.warn(`WARNING: binding to ${host} exposes an unauthenticated coordinator to the network. Use only on a trusted network.`);
  }
  server.listen(port, host, () => {
    console.log(`CHAP Core+Review reference on http://localhost:${port}/chap`);
    console.log(`Profiles: core/1.0, review/1.0`);
  });
}
