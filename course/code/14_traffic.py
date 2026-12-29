"""
Film 14. Eleven red lights: shadow, trial and production

An AI agent could run the traffic lights better than the old timetable. Hana
finds out in three steps, which CHAP calls modes. The mode goes with the task,
so she can trust the agent with one junction and only watch it at another.

  shadow       the agent does the work, and nobody acts on it
  trial        the work is real, and every piece of it waits for a person
  production   the work goes straight through

The workspace has a ceiling, which is the highest mode that anybody can ask for.
Anybody in it can also move the ceiling, the agent too, and the log says who did.
If only Hana should, your own program has to see to that.

New here: the mode of a task, control.set_mode_ceiling

    python 14_traffic.py
"""
from workspace import Workspace, refused, step

city = Workspace("wsp_traffic", mode="shadow", mode_ceiling="trial",
                 profiles=["core/1.0", "review/1.0", "modes/1.0", "control/1.0"])
hana = city.join("human:hana", role="traffic_engineer")
office = city.join("human:office", role="clerk")
flow = city.join("agent:flow", role="planner")


def green_time(junction, mode=None):
    """Flow works out how long the light should stay green, in the mode it is asked for."""
    task = hana.call("task.create", assignee="agent:flow", kind="green_time", mode=mode,
                     input={"junction": junction})["task_id"]
    flow.call("task.complete", task_id=task, output={"junction": junction, "wait_seconds": 18})
    return task


step("Two weeks in shadow. The answers are on the log, marked, and the lights ignore them")
at_the_station = green_time("station", mode="shadow")
print("  mode: ", city.task(at_the_station).mode)
print("  state:", city.task(at_the_station).state)

step("Somebody in another office asks for production by mistake")
refused(office, "task.create", assignee="agent:flow", kind="green_time", mode="production",
        input={"junction": "station"})

step("One junction goes to trial. Every change waits for Hana")
at_the_station = green_time("station", mode="trial")
print("  before she has looked:", city.task(at_the_station).state)
hana.call("decide.approve", task_id=at_the_station)
print("  once she has said yes:", city.task(at_the_station).state)

step("A month later she lifts the ceiling, and says why")
hana.call("control.set_mode_ceiling", new_ceiling="production",
          reason="A month of trial at the station. 40 yes and 2 no, and I know why for both.")
at_the_station = green_time("station", mode="production")
print("  the station: ", city.task(at_the_station).mode, "->", city.task(at_the_station).state)

step("The other 399 junctions stay in shadow")
at_the_hospital = green_time("hospital", mode="shadow")
print("  the hospital:", city.task(at_the_hospital).mode, "->", city.task(at_the_hospital).state)


def lights_follow(task):
    """The rule in Hana's own software. CHAP keeps the mode, and this is what acts on it."""
    return city.task(task).mode != "shadow" and city.task(task).state == "completed"


step("What the lights do")
print("  the station: ", "changes" if lights_follow(at_the_station) else "stays as it was")
print("  the hospital:", "changes" if lights_follow(at_the_hospital) else "stays as it was")

# Try this
#
# - Leave out mode= when you ask for a green time. The task takes the mode of the
#   workspace, which is shadow.
# - Before you trust an agent with something, write down what good enough would
#   look like: how many nights, and how many mistakes.
