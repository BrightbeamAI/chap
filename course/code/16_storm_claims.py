"""
Film 16. A tree through the roof: how much checking is enough

The storm has brought in twelve hundred claims, and there are two people to go
through them. So they ask two questions about each one. How much does it matter
if this is wrong? And how sure is the agent?

  review.depth     skip the review, check a sample, or read it properly
  escalate.auto    should this go to somebody else, by the rules you set
  task.route       who gets it

    python 16_storm_claims.py
"""
from workspace import Workspace, step

claims = Workspace("wsp_claims", profiles=["core/1.0", "review/1.0", "routing/1.0"])
diego = claims.join("human:diego", role="claims_lead")
aisha = claims.join("human:aisha", role="assessor")
assess = claims.join("agent:assess", role="reader")

# damage, euros, how much it matters, how sure the agent is. A number with a point
# in it goes in as text, because a call holds no floating-point numbers.
PILE = [
    ("a fence", 120, "low", "0.96"),
    ("some roof tiles", 1400, "medium", "0.81"),
    ("a tree through the roof", 64000, "high", "0.55"),
]

step("How much of this has to be checked?")
tasks = {}
for damage, euros, matters, sure in PILE:
    task = diego.call("task.create", assignee="agent:assess", kind="claim",
                      input={"damage": damage, "euros": euros},
                      routing_hints={"criticality": matters, "confidence": sure})["task_id"]
    advice = diego.call("review.depth", task_id=task)
    share = advice.get("sampling_probability")
    how_many = f", 1 in {round(1 / share)}" if share else ""
    print(f"  {damage:24} {euros:6} euros   {advice['depth']}{how_many}")
    tasks[damage] = task

step("Why? The answer comes with its reason, and the workspace keeps both")
print(" ", advice["rationale"]["summary"])

step("Does it have to leave the agent's hands?")
for damage, task in tasks.items():
    answer = assess.call("escalate.auto", task_id=task, default_escalation_target="human:diego")
    print(f"  {damage:24} {'yes, to ' + answer['to'] if answer['escalate'] else 'no'}")

step("Roofs go to Aisha. She was a roofer before she did this")
roof = tasks["a tree through the roof"]
# CHAP takes the first one on the list who is there and isn't paused.
chosen = diego.call("task.route", task_id=roof, candidates=["human:aisha", "human:diego"])
print("  it is with", chosen["selected"])

step("She goes and stands in that house")
aisha.call("task.complete", task_id=roof, output={"beams_gone": 2, "pay": 64000})
print("  the claim is", claims.task(roof).state)

claims.print_log(first=4)

# Try this
#
# - Change what matters and how sure the agent is, and watch where the lines are.
#   They are only the ones CHAP starts with. Where they go is up to you: pass your
#   own review_depth_policy to the Coordinator.
# - Every day, pull out a few of the claims that were skipped and read them anyway.
