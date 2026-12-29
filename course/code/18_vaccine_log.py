"""
Film 18. Nine degrees: prove the log was not changed

A fridge was at nine degrees one night, and by the morning the record said five.
With audit-scitt switched on, every entry carries a fingerprint of the one before
it, so a change shows. The logs in films 1 to 17 have none. And because somebody
could work out all the fingerprints again, the last one goes to people outside,
where he can't reach it.

New here: audit.verify_chain, audit.submit_to_scitt, audit.verify_receipt

    python 18_vaccine_log.py
"""
import hashlib
import json

from chap_coordinator import Coordinator
from chap_coordinator.audit import entry_record, link_hash
from chap_coordinator.canonical import ZERO_HASH

from workspace import Workspace, step


class Noticeboard:
    """A transparency log, as small as it gets. Somebody else keeps it, and nothing comes down."""

    def __init__(self):
        self.pinned = []

    def pin(self, statement):
        """Put up a statement about one entry, and give a receipt for it."""
        text = json.dumps(statement, sort_keys=True).encode()
        self.pinned.append(hashlib.sha256(text).hexdigest())
        return {"place": len(self.pinned) - 1, "fingerprint": self.pinned[-1]}

    def has(self, receipt):
        """Is what this receipt is for still up there?"""
        return self.pinned[receipt["place"]] == receipt["fingerprint"]


board = Noticeboard()
coordinator = Coordinator(scitt_submitter=board.pin, verify_scitt_receipt=board.has)
store = Workspace("wsp_vaccines", profiles=["core/1.0", "audit-scitt/1.0"], coordinator=coordinator)
zola = store.join("human:zola", role="manager")
frost = store.join("agent:frost", role="watcher")
fridge = store.join("service:fridge4", role="refrigerator")

step("The fridge reports every ten minutes. At 02:00 it is at nine degrees")
for at, degrees in [("01:50", 5), ("02:00", 9), ("02:10", 6), ("02:20", 5)]:
    reading = frost.call("task.create", assignee="service:fridge4", kind="reading",
                         input={"at": at})
    fridge.call("task.complete", task_id=reading["task_id"],
                output={"at": at, "degrees": degrees})
    if degrees > 8:
        frost.call("task.create", assignee="human:zola", kind="alarm",
                   input={"at": "02:01", "says": f"Fridge 4 is at {degrees} degrees."})

step("Every evening Zola sends the last fingerprint to the regulator")
at_the_regulator = zola.call("audit.verify_chain")["chain_head"]
print(" ", at_the_regulator[:40] + "...")

step("She also pins the evening's entries to a noticeboard that somebody else keeps")
receipts = zola.call("audit.submit_to_scitt")["receipts"]
print("  receipts:", len(receipts))
last = zola.call("audit.verify_receipt", receipt=receipts[-1]["receipt"])
print("  the last one is good:", last["verified"])

# What follows no call can do. He goes past CHAP, straight into the database.
book = store.coordinator.get_workspace("wsp_vaccines")

step("Somebody goes into the database and turns the nine into a five")
for entry in book.audit:
    if entry.envelope["params"].get("output", {}).get("at") == "02:00":
        entry.envelope["params"]["output"]["degrees"] = 5

step("In the spring an inspector runs the check. It reads the log from the beginning")
problems = zola.send("audit.verify_chain")["error"]["message"].split("; ")
print("  first:", problems[0] + ", the entry right after the change")
print("  then: ", len(problems) - 1, "more, all the way to the end")

step("Suppose he had worked out every fingerprint after that one again")
fingerprint = ZERO_HASH
for entry in book.audit:
    entry.prev_hash = fingerprint
    fingerprint = link_hash(entry_record(entry), fingerprint)
book.chain_head = fingerprint
check = zola.call("audit.verify_chain")
print("  the log agrees with itself:           ", check["ok"])
print("  and with the fingerprint outside:     ", check["chain_head"] == at_the_regulator)

step("What was the real figure? The alarm still says")
for entry in store.entries(method="task.create"):
    call = entry["envelope"]["params"]
    if call["kind"] == "alarm":
        print(" ", call["input"]["at"], call["input"]["says"])

# Try this
#
# - Change the last reading instead, the one at 02:20, and make it a four. No entry
#   comes after it, and it shows all the same: the check compares the head as well.
# - Leave out steps 2 and 3, and the last line of step 6, which needs them. Now ask
#   yourself how anybody could tell.
