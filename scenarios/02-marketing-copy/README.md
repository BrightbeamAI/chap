# Scenario 2: marketing copy with one drafter and one editor

> Narrative: [`IN_PRACTICE.md` §2](../../IN_PRACTICE.md#2-marketing-copy-with-one-drafter-and-one-editor)
> · Profiles: `core/1.0`, `review/1.0`, `audit-scitt/1.0` · No framework · good first issue

## The story

A two-person marketing team adds an agent that turns a client's brief into
a first draft. The editor edits and approves each draft before it ships.
The agent's drafts are fine, but the editor keeps making the same kinds of
edit, softening corporate openers most of all. Every Friday the team
retunes the prompt from memory.

With CHAP, each brief is a task and the agent's first draft is an artefact.
Each revision the editor makes is a `decide.override` with the diff, a
one-line rationale and tags from a short list the team has agreed. After
two months a query shows what the editor keeps fixing. Most of the edits
are to the opener, so the next prompt bans those patterns by name.

## Run it

```bash
python3 scenario.py
```

The script needs only the standard library, and calls no network or
service. It uses an installed `chap-coordinator` if it finds one, and
otherwise the `coordinator-py` in this repository, so a fresh clone needs
no install. Outside a clone, run `pip install chap-coordinator` first.

## What you will see

The script prints three things:

1. The first part checks whether the record can be trusted. It walks the
   hash chain as an auditor would, computing
   `sha256(JCS(record) || prev_hash)` for every entry, and confirms that
   the chain is intact. The record is the envelope, or the outcome and
   request of a refused call the coordinator recorded. Then it alters one
   past decision on a copy, and the check fails at the next entry. For
   each piece of copy that shipped, the chain names the editor who
   approved it.
2. The second reconstructs one edit. The ACME brief comes back out of the
   chain with the JSON Patch the editor applied to the opener, the
   rationale and the tags.
3. The third counts every override by tag. `opener-rewritten` is on five of
   the eight, so the next prompt revision names those opener patterns.

### Output shape

```
1. Is this record trustworthy?
   Audit entries on the chain: 58
   Chain verifies (hash-linked, intact): True
   If one decision were quietly edited: verifies = False (breaks at seq 33)

2. Two months later: what did the editor change on the ACME brief?
   edit (JSON Patch): [{'op': 'replace', 'path': '/sections/0/text', 'value': "We help teams ship faster. Here's how."}]
   rationale:         Opener was generic corporate boilerplate.
   tags:              ['opener-rewritten', 'tone-corporate-to-warm']

3. Override Learning Report (wsp_marketing)
   Total overrides: 8
   By tag:
     opener-rewritten        #####    5  (62.5%)
     tone-corporate-to-warm  ##       2  (25.0%)
     passive-to-active       ##       2  (25.0%)
     cliche-cut              ##       2  (25.0%)
```

The sample is small, so the script finishes at once. In a workspace with
hundreds of briefs, the same three queries show which edit comes up most.

## CHAP methods used

| Method | Role in the story |
|---|---|
| `workspace.create` | Open the workspace with `core/1.0`, `review/1.0` and `audit-scitt/1.0`, which turns on the hash chain. |
| `participant.join` | Join the editor (`human:editor@studio.com`) and the agent (`agent:copybot@studio.com`). |
| `task.create` | Open a `copy_draft` task for a brief, assigned to the agent. |
| `task.update` | The agent reports `in_progress`. |
| `task.complete` | The agent records its first draft as the task's output artefact. |
| `review.request` | The agent asks the editor to review, addressed `to` the editor. |
| `decide.approve` / `decide.reject` / `decide.override` | The editor decides. An override carries `diff`, `rationale` and `tags`. |
| `audit.read` | Read the chain, verify its links, and filter it to `decide.override` and `review.request`. |

Every scenario has to respect the authorisation rules. The editor joins
before they decide, and the review is addressed to them. A decision from a
non-member, or from a member who was not an addressed reviewer, is refused
(`-32011`).
