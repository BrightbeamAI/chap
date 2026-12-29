# The programs

Every film has a program that does what the film shows. It runs on your own machine, without a model and without a key.
Where a real system would call a model, there is a line of text that somebody wrote. The people, places and figures are
made up.

## Start here

You need Python 3.10 or later.

```
git clone https://github.com/BrightbeamAI/chap.git
cd chap/course/code
python3 -m venv .venv              # on Windows: python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
python 01_bridge.py
```

Two of the programs, for films 23 and 24, are in JavaScript. They need Node.js 22 or later:

```
npm install
node 23_tour.mjs
```

## How to work through them

1. Watch the film. It takes three or four minutes.
2. Read the program from top to bottom. It goes in numbered steps, and it prints the same steps when it runs.
3. Run it. What it should print is in [`expected/`](expected).
4. Run it again with `--wire` behind it, and you see every message as it travels. That works with all the Python programs
   except 3, 20, 23 and 26. In 9, 22 and 25 it is a great deal to read.
5. Do what it says under *Try this*, at the end of the file. You change a line or two, and CHAP answers.
   Often the program stops there. When it stops with an error, the last line is CHAP's reason.

## What they have in common

```python
from workspace import Workspace, refused, step

shop = Workspace("wsp_lamp_shop", profiles=["core/1.0", "review/1.0"])     # a workspace
maya = shop.join("human:maya", role="owner")                               # participants
drafter = shop.join("agent:drafter", role="drafter")

answer = maya.call("task.create", assignee="agent:drafter", kind="answer",  # a call, which makes a task
                   input={"says": "My lamp came in five pieces."}, review_required=True)["task_id"]
drafter.call("task.complete", task_id=answer, output={"text": "We'll refund you today."})

refused(drafter, "decide.approve", task_id=answer)     # a call that the coordinator turns down
shop.print_log()                                       # the log it has kept all along
```

`maya` and `drafter` are participants from the client library, and everything they do goes through `call`. The few lines
that most of the programs share are in [`workspace.py`](workspace.py), and they are worth a look. Film 3 does the same by
hand, so that you see each part once.

A role is a word of your own. One of them counts: only an `admin` can invite people, change the profiles, or cancel
somebody else's key (films 4, 17 and 19).

## The path

### 1 to 3: the idea, and the first lines

| Film | Program | New in it |
|---|---|---|
| 1 | [`01_bridge.py`](01_bridge.py) | One night in one place, and a letter that the log can answer. Read it as a story |
| 2 | [`02_harbour.py`](02_harbour.py) | The parts: a workspace, participants, a task, calls, the coordinator and the log |
| 3 | [`03_museum.py`](03_museum.py) | The same by hand, line by line: your first workspace |

### 4 to 7: the core

| Film | Program | New in it |
|---|---|---|
| 4 | [`04_ward.py`](04_ward.py) | Names, invitations, a stranger at the door, and what only a person can do |
| 5 | [`05_airport.py`](05_airport.py) | What a call looks like, what comes back, and how to send it twice without harm |
| 6 | [`06_film_studio.py`](06_film_studio.py) | The life of a task: finished, turned down, cancelled, replaced |
| 7 | [`07_greenhouse.py`](07_greenhouse.py) | Reading the log: by task, by person, by call, and what was refused |

### 8 to 13: working together

| Film | Program | New in it |
|---|---|---|
| 8 | [`08_lamp_shop.py`](08_lamp_shop.py) | A review: sent back once, then approved. A refund that takes two people |
| 9 | [`09_newsroom.py`](09_newsroom.py) | Correcting the work with a reason and a label, and counting the labels |
| 10 | [`10_eye_clinic.py`](10_eye_clinic.py) | "I can't judge this" and "I'd rather not be the one" |
| 11 | [`11_live_tv.py`](11_live_tv.py) | A quick question with a time limit, and what happens when nobody answers |
| 12 | [`12_mission_control.py`](12_mission_control.py) | Handing work over, and turning it down |
| 13 | [`13_observatory.py`](13_observatory.py) | A vote, and the reason of the one who lost it |

### 14 to 18: staying in control

| Film | Program | New in it |
|---|---|---|
| 14 | [`14_traffic.py`](14_traffic.py) | Shadow, trial and production, under a ceiling |
| 15 | [`15_print_works.py`](15_print_works.py) | Stopping an agent, sorting out its work, and putting the rules back |
| 16 | [`16_storm_claims.py`](16_storm_claims.py) | How much checking each piece of work needs, and who gets it |
| 17 | [`17_sealed_order.py`](17_sealed_order.py) | Signatures: an order that is changed on the way, copied, or forged. A lost key |
| 18 | [`18_vaccine_log.py`](18_vaccine_log.py) | A figure is changed in the log, and it shows |

### 19 to 22: designing a workspace

| Film | Program | New in it |
|---|---|---|
| 19 | [`19_base_camp.py`](19_base_camp.py) | Taking the profiles you need, and adding one on the way |
| 20 | [`20_food_bank.py`](20_food_bank.py), [`food_bank.json`](food_bank.json) | A design in a small file, and a run of it before anybody depends on it |
| 21 | [`21_eight_rooms.py`](21_eight_rooms.py) | Eight kinds of workspace, and a room that changes for an hour |
| 22 | [`22_wind_farm.py`](22_wind_farm.py) | An agent earns a licence, and your program holds it to that |

### 23 to 26: building one

| Film | Program | New in it |
|---|---|---|
| 23 | [`23_tour.mjs`](23_tour.mjs), [`23_tour.py`](23_tour.py) | Agents you have already: through MCP, through A2A, and from LangGraph |
| 24 | [`24_lift_doors.mjs`](24_lift_doors.mjs) | A gate in front of a git repository, and a change that needs two people |
| 25 | [`25_wild_dogs.py`](25_wild_dogs.py) | Counting what an agent was corrected for. It leaves a report in `wild_dogs.html` |
| 26 | [`26_night_train.py`](26_night_train.py), [`night_train.json`](night_train.json), [`concierge.py`](concierge.py) | All of it together: a server from one file, a page in the browser, an agent that connects |

## One call, up close

This is what `maya.call("task.create", ...)` sends. It's JSON-RPC 2.0, the format that MCP uses as well.

```json
{
  "jsonrpc": "2.0",
  "id": "human:maya-bd6809a0b4d14108ab486923751da3e9",
  "method": "task.create",
  "params": {
    "workspace": "wsp_lamp_shop",
    "from": "human:maya",
    "assignee": "agent:drafter",
    "kind": "answer",
    "input": { "says": "My lamp came in five pieces." },
    "review_required": true
  }
}
```

`method` says what she wants, `from` says who is asking, and the rest belongs to that kind of call. The coordinator checks
whether she may ask for it. If all is well it does what the call says, writes the call into the log as it came, and answers:

```json
{ "jsonrpc": "2.0", "id": "human:maya-bd68...", "result": { "task_id": "tsk_01MB1ACYJM4B1PA705ZTSKJERZ", "state": "created" } }
```

If not, nothing changes, and the answer has a reason in it. In Python that is a `ChapError`:

```json
{ "jsonrpc": "2.0", "id": "agent:drafter-41f0...", "error": { "code": -32011, "message": "The author of the work under review cannot decide it" } }
```

A call that was turned down is kept in the log too, when it came from somebody in the workspace and a rule stood in its
way: who may decide, a pause, a ceiling. Three kinds leave no line:

- a call that makes no sense, such as starting a task that is finished (film 6)
- a call that isn't signed as it should be, or is a copy of one that has counted (film 17)
- a call from a profile that isn't switched on (films 19 and 21). Calls from `control` are kept even then.

Reading the log and checking it leave no line either.

## The states of a task

| State | What it means | How it gets there |
|---|---|---|
| `created` | Somebody has asked for it | `task.create` |
| `in_progress` | Somebody is at it, or has it back | `task.update`, or `decide.reject` with `request_revision=True` |
| `review_requested` | It waits for a decision | `task.complete` when the task needs a review, or `review.request` |
| `completed` | It's done, and the result stays with it | `task.complete`, `decide.approve`, `decide.override` |
| `declined` | It was turned down | `task.update`, `decide.reject` |
| `abstained` | Whoever was asked has stepped aside | `abstain.declare` |
| `escalated` | It was passed on, and a new task carries the work | `escalate.raise` |
| `cancelled` | Nobody needs it any more | `control.cancel` |
| `superseded` | Another task has taken its place | `control.supersede` |
| `paused` | It's on hold | `control.pause` |

## Where you meet each call

CHAP 0.3 has 41 calls. Every one of them is in at least one program. The number is the film.

| Profile | Calls |
|---|---|
| `core` | `workspace.create` 1, `workspace.invite` 4, `workspace.describe` 15, `workspace.set_profiles` 19 |
| | `participant.join` 1, `participant.leave` 4, `participant.rotate_key` 17, `participant.revoke_key` 17 |
| | `task.create` 1, `task.complete` 1, `task.update` 6, `audit.read` 3 and 7 |
| `review` | `decide.approve` 1 and 2, `decide.reject` 8, `decide.override` 1 and 9 |
| | `review.request` 2 and 8, `review.acknowledge` 8, `abstain.declare` 10, `escalate.raise` 10 |
| `whisper` | `whisper.ask` 11, `whisper.answer` 11 |
| `handoff` | `handoff.propose` 12, `handoff.accept` 12, `handoff.decline` 12 |
| `deliberation` | `deliberate.open` 13, `deliberate.comment` 13, `deliberate.vote` 13, `deliberate.close` 13 |
| `control` | `control.pause` 5 and 15, `control.resume` 19, `control.cancel` 6, `control.supersede` 6 |
| | `control.set_mode_ceiling` 14, `control.snapshot` 15, `control.rollback` 15 |
| `routing` | `review.depth` 16, `escalate.auto` 16, `task.route` 16 |
| `audit-scitt` | `audit.verify_chain` 18, `audit.submit_to_scitt` 18, `audit.verify_receipt` 18 |

Four profiles add rules and no calls of their own: `modes` in film 14, `security-signed` in film 17, and `identity-oidc`
and `identity-vc`, which check who somebody is when they join and don't come up in the films. What each call takes and
gives back is in the [specification](../../SPECIFICATION.md) and in the [documents of the profiles](../../profiles/PROFILES.md).

## When something doesn't work

- **`No module named chap_coordinator`.** The environment from *Start here* isn't active in this terminal.
- **`pip` can't find a version.** Look at `python --version`. It has to be 3.10 or later.
- **Film 26 says that the server didn't start.** Another program uses port 8799. Change it in `night_train.json`, in
  `concierge.py` and in `26_night_train.py`.
- **Film 24 can't listen on port 8797.** Change `port` in the program.
- **Anything else.** Please [open an issue](https://github.com/BrightbeamAI/chap/issues).

`python check.py` runs all of the programs and compares what they print with `expected/`.

They were run with version 0.3.6 of [`chap-coordinator`](https://pypi.org/project/chap-coordinator/),
[`chap-langgraph`](https://pypi.org/project/chap-langgraph/) and [`chap-analytics`](https://pypi.org/project/chap-analytics/),
and of the [`@brightbeamai`](https://www.npmjs.com/org/brightbeamai) packages on npm. CHAP will grow, and words on the wire
may change. The ideas in the films are the part that stays.
