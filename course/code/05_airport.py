"""
Film 5. The last two seats: what a call looks like

Ines wants a new route for Lukas. This is what her computer sends, what comes
back, and what happens when the network drops and it sends the same thing again.

A call is JSON-RPC 2.0. If you have worked with MCP you know the format.

New here: task.create with a key, control.pause

    python 05_airport.py
"""
import json

from workspace import Workspace, step

airport = Workspace("wsp_airport", profiles=["core/1.0", "review/1.0", "control/1.0"])
ines = airport.join("human:ines", role="duty_manager")
rebook = airport.join("agent:rebook", role="planner")
seats = airport.join("service:seats", role="booking")

lukas = {"passenger": "Lukas", "to": "Oslo by 18:00", "with": "a violin, in the cabin"}


def tasks():
    return len(airport.coordinator.get_workspace("wsp_airport").tasks)


step("What Ines sends")
message = ines.envelope("task.create", {
    "assignee": "agent:rebook",
    "kind": "new_route",
    "input": lukas,
    "idempotency_key": "rebook-lukas-10-dec",
})
print(json.dumps(message, indent=2))

step("What comes back")
first = airport.coordinator.dispatch(message)
print(json.dumps(first, indent=2))

step("08:14  The network drops before the answer arrives, so it is sent again")
again = ines.call("task.create", assignee="agent:rebook", kind="new_route", input=lukas,
                  idempotency_key="rebook-lukas-10-dec")
print("  the same task as before:", again["task_id"] == first["result"]["task_id"])
print("  tasks in the workspace: ", tasks())

step("The same accident without a key")
for _ in range(2):
    ines.call("task.create", assignee="agent:rebook", kind="new_route", input={"passenger": "Noor"})
print("  tasks in the workspace: ", tasks())

step("When something is wrong, the answer is an error with a reason, and nothing has changed")
ines.call("control.pause", scope="participant", participant_uri="agent:rebook",
          reason="Checking a route.")
answer = ines.send("task.create", assignee="agent:rebook", kind="new_route", input=lukas)
print(json.dumps(answer["error"], indent=2))
print("  tasks in the workspace: ", tasks())

# Try this
#
# - Change the date in the second key. To the coordinator that is another job, so
#   Lukas gets a second task.
# - send() gives you the whole answer, error and all. call() gives you the result,
#   or raises a ChapError. Use call() in step 5 and see what Python says.
