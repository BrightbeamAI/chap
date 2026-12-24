# Methods

These are the statistics in `chap_analytics.stats`, `chap_analytics.graph` and
`chap_analytics.models`, with what each one computes, what it assumes, the
minimum it asks for, and how to read it.

A rate comes back as a tidy DataFrame with one row per group, which holds the
estimate, its Wilson interval and the count behind it. Some functions return
counts without an interval (`outcomes`, `tags`, `patch_paths`, `abstentions`),
and some return one row per item (`latency`, `sequential`, `cusum`). Where an
estimate has a minimum, the frame carries a `sufficient` flag, and its
`attrs["minimum"]` records the count the flag was judged against. Arguments
after the `*` in a signature are keyword-only. A function that lacks the data
to say anything returns its columns and no rows.

The population for every rate is the decided task, which is one whose last
review pass ended in a reviewer's approve, override, reject or abstain. Tasks
that were escalated, cancelled, superseded, declined by their assignee,
completed without a settling decision or are still open sit outside the
denominator, and `outcomes()` counts them so the denominator is visible. A task
sent back for revision and reviewed again is one task with two review passes,
and its outcome reads from the decision that settled the last pass.

From chap-coordinator 0.3.5, a task that has held a review completes only
through a decision, and completing it again opens a new pass, as it does on a
task that requires review. Before 0.3.5 the same completion finished the task,
and the log reads the same either way. The projection, which replays the log
into tables, opens the new pass when a decision or an acknowledgement on it
follows, or when the state read with the log shows the task under review.
Otherwise it reads the completion as the end of the task, as a log from before
0.3.5 means it.

## Rates

`rates(f, by=None, *, minimum=10)` gives the approval, override, rejection and
abstention shares among decided tasks, each with a 95% Wilson score interval.
The Wilson interval is used throughout because it behaves at small counts and
at rates near 0 and 1, where the normal approximation gives intervals that
cross the boundaries. `by` groups on a column of `tasks` (`kind`, `assignee`,
`mode`, `criticality`, `risk_tier`) or on `reviewer`, the reviewer who settled
the task. A tag labels a correction, so `tags()` reports tags separately, with
the share of overrides carrying each one.

`rates_over_time(f, freq="W", by=None, *, minimum=10, when="settled_at")` gives
the same shares per calendar period, bucketed on the time the task settled.
`freq` is a pandas offset alias, such as `D`, `W` or `MS`. A bucket with fewer
than ten decided tasks is flagged insufficient and drawn anyway, and the
interval band shows how little it pins down.

`refine_reverse(f, by=None, *, minimum=10)` gives the share of overrides whose
`intent_preserved` flag says the reviewer kept the agent's decision and
improved its expression, against the share that reversed it. The share is
computed over overrides where the flag was stated, and `unstated` counts the
rest. A high reversing share points at the policy or the model, and a high
refining share at wording and format.

## Where corrections land

`patch_paths(f, by="task_kind", *, top=None, depth="top_path")` counts, for
each group, how many overrides touched each part of the artefact, from the RFC
6902 operations on the override. An override touching a path twice counts once.
`share` is the fraction of the group's overrides that touched the path, so it
reads as "N in ten corrections of this kind edit the reply". `depth="path"`
uses the full JSON Pointer.

`path_rationales(f, path=None, kind=None)` lists the overrides behind one cell
of the heatmap, with who corrected what and the rationale they gave.

## Calibration

`calibration(f, bins=10, *, minimum=30)` returns the reliability table. It sets
reported confidence, parsed from `routing_hints.confidence` or the confidence
on `task.complete`, against the share of tasks reviewers accepted as drafted.
Each confidence bin has a row with the count, the mean reported confidence, the
observed acceptance and its Wilson interval. Abstentions are set aside because
they are neither acceptance nor correction. `attrs` carry `n`, `ece`, `brier`,
`sufficient` and `minimum`, and `calibration_summary` returns the same as a
dict.

Expected calibration error (`ece`) is the count-weighted mean absolute gap
between each bin's mean confidence and its observed acceptance. The Brier score
is the mean squared difference between the reported confidence and the
accept-or-not outcome, so it rewards both calibration and resolution. An agent
whose reported confidence carries no information has a flat reliability curve
at the overall acceptance rate, and an expected calibration error equal to the
average gap between its confidence and that rate. Thirty decided tasks with a
confidence is the minimum for the flag, and the curve needs more than that
before individual bins mean much, so the chart drops bins with fewer than five
tasks.

## Time to decision

`latency(f)` returns one row per review pass on a task that was decided or is
still open, with when the pass opened, how long until its first decision, and
whether it is still open. An open pass is measured to the end of the chain and
marked `event=False`, so an estimate can count it as censored. Passes on tasks
that were escalated, cancelled or superseded before a decision are outside this
table.

Where the log records `review.acknowledge`, sent as a reviewer opens a review,
`acknowledged_at` is the first such call in the pass, and the wait splits in
two. `time_to_open_s` runs from the request to that opening, and
`time_to_decide_s` from the opening to the first decision, which tells a review
that sat unseen from one a reviewer took a long time over. The decisions table
carries the same split for each decision's reviewer. Coordinators before 0.3.5
record no acknowledgements, and these columns are null on their logs.

A framework bridge can record a decision a person made in an interface outside
CHAP, and the time of that entry measures no review. `latency` marks the pass
`bridge-record` in `via`, and `survival`, `latency_by` and the latency brief
leave it out.

`survival(f, by=None)` gives the Kaplan-Meier estimate of the share of reviews
still waiting after each duration, with open reviews censored. Dropping the
open reviews flatters every latency figure, because the reviews that take
longest are the ones most likely to be open when the chain is read. `low` and
`high` are Greenwood 95% bounds. The curve's median is the time by which half
of reviews have been decided, counting the ones still waiting.

`latency_by(f, by="reviewer", *, minimum=5)` gives the count, median, 90th
percentile and mean time to first decision per group, on decided passes, with
the number of passes still open beside them. An open pass has no reviewer yet,
so with `by="reviewer"` the open passes share one row with no name. Group by
`task_kind` or `assignee` to see where they wait. Read the median and the 90th
percentile together, since a short median with a long tail is a queue with
occasional stalls, which is a different problem from a slow reviewer.

`open_queue(f)` lists the reviews still waiting, oldest first, with their age
at the end of the chain and, where the log records it, when a reviewer opened
them.

## Promotion readiness

`promotion(f, threshold=0.10, by="assignee", *, mode=None, prior=(1, 1), credible=0.90, minimum=20, counting="reversing")`
says whether an agent's rate of substantive correction is under a threshold.
`mode` restricts the tasks to one mode, so a trial agent is judged on its trial
work. `counting="reversing"` counts overrides with `intent_preserved` False
plus rejections, and `"changed"` counts every override and rejection. With a
Beta(a, b) prior, the posterior over the true rate after k corrections in n
decided tasks is Beta(a + k, b + n - k). The table gives its mean, a credible
interval and `p_below_threshold`, the posterior probability that the true rate
is under the threshold.

That probability is meaningful at any n. Twelve decisions give a wide posterior
and a number near the prior, and the reader sees both. `sufficient` marks
groups with at least twenty decided tasks, so the reader knows how much of the
number is prior. The default prior is uniform, and a workspace with a history
can pass the counts from a previous quarter as the prior.

`sequential(f, p0, p1, *, alpha=0.05, beta=0.20, by="assignee", counting="reversing")`
runs Wald's sequential probability ratio test on the same rate, task by task in
time order. `p0` is the rate an agent may run at and `p1` the rate that should
stop a promotion. `alpha` is the chance of holding a good agent and `beta` the
chance of promoting a bad one. Each row carries the cumulative log-likelihood
ratio and a verdict, which is `promote` once the ratio crosses the lower bound,
`hold` once it crosses the upper, and `continue` between. The test stops at its
first crossing and nothing after it counts, so the chart draws the line to that
point and labels it. The verdict in the last row is the current state of the
test.

The test answers a two-point question, `p0` against `p1`. It can promote an
agent whose true rate sits between them when the posterior above still shows a
fair chance of being over the threshold, so read the two together.

## Reviewer agreement

`agreement(f, *, minimum=10)` gives Fleiss' kappa over review passes where two
or more reviewers decided the same artefact, on accept against change (override
or reject), with abstentions left out. Fleiss' statistic assumes the same
number of raters on every subject, so passes are grouped by how many reviewers
decided them and one row is returned per group size.

Under `quorum:N` and `all_approve`, the review rules that ask more than one
reviewer to approve, a pass stays open for a second decision only while the
earlier reviewers approve, and an override or a rejection ends it. So the
passes compared here are the ones a first reviewer accepted, and kappa measures
how often the next reviewer agreed with an acceptance. When almost every shared
pass is an acceptance, observed agreement is high and kappa is low, because
kappa discounts the agreement expected from the base rate and there is little
disagreement left to measure. Where every decision is the same, kappa has no
value. The brief says so in both cases.

`vote_agreement()` computes the same statistic over the yea and nay votes in
deliberations, where one nay does not keep the others from voting. A voter can
read the earlier votes in the log, so the votes are only as independent as the
workspace keeps them.

`pairwise_agreement(f, *, minimum=10)` gives Cohen's kappa for each pair of
reviewers over the passes both decided, with one row per pair. The agreement
matrix in the report is drawn from it.

`abstentions(f, by="task_kind")` counts abstentions by their stated category
and group, with each group's decided count for scale. A cluster of abstentions
on one kind of task is a gap in reviewer coverage.

## Questions and handoffs

`whispers(f, by="asker", *, minimum=5)` gives how often agents ask, how often
the question lapses, and how fast an answer comes. The lapse rate carries a
Wilson interval over whispers that reached a resolution (answered or lapsed),
and pending ones are counted apart. When no answer arrives by the deadline, the
question lapses. Its default then stands and the agent goes on with it, unless
a late answer comes in before the coordinator's lapse check, which counts as a
lapse too. So a high lapse rate is a finding about the task inputs or the
routing of questions. The brief treats a lapse rate above a quarter as high.

`handoffs(f, by="recipient", *, minimum=5)` gives the acceptance rate per
recipient (or per proposer with `by="proposer"`), with a Wilson interval over
resolved handoffs, and the median time to a resolution.

## Chain assurance

`assurance(f, freq="D")` gives, per period, how many entries the chain holds,
accepted calls and recorded refusals together, and the share that are
hash-linked (`prev_hash` present), signed (the call carried a `sig`), and
covered by a recorded `audit.submit_to_scitt` range. SCITT is the IETF's
transparency-log architecture (Supply Chain Integrity, Transparency and Trust).

The three columns record what the chain carries, and do not verify a hash,
check a signature or fetch a receipt. You can check a hash-linked entry against
the one before it, and a signed entry against its sender's key. Submitted
entries were sent to a transparency log, and the receipts live outside the
chain. From 0.3.0 a coordinator keeps no submission on its log. Where the log
holds none, the brief and the report say so, and the chart leaves the submitted
share out.

## Drift

`cusum(f, *, target=None, shift=0.10, false_alarm_runs=1000, baseline=100, by=None, seed=0)`
runs a Bernoulli CUSUM on whether each decided task was changed, in time order.
`target` is the rate the process is believed to run at, and when unset it is
the rate over the first `baseline` decided tasks. The function holds it between
2% and 98%. `shift` is the rise the chart is tuned to catch, so the alternative
is `target + shift`. The decision interval is chosen by simulation so that,
when the rate has not moved, the average run between false alarms is near
`false_alarm_runs` tasks. It is the smallest interval on a 0.25 grid whose
simulated average run reaches that number. The result has one row per decided
task with the statistic, the interval and `alarm` where it was crossed, and the
statistic resets after an alarm.

The chart is tuned to one size of shift, so it catches a smaller rise later and
a larger one sooner. The baseline is the first hundred tasks, so a workspace
whose first hundred tasks were unusual should pass `target` explicitly.

## The graph

[`graph.md`](graph.md) describes the functions in `chap_analytics.graph`. These
four compute statistics.

`centrality(f)` gives, per participant, in and out degree (distinct
counterparts), weighted in and out (work items) and betweenness on the
collaboration graph. Betweenness is Brandes' algorithm over shortest paths on
the directed graph, counting hops and leaving weights out. It is high for
whoever sits between others' work.

`concentration(f, *, minimum=10)` gives, for each assignee, the top reviewer's
share of its decisions and the Herfindahl index over reviewers. An index of 1.0
means one reviewer decides everything, and with three reviewers sharing evenly
it is 0.33.

`coverage(f)` says, for each task whose work went out (approved, overridden,
completed after rejection, completed bypassing review, completed without
review), whether a person was on its path, because they decided on the task or
on a task it superseded, or did the work. `attrs` carry `shipped`, `covered`,
`share` and the uncovered task ids.

`duties(f)` lists where one actor held two roles that should be separate
(`self_review`, `delegator_review` and `self_handoff`), and each decision an
agent or a service made (`agent_decided`).

## Models

`models.reviewer_severity(f, *, minimum_decisions=30, minimum_reviewers=2, minimum_per_unit=5, l2=1.0, iterations=2000, learning_rate=0.05)`
tells a strict reviewer from one who is seeing weak work. With several
reviewers deciding on several agents, it fits one parameter per agent (quality)
and one per reviewer (severity) so that

    P(accepted as drafted) = sigmoid(quality[agent] - severity[reviewer] + baseline)

which is a Rasch-style logistic model. The fit is penalised maximum likelihood
in numpy. The L2 penalty keeps a reviewer or agent with few decisions near
zero, where the fit alone could run to infinity, and the `thin` column marks
the units that rest on fewer than `minimum_per_unit` decisions. Each estimate
carries an approximate standard error from the diagonal of the penalised
observed information, which leaves out the correlation between a reviewer's and
an agent's estimates. Each group is identified relative to its mean, so a
severity of +1.0 is one log-odds unit stricter than the average reviewer on
this chain.

Below thirty decisions, or with one reviewer, the function declines to fit and
`attrs["reason"]` says why. The model separates severity from quality only
where reviewers overlap on agents. Where each reviewer sees one agent, the
estimates are formally identified by the penalty alone, and neither the `thin`
flags nor the standard errors show it. Check for overlap first, with
`graph.collaboration(f)`.

## Conventions

Intervals are 95% unless named otherwise, and the promotion posterior uses a
90% credible interval by default. Durations are in seconds in the tables. The
survival and latency charts show hours, and the other charts say the unit in
their tooltips. Every function is deterministic for its inputs, and the CUSUM's
simulated decision interval takes a seed.
