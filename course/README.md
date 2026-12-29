<p align="center">
  <img src="cover.jpg" alt="Learn CHAP, 26 short films about people and AI agents at work. A ranger in a tent goes through photographs of animals. Beside her stands her agent, a glass cube with a light in it, and one line is drawn round both of them." width="100%">
</p>

# Learn CHAP

Twenty-six short films for engineers and developers who build systems in which people and AI agents do the same work.

In the first one, somebody has closed a bridge at ten past two in the morning, and an ambulance has had to go the long
way round. Six weeks later a letter asks who decided that, and why. The answer takes eight days and says very little. In
the last one, a night train waits at the same bridge, and all of it is on the log before anybody asks.

## Why the films are about people

CHAP is the [Collaborative Human-Agent Protocol](../README.md), an open protocol for work that
people and agents share. It brings the people into that work. They can ask for something, look at what an agent has
done, change it, say no, hand it on, and see later what happened and why. That gives them reasons to trust the agents
they work with, and the confidence to let them do more.

A diagram can show how the messages travel. It takes a story to show why anybody would want them. So every film goes to
a place where people work, a hospital ward, a lamp shop, an observatory, a mountain, and somebody there has a decision
to make.

## Watch

<!-- youtube -->
**[Watch them on YouTube](https://www.youtube.com/playlist?list=PLL-OXx5NEElM)**. New ones come out every day from Thursday 31 December 2026 until all twenty-six are there.
<!-- /youtube -->

The stories follow one another, and somebody or something from each film turns up in the next. You need to be able to
read code. You need to know nothing about CHAP.

| | Film | Length | What it is about | Its program |
|---|---|---|---|---|
| | **The idea** | | | |
| 1 | Who closed the bridge? | 4:11 | Why work that people and agents share needs one place and one record | [`01_bridge.py`](code/01_bridge.py) |
| 2 | Nine ships at first light | 4:10 | The parts: workspace, participants, tasks, calls, the coordinator, the log | [`02_harbour.py`](code/02_harbour.py) |
| 3 | Forty words by Friday | 3:36 | Your first workspace, in Python | [`03_museum.py`](code/03_museum.py) |
| | **The core** | | | |
| 4 | User 4471 | 3:49 | Names for people, agents and services, and what each of them may do | [`04_ward.py`](code/04_ward.py) |
| 5 | The last two seats | 3:24 | What a call looks like, what comes back, and how to send it twice safely | [`05_airport.py`](code/05_airport.py) |
| 6 | Shot forty-two | 3:17 | The life of a task, from created to completed, declined, cancelled or superseded | [`06_film_studio.py`](code/06_film_studio.py) |
| 7 | Four thousand tomato plants | 3:22 | Reading the log to find out what an agent knew when it decided | [`07_greenhouse.py`](code/07_greenhouse.py) |
| | **Working together** | | | |
| 8 | Elsa's lamp | 3:29 | Asking for a review, and who may give it | [`08_lamp_shop.py`](code/08_lamp_shop.py) |
| 9 | Ten minutes to print | 3:23 | Correcting an agent's work, with the reason and a label you can count | [`09_newsroom.py`](code/09_newsroom.py) |
| 10 | A ring on the retina | 3:25 | An agent that cannot tell, and a person who should not decide | [`10_eye_clinic.py`](code/10_eye_clinic.py) |
| 11 | How do you spell Siobhán? | 3:08 | A quick question with a time limit, and what happens when nobody answers | [`11_live_tv.py`](code/11_live_tv.py) |
| 12 | Halfway down a hill on Mars | 3:10 | Handing work over so that it always belongs to somebody | [`12_mission_control.py`](code/12_mission_control.py) |
| 13 | One clear night in ten | 3:41 | A vote, and the reason of the one who said no | [`13_observatory.py`](code/13_observatory.py) |
| | **Staying in control** | | | |
| 14 | Eleven red lights | 3:42 | Shadow, trial and production, with a ceiling that somebody has to raise | [`14_traffic.py`](code/14_traffic.py) |
| 15 | Two euros fifty | 3:37 | Pausing an agent, cancelling and replacing its work, and going back to Monday | [`15_print_works.py`](code/15_print_works.py) |
| 16 | A tree through the roof | 3:19 | How much to check, by how much it matters and how sure the agent is | [`16_storm_claims.py`](code/16_storm_claims.py) |
| 17 | One nought too many | 3:20 | Signatures, and what they catch | [`17_sealed_order.py`](code/17_sealed_order.py) |
| 18 | Nine degrees | 3:35 | A log in which nobody can quietly change a figure | [`18_vaccine_log.py`](code/18_vaccine_log.py) |
| | **Designing a workspace** | | | |
| 19 | What to leave behind | 3:09 | Choosing the profiles you need, and adding one later | [`19_base_camp.py`](code/19_base_camp.py) |
| 20 | The last kitchen on the list | 3:17 | Five questions that make a design | [`20_food_bank.py`](code/20_food_bank.py), [`food_bank.json`](code/food_bank.json) |
| 21 | Eight rooms | 3:24 | The kinds of workspace, and what each of them needs | [`21_eight_rooms.py`](code/21_eight_rooms.py) |
| 22 | Turbine thirty-one | 3:09 | A licence for what an agent may do alone, and what ends it | [`22_wind_farm.py`](code/22_wind_farm.py) |
| | **Building for real** | | | |
| 23 | Fourteen people and no beds | 2:54 | Bringing in the agents you have, over MCP, A2A or a bridge | [`23_tour.mjs`](code/23_tour.mjs), [`23_tour.py`](code/23_tour.py) |
| 24 | One second | 3:19 | A gate in front of your code, and two people for the lines that can hurt somebody | [`24_lift_doors.mjs`](code/24_lift_doors.mjs) |
| 25 | Forty kilometres the wrong way | 3:39 | Finding what an agent keeps getting wrong, and mending it | [`25_wild_dogs.py`](code/25_wild_dogs.py) |
| 26 | The night train | 4:19 | The whole desk, from one small file | [`26_night_train.py`](code/26_night_train.py), [`night_train.json`](code/night_train.json) |

[COURSE.md](COURSE.md) says where each of them happens, what you can do at the end, and what the drawings mean.

## Run the code

Every film has a program in [`code/`](code/) that does what the film shows. It runs on your own machine, without a model
and without a key.

```
git clone https://github.com/BrightbeamAI/chap.git
cd chap/course/code
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
python 01_bridge.py
```

That takes Python 3.10 or later. Two of the programs, for films 23 and 24, are in JavaScript and take Node.js 22 or later.

Each program goes in numbered steps and prints what happens in each of them. Put `--wire` behind it, and most of them
show you every message as it travels. At the end of the file there is something to try. [`code/README.md`](code/README.md) is the way
through all of them, with one call up close, the states of a task, and where you meet each of the 41 calls.

## How the films are made

A film is a script, a folder of photographs, a list of shots and a list of sounds. The voice is the clock: every word of
it has a time, and every picture, every stroke of a drawing and every sound is placed on a word. The drawings are made
by code, so a sentence can be changed and the film follows.

The recordings, pictures and sounds of all the films come to about 600 MB, so they aren't in this repository.

## What is made up, and what is real

The people, the companies and the figures in the stories are made up. The pictures of them, the lines they say and the
music were made with generative models, and nobody in the pictures is a real person. The narrator's voice is a model of
Arsalan Shahid's own voice. Some of the stories lean on things that did happen, and
[COURSE.md](COURSE.md#what-is-true-and-what-is-made-up) gives the sources. The code is real, and was run with version
0.3.6 of CHAP. CHAP is still before version 1.0, so the names of calls and fields may change after that.

## If something is wrong

[Open an issue](https://github.com/BrightbeamAI/chap/issues) and say which film it is and at what minute, or which file.
Questions are welcome in the [discussions](https://github.com/BrightbeamAI/chap/discussions).

## Licence

The code is under the [Apache License 2.0](../LICENSE). The scripts, texts, pictures and films are under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): use them and change them as you like, and name The CHAP
Authors. That licence does not cover a person's voice, so please do not make a model of the narrator's voice from the
films. [NOTICE](NOTICE) lists the fonts, icons and sounds that others made, each with its own licence.
