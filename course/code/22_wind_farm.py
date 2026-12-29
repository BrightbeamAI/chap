"""
Film 22. Turbine thirty-one: let an agent earn its licence

An AI agent looks at photographs of turbine blades. Signe treats it as she would
anyone who is new. First she checks everything, then one in five, and after six
hundred blades it may pass a clean one by itself. She writes that down, together
with what would end it. CHAP calls that a licence. It keeps the licence on the
log, and your own program has to read it and hold the agent to it.

    python 22_wind_farm.py
"""
from collections import namedtuple

from workspace import Workspace, step

site = Workspace("wsp_wind_farm", mode="trial", profiles=["core/1.0", "review/1.0", "modes/1.0"])
signe = site.join("human:signe", role="admin")
nils = site.join("human:nils", role="skipper")
wing = site.join("agent:wing", role="inspector")

BLADES = range(1, 601)
CRACKED = {112, 391, 404}           # what Signe found when she went out on a rope and looked
SEEN_BY = {                         # which cracks each version of the agent sees
    "4.2": {112, 391, 404},
    "5.0": {112, 404},              # 391 is the second blade of turbine thirty-one
}
Blade = namedtuple("Blade", "number clean task")


def look_at(number, version, mode):
    """The agent goes through the pictures of one blade, and says whether it is clean."""
    task = signe.call("task.create", assignee="agent:wing", kind="look_at_blade", mode=mode,
                      input={"blade": number, "version": version})["task_id"]
    clean = number not in SEEN_BY[version]
    wing.call("task.complete", task_id=task, output={"clean": clean})
    return Blade(number, clean, task)


def licence_for(version):
    """The licence for this version that is on the log, or None."""
    for entry in reversed(site.entries(method="task.complete", outcome="accepted")):
        handed_in = entry["envelope"]["params"]
        task = site.task(handed_in["task_id"])
        if task.kind == "licence" and handed_in["output"]["version"] == version:
            if task.state == "completed" and signe_is_behind(task, handed_in["from"]):
                return handed_in["output"]
    return None


def signe_is_behind(task, author):
    """She wrote it, or she approved it. Without this line the agent could write its own."""
    decisions = task.review.decisions if task.review else []
    return signe.uri in [author] + [decision["reviewer"] for decision in decisions]


def may_pass(blade, version):
    """May this blade go without Signe seeing it?"""
    held = licence_for(version)
    return held is not None and blade.clean


step("The first two hundred: she looks at every picture after it has. Then at one in five")
for number in BLADES:
    checked = number <= 200 or number % 5 == 0
    blade = look_at(number, "4.2", mode="trial" if checked else "production")
    if checked:
        signe.call("decide.approve", task_id=blade.task)
clean, cracked = look_at(7, "4.2", "production"), look_at(112, "4.2", "production")
print("  may it pass a clean blade?   ", may_pass(clean, "4.2"))

step("After six hundred she writes a licence, and it goes on the log")
paper = signe.call("task.create", assignee="human:signe", kind="licence", mode="production",
                   input={"for": "agent:wing"})["task_id"]
signe.call("task.complete", task_id=paper, output={
    "for": "agent:wing",
    "version": "4.2",
    "may": "pass a blade with no crack in it",
    "checked_on": "600 blades",
    "ends_when": "it misses a crack, or a new version comes",
})
print("  may it pass a clean blade?   ", may_pass(clean, "4.2"))
print("  and one with a crack in it?  ", may_pass(cracked, "4.2"))

step("September. A new version comes, and it is new again")
print("  may 5.0 pass a clean blade?  ", may_pass(clean, "5.0"))

step("It gets last year's pictures, in shadow, where nothing it says counts")
missed = []
for number in BLADES:
    blade = look_at(number, "5.0", mode="shadow")
    if blade.clean and number in CRACKED:
        missed.append(number)
print("  right: ", len(BLADES) - len(missed), "of", len(BLADES))
print("  missed:", missed)

step("Nils thinks that will do, and asks for a licence. Signe says no")
paper = nils.call("task.create", assignee="human:nils", kind="licence", review_required=True,
                  input={"for": "agent:wing"})["task_id"]
nils.call("task.complete", task_id=paper, output={
    "for": "agent:wing", "version": "5.0", "may": "pass a blade with no crack in it",
    "checked_on": "599 of 600 right"})
signe.call("decide.reject", task_id=paper, comment="It missed the crack on turbine thirty-one.")
print("  the licence is               ", site.task(paper).state)
print("  may 5.0 pass a clean blade?  ", may_pass(clean, "5.0"))

# Try this
#
# - November. Put a version "5.1" into SEEN_BY that sees all three cracks, run it in
#   shadow, and give it a licence of its own.
# - A missed crack should end the licence as well. Write that into licence_for.
