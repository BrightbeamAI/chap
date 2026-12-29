"""
Film 3. Forty words by Friday: your first workspace

A bowl needs a label. An agent writes it, and the curator decides what goes on
the wall. This program does everything by hand, so that you see each part once.
The others borrow a few lines from workspace.py.

New here: workspace.create, participant.join, audit.read

    pip install -r requirements.txt
    python 03_museum.py
"""
from chap_coordinator import Coordinator
from chap_coordinator.client import ChapError, Participant


def your_model(asked):
    """In a real system your model writes this, from what was asked. CHAP doesn't mind which one."""
    return ("Bowl with blue leaves. Painted under glaze, about 1200. Somebody ate from this "
            "every day. It has been broken twice, and each time somebody thought it was worth "
            "mending. The second repair is the lighter line under the rim.")


# 1. A coordinator. For now it runs inside this program, so there is nothing to set up.
museum = Coordinator()

# 2. Two participants. The first word of a name says what somebody is.
selin = Participant(museum, "wsp_labels", "human:selin")
scribe = Participant(museum, "wsp_labels", "agent:scribe")

# 3. Selin opens the workspace, with reviews switched on. Then both of them join.
selin.call("workspace.create", profiles=["core/1.0", "review/1.0"])
selin.call("participant.join", type="human")
scribe.call("participant.join", type="agent")

# 4. Selin gives Scribe a task, and says that a person has to look at the result.
task = selin.call("task.create", assignee="agent:scribe", kind="label",
                  input={"object": "bowl", "words": 40,
                         "notes": "About 1200. Broken twice, mended twice."},
                  review_required=True)

# 5. Scribe looks up what it was asked for, and hands in a label. The task isn't finished.
#    It waits for a person.
asked = museum.get_workspace("wsp_labels").tasks[task["task_id"]].input
label = your_model(asked)
answer = scribe.call("task.complete", task_id=task["task_id"], output={"label": label})
print("Scribe is done. The task says:", answer["state"])

# 6. Scribe gets impatient. Whoever did the work can't be the one to sign it off.
try:
    scribe.call("decide.approve", task_id=task["task_id"])
except ChapError as why:
    print("Refused.", why)

# 7. Selin reads the label and says yes.
answer = selin.call("decide.approve", task_id=task["task_id"], comment="Yes. Print it.")
print("Selin has read it. The task says:", answer["state"])

# 8. Nobody asked for a log. The coordinator has kept one since the first call.
print("\nThe log")
for entry in selin.call("audit.read")["entries"]:
    was_refused = "outcome" in entry
    call = entry["request"] if was_refused else entry["envelope"]
    print(entry["seq"], call["params"]["from"], call["method"], "refused" if was_refused else "")

# Try this
#
# - Take out review_required=True. Scribe's label goes straight through, and when
#   Selin wants to approve it, there is nothing left to approve.
# - In step 7, send it back instead of saying yes:
#       answer = selin.call("decide.reject", task_id=task["task_id"],
#                           comment="Too long to read standing up.", request_revision=True)
#   The task goes back to in_progress, and Scribe can hand in another one.
