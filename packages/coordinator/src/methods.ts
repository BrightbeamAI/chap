/**
 * Typed method definitions.
 *
 * Every CHAP method that ships in either reference implementation
 * gets a typed `Params` and `Result` shape here. The Coordinator's
 * typed facade (`coord.api.workspace.create`, `coord.api.task.complete`, …)
 * uses these types so callers get autocomplete and compile-time
 * checking without having to remember field names.
 *
 * The params match the parameter tables the MCP server publishes
 * (packages/coordinator-mcp/src/schemas.ts), and a test in that package
 * compares the two. A field that is on one side alone is named there with
 * the reason. The Coordinator keeps a field it does not know in the log
 * entry; to send one, use `dispatch()`.
 *
 * Methods the specification describes and neither implementation has are
 * excluded - they would mislead callers into thinking the local
 * Coordinator can dispatch them.
 */

import type {
  ArtefactId, AuditEntry, JoinPolicy, JsonPatchOp, Mode, ParticipantType, ParticipantUri, PauseScope,
  SignaturePolicy, TaskId, TaskState, WorkspaceId, WorkspaceState,
} from "./types.js";

// ---- shared building blocks ---------------------------------------

export interface WorkspaceParam {
  workspace: WorkspaceId;
  /** Who the call is for. core/SPEC.md 2.2 requires it, and this Coordinator accepts a call without it. */
  to?: ParticipantUri | ParticipantUri[];
  /** The sender's time, RFC 3339. As `to`: required by the specification, and accepted without. */
  ts?: string;
}
export interface ActorParam     { from: ParticipantUri }
export interface TaskParam      { task_id: TaskId }

// ============================================================
//   workspace.*
// ============================================================

export interface WorkspaceCreateParams extends Partial<WorkspaceParam>, Partial<ActorParam> {
  profiles?:           string[];
  routing_policy_uri?: string;
  mode?:               Mode;
  mode_ceiling?:       Mode;
  signature_policy?:   SignaturePolicy;
  join_policy?:        JoinPolicy;
  review_rule?:        string;
  step_up_window_sec?: number;
  min_acr?:            string;
}
export interface WorkspaceCreateResult { workspace: WorkspaceId; created: string }

export interface WorkspaceDescribeParams extends WorkspaceParam, Partial<ActorParam> {}
/** The workspace's descriptor (SPECIFICATION 6.2). */
export interface WorkspaceDescribeResult {
  id:                  WorkspaceId;
  created:             string;
  state:               WorkspaceState;
  mode:                Mode;
  mode_ceiling:        Mode;
  max_envelope_bytes:  number;
  step_up_window_sec:  number;
  signature_policy:    SignaturePolicy;
  join_policy:         JoinPolicy;
  review_rule:         string;
  profiles:            string[];
  members:             MemberDescriptor[];
  audit_count:         number;
  task_count:          number;
  override_count:      number;
  /** Present where the workspace has a hash chain. */
  evidence_head?:      string;
  routing_policy_uri?: string;
}
export interface MemberDescriptor {
  uri:           ParticipantUri;
  type:          ParticipantType;
  role:          string;
  joined:        string;
  display_name?: string;
  capabilities?: Record<string, unknown>;
  scopes?:       string[];
  /** The keys in force. */
  jwks?:         { keys: Array<Record<string, unknown>> };
  key_history?:  unknown[];
  paused?:       true;
  oidc_sub?:     string;
  vc_holder?:    string;
}

export interface WorkspaceSetProfilesParams extends WorkspaceParam, ActorParam {
  profiles: string[];
}
export interface WorkspaceSetProfilesResult { profiles: string[] }

export interface WorkspaceInviteParams extends WorkspaceParam, ActorParam {
  uri:       ParticipantUri;
  type:      ParticipantType;
  role?:     string;
  jwks?:     { keys: Array<Record<string, unknown>> };
  oidc_sub?: string;
}
export interface WorkspaceInviteResult {
  invited: true;
  uri: ParticipantUri;
  /** The kids registered, where the invitation was for a member that held no key in force. */
  registered?: string[];
}

// ============================================================
//   participant.*
// ============================================================

export interface ParticipantJoinParams extends WorkspaceParam, ActorParam {
  type:             "human" | "agent" | "service";
  role?:            string;
  display_name?:    string;
  scopes?:          string[];
  capabilities?:    Record<string, unknown>;
  jwks?:            { keys: Array<Record<string, unknown>> };
  /** identity-oidc/1.0 */
  oidc_token?:      string;
  /** identity-vc/1.0 */
  vc_presentation?: Record<string, unknown>;
}
export interface ParticipantJoinResult { joined: true; as: ParticipantUri }

export interface ParticipantLeaveParams extends WorkspaceParam, ActorParam {
  reason?: string;
}
export interface ParticipantLeaveResult { left: true }

export interface ParticipantRotateKeyParams extends WorkspaceParam, ActorParam {
  old_kid: string;
  new_jwk: Record<string, unknown>;
}
export interface ParticipantRotateKeyResult { rotated: true; old_kid: string; new_kid: string; valid_from: string }

export interface ParticipantRevokeKeyParams extends WorkspaceParam, ActorParam {
  target_uri: ParticipantUri;
  kid:        string;
  reason?:    string;
}
export interface ParticipantRevokeKeyResult { revoked: true; kid: string; revoked_at: string; reason?: string }

// ============================================================
//   task.*
// ============================================================

export interface TaskCreateParams extends WorkspaceParam, ActorParam {
  kind:             string;
  input:            Record<string, unknown>;
  /** Who does the work. Where it is left out, `to` names them. */
  assignee?:        ParticipantUri;
  to?:              ParticipantUri;
  mode?:            Mode;
  review_required?: boolean;
  routing_hints?:   Record<string, unknown>;
  deadline?:        string;
  idempotency_key?: string;
}
export interface TaskCreateResult { task_id: TaskId; state: TaskState }

export interface TaskUpdateParams extends WorkspaceParam, ActorParam, TaskParam {
  state:          "in_progress" | "declined" | "cancelled" | "completed";
  progress_note?: string;
}
export interface TaskUpdateResult { state: TaskState }

export interface TaskCompleteParams extends WorkspaceParam, ActorParam, TaskParam {
  output?:        unknown;
  /** A decimal string such as "0.86": CHAP hashes whole numbers only. */
  confidence?:    string;
  routing_hints?: Record<string, unknown>;
}
/** Completed, or in review where the task requires one or holds one. */
export type TaskCompleteResult =
  | { state: "completed" }
  | { state: "review_requested"; review_id: TaskId };

// ============================================================
//   review.* and decide.*
// ============================================================

export interface ReviewRequestParams extends WorkspaceParam, ActorParam, TaskParam {
  artefact:  unknown;
  to:        ParticipantUri | ParticipantUri[];
  rule?:     string;
  deadline?: string;
}
export interface ReviewRequestResult {
  state:         "review_requested";
  review_id:     TaskId;
  /** Present where the call added reviewers to a review already open. */
  amended?:      true;
  requested_to?: ParticipantUri[];
}

export interface ReviewAcknowledgeParams extends WorkspaceParam, ActorParam, TaskParam {}
/** `requested_at` is when the round acknowledged opened, and names it. */
export interface ReviewAcknowledgeResult { acknowledged: true; requested_at: string }

/** What every decision may carry. */
export interface DecisionParams extends WorkspaceParam, ActorParam, TaskParam {
  /** SHA-256 over the JCS form of the artefact the reviewer saw, as `sha256:<hex>`. A mismatch is refused. */
  approved_artefact_digest?: string;
  comment?: string;
  tags?:    string[];
}

export interface DecideApproveParams extends DecisionParams {}
/** `review_requested` where the review's rule needs more approvals. */
export interface DecideApproveResult { state: "completed" | "review_requested" }

export interface DecideRejectParams extends DecisionParams {
  /** Send the work back to its author to revise. Without it, the task is declined. */
  request_revision?: boolean;
}
export interface DecideRejectResult { state: "declined" | "in_progress" }

export interface DecideOverrideParams extends WorkspaceParam, ActorParam, TaskParam {
  diff:                      JsonPatchOp[];
  rationale:                 string;
  approved_artefact_digest?: string;
  tags?:                     string[];
  policy_refs?:              string[];
  logical_id?:               string;
  instance_id?:              string;
  intent_preserved?:         boolean;
}
export interface DecideOverrideResult {
  state:                "completed";
  override_artefact_id: ArtefactId;
  applied:              unknown;
}

export interface AbstainDeclareParams extends WorkspaceParam, ActorParam, TaskParam {
  reason:    string;
  /** A standard category (profiles/review.md 3.4) or one your deployment adds. "other" where it is left out. */
  category?: string;
}
export interface AbstainDeclareResult { state: "abstained" }

export interface EscalateRaiseParams extends WorkspaceParam, ActorParam {
  original_task_id: TaskId;
  new_task: {
    assignee: ParticipantUri;
    kind?:    string;
    input?:   Record<string, unknown>;
    mode?:    Mode;
  };
}
export interface EscalateRaiseResult { new_task_id: TaskId; escalated_from: TaskId }

// ============================================================
//   whisper.* (whisper/1.0)
// ============================================================

export interface WhisperAskParams extends WorkspaceParam, ActorParam, TaskParam {
  to:                ParticipantUri | ParticipantUri[];
  question:          string;
  options?:          Array<{ id: string; label?: string }>;
  deadline_ms:       number;
  default_if_lapsed: unknown;
  urgency?:          "low" | "medium" | "high";
}
export interface WhisperAskResult { whisper_id: string; deadline_ms: number }

export interface WhisperAnswerParams extends WorkspaceParam, ActorParam {
  whisper_id:     string;
  /** The id of the option chosen, where the whisper offered options. */
  answer_option?: string;
  answer?:        string;
  comment?:       string;
}
export interface WhisperAnswerResult { answered: true; whisper_id: string; task_id: TaskId }

// ============================================================
//   deliberate.* (deliberation/1.0)
// ============================================================

export interface DeliberateOpenParams extends WorkspaceParam, ActorParam {
  /** The participants who may vote. */
  to:               ParticipantUri | ParticipantUri[];
  rule:             string;
  question?:        string;
  task_id?:         TaskId;
  weights?:         Record<ParticipantUri, number>;
  veto?:            Record<ParticipantUri, boolean>;
  deadline?:        string;
  deliberation_id?: string;
}
export interface DeliberateOpenResult { deliberation_id: string; state: "open" }

export interface DeliberateCommentParams extends WorkspaceParam, ActorParam {
  deliberation_id: string;
  comment:         string;
}
export interface DeliberateCommentResult { accepted: true }

export interface DeliberateVoteParams extends WorkspaceParam, ActorParam {
  deliberation_id: string;
  vote:            "yea" | "nay" | "abstain";
  /** Recorded. The tally uses the weights given at deliberate.open. */
  weight?:         number;
  comment?:        string;
  veto_invoked?:   boolean;
}
export interface DeliberateVoteResult { recorded: true }

export interface DeliberateCloseParams extends WorkspaceParam, ActorParam {
  deliberation_id: string;
}
export interface DeliberateCloseResult {
  outcome: "approved" | "rejected" | "error";
  rule:    string;
  tally?:  Record<string, number>;
  vetoes?: ParticipantUri[];
  /** Why, where the votes alone do not say, such as "quorum not met". */
  reason?: string;
}

// ============================================================
//   handoff.* (handoff/1.0)
// ============================================================

export interface HandoffProposeParams extends WorkspaceParam, ActorParam {
  /** A participant, or a `group:` URI whose first acceptor takes the work. */
  to:             ParticipantUri;
  tasks:          Array<{
    task_id:         TaskId;
    title?:          string;
    status_summary?: string;
    next_action?:    string;
    blockers?:       string[];
  }>;
  summary?:       string;
  context_links?: string[];
  handoff_id?:    string;
}
export interface HandoffProposeResult { handoff_id: string; state: "proposed"; task_ids: TaskId[] }

export interface HandoffAcceptParams extends WorkspaceParam, ActorParam {
  handoff_id:         string;
  /** Which of the tasks to take. All of them where it is left out. */
  accepted_task_ids?: TaskId[];
  comment?:           string;
}
export interface HandoffAcceptResult { accepted: true; task_ids: TaskId[]; assignee: ParticipantUri }

export interface HandoffDeclineParams extends WorkspaceParam, ActorParam {
  handoff_id:        string;
  reason?:           string;
  suggested_target?: ParticipantUri;
}
export interface HandoffDeclineResult { recorded: true; state: "declined" | "proposed" }

// ============================================================
//   control.* (control/1.0)
// ============================================================

export interface ControlPauseParams extends WorkspaceParam, ActorParam {
  /** "task" where it is left out. */
  scope?:            PauseScope;
  task_id?:          TaskId;
  participant_uri?:  ParticipantUri;
  in_flight_policy?: "allow_to_complete" | "cancel";
  reason?:           string;
}
export type ControlPauseResult =
  | { scope: "task"; task_id: TaskId; state: "paused" }
  | { scope: "participant"; participant_uri: ParticipantUri; paused: true; in_flight_policy: string }
  | { scope: "workspace"; workspace: WorkspaceId; state: "paused" };

export interface ControlResumeParams extends WorkspaceParam, ActorParam {
  /** "task" where it is left out. */
  scope?:           PauseScope;
  task_id?:         TaskId;
  participant_uri?: ParticipantUri;
}
export type ControlResumeResult =
  | { scope: "task"; task_id: TaskId; state: TaskState }
  | { scope: "participant"; participant_uri: ParticipantUri; paused: false }
  | { scope: "workspace"; workspace: WorkspaceId; state: "active" };

export interface ControlCancelParams extends WorkspaceParam, ActorParam, TaskParam {
  reason?: string;
}
export interface ControlCancelResult { state: "cancelled" }

export interface ControlSupersedeParams extends WorkspaceParam, ActorParam, TaskParam {
  successor_task: {
    kind:             string;
    assignee?:        ParticipantUri;
    input?:           Record<string, unknown>;
    mode?:            Mode;
    review_required?: boolean;
  };
  reason?: string;
}
export interface ControlSupersedeResult { superseded_task_id: TaskId; new_task_id: TaskId; reason?: string }

export interface ControlSnapshotParams extends WorkspaceParam, ActorParam {
  label?:   string;
  include?: string[];
}
export interface ControlSnapshotResult {
  snapshot_artefact_id: ArtefactId;
  audit_seq:            number;
  artefact:             Record<string, unknown>;
}

export interface ControlRollbackParams extends WorkspaceParam, ActorParam {
  to_snapshot_artefact_id: ArtefactId;
  what_to_restore?:        string[];
  reason?:                 string;
}
export interface ControlRollbackResult {
  rolled_back_to: ArtefactId;
  audit_seq:      number;
  restored:       string[];
  reason?:        string;
}

export interface ControlSetModeCeilingParams extends WorkspaceParam, ActorParam {
  new_ceiling: Mode;
  reason?:     string;
}
export interface ControlSetModeCeilingResult { mode_ceiling: Mode; reason?: string }

// ============================================================
//   routing.* (routing/1.0)
// ============================================================

export interface TaskRouteParams extends WorkspaceParam, ActorParam, TaskParam {
  candidates: ParticipantUri[];
}
export interface TaskRouteResult {
  selected:          ParticipantUri;
  decision_artefact: ArtefactId;
  rationale:         Record<string, unknown>;
}

export interface ReviewDepthParams extends WorkspaceParam, ActorParam, TaskParam {
  artefact_routing_hints?: Record<string, unknown>;
}
export interface ReviewDepthResult {
  depth:                 "skip" | "spot_check" | "full" | "escalated";
  decision_artefact:     ArtefactId;
  sampling_probability?: number;
  rationale:             Record<string, unknown>;
}

export interface EscalateAutoParams extends WorkspaceParam, ActorParam, TaskParam {
  default_escalation_target?: ParticipantUri;
}
export interface EscalateAutoResult {
  escalate:          boolean;
  to?:               ParticipantUri;
  decision_artefact: ArtefactId;
  triggered_rule?:   Record<string, unknown>;
}

// ============================================================
//   audit.* (Core + audit-scitt/1.0)
// ============================================================

/** A window of the log: from_seq is in it, to_seq is not. */
export interface SeqRange { from_seq?: number; to_seq?: number }

export interface AuditReadParams extends WorkspaceParam, Partial<ActorParam> {
  range?: SeqRange;
  filter?: {
    method?:  string;
    from?:    ParticipantUri;
    task_id?: TaskId;
    outcome?: "accepted" | "refused";
  };
}
export interface AuditReadResult { entries: AuditEntry[]; next_seq: number }

export interface AuditSubmitToScittParams extends WorkspaceParam, Partial<ActorParam> {
  range?:  SeqRange;
  issuer?: string;
}
/** The receipts of the configured submitter, or the statements to submit where there is none. */
export type AuditSubmitToScittResult =
  | { receipts: Array<{ seq: number; receipt: Record<string, unknown> }> }
  | { statements: Array<Record<string, unknown>>; note: string };

export interface AuditVerifyReceiptParams extends Partial<WorkspaceParam>, Partial<ActorParam> {
  receipt: Record<string, unknown>;
}
export interface AuditVerifyReceiptResult { verified: true }

export interface AuditVerifyChainParams extends WorkspaceParam, Partial<ActorParam> {
  /** Not implemented. Supplying either is refused; see SPECIFICATION.md 10.2. */
  from_seq?: number;
  /** Not implemented. Supplying either is refused; see SPECIFICATION.md 10.2. */
  to_seq?:   number;
}
/**
 * The verdict of a local prev_hash chain replay.
 *
 * `status` is terminal and the three outcomes are mutually exclusive: a
 * broken chain is a JSON-RPC error, an unevaluated range is
 * `not_evaluated`, and `verified` requires complete coverage. A caller
 * reading `ok` alone therefore fails closed on a range that was never
 * checked, instead of taking a pass over entries no evidence covers.
 */
export interface AuditVerifyChainResult {
  status:            "verified" | "not_evaluated";
  /** True only when `status` is "verified". Never true beside a gap. */
  ok:                boolean;
  /** Present only when `status` is "not_evaluated". */
  reason?:           "unchained_prefix";
  entries_total:     number;
  entries_checked:   number;
  entries_unchecked: number;
  /** Seq of the first entry inside coverage; null when nothing was checked. */
  checked_from_seq:  number | null;
  chain_head:        string;
}

// ============================================================
//   Method-name → {params, result} map (single source of truth)
// ============================================================

export interface MethodTable {
  "workspace.create":          { params: WorkspaceCreateParams,       result: WorkspaceCreateResult       };
  "workspace.describe":        { params: WorkspaceDescribeParams,     result: WorkspaceDescribeResult     };
  "workspace.set_profiles":    { params: WorkspaceSetProfilesParams,  result: WorkspaceSetProfilesResult  };
  "workspace.invite":          { params: WorkspaceInviteParams,       result: WorkspaceInviteResult       };

  "participant.join":          { params: ParticipantJoinParams,       result: ParticipantJoinResult       };
  "participant.leave":         { params: ParticipantLeaveParams,      result: ParticipantLeaveResult      };
  "participant.rotate_key":    { params: ParticipantRotateKeyParams,  result: ParticipantRotateKeyResult  };
  "participant.revoke_key":    { params: ParticipantRevokeKeyParams,  result: ParticipantRevokeKeyResult  };

  "task.create":               { params: TaskCreateParams,            result: TaskCreateResult            };
  "task.update":               { params: TaskUpdateParams,            result: TaskUpdateResult            };
  "task.complete":             { params: TaskCompleteParams,          result: TaskCompleteResult          };

  "review.request":            { params: ReviewRequestParams,         result: ReviewRequestResult         };
  "review.acknowledge":        { params: ReviewAcknowledgeParams,     result: ReviewAcknowledgeResult     };
  "decide.approve":            { params: DecideApproveParams,         result: DecideApproveResult         };
  "decide.reject":             { params: DecideRejectParams,          result: DecideRejectResult          };
  "decide.override":           { params: DecideOverrideParams,        result: DecideOverrideResult        };
  "abstain.declare":           { params: AbstainDeclareParams,        result: AbstainDeclareResult        };
  "escalate.raise":            { params: EscalateRaiseParams,         result: EscalateRaiseResult         };

  "whisper.ask":               { params: WhisperAskParams,            result: WhisperAskResult            };
  "whisper.answer":            { params: WhisperAnswerParams,         result: WhisperAnswerResult         };

  "deliberate.open":           { params: DeliberateOpenParams,        result: DeliberateOpenResult        };
  "deliberate.comment":        { params: DeliberateCommentParams,     result: DeliberateCommentResult     };
  "deliberate.vote":           { params: DeliberateVoteParams,        result: DeliberateVoteResult        };
  "deliberate.close":          { params: DeliberateCloseParams,       result: DeliberateCloseResult       };

  "handoff.propose":           { params: HandoffProposeParams,        result: HandoffProposeResult        };
  "handoff.accept":            { params: HandoffAcceptParams,         result: HandoffAcceptResult         };
  "handoff.decline":           { params: HandoffDeclineParams,        result: HandoffDeclineResult        };

  "control.pause":             { params: ControlPauseParams,          result: ControlPauseResult          };
  "control.resume":            { params: ControlResumeParams,         result: ControlResumeResult         };
  "control.cancel":            { params: ControlCancelParams,         result: ControlCancelResult         };
  "control.supersede":         { params: ControlSupersedeParams,      result: ControlSupersedeResult      };
  "control.snapshot":          { params: ControlSnapshotParams,       result: ControlSnapshotResult       };
  "control.rollback":          { params: ControlRollbackParams,       result: ControlRollbackResult       };
  "control.set_mode_ceiling":  { params: ControlSetModeCeilingParams, result: ControlSetModeCeilingResult };

  "task.route":                { params: TaskRouteParams,             result: TaskRouteResult             };
  "review.depth":              { params: ReviewDepthParams,           result: ReviewDepthResult           };
  "escalate.auto":             { params: EscalateAutoParams,          result: EscalateAutoResult          };

  "audit.read":                { params: AuditReadParams,             result: AuditReadResult             };
  "audit.submit_to_scitt":     { params: AuditSubmitToScittParams,    result: AuditSubmitToScittResult    };
  "audit.verify_receipt":      { params: AuditVerifyReceiptParams,    result: AuditVerifyReceiptResult    };
  "audit.verify_chain":        { params: AuditVerifyChainParams,      result: AuditVerifyChainResult      };
}

export type MethodName = keyof MethodTable;
export type MethodParams<M extends MethodName> = MethodTable[M]["params"];
export type MethodResult<M extends MethodName> = MethodTable[M]["result"];
