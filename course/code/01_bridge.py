"""
Film 1. Who closed the bridge?

The night of the storm, with everybody in one workspace. The sensors report a
cable, an AI agent suggests closing a lane, the engineer changes that to the
whole bridge, and the duty officer agrees. Six weeks later a letter asks who
closed the bridge, and why. This time the answer takes one question to the log.

Read it as a story. The next programs take it apart, one kind of call at a time.

    python 01_bridge.py
"""
from workspace import Workspace, step

# Everybody who had a hand in that night, in one place.
bridge = Workspace("wsp_bridge", profiles=["core/1.0", "review/1.0"])
omar = bridge.join("human:omar", role="duty_officer")
ruth = bridge.join("human:ruth", role="engineer")
watch = bridge.join("agent:watch", role="lookout")
sensors = bridge.join("service:sensors", role="cables_and_wind")

step("02:01  The sensors report a cable, and ask Watch what to do")
advice = sensors.call("task.create", assignee="agent:watch", kind="advice",
                      input={"cable": 7, "seen": "It moves more than it should."},
                      review_required=True)["task_id"]

step("02:03  Watch suggests closing a lane")
watch.call("task.complete", task_id=advice, output={"close": "one lane"})
print("  its advice is now:", bridge.task(advice).state)

step("02:08  Ruth changes that to the whole bridge, and says why")
ruth.call("decide.override", task_id=advice,
          diff=[{"op": "replace", "path": "/close", "value": "the whole bridge"}],
          rationale="The wind is still rising.")
print("  what counts now:", bridge.task(advice).output)

step("02:10  Omar agrees, and the barriers come down")
order = ruth.call("task.create", assignee="human:ruth", kind="close_bridge",
                  input={"after": advice}, review_required=True)["task_id"]
ruth.call("task.complete", task_id=order, output={"barriers": "down"})
omar.call("decide.approve", task_id=order, comment="Agreed. Bring them down.")

step("Six weeks later. Who closed the bridge, and why?")
for entry in bridge.entries(task_id=advice, method="decide.override"):
    decision = entry["envelope"]["params"]
    print("  who:", decision["from"])
    print("  why:", decision["rationale"])

bridge.print_log()

# Try this
#
# - Ask the log what Watch had suggested before Ruth changed it. That was a
#   task.complete, and the words are in entry["envelope"]["params"]["output"].
# - Let Watch approve Ruth's order instead of Omar. Work that needs a review waits
#   for a person, and Watch isn't one.
