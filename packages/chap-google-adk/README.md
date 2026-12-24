# chap-google-adk

A [Google ADK](https://adk.dev/) agent is about to call a tool that sends
money, and ADK pauses the run for confirmation. `chap-google-adk` puts the
paused call in front of a person as a CHAP review. It waits for their
decision and returns the `ToolConfirmation` that resumes the run with what
they decided. The call then runs as proposed, with their arguments or with
their answer to the tool's question, or it does not run.

In [CHAP](https://github.com/BrightbeamAI/chap), the Collaborative
Human-Agent Protocol, a coordinator runs the workspace that people and
agents share and records each change in its audit log. People decide at a
desk, the page where their work waits.

The person reviews the paused call, its tool name, arguments and id. An edit
goes on the log as an RFC 6902 patch, so the log shows what changed and why.

## Install

```bash
pip install chap-google-adk
```

The package depends on `chap-coordinator>=0.3.6`. To run a live agent,
install the extra, which `request_confirmation` needs to build the
confirmation it returns:

```bash
pip install "chap-google-adk[google-adk]"
```

ADK's tool confirmation is experimental, and ADK does not support it with
`DatabaseSessionService` or `VertexAiSessionService`. Run it with a session
service that does, such as `InMemorySessionService`. Where the app uses
ADK's resume feature, send the confirmation with the invocation id of the
run that asked for it.

## Quick start

ADK pauses a call that needs confirmation with an `adk_request_confirmation`
call. `request_confirmation` opens a review of it and waits for the person's
decision, and the run resumes with the confirmation it returns. This runs
offline. A scripted model proposes the transfer, and a task on the event
loop stands in for Alice at her desk.

```python
import asyncio

from google.genai import types
from google.adk.agents import LlmAgent
from google.adk.models import BaseLlm, LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools import FunctionTool

from chap_coordinator import Coordinator
from chap_google_adk import ChapConfirmationBridge, apply_reviewed_args

coord = Coordinator(enable_chain=True)
bridge = ChapConfirmationBridge(coord, workspace="wsp_payments",
                                agent="agent:assistant#v1", reviewer="human:alice@example.org")


def transfer(amount: int, to: str) -> str:
    return f"sent {amount} to {to}"


class ScriptedLlm(BaseLlm):
    """Proposes the transfer, then closes once the tool has answered."""

    async def generate_content_async(self, llm_request, stream=False):
        if any(part.function_response for content in llm_request.contents
               for part in (content.parts or [])):
            yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text="done")]))
        else:
            yield LlmResponse(content=types.Content(role="model", parts=[types.Part(
                function_call=types.FunctionCall(name="transfer", args={"amount": 100, "to": "Alice"}))]))


async def alice_at_her_desk() -> None:
    """What a CHAP desk does for Alice: it shows her the call put to her,
    and she decides it in her own name. Here she caps the amount."""
    def call(method, **params):
        return coord.dispatch({"jsonrpc": "2.0", "id": method, "method": method, "params": {
            "workspace": "wsp_payments", "from": "human:alice@example.org", **params}})

    while not (submitted := call("audit.read", filter={"method": "task.complete"})["result"]["entries"]):
        await asyncio.sleep(0.1)
    review = submitted[0]["envelope"]["params"]
    print("Alice is shown:", review["output"])
    call("decide.override", task_id=review["task_id"], rationale="over the desk limit",
         diff=[{"op": "replace", "path": "/args/amount", "value": 50}])


async def main() -> None:
    agent = LlmAgent(name="pay", model=ScriptedLlm(model="scripted"),
                     tools=[FunctionTool(transfer, require_confirmation=True)],
                     before_tool_callback=apply_reviewed_args)
    runner = Runner(app_name="pay", agent=agent, session_service=InMemorySessionService())
    await runner.session_service.create_session(app_name="pay", user_id="u", session_id="s")

    paused = None
    async for event in runner.run_async(user_id="u", session_id="s", new_message=types.Content(
            role="user", parts=[types.Part(text="pay Alice 100")])):
        for part in (event.content.parts if event.content else []):
            if part.function_call and part.function_call.name == "adk_request_confirmation":
                paused = part.function_call

    desk = asyncio.create_task(alice_at_her_desk())
    confirmation = await bridge.request_confirmation(paused, llm_agent=agent)
    await desk
    async for event in runner.run_async(user_id="u", session_id="s", new_message=types.Content(
            role="user", parts=[types.Part(function_response=types.FunctionResponse(
                id=paused.id, name="adk_request_confirmation",
                response=confirmation.model_dump()))])):
        for part in (event.content.parts if event.content else []):
            if part.function_response:
                print(part.function_response.response)


asyncio.run(main())
```

## What the person's decision does

```
CHAP decision                         ToolConfirmation
---------------------------------     -----------------------------------
decide.approve                        confirmed=True
decide.override of the arguments      confirmed=True, payload={"args": ...}
decide.override of a tool's payload   confirmed=True, payload=the person's
anything else, or no decision         confirmed=False
```

The review is on a task that requires one, so only a person's decision
completes it. The run carries out exactly what was decided, or nothing.

ADK runs a confirmed call with the arguments the model proposed. When the
person edits them, theirs travel in the confirmation's payload, and
`apply_reviewed_args`, the agent's `before_tool_callback`, runs the call
with them. The bridge confirms an edit only where it can tell that the edit
will run. The agent whose tool the call names, which you pass as
`llm_agent`, must have that callback, and the tool must take the edited
arguments, with none missing that it needs and none it does not take, which
ADK would refuse or drop. Otherwise the call is not confirmed, and the hint
says why.

Some tools ask a question by calling
`tool_context.request_confirmation(hint=..., payload=...)`, as a leave tool
asks for `approved_days`. Give the bridge the `adk_request_confirmation`
call itself, and the person reviews the question and its payload with the
call. The tool reads their version of the payload. Its arguments run as the
model wrote them, so an edit of them is not confirmed.

Anything else is not confirmed, with the person's note as the hint, whether
they rejected the call, abstained, edited the call itself or asked for a
revision. After a revision request the task is declined, because the model's
next call is reviewed on a new one.

## Waiting, timeouts and cancellation

The bridge reads the task every two seconds (`poll_seconds`) for as long as
the reviewer takes, or until `timeout` seconds have passed. It never holds
up the event loop. A call nobody decided in time is not confirmed, and its
review is withdrawn, so no decision lands later on a call that never ran.
Cancelling the awaiting task withdraws the review too.

## Reach a desk over HTTP

A desk, such as `chap-coordinator serve` or a project from
`create-chap-app --template support-desk`, runs the coordinator in another
process, and the bridge reaches it with `chap_coordinator.client`. This runs
beside the `python desk.py` of a support-desk project:

```python
import json

from chap_coordinator.client import HttpCoordinator, Participant
from chap_google_adk import ChapConfirmationBridge

config = json.load(open("chap.config.json"))
agent_uri = config["agent"]["uri"]
http = HttpCoordinator(f"http://127.0.0.1:{config['port']}/chap")
bridge = ChapConfirmationBridge(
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
`record_decision(paused, confirmation)` records the confirmation your code
made, in the reviewer's name, as what it will make ADK do. A confirmation
with `confirmed=False` is a rejection. Where the call is confirmed, a
`payload={"args": ...}` that differs from its arguments is an override of
them, and a tool's payload is an override of the one it asked for, recorded
as the tool will read it. Any other confirmation is an approval.

```python
confirmation = ToolConfirmation(confirmed=True, payload={"args": {"amount": 50, "to": "Alice"}})
bridge.record_decision(paused, confirmation, llm_agent=agent, rationale="over the desk limit")
```

Give `llm_agent` too, since an edit of the arguments is recorded only where
ADK runs it, as above. A confirmation ADK would not run as recorded raises
`ValueError` with nothing recorded, and so does a `decision`, `returned` or
`diff` that disagrees with it. An override is recorded as a refining edit
(`intent_preserved=true`), which keeps the agent's decision. Pass
`intent_preserved=False` for a substituting edit, which decides differently.

The bridge writes the agent's `task.create` and `task.complete`, then the
`decide.*` call in the name of the approver, a person's `human:` URI. That
is the bridge's `reviewer` unless `approver` names another. The log then
holds your code's word for the decision, with no signature from the person
and no sign of what they saw. Each recorded decision therefore carries
`via: "bridge-record"`, which chap-analytics reads, and
`approved_artefact_digest`, the digest of the call. Where people sign,
`record_decision` raises `PersonRequired` and records nothing, and they
decide at the desk through `request_confirmation`.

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

- Ask at the desk first, through `request_confirmation`. `record_decision`
  records a decision made elsewhere, and is refused where people sign.
- Give the agent `before_tool_callback=apply_reviewed_args`, and the bridge
  the agent as `llm_agent=`, for an edit of the arguments to run or be
  recorded. Under 0.3.4 an edit was recorded and ADK ran the model's
  arguments. Pass the `adk_request_confirmation` call itself, so a tool's
  question and payload are reviewed with the call.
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

[`examples/01-approve-edit-reject.py`](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-google-adk/examples/01-approve-edit-reject.py)
drives confirmation-gated tools against real `google-adk`, offline and with
no API key. A desk decides the calls, with an approval, two edits, a
rejection and a leave tool's payload, and the script prints what each ran
with. It then records a confirmation made in its interface and prints the
chain. `tests/test_runner.py` runs `request_confirmation` and
`record_decision` with a real runner, against an in-process desk and a desk
server where people sign.

## Compatibility

- `chap-coordinator` 0.3.6 and later
- `google-adk` 1.29 and later (optional, tested with google-adk 1.29.0 and
  2.11.0)
- Python 3.10, 3.11, 3.12, 3.13

## Licence

The package is under the Apache 2.0 licence, and its
[LICENSE](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-google-adk/LICENSE)
file holds the text.
