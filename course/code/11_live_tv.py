"""
Film 11. How do you spell Siobhán? Ask a quick question

The programme is live, and the agent that writes the captions needs one word. It
asks Mei and carries on while it waits. CHAP calls that a whisper: one small
question, a few answers to choose from, a time limit, and what the agent will do
if nobody answers.

New here: whisper.ask, whisper.answer

    python 11_live_tv.py
"""
from workspace import Workspace, refused, step

studio = Workspace("wsp_evening_programme", profiles=["core/1.0", "whisper/1.0"])
kofi = studio.join("human:kofi", role="director")
mei = studio.join("human:mei", role="producer")
captions = studio.join("agent:captions", role="caption_writer")

job = kofi.call("task.create", assignee="agent:captions", kind="captions",
                input={"programme": "The evening programme"})["task_id"]

step("19:04  The agent has heard a name, and asks how to write it")
name = captions.call(
    "whisper.ask", task_id=job, to=["human:mei"],
    question="How do you spell the guest's name?",
    options=[{"id": "siobhan", "label": "Siobhán"},
             {"id": "shivaun", "label": "Shivaun"},
             {"id": "nobody", "label": "Leave the name out"}],
    deadline_ms=20_000,
    default_if_lapsed="nobody")
print("  Mei has", name["deadline_ms"] // 1000, "seconds")

step("Four seconds later Mei presses the first one")
mei.call("whisper.answer", whisper_id=name["whisper_id"], answer_option="siobhan")
answer = studio.entries(method="whisper.answer")[0]["envelope"]["params"]
print("  she said:", answer["answer_option"])

step("19:34  A lamp has blown, and nobody is looking at a screen")
surname = captions.call(
    "whisper.ask", task_id=job, to=["human:mei"],
    question="What is her colleague's surname?",
    options=[{"id": "as_heard", "label": "Write it as I heard it"},
             {"id": "colleague", "label": "Write: a colleague"}],
    deadline_ms=20_000,
    default_if_lapsed="colleague")

# Twenty seconds go by. A question doesn't lapse by itself: the program that holds the
# coordinator has to run this line from time to time. The server of chap-coordinator
# 0.3.6 doesn't do it for you. Here the line also says what time it is, so that you
# don't have to wait.
studio.coordinator.check_whisper_lapses(studio.name, now="2099-01-01T00:00:00.000Z")

step("The coordinator writes down that nobody answered, and what went out instead")
note = studio.entries()[-1]["envelope"]["params"]
print(" ", note["kind"], "->", note["default_applied"])

step("Mei looks up. It is too late for this one")
refused(mei, "whisper.answer", whisper_id=surname["whisper_id"], answer_option="as_heard")

studio.print_log(first=4)

# Try this
#
# - Let Mei choose an answer that isn't on the list.
# - Think of a question from your own work, and write its default_if_lapsed. If no
#   answer is safe when nobody is there, use a review. There the work waits.
