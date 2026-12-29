"""
Film 17. One nought too many: prove who sent it

Lena orders five thousand bearings, and somewhere on the way it becomes fifty
thousand. With a signature on every call, the coordinator can tell. Each
participant keeps a private key. The key that checks goes to the coordinator
when they join, and it can't be used to sign. In the code, jwk is the key that
checks, written as JSON, and kid is its name.

New here: a signer, participant.rotate_key, participant.revoke_key

    pip install "chap-coordinator[crypto]"        requirements.txt has it already
    python 17_sealed_order.py
"""
import copy
import tempfile

from chap_coordinator.client import Signer

from workspace import Workspace, refused, step

keys = tempfile.mkdtemp()           # in real life, a folder that only its owner can read


def new_key(uri):
    """Make a key for somebody, or find the one that is there."""
    return Signer.load_or_create(uri, keys)


step("Pavel and Lena join, each with a key. From now on every call has to be signed")
orders = Workspace("wsp_orders", profiles=["core/1.0", "security-signed/1.0"])
pavel = orders.join("human:pavel", role="admin", signer=new_key("human:pavel"))
lena = orders.join("human:lena", role="buyer", signer=new_key("human:lena"))


def arrives(message):
    """The coordinator opens a message. Print what it makes of it."""
    answer = orders.coordinator.dispatch(message)
    print("  accepted" if "result" in answer else f"  refused: {answer['error']['message']}")


step("Lena's order leaves her office, signed")
order = {"assignee": "human:pavel", "kind": "order",
         "input": {"part": "bearing 6204", "quantity": 5000}}
signed = lena.envelope("task.create", order)
print("  sig:", signed["sig"][:28] + "...")

step("On the way, one of the systems turns it into fifty thousand")
changed = copy.deepcopy(signed)
changed["params"]["input"]["quantity"] = 50000
arrives(changed)

step("As Lena signed it")
arrives(signed)

step("Somebody copies it and sends it again, hoping for a second lorry")
arrives(signed)

step("Somebody writes an order in her name, without her key")
arrives(orders.outsider("human:lena").envelope("task.create", order))

step("A new year, a new key. Lena signs the change with the old one")
next_key = Signer.load_or_create("human:lena", keys + "/next")
lena.call("participant.rotate_key", old_kid=lena.signer.kid, new_jwk=next_key.public_jwk)
lena.signer = next_key
arrives(lena.envelope("task.create", order))

step("In March she leaves her laptop on a train. Pavel has the key cancelled")
pavel.call("participant.revoke_key", target_uri="human:lena", kid=lena.signer.kid,
           reason="The laptop is on a train to the coast.")
refused(lena, "task.create", **order)
signed_before = orders.entries(method="task.create", outcome="accepted")
print("  the orders she signed before that are still good:", len(signed_before))

step("She gets a new one, and an admin lets it in")
lena.signer = Signer.load_or_create("human:lena", keys + "/after_the_train")
pavel.call("workspace.invite", uri="human:lena", type="human",
           jwks={"keys": [lena.signer.public_jwk]})
arrives(lena.envelope("task.create", order))

# Try this
#
# - Change one letter of the part in step 3 instead of the figure. Everything that
#   was signed has to be as it was, down to the last comma.
# - A signature says who sent something, and that nobody touched it. It doesn't say
#   that five thousand was the right number. For that, use a review.
