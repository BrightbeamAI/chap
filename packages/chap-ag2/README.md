# chap-ag2

An [AG2](https://github.com/ag2ai/ag2) (AutoGen) agent writes a message that
promises a refund, and a person should see it first. At the chat's
human-input turn, `chap-ag2` puts the message, with its text and the tool
calls it would make, in front of a person as a CHAP review. It waits for
their decision and gives AG2 the reply that carries it out. With AG2 1.x, a
tool middleware does the same for each call of a tool.

In [CHAP](https://github.com/BrightbeamAI/chap), the Collaborative
Human-Agent Protocol, a coordinator runs the workspace that people and
agents share and records each change in its audit log. People decide at a
desk, the page where their work waits.

## Install

```bash
pip install chap-ag2
```

The package depends on `chap-coordinator>=0.3.6`. AG2 is optional, since the
bridge reads messages and replies as plain values. To run a live
conversation, install the extra:

```bash
pip install "chap-ag2[ag2]"
```

The extra installs AG2 0.x (`ag2>=0.9,<1`), whose `autogen` package asks for
human input through `get_human_input`, where `request_reply` works. AG2 1.0
replaced that package. It asks a person through a hook, `ag2.hitl`, and its
`approval_required()` tool middleware asks a yes or no through that hook.
With AG2 1.x, install it yourself and gate tools with `tool_approval`,
below:

```bash
pip install chap-ag2 "ag2>=1.2,<2"
```

## Quick start

AG2 asks for human input by calling `get_human_input`. There
`self.last_message()` is the agent's message and the return value is the
person's reply, so `request_reply` opens a review of the one, waits for the
person's decision and returns the other. This runs offline. The assistant
answers with a fixed draft, and a thread stands in for Alice at her desk.

```python
import threading
import time

from autogen import ConversableAgent, UserProxyAgent

from chap_coordinator import Coordinator
from chap_ag2 import ChapTurnBridge

coord = Coordinator(enable_chain=True)
bridge = ChapTurnBridge(coord, workspace="wsp_support",
                        agent="agent:assistant#v1", reviewer="human:alice@example.org")


class ReviewedUser(UserProxyAgent):
    def get_human_input(self, prompt, **kw):
        return bridge.request_reply(self.last_message())


def alice_at_her_desk() -> None:
    """What a CHAP desk does for Alice: it shows her the message put to her,
    and she decides it in her own name. Here she lowers the refund."""
    def call(method, **params):
        return coord.dispatch({"jsonrpc": "2.0", "id": method, "method": method, "params": {
            "workspace": "wsp_support", "from": "human:alice@example.org", **params}})

    while not (submitted := call("audit.read", filter={"method": "task.complete"})["result"]["entries"]):
        time.sleep(0.1)
    review = submitted[0]["envelope"]["params"]
    print("Alice is shown:", review["output"])
    call("decide.override", task_id=review["task_id"], rationale="over the desk limit",
         diff=[{"op": "replace", "path": "", "value": "Draft: refund $50 to Alice."}])


threading.Thread(target=alice_at_her_desk).start()
assistant = ConversableAgent("assistant", llm_config=False,
                             default_auto_reply="Draft: refund $100 to Alice.")
user = ReviewedUser("user", human_input_mode="ALWAYS", code_execution_config=False)
result = user.initiate_chat(assistant, message="please draft a refund", max_turns=2, silent=True)
print([message["content"] for message in result.chat_history])
```

## What the person's decision does

The person reviews the whole message, its text and every tool or function
call it would make, with their arguments. If it has neither, the bridge
raises `ValueError`, since nobody can approve what they were not shown. The
review is on a task that requires one, so only a person's decision completes
it. The reply carries the decision out:

```
CHAP decision                          reply to AG2
-----------------------------------    ---------------------------------
decide.approve                         "" (AG2 carries on: it runs the
                                       message's tool calls as proposed)
decide.override of a text message      the person's version
decide.override of a tool call         a reply that refuses the call and
                                       gives the person's version of it
decide.reject, asking for another      the person's note
any other ending                       raises ReviewRejected
```

AG2 0.x runs a tool call only with the arguments the model wrote, and a
non-empty human reply stops the calls of the message it answers, so an edit
of a call is not run. The reply gives the agent the person's version to make
again, and that call is reviewed in its turn. When the person asks for a
revision, the reply is their note, and the task is declined because the
agent's next message is reviewed on a new one. When they reject the message,
`get_human_input` raises `ReviewRejected`, which ends the chat, so nothing
takes its last message for an approved one. The exception's `outcome` says
how the review ended.

## What a chat does with it

When the person overrides a text message, the agent gets their version as
the human's reply. The chat carries it as feedback, and the agent answers
with a new message, which is reviewed at the next human turn. A chat that
ends on `max_turns` ends on a message nobody was asked about, since AG2 asks
for no human input then. End the chat on the person's approval with
`is_termination_msg`, or take what was approved from CHAP, where the task's
output is the message as decided.

In a group chat the person's agent talks to the `GroupChatManager`, and
`self.last_message()` is the group's last message, whoever wrote it. The
bridge records it as the work of its `agent`, so review in a group only
where that agent spoke last, by its `name`.

## Waiting, timeouts and async chats

The bridge reads the task every two seconds (`poll_seconds`) for as long as
the reviewer takes, or until `timeout` seconds have passed. It then
withdraws the review, so no decision lands later on a message the chat did
not wait for, and raises `TimeoutError`, which ends the chat.

A chat started with `a_initiate_chat` asks `a_get_human_input`. Await
`request_reply_async` there. It never holds up the event loop, and
cancelling the awaiting task withdraws the review:

```python
class ReviewedUser(UserProxyAgent):
    async def a_get_human_input(self, prompt, **kw):
        return await bridge.request_reply_async(self.last_message())
```

## Approve a tool call with AG2 1.x

`bridge.tool_approval()` is a tool middleware of the same kind as AG2's
`approval_required()`. It puts each call of the tool in front of a person at
a CHAP desk, where they can also change its arguments, and runs it as they
decide:

```python
from ag2 import Agent, tool

from chap_coordinator import Coordinator
from chap_ag2 import ChapTurnBridge

bridge = ChapTurnBridge(Coordinator(enable_chain=True), workspace="wsp_payments",
                        agent="agent:payer#v1", reviewer="human:alice@example.org")


@tool(middleware=[bridge.tool_approval()])
def transfer(amount: int, to: str) -> str:
    """Send money."""
    return f"sent {amount} to {to}"
```

The person reviews the call, its tool name, arguments and call id, on a task
that requires review. If they approve it, the call runs as the model made
it, and if they override its arguments, it runs with theirs. Anything else
runs nothing and answers the model with the person's note, whether they
rejected the call, abstained, edited anything but the arguments or asked for
a revision, whose task is then declined. Waiting never holds up the event
loop. When nobody decides within `timeout` seconds nothing runs, the model
is told so and the review is withdrawn, as it is when the turn is cancelled.

## Reach a desk over HTTP

A desk, such as `chap-coordinator serve` or a project from
`create-chap-app --template support-desk`, runs the coordinator in another
process, and the bridge reaches it with `chap_coordinator.client`. This runs
beside the `python desk.py` of a support-desk project:

```python
import json

from chap_coordinator.client import HttpCoordinator, Participant
from chap_ag2 import ChapTurnBridge

config = json.load(open("chap.config.json"))
agent_uri = config["agent"]["uri"]
http = HttpCoordinator(f"http://127.0.0.1:{config['port']}/chap")
bridge = ChapTurnBridge(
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
`record_turn(message, reply, decision=...)` records the turn your code took,
in the reviewer's name:

```
decision      CHAP envelope
--------      ---------------------------
approve       decide.approve
override      decide.override   (message vs reply, as a diff)
reject        decide.reject
```

AG2's human turn is a weak signal. The same loop carries plain dialogue,
edits, approvals and "exit", and inferring intent would write decisions
nobody made, so `decision` says which it was. Only an empty reply is taken
to approve, and a non-empty reply with no `decision` records nothing. An
edit of a tool call is refused with `ValueError`, since AG2 0.x would not
run it. An override is recorded as a refining edit
(`intent_preserved=true`), which keeps the agent's decision. Pass
`intent_preserved=False` for a substituting edit, which decides differently.

The bridge writes the agent's `task.create` and `task.complete`, then the
`decide.*` call in the name of the approver, a person's `human:` URI. That
is the bridge's `reviewer` unless `approver` names another. The log then
holds your code's word for the decision, with no signature from the person
and no sign of what they saw. Each recorded decision therefore carries
`via: "bridge-record"`, which chap-analytics reads, and
`approved_artefact_digest`, the digest of the message. Where people sign,
`record_turn` raises `PersonRequired` and records nothing, and they decide
at the desk through `request_reply`.

## What you get in the audit chain

With `Coordinator(enable_chain=True)`, as in the quick start, each entry
carries the hash of the one before it in `prev_hash`. The quick start leaves
these entries, which `bridge.audit()` returns:

```
seq=0  workspace.create
seq=1  participant.join  agent:assistant#v1
seq=2  participant.join  human:alice@example.org
seq=3  task.create       agent:assistant#v1   kind=agent_message  review_required=true
seq=4  task.complete     agent:assistant#v1   the message; opens the review
seq=5  decide.override   human:alice@example.org  diff=[{op:replace, path:, value:"Draft: refund $50 to Alice."}]
```

You can verify the chain outside the coordinator, or anchor it to a SCITT
transparency service with the `audit-scitt/1.0` profile.

## Upgrading from 0.3.4

- The `ag2` extra installs AG2 0.x (`ag2>=0.9,<1`). Under 0.3.4 it resolved
  to AG2 1.x, which has no `autogen` module.
- Ask at the desk first, through `request_reply`. `record_turn` records a
  decision made elsewhere, and is refused where people sign.
- A message is reviewed with its tool calls. Before, a person saw only its
  content, which for a tool-call message was nothing, and approving it ran
  the call.
- A recorded turn opens its review with `task.create` then `task.complete`,
  on a task that requires one, and sends no `review.request`. Its approver
  must be a person, a `human:` URI.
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
- `ReviewRejected` is a `RuntimeError`, with an `outcome`.

## Example

[`examples/01-approve-edit-reject.py`](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-ag2/examples/01-approve-edit-reject.py)
runs a real AG2 0.x conversation, with no LLM needed. Sam decides its
messages at a desk, with an approval, an edit, a revision and a rejection,
and the script then records a turn taken in its interface and prints the
chain. `tests/test_conversation.py` runs `request_reply` in real
conversations, tool calls included, and `tests/test_tool_approval.py` runs
`tool_approval` on an AG2 1.x agent with a scripted model.

## Compatibility

- `chap-coordinator` 0.3.6 and later
- `ag2` 0.9 to 0.x for `request_reply` and `record_turn`, through
  `get_human_input` (optional, tested with ag2 0.9 and 0.14.0)
- `ag2` 1.2 and later 1.x for `tool_approval` (tested with ag2 1.2.0 and
  1.2.2)
- Python 3.10, 3.11, 3.12, 3.13

## Licence

The package is under the Apache 2.0 licence, and its
[LICENSE](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-ag2/LICENSE)
file holds the text.
