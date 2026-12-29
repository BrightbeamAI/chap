"""
Film 4. User 4471: who is in the room

Somebody raised a dose in the night, and the chart says it was user 4471. That
turned out to be everyone on the ward. Here everybody has a name of their own,
and the first word of it says what they are: human, agent or service.

New here: workspace.invite, participant.leave

    python 04_ward.py
"""
from workspace import Workspace, call_in, refused, step

step("Amara opens the ward. Nobody gets in without an invitation")
ward = Workspace("wsp_ward", profiles=["core/1.0", "review/1.0"], join_policy="invite")
amara = ward.join("human:amara", role="admin")      # an admin can let others in


def let_in(uri, role):
    """Amara says who may come in and what they do here. Then they join."""
    amara.call("workspace.invite", uri=uri, type=uri.split(":")[0], role=role)
    return ward.join(uri, role=role)


jonas = let_in("human:jonas", "nurse")
locum = let_in("human:locum", "covering_doctor")
dose = let_in("agent:dose#v2", "adviser")           # the version is part of the name
cabinet = let_in("service:cabinet", "medicine_cabinet")

step("Somebody comes in from the corridor")
refused(ward.outsider("human:visitor"), "participant.join", type="human", role="visitor")

step("03:04  Jonas raises the dose, under his own name, and says what he saw")
change = jonas.call("task.create", assignee="human:jonas", kind="dose_change",
                    input={"bed": 7, "patient": "Yusuf"}, review_required=True)["task_id"]
jonas.call("task.complete", task_id=change,
           output={"dose": "raised", "note": "Pain 8 out of 10. Awake since one."})

step("The agent can advise as much as it likes. Only a person can decide")
refused(dose, "decide.approve", task_id=change)

step("08:00  Amara wants to know who changed the dose, and why")
for entry in ward.entries(task_id=change, method="task.complete"):
    call = call_in(entry)["params"]
    print("  who:", call["from"])
    print("  why:", call["output"]["note"])
amara.call("decide.approve", task_id=change, comment="Thank you, Jonas. That was right.")

step("The covering doctor leaves at the end of the month")
locum.call("participant.leave")
refused(locum, "task.create", assignee="human:jonas", kind="dose_change", input={"bed": 7})

ward.print_log()

# Try this
#
# - Take out join_policy="invite". The door is open now, so the visitor walks in
#   and the program stops at step 2.
# - Nothing here stops somebody from typing Jonas's name. Look at 17_sealed_order.py
#   for what does.
