// The JSON-RPC calls the page sends, built in one place so the smoke test can
// send the same ones to a coordinator. index.html loads this before
// playground.js. Each builder returns [method, params].
globalThis.playgroundCalls = (workspace) => {
  const MAYA = "human:maya@local";
  const SAM = "human:sam@local";
  const BOT = "agent:triage-bot@local";

  const draftFor = (critical) => ({
    body: critical
      ? "Thanks for getting in touch. We will look into this charge."
      : "Hi! Your order is still in transit. Most arrive within 5 to 7 business days. We're sorry for any anxiety the wait causes.",
    tone: "warm_professional",
    severity: critical ? "high" : "low",
  });

  return {
    // -- decisions, as the person at the page ------------------------------

    approve: (from, task_id) => ["decide.approve", { workspace, task_id, from }],

    override: (from, task_id, { diff, rationale, tags }) => ["decide.override", {
      workspace, task_id, from, diff, rationale, tags,
      // The task id is the durable name of the work, one artefact per task
      // (SPECIFICATION 9.2.1). The page edits wording, so the decision the
      // draft makes stands: intent_preserved is true (9.4). A desk where a
      // person can also replace the decision would ask which it was.
      logical_id: `lgl_${task_id.replace(/^tsk_/, "")}`,
      intent_preserved: true,
    }],

    // Sam joins the open review. The artefact is the one under review, so the
    // decisions already made on it stand (SPECIFICATION 8.1).
    askSam: (task_id, artefact) => ["review.request", { workspace, task_id, from: MAYA, to: [SAM], artefact }],

    // Sam sends the draft back: his rejection asks for a revision, and the
    // bot opens a second round with Maya, who sees his comment on the task.
    sendBack: (task_id, comment) => ["decide.reject", { workspace, task_id, from: SAM, comment, request_revision: true }],
    askMaya: (task_id, artefact) => ["review.request", { workspace, task_id, from: BOT, to: [MAYA], artefact }],

    // -- the guided tour ----------------------------------------------------
    //
    // The tour stands in for the bot, so it needs no model: it sends what
    // the bot sends, with a canned draft.

    tourTicket: (ticket, criticality) => ["task.create", {
      workspace,
      from: "service:coord@local",
      kind: "draft_response",
      assignee: BOT,
      input: { ticket_id: ticket.id, subject: ticket.subject, body: ticket.body, customer: ticket.customer },
      routing_hints: { ...ticket.routing_hints, criticality },
    }],

    tourStart: (task_id) => ["task.update", { workspace, task_id, from: BOT, state: "in_progress" }],

    // The bot is sure of the easy ticket and unsure of the critical one. A
    // decimal travels as a string, since CHAP hashes whole numbers only.
    tourDraft: (task_id, criticality) => {
      const critical = criticality === "critical";
      const confidence = critical ? "0.55" : "0.92";
      return ["task.complete", {
        workspace, task_id, from: BOT, confidence,
        output: draftFor(critical),
        routing_hints: { confidence, model_id: "walkthrough-sim", cost_consumed_usd: 0, latency_ms: 1200 },
      }];
    },

    // Then the bot asks the routing policy how closely to review the draft and
    // whether a senior reviewer is needed, and opens the review with whoever
    // that names.
    tourDepth: (task_id, criticality) => ["review.depth", {
      workspace, task_id, from: BOT,
      artefact_routing_hints: { confidence: criticality === "critical" ? "0.55" : "0.92" },
    }],

    tourEscalation: (task_id) => ["escalate.auto", { workspace, task_id, from: BOT }],

    tourReview: (task_id, criticality, escalation) => ["review.request", {
      workspace, task_id, from: BOT,
      to: escalation.escalate && escalation.to ? [MAYA, escalation.to] : [MAYA],
      rule: "any_one_approves",
      artefact: draftFor(criticality === "critical"),
    }],
  };
};
