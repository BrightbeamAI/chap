"""
Film 6. Shot forty-two: the life of a task

Noor has nine hundred shots to clean up. A task always has a state, so she can
see from her father's bedside where each of them is. Four of them:

  shot 42   created, in_progress, completed      most of them go like this
  shot 51   created, declined                    the agent can't do it, and says why
  shot 58   created, cancelled                   nobody needs it any more
  shot 60   created, superseded                  another task has taken its place

New here: task.update, control.cancel, control.supersede

    python 06_film_studio.py
"""
from workspace import Workspace, refused, step

studio = Workspace("wsp_effects", profiles=["core/1.0", "control/1.0"])
noor = studio.join("human:noor", role="supervisor")
theo = studio.join("human:theo", role="artist")
paint = studio.join("agent:paint", role="painter")


def take_out_wires(shot, frames, who):
    """Noor makes a task. It holds everything that somebody will need to do it."""
    task = noor.call("task.create", assignee=who, kind="wires",
                     input={"shot": shot, "frames": frames, "ask": "Take out the two wires."})
    print(f"  shot {shot}: {task['state']}, for {who}")
    return task["task_id"]


def now(shot, task):
    print(f"  shot {shot}: {studio.task(task).state}")


step("Shot 42 goes the way most of them do")
shot42 = take_out_wires(42, "1 to 96", "agent:paint")
paint.call("task.update", task_id=shot42, state="in_progress", progress_note="Frame 1 of 96")
now(42, shot42)
paint.call("task.complete", task_id=shot42, output={"file": "shot_042_clean.mov"})
now(42, shot42)

step("Shot 51 is in the rain. Paint turns it down and says why, so Theo gets it")
rain = take_out_wires(51, "1 to 140", "agent:paint")
paint.call("task.update", task_id=rain, state="declined",
           progress_note="I can't tell the wires from the rain.")
now(51, rain)
take_out_wires(51, "1 to 140", "human:theo")

step("The director cuts the rooftop chase, so nobody has to clean shot 58")
chase = take_out_wires(58, "1 to 210", "agent:paint")
noor.call("control.cancel", task_id=chase, reason="The scene has been cut.")
now(58, chase)

step("A longer take of shot 60 turns up. A new task takes the place of the old one")
old = take_out_wires(60, "1 to 80", "agent:paint")
new = noor.call("control.supersede", task_id=old, reason="There is a longer take.",
                successor_task={"kind": "wires", "assignee": "agent:paint",
                                "input": {"shot": 60, "frames": "1 to 131"}})["new_task_id"]
now(60, old)
print("  and it knows which task replaced it:", studio.task(old).superseded_by == new)

step("Saturday night. Paint picks up shot 42 again by mistake")
refused(paint, "task.update", task_id=shot42, state="in_progress")
now(42, shot42)

# Try this
#
# - Let Theo finish shot 51: keep what take_out_wires gives back in step 2, and
#   have theo call task.complete on it.
# - Try to cancel shot 42 as well. A task that is finished stays finished.
