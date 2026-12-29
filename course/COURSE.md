# Learn CHAP

Twenty-six short films for engineers and developers who build systems in which people and AI agents do the same work
together. The first film begins with a bridge that somebody closed at ten past two in the morning. The last one ends
with a night train that is run from one small file. You need to be able to read code. You need to know nothing about CHAP.

CHAP is the [Collaborative Human-Agent Protocol](../README.md). It is open source, and
[brightbeam.works/chap](https://brightbeam.works/chap) introduces it.

## How to watch it

<!-- youtube -->
**[Watch them on YouTube](https://www.youtube.com/playlist?list=PLL-OXx5NEElM)**. New ones come out every day from Thursday 31 December 2026 until all twenty-six are there.
<!-- /youtube -->

Every film has a program in [`code/`](code/) that does what the film shows. Watch the film, read the program, run it, and
then do what it says under *Try this* at the end of the file.

```
cd code
pip install -r requirements.txt
python 01_bridge.py
```

That takes Python 3.10 or later. [`code/README.md`](code/README.md) has the way through all of them.

## What you can do at the end

- Say what a workspace, a participant, a task, a call and the log are for, and set one up.
- Choose between a review, a correction, a quick question, a handover, a vote and an emergency stop.
- Decide how far an agent may go alone, how much of its work to check, and what would change your mind.
- Design a workspace for a job, write it down on a page, and turn the page into a file that runs.
- Connect agents over MCP, A2A or a framework, and put a gate in front of your own code.
- Read the log to find what an agent keeps getting wrong, and find out whether the fix worked.

## The films

The stories follow one another. Somebody or something from each film turns up in the next.

### The idea

| | Film | Length | Where it happens | What it is about |
|---|---|---|---|---|
| 1 | Who closed the bridge? | 4:11 | A bridge in a storm | Why work that people and agents share needs one place and one record |
| 2 | Nine ships at first light | 4:10 | A harbour, the morning after | The parts: workspace, participants, tasks, calls, the coordinator, the log |
| 3 | Forty words by Friday | 3:36 | A museum | Your first workspace, in Python |

### The core

| | Film | Length | Where it happens | What it is about |
|---|---|---|---|---|
| 4 | User 4471 | 3:49 | A hospital ward | Names for people, agents and services, and what each of them may do |
| 5 | The last two seats | 3:24 | An airport in the fog | What a call looks like, what comes back, and how to send it twice safely |
| 6 | Shot forty-two | 3:17 | A film studio | The life of a task, from created to completed, declined, cancelled or superseded |
| 7 | Four thousand tomato plants | 3:22 | A greenhouse on the coldest night of the year | Reading the log to find out what an agent knew when it decided |

### Working together

| | Film | Length | Where it happens | What it is about |
|---|---|---|---|---|
| 8 | Elsa's lamp | 3:29 | A lamp shop | Asking for a review, and who may give it |
| 9 | Ten minutes to print | 3:23 | A newspaper | Correcting an agent's work, with the reason and a label you can count |
| 10 | A ring on the retina | 3:25 | An eye clinic | An agent that cannot tell, and a person who should not decide |
| 11 | How do you spell Siobhán? | 3:08 | Live television | A quick question with a time limit, and what happens when nobody answers |
| 12 | Halfway down a hill on Mars | 3:10 | The control room of a rover | Handing work over so that it always belongs to somebody |
| 13 | One clear night in ten | 3:41 | An observatory | A vote, and the reason of the one who said no |

### Staying in control

| | Film | Length | Where it happens | What it is about |
|---|---|---|---|---|
| 14 | Eleven red lights | 3:42 | A city's traffic lights | Shadow, trial and production, with a ceiling that somebody has to raise |
| 15 | Two euros fifty | 3:37 | A printing works | Pausing an agent, cancelling and replacing its work, and going back to Monday |
| 16 | A tree through the roof | 3:19 | An insurance office | How much to check, by how much it matters and how sure the agent is |
| 17 | One nought too many | 3:20 | A warehouse | Signatures, and what they catch |
| 18 | Nine degrees | 3:35 | A vaccine store | A log in which nobody can quietly change a figure |

### Designing a workspace

| | Film | Length | Where it happens | What it is about |
|---|---|---|---|---|
| 19 | What to leave behind | 3:09 | A mountain | Choosing the profiles you need, and adding one later |
| 20 | The last kitchen on the list | 3:17 | A food bank | Five questions that make a design |
| 21 | Eight rooms | 3:24 | Every place so far | The kinds of workspace, and what each of them needs |
| 22 | Turbine thirty-one | 3:09 | A wind farm | A licence for what an agent may do alone, and what ends it |

### Building for real

| | Film | Length | Where it happens | What it is about |
|---|---|---|---|---|
| 23 | Fourteen people and no beds | 2:54 | A band on tour | Bringing in the agents you have, over MCP, A2A or a bridge |
| 24 | One second | 3:19 | The lift of an opera house | A gate in front of your code, and two people for the lines that can hurt somebody |
| 25 | Forty kilometres the wrong way | 3:39 | A reserve with wild dogs | Finding what an agent keeps getting wrong, and mending it |
| 26 | The night train | 4:19 | A train that stops at the bridge from film 1 | The whole desk, from one small file |

## The same shape means the same thing in every film

| What you see | What it stands for |
|---|---|
| An orange glass cube with a light and turning rings | An AI agent |
| A photograph of somebody, or a round portrait | A person |
| A tall slab of pale-blue glass | A service, which is ordinary software |
| A gold line round a place | The workspace |
| A label with a name on it, such as `human:ana` or `agent:berth` | How a call says who it comes from |
| A counter with nobody behind it. A slip of paper is handed in, looked at twice and stamped | The coordinator, and a call that it accepts or refuses |
| A page in a logbook | The log |

Words on the screen are light on a photograph and dark on paper. Orange is for what the agent says and does, and for the
one word to remember.

Each film also has a drawing of its own that grows while the story is told, such as the sea chart in film 2.

## What will age

CHAP is still before version 1.0, so names of methods and fields may change. The films explain the idea first and name
the call second, and they leave out field lists, limits and version numbers. The code was run with version 0.3.6.

## What is true and what is made up

The people, the companies and the figures in the stories are made up. The photographs of them, the shots that move, the
lines they say and the music were made with generative models. The narrator's voice is a model of Arsalan Shahid's own
voice. These things are real:

- **Film 10.** A ring on the retina and a shadow beside it can go with a tear that needs treating quickly.
  [EyeWiki on retinal tears](https://eyewiki.org/Horseshoe_or_Flap_Tear)
- **Film 12.** In nine hospitals a set way of handing patients over was followed by 23 percent fewer medical errors.
  [Starmer and others, New England Journal of Medicine, 2014](https://pubmed.ncbi.nlm.nih.gov/25372088/). Rovers do stop by
  themselves when their wheels slip. [NASA JPL](https://www.jpl.nasa.gov/images/pia26514-view-of-rover-driving-software-during-a-slippery-drive)
- **Film 15.** A Bible printed in London in 1631 left the word "not" out of a commandment.
  [The Wicked Bible](https://en.wikipedia.org/wiki/Wicked_Bible)
- **Film 17.** In December 2005 a trader in Tokyo offered 610,000 shares at one yen each, and meant one share at 610,000 yen.
  [NBC News](https://www.nbcnews.com/news/amp/wbna10394551)
- **Film 18.** A company called Surety has printed the fingerprint of its records in the New York Times every week since 1995.
  [Vice](https://www.vice.com/en/article/what-was-the-first-blockchain/). Vaccines are kept between two and eight degrees.
  [Virginia Department of Health](https://vdh.virginia.gov/content/uploads/sites/11/2024/05/Vaccine-Temperature-Excursion-Protocol.pdf)
- **Film 24.** The American rules ask for lift doors to stay open for at least three seconds.
  [US Access Board](https://www.access-board.gov/ada/guides/chapter-4-elevators-and-platform-lifts/)
- **Film 25.** There are about seven thousand African wild dogs left, and wire snares kill many of them.
  [National Geographic](https://www.nationalgeographic.com/animals/article/african-wild-dogs-snares-poaching)
