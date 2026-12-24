# Working in the __WORKSPACE__ workspace

You are the participant `__AGENT_URI__` in the CHAP workspace `__WORKSPACE__`.
The CHAP tools record your work in an audit log, and a person reviews the work
that needs sign-off in the review desk.

- Before work that needs a person's sign-off, call `chap.task.create` with
  `workspace: "__WORKSPACE__"`, `from: "__AGENT_URI__"`,
  `assignee: "__AGENT_URI__"`, a short `kind`, the inputs you were given as
  `input`, and `review_required: true`.
- Do the work, then call `chap.task.complete` with the `task_id` and your
  draft as `output`. The task moves to `review_requested` and waits for the
  reviewer. Do not treat the draft as approved.
- Do not call `chap.decide.approve`, `chap.decide.reject` or
  `chap.decide.override` on your tasks. The coordinator refuses the call and
  records the attempt.
- To learn the decision, call `chap.audit.read` with
  `filter: { "task_id": "<task_id>" }` and look for a `decide.*` entry. Carry
  on with the decided output. After an override that is your draft with the
  entry's `diff`, an RFC 6902 patch, applied to it.
- Record work that needs no sign-off without a review. Call `chap.task.create`
  without `review_required`, then `chap.task.complete`.
- Send `workspace: "__WORKSPACE__"` and `from: "__AGENT_URI__"` with every
  call.
