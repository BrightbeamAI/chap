"""
Film 8. Elsa's lamp: ask for a review

Elsa's lamp came in five pieces. The shop's AI agent has an answer in four
seconds, and it promises her money. That isn't how they do things here, so Maya
reads every answer before it goes out.

A person who reviews can do three things. This program approves and sends back.
The third one, correcting it yourself, is in 09_newsroom.py.

New here: decide.reject, review.acknowledge, and a rule for two

    python 08_lamp_shop.py
"""
from workspace import Workspace, refused, step

shop = Workspace("wsp_lamp_shop", profiles=["core/1.0", "review/1.0"])
maya = shop.join("human:maya", role="owner")
priya = shop.join("human:priya", role="accounts")
drafter = shop.join("agent:drafter", role="drafter")

step("Maya gives Drafter a message to answer, and says that a person has to look")
answer = maya.call("task.create", assignee="agent:drafter", kind="answer",
                   input={"from": "Elsa", "says": "My lamp came in five pieces."},
                   review_required=True)["task_id"]

step("Drafter writes its answer. The task stops, and waits for a person")
drafter.call("task.complete", task_id=answer,
             output={"text": "We're so sorry. We'll refund you today."})
print("  the task is now:", shop.task(answer).state)

step("Drafter tries to save Maya the trouble")
refused(drafter, "decide.approve", task_id=answer)

step("Maya says that she has it, and sends it back with a note")
maya.call("review.acknowledge", task_id=answer)
maya.call("decide.reject", task_id=answer, request_revision=True,
          comment="We replace broken lamps before we refund.")
print("  the task is now:", shop.task(answer).state)

step("Drafter has another go, and Maya says yes")
drafter.call("task.complete", task_id=answer,
             output={"text": "We're so sorry. A new lamp is on its way. Would Friday suit you?"})
maya.call("decide.approve", task_id=answer)
print("  the task is now:", shop.task(answer).state)
print("  what goes to Elsa:", shop.task(answer).output["text"])

step("A hotel wants 900 euros back for a chandelier. That takes two people")
refund = maya.call("task.create", assignee="agent:drafter", kind="refund",
                   input={"from": "Grand Hotel", "euros": 900})["task_id"]
drafter.call("task.complete", task_id=refund, output={"refund": 900})
# Without review_required this task now counts as completed. It goes back to waiting
# when somebody asks for a review. Maya does that herself, and names the two.
maya.call("review.request", task_id=refund, to=["human:maya", "human:priya"],
          rule="all_approve", artefact={"refund": 900})
maya.call("decide.approve", task_id=refund)
print("  after Maya: ", shop.task(refund).state)
priya.call("decide.approve", task_id=refund)
print("  after Priya:", shop.task(refund).state)

shop.print_log(first=4)

# Try this
#
# - Write rule="any_one_approves" for the refund. One yes is enough now, and
#   Priya comes too late.
# - Maya is held to the same rule. Let her answer a message herself, with
#   assignee="human:maya" and review_required=True, and try to approve it.
