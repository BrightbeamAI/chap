"""
Film 2. Nine ships at first light: the parts of CHAP

Ana runs the harbour. She asks an AI agent where the Aurora can go, the agent
makes a plan, and nobody moves until Ana has said yes.

The parts, in the order in which they turn up:
  - a workspace, where all of it happens
  - participants: people, agents and services, who join in the same way
  - a task, which is a piece of work somebody has to do
  - calls, which are the messages they send
  - a coordinator, which checks every call and answers it
  - a log, which keeps who asked for what, and when

New here: task.create, task.complete, review.request, decide.approve

    python 02_harbour.py            add --wire to see the messages themselves
"""
from workspace import Workspace, refused, step

step("Four participants join one workspace")
harbour = Workspace("wsp_harbour", profiles=["core/1.0", "review/1.0"])
ana = harbour.join("human:ana", role="harbour_master")
joss = harbour.join("human:joss", role="pilot")
berth = harbour.join("agent:berth", role="planner")
tides = harbour.join("service:tides", role="gauge")

step("Ana makes a call. It gives Berth a task")
find = ana.call("task.create", assignee="agent:berth", kind="find_berth",
                input={"ship": "Aurora", "because": "She is short of fuel."})
print("  the coordinator answers:", find["state"])

step("Berth asks Tides how deep the water will be")
depth = berth.call("task.create", assignee="service:tides", kind="depth",
                   input={"berth": 4, "at": "08:20"})
tides.call("task.complete", task_id=depth["task_id"], output={"depth_cm": 1140})

step("Berth has a plan, and asks Ana to look at it")
plan = {"ship": "Aurora", "berth": 4, "at": "08:20"}
berth.call("task.complete", task_id=find["task_id"], output=plan)
# Here Berth asks for the review itself. In film 3 the task says from the start that it
# needs one.
berth.call("review.request", task_id=find["task_id"], to=["human:ana"], artefact=plan)
print("  the task is now:", harbour.task(find["task_id"]).state)

step("Joss is in a hurry and says yes himself. It was Ana who was asked")
refused(joss, "decide.approve", task_id=find["task_id"])

step("Ana says yes")
ana.call("decide.approve", task_id=find["task_id"], comment="Bring her in.")
print("  the task is now:", harbour.task(find["task_id"]).state)

harbour.print_log()

# Try this
#
# - Ask both of them: to=["human:ana", "human:joss"]. Now Joss may say yes. The
#   program stops at step 5, because it had expected him to be turned down.
