# Start here

One command opens a review desk, where you make a real decision about an agent's work in about two minutes.

```sh
git clone https://github.com/BrightbeamAI/chap.git
cd chap
python3 start-here/start.py
```

You need Python 3.10 or newer and nothing else. The coordinator runs from the checkout, with no install, npm, Docker, model or API key.

Your browser opens on the desk, which runs on your computer. An agent has drafted a reply that promises a customer a delivery date the tracking data does not support. Correct the promise, give a reason and click **Approve my edit**. The desk then shows the draft, your patch, your reason and the hash-linked entries that record all three.

Next, pick a second draft under "Start another review", give a reason and click **Reject**. Pick a third and leave it alone. It stays pending, and your code gets no result from a pending or rejected draft. Stop the process and start it again, and your decisions are still there.

If port 7331 is taken, add `--port 0` and the operating system picks a free one. If no browser opens, use the link that the terminal prints.

## Send your agent's output for review

Save this as `start-here/my_first_review.py`, next to `chap_starter.py`, and run it with `python3 start-here/my_first_review.py`.

```python
from chap_starter import ReviewGate, ReviewPending, ReviewRejected, ask_in_terminal

with ReviewGate() as chap:
    task = chap.propose({"text": "whatever your agent produced"})
    ask_in_terminal(chap, task)
    try:
        print("Approved:", chap.result(task))
    except (ReviewPending, ReviewRejected) as stop:
        print("Not authorised to continue:", stop)
```

`result()` returns the exact object you approved. When the next step must not run, it raises `ReviewPending` or `ReviewRejected`, and it never falls back to the draft, so the script catches both exceptions and prints why it stopped. Keep your model, your framework and your tool code as they are, and put these lines where a person has to review the output.

[`start-here/README.md`](./start-here/README.md) covers the two ways to open a review, what is real in the desk, and how to show an artefact so that a reviewer sees what they are signing.

## Where to go after that

| You want to | Go to |
| --- | --- |
| Learn CHAP from the beginning, with films and code | [`course/README.md`](./course/README.md), 26 short films with a program for each |
| Use the coordinator as a library in your process | `npm install @brightbeamai/chap-coordinator` or `pip install chap-coordinator`, from [`packages/coordinator/`](./packages/coordinator/) and [`packages/coordinator-py/`](./packages/coordinator-py/) |
| Start a project that runs against your agent and data | `npx create-chap-app`, from [`packages/create-chap-app/`](./packages/create-chap-app/). The templates are the code gate, an MCP gate for Claude Desktop, Cursor and Claude Code, a support desk, an outbound approval gate and a production set |
| Have every commit your coding agent makes reviewed, signed and verifiable | The code gate, on Node.js. Run `npx create-chap-app my-gate`, then `cd my-gate`, `npm install` and `npm run demo` |
| Design a workspace for a job | [`workspaces/README.md`](./workspaces/README.md), with a tested design for each kind |
| See what each profile changes | [`docs/profile-explorer.md`](./docs/profile-explorer.md) |
| See the envelopes themselves | [`examples/00-five-minute-start.md`](./examples/00-five-minute-start.md), then the [ten worked examples](./examples/), whose calls `python examples/run.py` sends |
| Use CHAP as MCP tools in Claude Desktop or Cursor | [`examples/drive-chap-from-claude-desktop.md`](./examples/drive-chap-from-claude-desktop.md) |
| Connect the framework you already use | [`IMPLEMENTATIONS.md`](./IMPLEMENTATIONS.md), for LangGraph, Pydantic AI, LlamaIndex, AG2 and Google ADK |
| Drive CHAP from an agent-to-agent orchestrator | [`examples/drive-chap-from-an-a2a-orchestrator.md`](./examples/drive-chap-from-an-a2a-orchestrator.md) |
| Read worked stories in a domain like yours | [`IN_PRACTICE.md`](./IN_PRACTICE.md) and [`scenarios/`](./scenarios/) |
| Look up methods, states and error codes | [`SPECIFICATION.md`](./SPECIFICATION.md) |
| Read what the optional profiles add | [`profiles/`](./profiles/) |
| Build a coordinator and test that it conforms | [`conformance/`](./conformance/) |
| Read the reasoning behind the design | [the paper](https://arxiv.org/abs/2606.09751) and [`ARCHITECTURE.md`](./ARCHITECTURE.md) |

If you have a question, or the first run fails, [open a discussion](https://github.com/BrightbeamAI/chap/discussions).
