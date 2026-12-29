"""
Film 15. Two euros fifty: stop, replace and roll back

Two thousand covers have been printed with the wrong price on them. Felix stops
the press, and then he stops the agent that laid them out. After that there is
work to sort out, and a rule to put back.

  control.pause       no new work for somebody, or for everybody
  control.cancel      this task isn't needed
  control.supersede   this task is replaced by another one
  control.rollback    the rules go back to how they were in a snapshot

    python 15_print_works.py
"""
from workspace import Workspace, refused, step

works = Workspace("wsp_print_works", mode="trial", mode_ceiling="trial",
                  profiles=["core/1.0", "review/1.0", "modes/1.0", "control/1.0"])
marta = works.join("human:marta", role="shift_manager")
felix = works.join("human:felix", role="printer")
office = works.join("human:office", role="day_office")
setter = works.join("agent:setter", role="layout")


def ceiling():
    return marta.call("workspace.describe")["mode_ceiling"]


step("Monday  Marta takes a snapshot, a copy of who may do what and how far agents can go")
monday = marta.call("control.snapshot", label="Monday",
                    include=["members", "mode_ceiling"])["snapshot_artefact_id"]
print("  the ceiling is", ceiling())

step("Thursday, 18:00  The Christmas rush. Somebody lets covers go straight through")
office.call("control.set_mode_ceiling", new_ceiling="production", reason="The Christmas rush.")
print("  the ceiling is", ceiling())


def cover(title):
    return office.call("task.create", assignee="agent:setter", kind="cover", mode="production",
                       input={"title": title, "price": "250"})["task_id"]


guide = cover("City guide")
diary = cover("Next year's diary")

step("Friday, 03:20  Felix sees the price, and pauses the agent. Anybody here may do that")
felix.call("control.pause", scope="participant", participant_uri="agent:setter",
           reason="The cover says 2.50. It should say 25.")
refused(office, "task.create", assignee="agent:setter", kind="cover", input={"title": "Calendar"})
refused(setter, "control.resume", scope="participant", participant_uri="agent:setter")

step("Marta sorts out the two jobs it still had")
marta.call("control.cancel", task_id=diary, reason="The same mistake, and it isn't due for a week.")
print("  the diary:     ", works.task(diary).state)
by_hand = marta.call(
    "control.supersede", task_id=guide, reason="The price is 25, and the lorry comes at seven.",
    successor_task={"kind": "cover", "assignee": "human:felix", "mode": "trial",
                    "input": {"title": "City guide", "price": "25.00"}})["new_task_id"]
print("  the city guide:", works.task(guide).state)
print("  the new one:    for", works.task(by_hand).assignee)

step("She rolls the workspace back to Monday, so that every cover waits for a person again")
before = len(works.entries())
marta.call("control.rollback", to_snapshot_artefact_id=monday,
           reason="Every cover waits for a person.")
print("  the ceiling is", ceiling())
print("  the log grew by", len(works.entries()) - before, "entry. Nothing was taken off it")
print("  the diary is still", works.task(diary).state)

works.print_log(first=5)

# Try this
#
# - Let Felix lift the pause with control.resume, and give Setter the calendar. Leave
#   out mode=, and it waits for a person. cover() asks for production, and since the
#   rollback that is turned down.
# - A rollback puts back rules. It can't fetch back what has left the building. Find
#   the step in your own work that can't be undone, and put the check before it.
