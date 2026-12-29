"""
Film 12. Halfway down a hill on Mars: hand work over

Yuki has been thinking about the rover for seven hours, and her shift ends in
ten minutes. Carlos has just walked in. A handoff names the work, says what has
been tried and what she would do next, and nothing changes hands until he has
said yes.

New here: handoff.propose, handoff.accept, handoff.decline

    python 12_mission_control.py
"""
from workspace import Workspace, step

control = Workspace("wsp_rover", profiles=["core/1.0", "handoff/1.0"])
yuki = control.join("human:yuki", role="day_lead")
carlos = control.join("human:carlos", role="night_lead")
planner = control.join("agent:planner", role="planner")


def job(who, kind, ask):
    return yuki.call("task.create", assignee=who, kind=kind, input={"ask": ask})["task_id"]


def whose(task):
    return control.task(task).assignee


drive = job("human:yuki", "drive", "Bring the rover down the slope.")
photo = job("human:yuki", "photograph", "The left front wheel.")
rock = job("human:yuki", "drill", "The pale rock, for the geologists.")

step("17:50  Yuki offers Carlos the drive and the photograph")
offer = yuki.call(
    "handoff.propose", to="human:carlos",
    summary="Halfway down. The left front wheel slips. "
            "We tried turning left, and it dug itself in.",
    tasks=[{"task_id": drive, "next_action": "Two metres, straight down. Then stop and look."},
           {"task_id": photo, "next_action": "Before you drive."}])
print("  while he reads it, the drive is with", whose(drive))

step("Carlos asks one thing about the wheel, and says yes")
carlos.call("handoff.accept", handoff_id=offer["handoff_id"])
print("  the drive is with     ", whose(drive))
print("  the photograph is with", whose(photo))

step("There is a third thing, and he turns it down while she's still there")
offer = yuki.call("handoff.propose", to="human:carlos", tasks=[{"task_id": rock}],
                  summary="Drill the pale rock tonight.")
carlos.call("handoff.decline", handoff_id=offer["handoff_id"],
            reason="Nobody on nights is trained on the drill.")
print("  the rock is still with", whose(rock))

step("In the night the wheels slip more than Planner has been told to put up with")
move = job("agent:planner", "plan_move", "Work out the next move.")
offer = planner.call("handoff.propose", to="human:carlos", tasks=[{"task_id": move}],
                     summary="The wheels slip more than I am allowed.")
print("  until somebody takes it, the move is with", whose(move))
carlos.call("handoff.accept", handoff_id=offer["handoff_id"])
print("  and now it is with", whose(move))

control.print_log(first=4)

# Try this
#
# - Let Yuki offer the drive again after step 2. She can only hand over work that
#   is hers.
# - Write the summary for something you are in the middle of today. Begin with
#   what you tried that didn't work.
