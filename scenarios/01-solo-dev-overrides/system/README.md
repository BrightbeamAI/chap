# Scenario 1 as a working system

This is scenario 1 inside a real agent framework,
[Pydantic AI](https://ai.pydantic.dev). The agent stops before it posts a
review, the developer decides, and CHAP records the decision.
[`../scenario.py`](../scenario.py) stages the same story with no framework
and no dependencies.

## Run it

```bash
pip install chap-pydantic-ai "pydantic-ai-slim>=1.41"
python3 system.py
```

The bridge brings `chap-coordinator` with it. The script needs no API key
and makes no network calls. It prints the decisions CHAP recorded and the
override learning report, as the core scenario does, and here every
decision comes from a real agent run that stopped at its approval gate.

## What is real and what is stubbed

These parts are real:

- Pydantic AI runs the agent. Its `Agent` has a tool marked
  `requires_approval=True`, so the framework suspends the run at the tool
  call and resumes it once the decision is supplied. This is the
  framework's deferred-tool mechanism, unchanged, as you would use it in
  production.
- CHAP records every approval, edit or denial. The
  [`chap-pydantic-ai`](../../../packages/chap-pydantic-ai/) bridge turns
  each one into a `decide.approve`, `decide.override` or `decide.reject` in
  the reference coordinator's audit log. The entry is in the developer's
  name and marked `via: "bridge-record"`, as a decision made outside CHAP.

Two parts are stubbed, so that the demo runs offline and gives the same
result each time:

- A deterministic `FunctionModel` plays the review bot and proposes
  realistic findings. Replacing it with a live model is a one-line change
  (see below).
- A fixed `DECISIONS` table, keyed by PR, decides for the developer. In a
  live system a person decides at the approval prompt.

A live system therefore differs in the model behind the agent and the
person behind the decision. The CHAP integration is the same.

This log has no hash chain, because the bridge opens its workspace with
`core/1.0` and `review/1.0`. Add `audit-scitt/1.0` to the bridge's
`profiles` to turn the chain on.

## From this to a live system

The `LIVE MODE` note at the end of `system.py` describes the change:

```python
# offline (this file):
agent = Agent(FunctionModel(review_bot), output_type=[str, DeferredToolRequests])

# live:
agent = Agent("anthropic:claude-sonnet-5-6", output_type=[str, DeferredToolRequests])
```

Then take the decisions from the developer at the approval prompt, where
`DECISIONS` supplies them now. The bridge and the log stay as they are. To
have the developer decide at a CHAP desk, with the review open there until
they do, call `bridge.request_results(pending)` and resume the agent with
the results it returns.

## Contributing a system implementation

Copy the shape of this one:

1. A real agent framework drives the workflow, through any of the five
   adapters:
   [`chap-langgraph`](../../../packages/chap-langgraph/),
   [`chap-pydantic-ai`](../../../packages/chap-pydantic-ai/),
   [`chap-ag2`](../../../packages/chap-ag2/),
   [`chap-llama-index`](../../../packages/chap-llama-index/),
   [`chap-google-adk`](../../../packages/chap-google-adk/).
2. CHAP mediates the person's decision and records it.
3. It runs offline by default, with a stub model and scripted decisions, so
   that CI and a first-time reader can run it, and its README gives the
   one-line change to a live model.
4. The README says what is real and what is stubbed.

Put an implementation of another scenario, or another framework's version
of this one, in that scenario's folder, and add it to the table in
[`../../README.md`](../../README.md).
