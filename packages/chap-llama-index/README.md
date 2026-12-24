# chap-llama-index

A step in a [LlamaIndex
Workflow](https://developers.llamaindex.ai/python/framework/understanding/workflows/)
proposes a payment and pauses for human input. `chap-llama-index` puts the
proposed output in front of a person as a CHAP review. It waits for their
decision and answers the workflow with what they decided.

In [CHAP](https://github.com/BrightbeamAI/chap), the Collaborative
Human-Agent Protocol, a coordinator runs the workspace that people and
agents share and records each change in its audit log. People decide at a
desk, the page where their work waits.

The person reviews the proposed output on the `InputRequiredEvent`, which is
its `proposed` field or else all of its fields. If the event proposes
nothing, the bridge raises `ValueError`, since nobody can approve what they
were not shown. The decision comes back on a `HumanResponseEvent`. An edit
goes on the log as an RFC 6902 patch, so the log shows what changed and why.

## Install

```bash
pip install chap-llama-index
```

The package depends on `chap-coordinator>=0.3.6`. To run a live workflow,
install the extra, which `request_response` needs to build the event it
returns:

```bash
pip install "chap-llama-index[llama-index]"
```

## Quick start

A step returns an `InputRequiredEvent` and waits, and a second step consumes
the `HumanResponseEvent` that answers it. The driver that streams the
workflow's events hands each pause to `request_response`, which opens a
review of the proposed output and waits for the person's decision. This runs
offline. A task on the event loop stands in for Alice at her desk.

```python
import asyncio

from workflows import Context, Workflow, step
from workflows.events import HumanResponseEvent, InputRequiredEvent, StartEvent, StopEvent

from chap_coordinator import Coordinator
from chap_llama_index import ChapHitlBridge

coord = Coordinator(enable_chain=True)
bridge = ChapHitlBridge(
    coord,
    workspace="wsp_payments",
    agent="agent:writer#v1",
    reviewer="human:alice@example.org",
)


class PaymentReview(Workflow):
    @step
    async def propose(self, ctx: Context, ev: StartEvent) -> InputRequiredEvent:
        return InputRequiredEvent(prefix="approve payment? ", proposed={"amount": 100, "to": "acct-9"})

    @step
    async def pay(self, ctx: Context, ev: HumanResponseEvent) -> StopEvent:
        if ev.get("decision") in ("approve", "override"):
            return StopEvent(result=f"paid {ev.get('response')}")
        return StopEvent(result=f"not paid: {ev.get('response')}")


async def alice_at_her_desk() -> None:
    """What a CHAP desk does for Alice: it shows her the output put to her,
    and she decides it in her own name. Here she caps the amount."""
    def call(method, **params):
        return coord.dispatch({"jsonrpc": "2.0", "id": method, "method": method, "params": {
            "workspace": "wsp_payments", "from": "human:alice@example.org", **params}})

    while not (submitted := call("audit.read", filter={"method": "task.complete"})["result"]["entries"]):
        await asyncio.sleep(0.1)
    review = submitted[0]["envelope"]["params"]
    print("Alice is shown:", review["output"])
    call("decide.override", task_id=review["task_id"], rationale="over the desk limit",
         diff=[{"op": "replace", "path": "/amount", "value": 50}])


async def main() -> None:
    desk = asyncio.create_task(alice_at_her_desk())
    handler = PaymentReview(timeout=None).run()
    async for event in handler.stream_events():
        if isinstance(event, InputRequiredEvent):
            handler.ctx.send_event(await bridge.request_response(event))
    print(await handler)
    await desk


asyncio.run(main())
```

## What the response carries

The review is on a task that requires one, so only a person's decision
completes it. The `HumanResponseEvent` carries these fields:

| Field | What it holds |
|---|---|
| `response` | The output as decided, which after an edit is the person's version, or their note when nothing was approved |
| `decision` | `approve`, `override`, `revise` (sent back for another), `reject`, `abstain`, or another ending of the review |
| `user_name`, `rationale`, `tags` | Who decided, their note and their tags |
| `chap_task_id` | The CHAP task |

It also carries every other field of the `InputRequiredEvent`, so a step
that waits with
`ctx.wait_for_event(HumanResponseEvent, requirements={"request_id": rid})`
receives the response to its request.

A workflow's timeout, 45 seconds by default, counts the time the person
takes to decide. Give it `timeout=None`, or one long enough.

## A revision

When the person sends the output back for another, `decision` is `revise`.
Pass the response's `chap_task_id` back to propose the next output on the
same task, which opens the next round of the same review:

```python
async for event in handler.stream_events():
    if isinstance(event, InputRequiredEvent):
        response = await bridge.request_response(event, task_id=event.get("chap_task_id"))
        handler.ctx.send_event(response)
```

The step that proposes again copies `chap_task_id` from the `revise`
response onto its new `InputRequiredEvent`.

## Waiting, timeouts and cancellation

The bridge reads the task every two seconds (`poll_seconds`) for as long as
the reviewer takes, or until `timeout` seconds have passed. It never holds
up the event loop. After the timeout it withdraws the review, so no decision
lands later on output the workflow did not use, and raises `TimeoutError`.
Cancelling the awaiting task withdraws the review the same way.

## Reach a desk over HTTP

A desk, such as `chap-coordinator serve` or a project from
`create-chap-app --template support-desk`, runs the coordinator in another
process, and the bridge reaches it with `chap_coordinator.client`. This runs
beside the `python desk.py` of a support-desk project:

```python
import json

from chap_coordinator.client import HttpCoordinator, Participant
from chap_llama_index import ChapHitlBridge

config = json.load(open("chap.config.json"))
agent_uri = config["agent"]["uri"]
http = HttpCoordinator(f"http://127.0.0.1:{config['port']}/chap")
bridge = ChapHitlBridge(
    Participant(http, config["workspace"], agent_uri),
    workspace=config["workspace"],
    agent=agent_uri,
    reviewer=config["humans"][0]["uri"],
)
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

Where people decide in your interface,
`record_decision(input_event, response_event, decision=...)` records the
decision your code made, in the reviewer's name:

```
decision      CHAP envelope
--------      ---------------------------
approve       decide.approve
override      decide.override   (proposed vs returned, as a diff)
reject        decide.reject
```

Workflows events carry no approve, edit or reject signal, so `decision` says
which it was, and the bridge never guesses it from the response text.
`proposed`, `returned`, `rationale`, `tags`, `intent_preserved` and
`approver` default to fields of the events (`event.get(...)`), and each can
be given per call. An override is recorded as a refining edit
(`intent_preserved=true`), which keeps the agent's decision. Pass
`intent_preserved=False` for a substituting edit, which decides differently.

The bridge writes the agent's `task.create` and `task.complete`, then the
`decide.*` call in the name of the approver, a person's `human:` URI. That
is the response's `user_name`, or else the bridge's `reviewer`. The log then
holds your code's word for the decision, with no signature from the person
and no sign of what they saw. Each recorded decision therefore carries
`via: "bridge-record"`, which chap-analytics reads, and
`approved_artefact_digest`, the digest of the proposed output. Where people
sign, `record_decision` raises `PersonRequired` and records nothing, and
they decide at the desk through `request_response`.

## What you get in the audit chain

With `Coordinator(enable_chain=True)`, as in the quick start, each entry
carries the hash of the one before it in `prev_hash`. The quick start leaves
these entries, which `bridge.audit()` returns:

```
seq=0  workspace.create
seq=1  participant.join  agent:writer#v1
seq=2  participant.join  human:alice@example.org
seq=3  task.create       agent:writer#v1   kind=workflow_output  review_required=true
seq=4  task.complete     agent:writer#v1   the output; opens the review
seq=5  decide.override   human:alice@example.org  diff=[{op:replace, path:/amount, value:50}]
```

You can verify the chain outside the coordinator, or anchor it to a SCITT
transparency service with the `audit-scitt/1.0` profile.

## Upgrading from 0.3.4

- Ask at the desk first, through `request_response`. `record_decision`
  records a decision made elsewhere, and is refused where people sign.
- `decision` on the response says how the review ended, and tells `revise`,
  `abstain` and other endings from `reject`. The response carries the input
  event's fields.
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

[`examples/01-approve-edit-reject.py`](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-llama-index/examples/01-approve-edit-reject.py)
drives one paused workflow against real `llama-index-workflows`. A desk
decides on it, with an approval, a refining edit, a substituting edit, a
rejection and a revision, and the script then records a decision made in its
interface and prints the chain. `tests/test_workflow.py` runs
`request_response` in real workflows, against an in-process desk and a desk
server where people sign.

## Compatibility

- `chap-coordinator` 0.3.6 and later
- `llama-index-workflows` 1.x and 2.x (optional, tested with
  llama-index-workflows 1.0.0 and 2.26.1)
- Python 3.10, 3.11, 3.12, 3.13

## Licence

The package is under the Apache 2.0 licence, and its
[LICENSE](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-llama-index/LICENSE)
file holds the text.
