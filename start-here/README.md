# The starter

This folder holds a local review desk and a small Python helper, so you can see a reviewed workflow at work before you read the specification. All of it is example code to copy, change and cut down. It is not a published SDK, and it adds nothing to CHAP's message format.

```sh
python3 start-here/start.py
```

You need Python 3.10 or newer. Inside the checkout the coordinator loads from `packages/coordinator-py`, so there is nothing to install. If you copy this folder somewhere else, run `pip install chap-coordinator` first.

## What runs

| Command | What it shows |
| --- | --- |
| `python3 start.py` | The review desk in your browser, with the log beside it. An agent proposes, you decide, and your code uses the result. |
| `python3 hello.py` | The same three steps in one short Python file. |
| `python3 guarded_tool.py` | A function that runs only on arguments a person has approved. |
| `python3 resume.py` (twice) | A pending review that survives when the process exits. |
| `node agent.mjs` | The same steps from Node.js, with the desk running. |

These commands run from this folder. From the repository root, put `start-here/` before the file name. `hello.py`, `guarded_tool.py` and `resume.py` ask for your decision in the terminal, and if you press **Enter** without choosing, nothing is authorised.

Only `agent.mjs` needs Node.js, in version 18 or newer for its built-in `fetch`.

## The helper

The helper has three calls. The comments name the CHAP methods that the first two send.

```python
from chap_starter import ReviewGate, ReviewPending, ReviewRejected

with ReviewGate() as chap:
    task = chap.propose({"text": "..."})       # task.create + review.request
    chap.decide(task, "edit",                   # decide.override
                edited={"text": "..."},
                rationale="why you changed it")
    reviewed = chap.result(task)                # the exact approved object
```

`propose` takes any JSON object. `decide` takes `approve`, `edit` or `reject`, and requires a reason for the last two. `result` returns the reviewed object or raises `ReviewPending` or `ReviewRejected`, and it never falls back to the draft. `audit()` returns the log's entries, `verdict()` returns the chain verdict as data, and `export(path)` writes both to a file that someone else can check.

`ReviewGate(db="chap.db")` keeps the log between runs. One process owns one database, because each workspace needs a single writer.

## Two ways to put a draft in front of a person

This starter uses `review.request`. The task goes from `created` to `review_requested`, and the coordinator holds the draft as the artefact under review. The task's `output` stays empty until a decision fills it, so the log never says the work finished before anyone looked. `hello.py` prints the entries, ending with `task.create`, `review.request` and your decision, such as `decide.override`.

The other way is to set `review_required` on `task.create`. `task.complete` then opens the review, and a decision completes the task. The coordinator addresses that review to every person in the workspace except the completer and the assignee, and refuses the completion if there is nobody else. Use it when the coordinator should insist that a person sees the work, as the framework bridges do.

[SPECIFICATION.md §8.1](../SPECIFICATION.md#81-lifecycle) has the full transition table.

### Why there is no `task.complete` here

An agent can also complete a task and then request a review of its output, as in the [90-second tour](../docs/tour.md). The starter avoids that, because the log would hold a completion before anyone had looked at the work.

## What is real in the desk

The coordinator, participants, tasks, JSON Patches, decisions, SQLite storage, hash-linked log, chain verification and downloadable evidence are all real. Only the drafts are made up.

Two secret tokens, called capabilities, keep the reviewer and the agent apart on one machine. The terminal prints the reviewer's once, and it travels in the URL fragment, so it never reaches the server log. The agent's is written to `.data/agent.json`, with mode 0600 where the filesystem has POSIX modes. Windows gives that file its default access control list, so there it is protected no better than your other files.

The desk is for teaching and has no identity system. A `human:` URI labels a participant and does not authenticate a person. For decisions that must be non-repudiable, read [`profiles/security-signed.md`](../profiles/security-signed.md).

The desk's HTTP API is a convenience for the demo and does not speak CHAP. To use CHAP over a network, run a [reference server](../reference/) or the published [MCP server](../examples/drive-chap-from-claude-desktop.md).

## Show reviewers what they are signing

A decision made here carries a digest of the artefact, so the chain proves what was decided. It cannot prove what the reviewer saw.

`JSON.stringify` and most terminals pass U+202E RIGHT-TO-LEFT OVERRIDE and the zero-width characters through untouched. An amount stored as `10000.1 USD` with two hidden characters in it can therefore appear as `1001.00 USD`, and the log records that a person approved text they never saw.

The desk renders every string an agent wrote through `web/render.mjs`, which draws each invisible character as its name in a box and puts a warning above the draft. To try it, open the paste box under "Start another review" and send `{"amount": "100‮00.1‬ USD"}`. If you build a screen for reviewers, make it do something equivalent, because the protocol cannot.

## Tests

Run the tests from the repository root.

```sh
python3 -m unittest discover -s start-here/tests   # the helper and the API
node --test start-here/tests/render.test.mjs       # hidden characters

npm --prefix start-here/tests install              # jsdom, for the last one
node --test start-here/tests/desk.test.mjs         # the desk in a real DOM
```

The desk test builds the document from the page the server serves and lets the shipped `web/app.js` drive it, so it tests the same file the browser loads. It skips itself when jsdom is absent.

## Boundaries

The starter has no hosted deployment, no production authentication and no external transparency service. It calls no model, sends no email and does not guarantee that a tool runs exactly once. The demo sends no telemetry and writes only to `start-here/.data/`, which git ignores. Delete that folder to start over.
