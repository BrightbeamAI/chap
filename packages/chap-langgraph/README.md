# chap-langgraph

A [LangGraph](https://github.com/langchain-ai/langgraph) node drafts a reply
to a customer, and a person should decide on it before the graph sends it.
With `chap-langgraph` the node puts its draft in front of a person as a CHAP
review. The graph waits for their decision and carries on with what they
decided, and the inside of your graph nodes stays as it is.

In [CHAP](https://github.com/BrightbeamAI/chap), the Collaborative
Human-Agent Protocol, a coordinator runs the workspace that people and
agents share and records each change in its audit log. People decide at a
desk, the page where their work waits. Each node makes these CHAP calls:

```
LangGraph                          CHAP
-----------------------------      ------------------------------------------
draft node: hil_review(...)        task.create (review required), task.complete
                                   the person decides at a desk: decide.*
review node: wait_for_decision     the decision, read back from the task
             apply_decision        the draft as decided, or ReviewRejected
```

## Install

```bash
pip install chap-langgraph
```

The package depends on `chap-coordinator>=0.3.6`. The bridge imports neither
LangGraph nor LangChain, since it takes dict-shaped state and returns
LangGraph-shaped values. To run the example and the graph tests, install the
extra:

```bash
pip install "chap-langgraph[langgraph]"
```

## Quick start

LangGraph runs a node again from its first line when the graph resumes, so
one node opens the review and the next applies the decision. `draft` writes
the draft and opens its review with `hil_review`. The node finishes, and its
result, with the review's task id, is checkpointed. `review` pauses the
graph on `interrupt()` while the person decides. Resumed, it reads their
decision from CHAP with `wait_for_decision` and applies it, so the graph
carries on with the draft as decided, and a draft the person did not approve
goes no further.

```python
from typing import Any, Optional, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from chap_coordinator import Coordinator
from chap_langgraph import ChapBridge, ReviewRejected, hil_review

coord = Coordinator(enable_chain=True)
bridge = ChapBridge(
    coord,
    workspace="wsp_drafter",
    agent="agent:drafter#v1",
    reviewer="human:alice@example.org",
)


class State(TypedDict, total=False):
    ticket: str
    reply: Any
    rejected: Optional[str]
    chap_task_id: str
    chap_artefact: Any
    chap_artefact_digest: str
    chap_kind: str


def draft(state: State) -> State:
    reply = {"reply": f"Thank you for writing about {state['ticket']!r}."}
    return hil_review(bridge, reply, kind="draft_response", input_={"ticket": state["ticket"]})


def review(state: State) -> State:
    interrupt({"task_id": state["chap_task_id"], "draft": state["chap_artefact"]})
    decision = bridge.wait_for_decision(state["chap_task_id"])
    try:
        reply = bridge.apply_decision(state["chap_task_id"], decision, state["chap_artefact"])
    except ReviewRejected as rejected:
        return {"reply": None, "rejected": rejected.rationale}
    return {"reply": reply}


builder = StateGraph(State)
builder.add_node("draft", draft)
builder.add_node("review", review)
builder.add_edge(START, "draft")
builder.add_edge("draft", "review")
builder.add_edge("review", END)
graph = builder.compile(checkpointer=InMemorySaver())

config = {"configurable": {"thread_id": "ticket-1"}}
paused = graph.invoke({"ticket": "a late refund"}, config)
shown = paused["__interrupt__"][0].value
print("Alice is shown:", shown["draft"])

# Alice decides at her CHAP desk, in her own name. Here one call stands in
# for her desk: she approves the draft she was shown.
coord.dispatch({"jsonrpc": "2.0", "id": "alice-1", "method": "decide.approve",
                "params": {"workspace": "wsp_drafter", "from": "human:alice@example.org",
                           "task_id": shown["task_id"], "comment": "Fine to send."}})

final = graph.invoke(Command(resume=True), config)
print("sent:", final["reply"])
```

The resume value only wakes the graph. Since the decision is read from CHAP,
the graph carries on with what the person decided at the desk, and nothing
in the resume can change it.

A graph that may hold a worker while the person decides can leave
`interrupt()` out. `wait_for_decision` then waits in the node, reading the
task every two seconds (`poll_seconds`) for as long as the reviewer takes,
or until `timeout` seconds have passed. A wait that stops leaves the review
open, since the graph's state holds its task id and resuming the graph waits
on it again. To give a draft up, so that no decision lands on it, call
`bridge.withdraw(task_id)`.

The review is addressed to every person in the workspace. When the
coordinator is in your process and requires no signatures, `reviewer` joins
the workspace as the first review opens.

## Reach a desk over HTTP

A desk, such as `chap-coordinator serve` or a project from
`create-chap-app --template support-desk`, runs the coordinator in another
process, and the bridge reaches it with `chap_coordinator.client`. This runs
beside the `python desk.py` of a support-desk project:

```python
from chap_coordinator.client import HttpCoordinator, Participant
from chap_langgraph import ChapBridge

agent = Participant(HttpCoordinator("http://127.0.0.1:8788/chap"), "wsp_support", "agent:drafter")
bridge = ChapBridge(agent, workspace="wsp_support", agent="agent:drafter", reviewer="human:you@local")
```

The bridge joins the agent, takes the desk's workspace as it is, and reads
each task with the desk's `GET /api/tasks/<id>`. The template sets
`"require_signatures": "humans"`, so the agent calls unsigned and each
person signs at the desk. Where every call is signed, give the `Participant`
the agent's key as well, `Signer.load_or_create("agent:drafter", "keys")`.
Where people sign, the bridge joins no person and records no decision in
anyone's name. A review opens once a person has joined from the desk, and
each decision is theirs, signed with their key. `hil_review` waits until a
person has joined.

## What `apply_decision` returns

`apply_decision(task_id, decision, artefact)` returns the draft to carry on
with, as the coordinator holds it. If the person approved it, that is the
draft they were shown. If they overrode it, it is their version, the draft
with their JSON Patch applied.

Anything else raises `ReviewRejected`, so a draft nobody approved goes no
further. Its `outcome` says how the review ended, which is `reject`,
`revise` when the person asked for another draft, `abstain`, or the state
another ending left the task in. It also carries the task id, the reviewer
and their note as `rationale`. Catch it in the node and route, or let it end
the run, since LangGraph's default retry policy does not retry a
`RuntimeError`.

## A revision

When the person asks for another draft, the task goes back to `in_progress`
and `ReviewRejected.outcome` is `revise`. Route back to the drafting node,
and open the next round of the same review with `existing_task_id`:

```python
def redraft(state: State) -> State:
    reply = {"reply": produce_draft(state, note=state["rejected"])}
    return hil_review(bridge, reply, kind="draft_response",
                      existing_task_id=state["chap_task_id"])
```

## Recording a decision made elsewhere

Where the person decides in your interface, and the graph's resume value
carries their decision, `apply_decision` records it in the reviewer's name:

```python
"approve"                                                # decide.approve
"reject"                                                 # decide.reject
{"action": "reject", "rationale": "...",
 "request_revision": True}                               # decide.reject, another draft
{"diff": [...], "rationale": "...", "tags": [...]}       # decide.override
```

The log then holds your code's word for the decision, with no signature from
the person and no sign of what they saw. Each recorded decision therefore
carries `via: "bridge-record"`, which chap-analytics reads, and
`approved_artefact_digest`, the digest of the draft. That is the draft the
graph's state holds, unless your interface sends back the
`chap_artefact_digest` of the one it showed, as `approved_artefact_digest`
in the payload. The coordinator refuses a decision on any draft but the one
under review. A node that runs again after recording a decision reads it
back, and records nothing twice. Where people sign, `apply_decision` raises
`PersonRequired` and records nothing, and they decide at the desk.

## Parallel drafts

Give each parallel branch a prefix for its keys, so the branches do not
write the same state key in one step:

```python
def draft_refund(state):
    return hil_review(bridge, refund_reply(state), kind="refund", prefix="refund_")

def draft_apology(state):
    return hil_review(bridge, apology(state), kind="apology", prefix="apology_")
```

`refund_task_id` and `refund_artefact` then go to the refund's
`wait_for_decision` and `apply_decision`. For a number of drafts known only
at run time, send each item to the drafting node with `Send`, collect the
`hil_review` results under a list key with an `operator.add` reducer, and
wait for each review in the next node.

## What you get in the audit chain

With `Coordinator(enable_chain=True)`, as in the quick start, each entry
carries the hash of the one before it in `prev_hash`. The quick start leaves
these entries, which `bridge.audit()` returns:

```
seq=0  workspace.create
seq=1  participant.join     agent:drafter#v1
seq=2  participant.join     human:alice@example.org
seq=3  task.create          kind=draft_response  review_required=true
seq=4  task.complete        the draft; opens the review
seq=5  decide.approve       from=human:alice@example.org
```

You can verify the chain outside the coordinator, or anchor it to a SCITT
transparency service with the `audit-scitt/1.0` profile.

## Upgrading from 0.3.4

- Ask at the desk first, through `hil_review`, then `wait_for_decision` and
  `apply_decision`. A resume payload records a decision made elsewhere, and
  is refused where people sign.
- `apply_decision` takes a third argument, the draft as the graph's state
  holds it, in
  `bridge.apply_decision(state["chap_task_id"], decision, state["chap_artefact"])`.
  It returns the draft as the coordinator holds it, and raises
  `ReviewRejected` for anything not approved. In 0.3.4 a rejection returned
  `None`, and the documented `applied or draft` carried the rejected draft
  on.
- Call `hil_review` in the node that makes the draft, and wait or interrupt
  in the next. In one node, the draft is made a second time on resume and
  the decision lands on a draft the person never saw. Return only the keys a
  node changes, since the 0.3.4 README's
  `{"draft": applied or state["chap_artefact"], **state}` put the old draft
  back over the person's version.
- `hil_review` opens the review with `task.create` then `task.complete`, on
  a task that requires one, so it is addressed to every person in the
  workspace.
- The bridge joins the agent when it is made and, where nobody signs, the
  reviewer when the first review opens.
- The bridge checks its parties when it is made, and raises `ValueError`
  when the agent is not an `agent:` or `service:` URI, the reviewer is not a
  person (a `human:` URI), a `Participant` given as the coordinator calls as
  anyone but the agent, or the workspace exists without `core/1.0` and
  `review/1.0`. An empty draft raises `ValueError` too, since nobody can
  approve what they were not shown.
- `create_task`, `complete_with_review`, `approve`, `reject` and `override`
  are gone. They recorded a decision in a person's name bound to nothing
  they were shown. `apply_decision` records one from your interface, bound
  to the draft.
- A refusal raises `chap_coordinator.client.ChapError`, exported here as
  `ChapError` and, under its earlier name, as `ChapBridgeError`. Its message
  reads `<method>: <message> (<code>)`.
- `ReviewRejected` is a `RuntimeError`, with an `outcome`.
- `decide.approve` and `decide.reject` carry the person's note as `comment`,
  where the desk and chap-analytics read it, and no note where the payload
  gives none.

## Example

[`examples/01-review-in-a-graph.py`](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-langgraph/examples/01-review-in-a-graph.py)
runs the graph above offline, with no API key, and LangGraph's fake chat
model drafts each reply. A person at a desk that shares the coordinator
approves one draft, edits one, and sends one back for another, which they
approve. The script then verifies the chain and prints it.

## Compatibility

- `chap-coordinator` 0.3.6 and later
- `langgraph` 1.x (optional, tested with langgraph 1.0.0 and 1.2.25, and
  langchain-core 1.7.6)
- Python 3.10, 3.11, 3.12, 3.13

## Licence

The package is under the Apache 2.0 licence, and its
[LICENSE](https://github.com/BrightbeamAI/chap/blob/main/packages/chap-langgraph/LICENSE)
file holds the text.
