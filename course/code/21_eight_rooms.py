"""
Film 21. Eight rooms: the kinds of workspace

What will people mostly be doing in there? Watching something, making something,
sharing it out? The answer tells you which profiles to switch on. And a room can
change for an hour: when the wind had dropped, Omar switched on votes, used them
once, and switched them off again.

    python 21_eight_rooms.py
"""
from workspace import Workspace, refused, step

ROOMS = [
    # kind             what people mostly do in there  profiles beside the core
    ("control room",   "keep something running",      "review control routing modes whisper"),
    ("studio",         "make something",              "review handoff"),
    ("council",        "decide something together",   "review deliberation"),
    ("exchange",       "share out a lot of work",     "routing handoff"),
    ("rehearsal hall", "try something out",           "modes control"),
    ("arena",          "compare one with another",    "review modes"),
    ("commons",        "keep something for everybody", "review audit-scitt"),  # and signed calls
    ("guild",          "learn the job",               "review whisper modes"),
]

step("Eight kinds of workspace, and what each of them has switched on")
for kind, what_for, extras in ROOMS:
    profiles = ["core/1.0"] + [f"{name}/1.0" for name in extras.split()]
    room = Workspace("wsp_" + kind.replace(" ", "_"), profiles=profiles)
    room.join("human:you", role="admin")
    print(f"  {kind:15} {what_for:29} {extras}")

step("The control room at the bridge. Something is running, and people are ready to step in")
usual = ["core/1.0", "review/1.0", "control/1.0", "whisper/1.0"]
bridge = Workspace("wsp_bridge", profiles=usual)
omar = bridge.join("human:omar", role="admin")
ruth = bridge.join("human:ruth", role="engineer")
nell = bridge.join("human:nell", role="traffic")
watch = bridge.join("agent:watch", role="lookout")
sensors = bridge.join("service:sensors", role="wind")
wind = sensors.call("task.create", assignee="agent:watch", kind="wind", input={"gusts_mph": 34})
watch.call("task.complete", task_id=wind["task_id"], output={"says": "The wind has dropped."})
print("  Watch says:", bridge.task(wind["task_id"]).output["says"])

step("Omar wants all three of them to agree before it opens. This room has no votes")
three = ["human:omar", "human:ruth", "human:nell"]
question = {"question": "Do we open the bridge?", "to": three, "rule": "all_approve"}
refused(omar, "deliberate.open", **question)

step("So he switches them on, and they vote")
omar.call("workspace.set_profiles", profiles=[*usual, "deliberation/1.0"])
vote = omar.call("deliberate.open", **question)["deliberation_id"]
ruth.call("deliberate.vote", deliberation_id=vote, vote="yea",
          comment="The cables are quiet. I've just been out to listen.")
nell.call("deliberate.vote", deliberation_id=vote, vote="yea",
          comment="The road is clear at both ends.")
omar.call("deliberate.vote", deliberation_id=vote, vote="yea")
print("  the outcome:", omar.call("deliberate.close", deliberation_id=vote)["outcome"])

step("And he switches them off again. What was said stays on the log")
omar.call("workspace.set_profiles", profiles=usual)
# The vote that was turned down isn't in it. That profile was off, so it left no line.
bridge.print_log(first=6)

# Try this
#
# - Which of the eight is closest to your own work? Copy its design and start
#   changing it: https://github.com/BrightbeamAI/chap/tree/main/workspaces
