# chap-pydantic-ai

A [Pydantic AI](https://ai.pydantic.dev) agent wants to call a tool that
sends money, and the run pauses for approval. `chap-pydantic-ai` puts each
proposed call in front of a person as a CHAP review. It waits for their
decision and hands Pydantic AI the results that carry it out. The call then
runs as proposed or with the person's arguments, or it does not run.

In [CHAP](https://github.com/BrightbeamAI/chap), the Collaborative
Human-Agent Protocol, a coordinator runs the workspace that people and
agents share and records each change in its audit log. People decide at a
desk, the page where their work waits.

The person reviews the proposed call, its tool name, arguments and
`tool_call_id`. An edit goes on the log as an RFC 6902 patch, so the log
shows what changed and why.

## Install

```bash
pip install chap-pydantic-ai
```

The package depends on `chap-coordinator>=0.3.5`. To run a live agent,
install the extra. It brings the Pydantic AI, 1.41 or later, that
`request_results` needs to build the results it returns:

```bash
pip install "chap-pydantic-ai[pydantic-ai]"
```

## Quick start

A tool marked `requires_approval=True` ends the run with a
`DeferredToolRequests` output. `request_results` opens a review of each
pending call and waits for the person's decisions, and the run resumes with
the `DeferredToolResults` it returns. This runs offline. `TestModel`
proposes the call, and a thread stands in for Alice at her desk.

```python
import threading
import time

from pydantic_ai import Agent, DeferredToolRequests
from pydantic_ai.models.test import TestModel

from chap_coordinator import Coordinator
from chap_pydantic_ai import ChapApprovalBridge

agent = Agent(TestModel(), output_type=[str, DeferredToolRequests])  # or "openai:gpt-5.5"


@agent.tool_plain(requires_approval=True)
def transfer(amount: int, to: str) -> str:
    return f"sent {amount} to {to}"


coord = Coordinator(enable_chain=True)
bridge = ChapApprovalBridge(
    coord,
    workspace="wsp_payments",
    agent="agent:assistant#v1",
    reviewer="human:alice@example.org",
)


def alice_at_her_desk() -> None:
    """What a CHAP desk does for Alice: it shows her each call put to her,
    and she decides it in her own name. Here she caps the amount."""
    def call(method, **params):
        return coord.dispatch({"jsonrpc": "2.0", "id": method, "method": method, "params": {
            "workspace": "wsp_payments", "from": "human:alice@example.org", **params}})

    while not (submitted := call("audit.read", filter={"method": "task.complete"})["result"]["entries"]):
        time.sleep(0.1)
    review = submitted[0]["envelope"]["params"]
    print("Alice is shown:", review["output"])
    call("decide.override", task_id=review["task_id"], rationale="over the desk limit",
         diff=[{"op": "replace", "path": "/args/amount", "value": 50}])


threading.Thread(target=alice_at_her_desk).start()
result = agent.run_sync("pay the invoice")
results = bridge.request_results(result.output)
result = agent.run_sync("pay the invoice", message_history=result.all_messages(),
                        deferred_tool_results=results)
print(result.output)
```

## What the person's decision does

```
CHAP decision                        Pydantic AI resolution
---------------------------------    ---------------------------------
decide.approve                       ToolApproved()
decide.override of the arguments     ToolApproved(override_args=...)
anything else, or no decision        ToolDenied(message=...)
```

Each call gets a separate review. The review is on a task that requires one,
so only a person's decision completes it. All the reviews open before the
first wait, so the person sees them together, and each is addressed to every
person in the workspace. The run carries out exactly what was decided, or
nothing:

- An approval runs the call as proposed, and an override runs it with the
  person's arguments. Pydantic AI checks those against the tool as it checks
  the model's, so arguments the tool cannot take run nothing, and the model
  is told why.
- A rejection denies the call, with the person's note as the message the
  model reads.
- An edit to anything but the arguments, such as the tool name, or one that
  takes the arguments away, is denied, because the run cannot carry it out.
- A request for a revision denies the call with the person's note. Its task
  is declined, because the model's next call is reviewed on a new one.

Each result's metadata names the CHAP task, the reviewer and the `outcome`
(approve, override, revise, reject, abstain, another ending, or
`no decision`), and the tool reads it as `ctx.tool_call_metadata`.

## Waiting, timeouts and async code

The bridge reads the task every two seconds (`poll_seconds`) for as long as
the reviewer takes, or until `timeout` seconds have passed. A call nobody
decided in time is denied, with a message that says so, and its review is
withdrawn, so no decision lands later on a call that never ran. Calls
decided in time run as decided. If the wait is interrupted, the bridge
withdraws every review still open before the interrupt propagates.

In async code, await `request_results_async`:

```python
results = await bridge.request_results_async(result.output, timeout=600)
```

It never holds up the event loop. Cancelling the awaiting task, as
`asyncio.wait_for` does on its timeout, withdraws the reviews still open.

## Reach a desk over HTTP

A desk, such as `chap-coordinator serve` or a project from
`create-chap-app --template support-desk`, runs the coordinator in another
process, and the bridge reaches it with `chap_coordinator.client`. This runs
beside the `python desk.py` of a support-desk project:

```python
import json

from chap_coordinator.client import HttpCoordinator, Participant
from chap_pydantic_ai import ChapApprovalBridge

config = json.load(open("chap.config.json"))
agent_uri = config["agent"]["uri"]
http = HttpCoordinator(f"http://127.0.0.1:{config['port']}/chap")
bridge = ChapApprovalBridge(
    Participant(http, config["workspace"], agent_uri),
    workspace=config["workspace"],
    agent=agent_uri,
    reviewer=config["humans"][0]["uri"],
)
results = bridge.request_results(requests)   # the reviews open in the desk
```

The bridge joins the agent, takes the desk's workspace as it is, and reads
each task with the desk's `GET /api/tasks/<id>`. The template sets
`"require_signatures": "humans"`, so the agent calls unsigned and each
person signs at the desk. Where every call is signed, give the `Participant`
the agent's key as well, `Signer.load_or_create(agent_uri, "keys")`. Where
people sign, the bridge joins no person and records no decision in anyone's
name. A review opens once a person has joined from the desk, and each
decision is theirs, signed with their key.

## Recording a decision made elsewhere

Where people decide in your interface, `record_results(requests, results)`
records the resolutions your code made, one CHAP decision per call, in the
reviewer's name:

```
Pydantic AI resolution               CHAP envelope
---------------------------------    ---------------------------------
True / ToolApproved()                decide.approve
ToolApproved(override_args=...)      decide.override (a diff of the args)
False / ToolDenied(message=...)      decide.reject
```

Record the same results the run resumes with, so what is recorded is what
runs. The bridge writes the agent's `task.create` and `task.complete`, then
the `decide.*` call in the name of the approver, a person's `human:` URI.
That is the bridge's `reviewer` unless the results name another. The log
then holds your code's word for the decision, with no signature from the
person and no sign of what they saw. Each recorded decision therefore
carries `via: "bridge-record"`, which chap-analytics reads, and
`approved_artefact_digest`, the digest of the call as proposed. Where people
sign, `record_results` raises `PersonRequired` and records nothing, and they
decide at the desk through `request_results`.

The results name the approver, rationale, tags and `intent_preserved` in
`results.metadata[tool_call_id]`:

```python
results.metadata = {call.tool_call_id: {
    "approver":         "human:sam@example.org",
    "rationale":        "over the desk limit; capped to 50",
    "tags":             ["limit-exceeded"],
    "intent_preserved": True,   # the same decision, a smaller amount
}}
```

An override is recorded as a refining edit (`intent_preserved=true`), which
keeps the agent's decision. Pass `intent_preserved=False` for a substituting
edit, which decides differently.
`record_decision(call, resolution, **signal)` records one call.

## What you get in the audit chain

With `Coordinator(enable_chain=True)`, as in the quick start, each entry
carries the hash of the one before it in `prev_hash`. The quick start leaves
these entries, which `bridge.audit()` returns:

```
seq=0  workspace.create
seq=1  participant.join  agent:assistant#v1
seq=2  participant.join  human:alice@example.org
seq=3  task.create       agent:assistant#v1   kind=transfer  review_required=true
seq=4  task.complete     agent:assistant#v1   the call; opens the review
seq=5  decide.override   human:alice@example.org  diff=[{op:replace, path:/args/amount, value:50}]
```

You can verify the chain outside the coordinator, or anchor it to a SCITT
transparency service with the `audit-scitt/1.0` profile.

## Upgrading from 0.3.4

- Ask at the desk first, through `request_results`. `record_results` records
  a decision made elsewhere, and is refused where people sign.
- A recorded decision opens its review with `task.create` then
  `task.complete`, on a task that requires one, and sends no
  `review.request`. Its approver must be a person, a `human:` URI.
- The bridge joins the agent when it is made and, where nobody signs, the
  reviewer when the first review opens.
- The bridge checks its parties when it is made, and raises `ValueError`
  when the agent is not an `agent:` or `service:` URI, the reviewer is not a
  person (a `human:` URI), a `Participant` given as the coordinator calls as
  anyone but the agent, or the workspace exists without `core/1.0` and
  `review/1.0`.
- A refusal raises `chap_coordinator.client.ChapError`, exported here as
  `ChapError` and, under its earlier name, as `ChapBridgeError`. Its message
  reads `<method>: <message> (<code>)`.

## Example

[`examples/01-approve-edit-deny.py`](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-pydantic-ai/examples/01-approve-edit-deny.py)
drives one approval-gated tool with Pydantic AI's `TestModel`, offline and
with no API key. A desk decides its calls, with an approval, two edits and a
denial, and the script then records a decision made in its interface and
prints the chain. `tests/test_agent.py` runs `request_results` with a real
agent, against an in-process desk and a desk server where people sign.

## Compatibility

- `chap-coordinator` 0.3.5 and later
- `pydantic-ai` 1.41 and later (optional, tested with pydantic-ai-slim
  1.41.0 and pydantic-ai 2.54.0)
- Python 3.10, 3.11, 3.12, 3.13

## Licence

The package is under the Apache 2.0 licence, and its
[LICENSE](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-pydantic-ai/LICENSE)
file holds the text.
