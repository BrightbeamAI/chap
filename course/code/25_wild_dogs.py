"""
Film 25. Forty kilometres the wrong way: learn from the record

An AI agent names the animals on two hundred cameras. It keeps saying wild dog
when it's a hyena, and people correct it and say what gave it away. Njeri asks the
log how often that happened, and why. The labels say how often. For the why, you
have to read the reasons.

chap-analytics does this kind of counting for you. It reads the log and leaves a
report beside this file, wild_dogs.html.

    pip install "chap-analytics[coordinator]"       requirements.txt has it already
    python 25_wild_dogs.py
"""
from collections import Counter
from pathlib import Path

from chap_analytics import export, frames, from_coordinator, report

from workspace import Workspace, step

reserve = Workspace("wsp_reserve", mode="trial", profiles=["core/1.0", "review/1.0", "modes/1.0"])
njeri = reserve.join("human:njeri", role="admin")
alice = reserve.join("human:alice", role="volunteer")
spotter = reserve.join("agent:spotter", role="classifier")


def picture(camera, infrared, says):
    """A camera has taken a picture, and Spotter says what is in it. A person looks at it next."""
    task = njeri.call("task.create", assignee="agent:spotter", kind="name_the_animal",
                      input={"camera": camera, "infrared": infrared})["task_id"]
    spotter.call("task.complete", task_id=task, output={"animal": says})
    return task


# Three months of wild dogs that turned out to be something else. In the film Alice
# and hundreds of others corrected them. Here they are made up.
CORRECTIONS = [
    # label        times  what gave it away
    ("night",      30, "Look at the ears. A wild dog's are as round as saucers."),
    ("dust",        5, "That's a jackal in a cloud of dust."),
    ("far-away",    4, "It's a quarter of a mile off, and it's an impala."),
    ("tall-grass",  3, "You can only see its back. It's a hyena's."),
]

step("Three months of corrections")
for label, times, reason in CORRECTIONS:
    for n in range(times):
        task = picture(camera=1 + n * 7, infrared=label == "night", says="wild dog")
        alice.call("decide.override", task_id=task,
                   diff=[{"op": "replace", "path": "/animal", "value": "something else"}],
                   rationale=reason, tags=[label],
                   intent_preserved=False)      # the answer itself was wrong
print("  on the log:", len(reserve.entries()), "entries")

step("Njeri asks the log what the corrections were for")
corrections = reserve.entries(method="decide.override", outcome="accepted")
labels = Counter(tag for entry in corrections for tag in entry["envelope"]["params"]["tags"])
print("  corrections:", len(corrections))
for label, times in labels.most_common():
    print(f"  {label:11} {times}")

step("chap-analytics counts the same, and brings the reasons along")
tables = frames(from_coordinator(reserve.coordinator, "wsp_reserve"))
for row in export.prompt_revision_candidates(tables, top=2).to_dict("records"):
    print(f"  {row['tag']}, {row['n']} times. {row['examples'][0]}")
report.write(tables, Path(__file__).with_name("wild_dogs.html"))
print("  the whole report is in wild_dogs.html")

step("The rule they made that day")


def straight_to_njeri(says, infrared):
    """A wild dog that Spotter sees at night goes past a person first."""
    return not (says == "wild dog" and infrared)


for when, infrared in [("by day", False), ("at night", True)]:
    goes = "straight to Njeri" if straight_to_njeri("wild dog", infrared) else "to a person first"
    print(f"  wild dog, {when:9} {goes}")

# Try this
#
# - Open wild_dogs.html in a browser.
# - Count something of your own: how many corrections did each person make? The
#   name is in entry["envelope"]["params"]["from"].
