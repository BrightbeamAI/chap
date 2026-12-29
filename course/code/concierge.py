"""
Concierge, the agent on the night train.

It is a program of its own. It reaches the coordinator over HTTP, through the
client library, and it knows nothing about the rest of 26_night_train.py. A real
one would call a model to write its messages.
"""
from chap_coordinator.client import HttpCoordinator, Participant


class Concierge:
    def __init__(self, url="http://127.0.0.1:8799/chap"):
        self.me = Participant(HttpCoordinator(url), "wsp_night_train", "agent:concierge")

    def write(self, task_id, text):
        """Hand in a message. The workspace is in trial, so it waits for a person."""
        return self.me.call("task.complete", task_id=task_id, output={"text": text})["state"]

    def ask(self, task_id, who, question, minutes, if_nobody_answers):
        """Ask somebody a quick question, and say what Concierge will do if they don't answer."""
        return self.me.call("whisper.ask", task_id=task_id, to=[who], question=question,
                            deadline_ms=minutes * 60_000,
                            default_if_lapsed=if_nobody_answers)["whisper_id"]
