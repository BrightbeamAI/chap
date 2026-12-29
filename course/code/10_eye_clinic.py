"""
Film 10. A ring on the retina: when you should not decide

An AI agent reads photographs of the inside of the eye. One of them has a ring
in it that it has never seen, so it passes the picture on. Another one is fine,
but Nadia knows the patient, so she steps aside.

  escalate.raise     I can't judge this. Here is somebody who can
  abstain.declare    I could judge this, and I'd rather not be the one

    python 10_eye_clinic.py
"""
from workspace import Workspace, refused, step

clinic = Workspace("wsp_eye_clinic", profiles=["core/1.0", "review/1.0"])
nadia = clinic.join("human:nadia", role="optometrist")
erik = clinic.join("human:erik", role="consultant")
retina = clinic.join("agent:retina", role="reader")
camera = clinic.join("service:camera", role="camera")


def new_picture(patient):
    """The camera has taken a picture, and Retina is to say what is in it."""
    return camera.call("task.create", assignee="agent:retina", kind="read_picture",
                       input={"patient": patient})["task_id"]


step("11:00  Kwame's picture. Retina can't read it, says so, and passes it to Erik")
kwame = new_picture("Kwame")
passed_on = retina.call(
    "escalate.raise", original_task_id=kwame,
    reason="I can't read this one. Somebody should look at it.",
    new_task={"kind": "read_picture", "assignee": "human:erik",
              "input": {"patient": "Kwame", "seen": "a faint ring, and a shadow to one side"}})
print("  Retina's task:", clinic.task(kwame).state)
print("  a new one for:", clinic.task(passed_on["new_task_id"]).assignee)

step("14:00  Erik looks at Kwame's eye")
erik.call("task.complete", task_id=passed_on["new_task_id"],
          output={"ring": "harmless", "beside_it": "a small tear", "done": "sealed with a laser"})
print("  his task:", clinic.task(passed_on["new_task_id"]).state)

step("16:50  This one looks healthy. Then Nadia sees the name")
karim = new_picture("Karim")
reading = {"reading": "healthy"}
retina.call("task.complete", task_id=karim, output=reading)
retina.call("review.request", task_id=karim, to=["human:nadia"], artefact=reading)
nadia.call("abstain.declare", task_id=karim, reason="He is my brother.",
           category="conflict_of_interest")
print("  the task:", clinic.task(karim).state)

step("Nobody has decided yet, so it goes to Erik")
retina.call("review.request", task_id=karim, to=["human:erik"], artefact=reading)
erik.call("decide.approve", task_id=karim, comment="It's fine.")
print("  the task:", clinic.task(karim).state)

step("How often does it happen, and why? The reasons are on the log")
for method in ("escalate.raise", "abstain.declare"):
    for entry in clinic.entries(method=method):
        said = entry["envelope"]["params"]
        print(f"  {said['from']:13} {method:16} {said['reason']}")

# Try this
#
# - Let Nadia change her mind and call decide.approve after she has stepped aside.
#   Put refused(nadia, "decide.approve", task_id=karim) after step 3.
# - Pass Kwame's picture to somebody who hasn't joined, "human:locum". Work can only
#   go to somebody who is there to take it.
