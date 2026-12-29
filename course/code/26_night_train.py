"""
Film 26. The night train: build the whole desk

Everything from the course, in one night. It starts with one small file,
night_train.json, which names the workspace, the people, the agent and the
profiles. A server runs from that file. The people decide on a page in the
browser, and the agent is a program of its own that connects over HTTP.

This program starts the server, plays the night through it, and stops it again:

    python 26_night_train.py

To have the page in front of you, start the server yourself and open the address
that it prints:

    chap-coordinator serve --config night_train.json

That server keeps everything in night_train.db, beside this file. Run this program
while it is up, and the night is on the page. It ends with Concierge paused, so stop
the server and delete night_train.db before you start again.

"operator" in night_train.json is the one service that may join, here the timetable.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

from chap_coordinator.client import ChapEndpointError, HttpCoordinator, Participant

from concierge import Concierge
from workspace import refused, step

CONFIG = Path(__file__).with_name("night_train.json")
server = subprocess.Popen(
    [sys.executable, "-m", "chap_coordinator", "serve", "--config", str(CONFIG)],
    env={**os.environ, "CHAP_DB_PATH": ":memory:"}, stdout=subprocess.DEVNULL)

train = HttpCoordinator("http://127.0.0.1:8799/chap")
klara = Participant(train, "wsp_night_train", "human:klara")            # in charge of the train
milo = Participant(train, "wsp_night_train", "human:milo")              # the conductor
petra = Participant(train, "wsp_night_train", "human:petra")            # the day crew
timetable = Participant(train, "wsp_night_train", "service:timetable")  # the railway's own system
concierge = Concierge()                                                 # the agent, in concierge.py


def wait_for_the_server():
    for _ in range(100):
        try:
            return timetable.join("service", role="timetable")
        except ChapEndpointError:
            time.sleep(0.1)
    raise SystemExit("The server didn't start. Is something else using port 8799?")


def job(kind, **what):
    """The timetable has news, or a passenger needs something. Concierge gets the job."""
    answer = timetable.call("task.create", assignee="agent:concierge", kind=kind, input=what)
    return answer["task_id"]


def the_night():
    step("02:08  A message comes down the line. The bridge is closed")
    bridge = job("announcement", what="The bridge is closed.", closed_at="02:08",
                 closed_by="Ruth, the bridge engineer", why="The wind is still rising.",
                 looks_again_at="05:00")
    state = concierge.write(bridge, "We're sorry for the delay. "
                                    "We expect to be moving again in one hour.")
    print("  Concierge has an announcement ready:", state)

    step("Klara takes out the last part, and it goes out")
    klara.call("decide.override", task_id=bridge,
               diff=[{"op": "replace", "path": "/text", "value": "We're sorry for the delay."}],
               rationale="Don't promise them a time that nobody has given us.", tags=["no-times"])
    print("  what the passengers hear:", train.task(bridge)["output"]["text"])

    step("A man in coach six wants to know who closed the bridge. Milo looks it up")
    known = train.task(bridge)["input"]
    print(f"  It was {known['closed_by']}, at {known['closed_at']}. {known['why']}")
    print(f"  She'll look at it again at {known['looks_again_at']}.")

    step("03:00  Somebody in coach two has insulin that has to stay cold")
    coach_two = job("passenger", coach=2, needs="A cold place for insulin.")
    question = concierge.ask(coach_two, "human:milo", "Is there a fridge on this train?",
                             minutes=10, if_nobody_answers="Bring ice from the dining car.")
    milo.call("whisper.answer", whisper_id=question,
              answer="Yes. In the dining car, under the counter.")
    print("  Milo has answered")

    step("04:00  It tells people to change at a station that is shut. Milo pauses it")
    wrong = [job("message", coach=coach) for coach in (3, 4, 7)]
    for message in wrong:
        concierge.write(message, "Please change at the next station.")
    milo.call("control.pause", scope="participant", participant_uri="agent:concierge",
              reason="It is sending people to a station that's shut for the night.")
    for message in wrong:
        klara.call("control.cancel", task_id=message, reason="That station is shut.")
    print("  the three messages:", ", ".join(train.task(message)["state"] for message in wrong))
    refused(timetable, "task.create", assignee="agent:concierge", kind="message",
            input={"coach": 8})

    step("06:00  The day crew comes aboard, and Klara hands over")
    baby = klara.call("task.create", assignee="human:klara", kind="passenger", mode="production",
                      input={"coach": 5, "needs": "Quiet. The baby is asleep at last."})["task_id"]
    offer = klara.call(
        "handoff.propose", to="human:petra",
        summary="Concierge is paused, and we've done the messages by hand since four. "
                "The man in coach six was worried about his mother. He's all right now.",
        tasks=[{"task_id": baby, "next_action": "Keep the lights down in coach five until eight."}])
    petra.call("handoff.accept", handoff_id=offer["handoff_id"])
    print("  coach five is with", train.task(baby)["assignee"])

    step("06:50  The bridge is open. It's all on the log, if anybody ever writes in to ask")
    check = klara.call("audit.verify_chain")
    print(f"  {check['entries_total']} entries, and the chain is {check['status']}")


try:
    wait_for_the_server()
    the_night()
finally:
    server.terminate()
    server.wait()

# Try this
#
# - Start the server yourself, open the page as Klara, and let a program of your own
#   hand in work as agent:concierge. You decide on it in the browser.
# - Pick one job, with two or three people and one agent, where it would matter if
#   something went wrong. Copy night_train.json, put your own names in it, and add
#   "require_signatures": "humans", as film 24 does. Without that line any program
#   that reaches the port can decide as Klara, the agent's too. Run it for a month,
#   and then read the log from top to bottom.
