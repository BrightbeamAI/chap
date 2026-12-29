"""
Film 13. One clear night in ten: decide as a group

Something new is shining in the sky. It may be a star that has blown up, and it
may be dust. Leila could decide alone, but it's Tomas and Ingrid's night, so she
puts it to a vote. CHAP calls that a deliberation, and it keeps the reasons of
whoever lost.

New here: deliberate.open, comment, vote and close

    python 13_observatory.py
"""
from workspace import Workspace, refused, step

dome = Workspace("wsp_observatory", profiles=["core/1.0", "deliberation/1.0"])
leila = dome.join("human:leila", role="director")
tomas = dome.join("human:tomas", role="survey")
ingrid = dome.join("human:ingrid", role="survey")
scout = dome.join("agent:scout", role="finder")

step("20:10  Leila writes the question down, names the voters, and sets the rule")
talk = leila.call("deliberate.open", question="Do we turn the telescope?",
                  to=["human:leila", "human:tomas", "human:ingrid"],
                  rule="quorum:3")["deliberation_id"]       # all three vote, and the majority wins

step("They argue")
tomas.call("deliberate.comment", deliberation_id=talk,
           comment="The map can wait. If this is a star and we miss it, I'll never forgive myself.")
ingrid.call("deliberate.comment", deliberation_id=talk,
            comment="You said that in April, about some dust.")

step("They vote")
leila.call("deliberate.vote", deliberation_id=talk, vote="yea")
tomas.call("deliberate.vote", deliberation_id=talk, vote="yea")
ingrid.call("deliberate.vote", deliberation_id=talk, vote="nay",
            comment="We get one clear night in ten, and this is usually dust.")

step("Scout would like a vote too. Leila hasn't given it one")
refused(scout, "deliberate.vote", deliberation_id=talk, vote="yea")

step("Leila closes it")
result = leila.call("deliberate.close", deliberation_id=talk)
print("  the outcome:", result["outcome"])

step("Next year somebody asks why the map is late")
for entry in dome.entries(method="deliberate.vote", outcome="accepted"):
    vote = entry["envelope"]["params"]
    print(f"  {vote['from']:13} {vote['vote']:4} {vote.get('comment', '')}".rstrip())

# Try this
#
# - Set rule="all_approve", for a question where one objection ought to be enough.
# - Put "agent:scout" on the list of voters, and it gets its vote. Think about who
#   has to live with the answer before you do that.
