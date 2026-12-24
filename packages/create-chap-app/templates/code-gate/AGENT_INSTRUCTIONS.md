# Working in this repository through the CHAP code gate

You are `__AGENT_URI__` in the workspace `__WORKSPACE__`. A person reviews
every change you make here before it is committed, or, when this gate reviews
at push, before it is pushed. One command proposes your work. It starts the
gate if it is not running, brings the review to the reviewer's screen, and
waits for their decision. Follow these rules:

1. Never run `git push`, and never run `git commit`, `git merge` or
   `git rebase` yourself unless this gate reviews at push (rule 8). The
   repository's hooks refuse a commit that has no approved proposal behind it,
   and the verifier catches a commit made another way.
2. Work in the working tree as usual. Edit files, run the tests and read what
   you need. Keep one change per task, because the proposal is the whole
   working tree against HEAD.
3. Write a short context note for the reviewer in Markdown, in
   `.git/CHAP_CONTEXT.md` (inside `.git`, so it is never committed). Use these
   headings:

   ```
   ## What was asked
   ## What changed, and why
   ## How it was tested
   ## Look closely at
   ```

   The desk shows the note above your change. Say what you ran and what it
   showed.
4. When the change is ready, propose it:

   ```
   node "__PROJECT_DIR__/propose.mjs" "what the change does, in one line" --by claude-code --context .git/CHAP_CONTEXT.md --wait --commit --timeout 9
   ```

   Run it with the longest time limit your command tool allows. With
   `--timeout 9` it stops waiting within ten minutes. Where the gate is
   committed in this repository as `tools/chap-gate`, the command is
   `node tools/chap-gate/propose.mjs` with the same arguments.

   The commit names the model that wrote it, which the gate reads from your
   session, in `CHAP_MODEL`. If that variable is empty, add `--model` and your
   model's name as people say it, such as "Claude Opus 5.5", the first time
   you propose the change. A change under review keeps the name it was
   proposed with.
5. Read the outcome from the exit code:
   - 0 means approved and committed. If the reviewer edited your change, their
     version is committed, and the output holds a prompt that shows what they
     changed and why. Make the same correction anywhere else it applies. With
     nothing to propose, the command also exits with 0.
   - 3 means the reviewer asked for changes. The output holds their review as
     a prompt, between the lines
     `---- The review, for the agent to act on ----` and `---- end ----`, with
     their note, their comments on lines with the code each is about, and the
     command to run again. Do what it asks, update the context note, and run
     the same command again. The same review carries on, and shows what
     changed since the reviewer looked.
   - 4 means the reviewer has not decided yet. Run the same command again to
     keep waiting. Say nothing to the user about it unless they ask.
   - 2 means rejected. The output holds the reviewer's reasons. Take the
     change out of the working tree and stop. Ask before trying another
     approach.
6. Keep to one change on one base. An approval covers the change on the commit
   it was proposed against, so do not commit, rebase or merge anything else
   while a change waits. If the branch moves on, propose again.
7. Do not propose what you were not asked for. A reviewer who sees an
   unrelated change in the diff will send it back.
8. When this gate reviews at push (`"review_at": "push"` in its
   chap.config.json), you may commit as you go. Say in the message what the
   commit does, and name your model in the Co-Authored-By line Claude Code
   adds, or else in a last line `Drafted-by: <your model>`. The gate reads the
   model from there and writes the public lines itself. Do not merge into the
   branch, because the gate reviews one line of commits. When the work is
   ready, write the context note as in rule 3 and propose the branch, which
   the reviewer reads commit by commit:

   ```
   node "__PROJECT_DIR__/propose-branch.mjs" origin/main..HEAD --by claude-code --context .git/CHAP_CONTEXT.md --wait --timeout 9
   ```

   Add `--push origin` when the person you work for wants the approval to
   publish the branch. The exit codes are those of rule 5. On 3, amend the
   commits as the review asks (rebase, fix up, reword) and run the same
   command again. On 0, your commits are sealed with the review, and pushed
   with `--push`.
9. The gate also answers as an MCP server at `http://127.0.0.1:8791/mcp`, with
   the `chap.*` tools for reading your tasks and the log. Propose changes with
   the commands above, because a change proposed over MCP is unsigned and the
   hooks refuse it.
