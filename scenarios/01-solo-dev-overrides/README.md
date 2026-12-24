# Scenario 1: the solo dev who cannot remember what they overrode

> Narrative: [`IN_PRACTICE.md` §1](../../IN_PRACTICE.md#1-the-solo-dev-who-cannot-remember-what-they-overrode)
> · Profiles: `core/1.0`, `review/1.0`, `audit-scitt/1.0` · No framework · good first issue

## The story

You ship to GitHub, and a code-review bot comments on every pull request.
You accept most of its comments, reject some and rewrite a few before you
merge. Three months in you have a vague sense that the bot is "pretty
good", but you could not tell a colleague which things it gets wrong.

With CHAP, every decision is an envelope on a hash-linked audit chain. When
you edit a comment before merging, you send a `decide.override` with the
diff, a one-line rationale and tags. Months later you can query everything
you overrode. If an entry is altered afterwards, the links that follow it
stop matching, and a chain head kept elsewhere shows whether the whole log
was rewritten.

## Run it

```bash
python3 scenario.py
```

The script needs only the standard library, and calls no network or
service. It uses an installed `chap-coordinator` if it finds one, and
otherwise the `coordinator-py` in this repository, so a fresh clone needs
no install. Outside a clone, run `pip install chap-coordinator` first.

### Two ways to run this scenario

| | [`scenario.py`](./scenario.py) | [`system/`](./system/) |
|---|---|---|
| What it is | The story, staged directly against the coordinator. | The story, wired into a real agent framework (Pydantic AI). |
| What it shows | What CHAP records, and how to verify and query it. | CHAP in the approval path of a real framework. |
| What it needs | The standard library. | `pip install chap-pydantic-ai "pydantic-ai-slim>=1.41"`, still offline, with no API key. |
| What to copy it for | A first scenario. | A complete system example. |

Start with `scenario.py`, then open [`system/`](./system/) to see the same
story inside an agent's run. The two make slightly different decisions,
because the system version treats each review as one action that needs
approval. Both reach the same finding, that most of your overrides correct
one false positive about framework signatures.

## What you will see

The script prints three things:

1. The first part checks whether the record can be trusted. It walks the
   hash chain as an auditor would, computing
   `sha256(JCS(record) || prev_hash)` for every entry, and confirms that
   the chain is intact. The record is the envelope, or the outcome and
   request of a refused call the coordinator recorded. Then it alters one
   past decision on a copy, and the check fails at the next entry. A
   spreadsheet has no such check.
2. The second reconstructs one override. PR-472 comes back out of the chain
   with the JSON Patch you applied, your rationale and your tags.
3. The third counts every override by tag. Three of the four correct the
   same false positive about framework signatures, so the next prompt you
   give the bot can name that pattern.

### Output shape

```
1. Is this record trustworthy?
   Audit entries on the chain: 43
   Chain verifies (hash-linked, intact): True
   If one decision were quietly edited: verifies = False (breaks at seq 18)

2. Three months later: what did I change on PR-472, and why?
   edit (JSON Patch): [{'op': 'replace', 'path': '/comments/0/severity', 'value': 'info'}]
   rationale:         Bot flags unused parameter on every event handler...
   tags:              ['false-positive', 'framework-pattern-misread']

3. Override Learning Report (wsp_my_reviews)
   Total overrides: 4
   By tag:
     false-positive             ###      3  (75.0%)
     framework-pattern-misread  ###      3  (75.0%)
     cosmetic-pref              #        1  (25.0%)
```

The sample is small, so the script finishes at once. In a workspace with
hundreds of decisions, the same three queries show what the bot gets wrong
most often.

## CHAP methods used

| Method | Role in the story |
|---|---|
| `workspace.create` | Open the workspace with `core/1.0`, `review/1.0` and `audit-scitt/1.0`, which turns on the hash chain. |
| `participant.join` | Join the developer (`human:me@local`) and the bot (`agent:cursor@local`). |
| `task.create` | Open a `code_review` task for a PR, assigned to the bot. |
| `task.update` | The bot reports `in_progress`. |
| `task.complete` | The bot records its review as the task's output artefact. |
| `review.request` | The bot asks the developer to review, addressed `to` the developer. |
| `decide.approve` / `decide.reject` / `decide.override` | The developer decides. An override carries `diff`, `rationale` and `tags`. |
| `audit.read` | Read the chain, verify its links, and filter it by method to find the overrides and the PR each one belongs to. |

Every scenario has to respect the authorisation rules. The developer joins
before they decide, and the review is addressed to them. A decision from a
non-member, or from a member who was not an addressed reviewer, is refused
(`-32011`).
