"""
Film 9. Ten minutes to print: correct the work and say why

The agent's headline says that the bridge is in danger of collapse. Nobody has
said so. Grace has eight minutes, so she writes a better one herself. CHAP calls
that an override. It wants a reason, and it takes a label, and at the end of the
month the labels show what the agent keeps getting wrong.

New here: decide.override

    python 09_newsroom.py
"""
from collections import Counter

from workspace import Workspace, step

paper = Workspace("wsp_newsroom", profiles=["core/1.0", "review/1.0"])
grace = paper.join("human:grace", role="night_editor")
kwame = paper.join("human:kwame", role="reporter")
sub = paper.join("agent:headlines", role="sub_editor")


def headline_for(story, suggested):
    """Grace asks for a headline, and the agent suggests one. It waits for her."""
    task = grace.call("task.create", assignee="agent:headlines", kind="headline",
                      input={"story": story}, review_required=True)["task_id"]
    sub.call("task.complete", task_id=task, output={"headline": suggested})
    return task


step("02:40  Kwame's story is in, and the agent suggests a headline")
task = headline_for(story="An engineer closed the bridge at ten past two.",
                    suggested="Bridge in danger of collapse")
print("  it says:", paper.task(task).pending_artefact["headline"])

step("02:42  Grace changes it, and says why")
new = "Bridge closed while engineers check a cable"
grace.call("decide.override", task_id=task,
           diff=[{"op": "replace", "path": "/headline", "value": new}],
           rationale="Nobody has said it could collapse.",
           tags=["not-confirmed"])
print("  it says:", paper.task(task).output["headline"])
print("  the task is:", paper.task(task).state)

step("Three things stay on the log: what it was, what it is, and why")
handed_in = paper.entries(method="task.complete")[0]["envelope"]["params"]
correction = paper.entries(method="decide.override")[0]["envelope"]["params"]
print("  the agent wrote:", handed_in["output"])
print("  Grace changed:  ", correction["diff"])
print("  because:        ", correction["rationale"])

# The rest of the month, made up here so that there is something to count.
rest_of_the_month = {"not-confirmed": 25, "too-long": 6, "wrong-name": 5, "dull": 4}
for label, times in rest_of_the_month.items():
    for n in range(times):
        task = headline_for(f"Story {n}", "What the agent wrote")
        grace.call("decide.override", task_id=task,
                   diff=[{"op": "replace", "path": "/headline", "value": "What Grace wrote"}],
                   rationale="Her reason, in one short sentence.", tags=[label])

step("At the end of the month Kwame counts the labels")
labels = Counter()
for entry in paper.entries(method="decide.override", outcome="accepted"):
    labels.update(entry["envelope"]["params"]["tags"])
print("  corrections:", labels.total())
for label, times in labels.most_common():
    print(f"  {label:14} {times}")

# Try this
#
# - Leave out the rationale. The coordinator turns the correction down.
# - diff is a JSON Patch, a short list of edits (RFC 6902). Add a second one that
#   puts in a line that wasn't there:
#       {"op": "add", "path": "/line_below", "value": "They look at it again when it's light."}
