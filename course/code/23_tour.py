"""
Film 23. Fourteen people and no beds: the agent that was built with a framework

Crew keeps track of everybody's hours, and a friend of Jules's built it with
LangGraph. When its graph stops and waits for a person, a bridge turns that into
a review in the workspace. Once Jules has decided, the graph carries on with
what she decided. The other two agents are in 23_tour.mjs.

    pip install "chap-langgraph[langgraph]"       requirements.txt has it already
    python 23_tour.py
"""
from typing import Any, TypedDict

from chap_coordinator import Coordinator
from chap_coordinator.client import Participant
from chap_langgraph import ChapBridge, hil_review
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from workspace import call_in, step

# The bridge opens the workspace, and lets both of them in: Crew, which does the
# work, and Jules, who decides.
coordinator = Coordinator()
bridge = ChapBridge(coordinator, workspace="wsp_tour", agent="agent:crew", reviewer="human:jules")
jules = Participant(coordinator, "wsp_tour", "human:jules")


class State(TypedDict, total=False):
    """What the graph remembers from one node to the next. The chap_ fields belong to the bridge."""
    show: str
    call: Any
    chap_task_id: str
    chap_artefact: Any
    chap_artefact_digest: str
    chap_kind: str


def plan(state: State) -> State:
    """Crew works out when everybody has to be there, and opens a review of it."""
    proposal = {"show": state["show"], "crew_call": "13:00", "last_shift_ended": "02:30"}
    return hil_review(bridge, proposal, kind="crew_call")


def wait_for_jules(state: State) -> State:
    """The graph stops here. When it wakes up, it takes what Jules decided."""
    interrupt({"task_id": state["chap_task_id"]})
    decision = bridge.wait_for_decision(state["chap_task_id"])
    return {"call": bridge.apply_decision(state["chap_task_id"], decision, state["chap_artefact"])}


graph = StateGraph(State)
graph.add_node("plan", plan)
graph.add_node("wait_for_jules", wait_for_jules)
graph.add_edge(START, "plan")
graph.add_edge("plan", "wait_for_jules")
graph.add_edge("wait_for_jules", END)
crew = graph.compile(checkpointer=InMemorySaver())
thread = {"configurable": {"thread_id": "graz"}}

step("Crew makes a plan for Graz, and its graph stops")
stopped = crew.invoke({"show": "Graz"}, thread)
task_id = stopped["__interrupt__"][0].value["task_id"]
task = coordinator.get_workspace("wsp_tour").tasks[task_id]
print("  in the workspace that is a task:", task.state)
print("  it says:", task.pending_artefact)

step("Jules changes one thing, and says why")
jules.call("decide.override", task_id=task_id,
           diff=[{"op": "replace", "path": "/crew_call", "value": "13:30"}],
           rationale="They finished at half past two. They get their eleven hours.", tags=["rest"])

step("The graph carries on with what she decided")
finished = crew.invoke(Command(resume=True), thread)
print("  it says:", finished["call"])

print("\nThe log")
for entry in jules.call("audit.read")["entries"]:
    call = call_in(entry)
    print(f"  {entry['seq']:3}  {call['params'].get('from', 'the bridge'):13} {call['method']}")

# Try this
#
# - Let Jules call decide.approve instead, and look at what the graph gets back.
# - There are bridges for other frameworks as well. The list is in the README of
#   CHAP: https://github.com/BrightbeamAI/chap
