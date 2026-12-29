"""
Film 7. Four thousand tomato plants: reading the log

The plants have frozen. Bram is sure that Lotte turned the heating down, and
Lotte is sure that she didn't. Before it turns into an argument, they read the
log. You can ask it for the entries you want: about one task, from one person,
of one kind, or only the ones that were refused.

New here: audit.read with a filter

    python 07_greenhouse.py
"""
import json

from workspace import Workspace, call_in, in_short, refused, step

greenhouse = Workspace("wsp_greenhouse", profiles=["core/1.0", "review/1.0"])
bram = greenhouse.join("human:bram", role="grower")
lotte = greenhouse.join("human:lotte", role="night_manager")
climate = greenhouse.join("agent:climate", role="planner")
boilers = greenhouse.join("service:boilers", role="boilers")

step("22:00  Lotte asks for a heating plan, Climate writes one, and she says yes")
plan = lotte.call("task.create", assignee="agent:climate", kind="heating_plan",
                  input={"for": "tonight"}, review_required=True)["task_id"]
climate.call("task.complete", task_id=plan,
             output={"boilers": 1, "forecast": "-2", "forecast_from": "15:00"})
refused(climate, "decide.approve", task_id=plan)
lotte.call("decide.approve", task_id=plan, comment="Mild night. Fine by me.")

step("The boilers do what they are told")
job = lotte.call("task.create", assignee="service:boilers", kind="set_boilers",
                 input={"boilers": 1, "plan": plan})["task_id"]
boilers.call("task.complete", task_id=job, output={"boilers": 1})

step("06:00  Bram asks who wanted a heating plan")
for entry in greenhouse.entries(method="task.create"):
    call = call_in(entry)
    print(f"  {call['params']['from']:14} {in_short(call['params'])}")

step("And what became of it")
for entry in greenhouse.entries(task_id=plan):
    call = call_in(entry)
    words = "refused" if "outcome" in entry else in_short(call["params"])
    print(f"  {call['params']['from']:14} {call['method']:15} {words}")

step("So it was her. Then she points at the time of the forecast")
written = greenhouse.entries(task_id=plan, method="task.complete")[0]
print("  the plan was made at 22:00 from a forecast of",
      call_in(written)["params"]["output"]["forecast_from"])
print("  by then there was a newer one, and it said eleven below")

step("One entry, as the log keeps it")
last = greenhouse.entries(task_id=plan, outcome="accepted")[-1]
print(json.dumps({field: last[field] for field in ("seq", "arrived", "envelope")}, indent=2))

step("Other ways to ask")
print("  from Lotte:  ", len(greenhouse.entries(**{"from": "human:lotte"})), "entries")
print("  tasks made:  ", len(greenhouse.entries(method="task.create")), "entries")
print("  turned down: ", len(greenhouse.entries(outcome="refused")), "entry")

# Try this
#
# - Bram made a rule: a heating plan uses a forecast from the last hour. Write a
#   function that checks forecast_from, and let Lotte call decide.reject when the
#   forecast is older than that.
