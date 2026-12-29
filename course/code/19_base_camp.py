"""
Film 19. What to leave behind: pick the profiles you need

Tenzin packs for the mountain, and he packs CHAP in the same way. The core is
always there. Everything else is a profile, and he switches on the ones they are
going to need. A call from a profile that isn't there is turned down.

  review       nobody acts on the forecast until Tenzin has read it
  handoff      twice a day somebody new takes over the radio
  whisper      a quick question for somebody who is hanging on a rope

New here: workspace.set_profiles, control.resume

    python 19_base_camp.py
"""
from workspace import Workspace, refused, step

step("The evening before. Three profiles go into the bag")
packed = ["core/1.0", "review/1.0", "handoff/1.0", "whisper/1.0"]
camp = Workspace("wsp_expedition", profiles=packed)
tenzin = camp.join("human:tenzin", role="admin")
freya = camp.join("human:freya", role="doctor")
dawa = camp.join("human:dawa", role="climber")
forecast = camp.join("agent:forecast", role="forecaster")
print("  packed:", ", ".join(tenzin.call("workspace.describe")["profiles"]))

step("The forecast for tomorrow. It waits until Tenzin has read it")
day = tenzin.call("task.create", assignee="agent:forecast", kind="forecast",
                  input={"for": "tomorrow"}, review_required=True)["task_id"]
forecast.call("task.complete", task_id=day,
              output={"go": False, "because": "Wind over the ridge from noon."})
tenzin.call("decide.approve", task_id=day, comment="We stay where we are.")
print("  it says:", camp.task(day).output)

step("Nine days later Dawa doesn't like it, and asks for a vote")
refused(dawa, "deliberate.open", question="Do we go on?",
        to=["human:tenzin", "human:freya", "human:dawa"], rule="quorum:3")

step("Halfway up a climber falls ill. Freya wants to be able to stop everything")
refused(freya, "control.pause", scope="workspace", reason="A climber is ill.")

step("So Tenzin switches on control. It is one call, and it goes on the log")
tenzin.call("workspace.set_profiles", profiles=[*packed, "control/1.0"])
freya.call("control.pause", scope="workspace", reason="A climber is ill.")
print("  the workspace is", tenzin.call("workspace.describe")["state"])

step("While it is paused, nobody gets anything new to do")
refused(tenzin, "task.create", assignee="agent:forecast", kind="forecast", input={"for": "Friday"})
freya.call("control.resume", scope="workspace")
print("  the workspace is", tenzin.call("workspace.describe")["state"])

# Dawa's call isn't in it. A call from a profile that is switched off leaves no line,
# and only control is an exception.
camp.print_log(first=5)

# Try this
#
# - Let Freya switch on the votes. Only an admin can change what a workspace has.
# - Which ones would you pack? If you aren't sure, take review. You can add another
#   whenever you like.
