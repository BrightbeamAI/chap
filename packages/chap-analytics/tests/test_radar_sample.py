"""
The Intelligence Radar sample, and the planted events its ledgers have to find.

Six months against a real coordinator: a contribution review whose guidance
changes in July, a model behind contributors' assistants that changes in
September and is withdrawn in October, and one reviewer stricter than the
rest. Each test reads a planted event back out of the ledgers, and the main
events are read on more than one seed.
"""
from __future__ import annotations

import os

import pytest

pd = pytest.importorskip("pandas")
pytest.importorskip("chap_coordinator", reason="the sample drives a real coordinator")

from chap_analytics import _radar, from_sqlite, frames, ledgers, sample  # noqa: E402

T = sample.RADAR_TIMELINE


def has(tag):
    return lambda tags: tag in tags


@pytest.fixture(scope="module")
def chain():
    return sample.intelligence_radar()


@pytest.fixture(scope="module")
def L(chain):
    return ledgers.extract(chain, ledgers.RADAR)


def in_the_work(L):
    return L.decision[~L.decision["on_change"]]


def test_the_sample_is_six_months_of_work(chain, L):
    assert 12_000 <= len(chain.events) <= 18_000
    assert L.decision["ts"].min() < pd.Timestamp("2026-06-08", tz="UTC")
    assert L.decision["ts"].max() > pd.Timestamp("2026-11-20", tz="UTC")
    for name, df in L:
        assert len(df) > 50, name


def test_every_row_verifies_against_the_chain(L):
    assert L.verify()["ok"].all()


def test_the_clock_runs_through_every_event(chain):
    stamps = pd.to_datetime(pd.Series([e["envelope"]["params"]["ts"] for e in chain.events
                                       if e.get("envelope") and "ts" in e["envelope"]["params"]]))
    assert (stamps.diff().dropna() >= pd.Timedelta(0)).all()
    assert stamps.diff().max() < pd.Timedelta(hours=72)


@pytest.mark.parametrize("seed", [7, 1, 3])
def test_the_planted_events_hold_on_more_than_one_seed(seed, L):
    L = L if seed == 7 else ledgers.extract(sample.intelligence_radar(seed=seed), ledgers.RADAR)
    work = in_the_work(L)
    before = work[work["ts"] < T["guidance_release"]]
    after = work[work["ts"] >= T["guidance_release"]]
    share = lambda d: d["tags"].apply(has("source-not-independent")).mean()  # noqa: E731
    changes = lambda d: (d["choice"] == "changes").mean()  # noqa: E731
    assert share(before) > 2.5 * share(after)
    assert changes(before) > changes(after) + 0.02
    assisted = work[work["assisted_by"].notna()]
    model = assisted["assisted_by"].apply(lambda a: a["model"])
    misread = assisted["tags"].apply(has("source-misread"))
    assert misread[model == "model-b"].mean() > 3 * misread[model == "model-a"].mean()
    reviewers = work[work["role"] == "reviewer"]
    rate = reviewers.groupby("actor")["choice"].apply(lambda c: (c == "changes").mean())
    assert rate.idxmax() == T["strict_reviewer"]


def test_decisions_come_sooner_after_the_release(chain):
    d = frames(chain).decisions
    d = d[d["task_kind"] != "change_proposal"].dropna(subset=["latency_s"])
    before = d.loc[d["ts"] < T["guidance_release"], "latency_s"].median()
    after = d.loc[d["ts"] >= T["guidance_release"], "latency_s"].median()
    assert after < 0.85 * before


def test_the_new_model_s_drafts_come_only_after_it_went_in(L):
    work = in_the_work(L)
    assisted = work[work["assisted_by"].notna()]
    model_b = assisted[assisted["assisted_by"].apply(lambda a: a["model"] == "model-b")]
    assert len(model_b) > 100 and (model_b["ts"] >= T["model_change"]).all()
    late = assisted[assisted["ts"] > T["model_withdrawn"] + pd.Timedelta(days=10)]
    model_a = late[late["assisted_by"].apply(lambda a: a["model"] == "model-a")]
    assert set(model_a["assisted_by"].apply(lambda a: a["harness"])) == {"radar-mcp 1.5.1"}


def test_three_changes_were_proposed_and_decided(L):
    changes = L.decision[L.decision["on_change"]]
    assert list(changes["choice"]) == ["approve"] * 3
    assert changes["actor"].str.startswith("human:e-").all() and changes["digest_bound"].all()
    assert (changes["task_kind"] == "change_proposal").all()


def test_approvals_bind_the_digest_they_approved(L):
    work = in_the_work(L)
    assert work.loc[work["choice"] == "approve", "digest_bound"].all()


def test_labels_that_move_back_rested_on_a_vendor_s_own_benchmark(L):
    moved = L.outcome[L.outcome["kind"] == "label-moved"]
    held = L.outcome[L.outcome["kind"] == "label-held"]
    assert len(moved) > 8 and len(held) > 50
    assert moved["linked"].all() and (moved["verdict"] == "overturns").all()
    assert (moved["lag_days"] > 0).all()
    decided = L.decision.set_index("seq")

    def vendor_only(outcomes):
        evidence = decided.loc[outcomes["tests_seq"].astype(int), "evidence"]
        return evidence.apply(lambda ev: bool(ev) and all("vendor-" in str(e) for e in ev)).mean()

    assert vendor_only(moved) > 0.5 and vendor_only(moved) > 5 * vendor_only(held)


def test_lapsed_questions_lapse_when_their_deadline_passes(chain):
    w = frames(chain).whispers
    lapsed = w[w["lapsed"].fillna(False).astype(bool)]
    assert len(lapsed) > 10
    assert lapsed["asked_at"].dt.month.nunique() >= 4
    notices = [e for e in chain.events
               if (e.get("envelope") or {}).get("params", {}).get("kind") == "whisper_lapsed"]
    stored = chain.state["whispers"]
    assert notices
    for n in notices:
        p = n["envelope"]["params"]
        asked = pd.Timestamp(stored[p["whisper_id"]]["asked_at"])
        assert pd.Timestamp(p["ts"]) >= asked + pd.Timedelta(hours=23)


def test_an_appeal_s_outcome_follows_the_board_s_vote(L, chain):
    f = frames(chain)
    assert set(f.deliberations["outcome"]) == {"approved", "rejected"}
    for d in f.deliberations.itertuples():
        outcome = L.outcome[(L.outcome["tests_task"] == d.task_id)
                            & L.outcome["kind"].str.startswith("appeal")].iloc[0]
        upheld = d.outcome == "approved"
        assert outcome["kind"] == ("appeal-upheld" if upheld else "appeal-dismissed")
        assert outcome["verdict"] == ("overturns" if upheld else "confirms")


def test_a_recusal_carries_the_work_on_in_a_successor(chain, L):
    tasks = frames(chain).tasks.set_index("task_id")
    recused = L.decision[L.decision["choice"] == "abstain"]
    assert len(recused) > 0
    successors = tasks[tasks["supersedes"].isin(set(recused["task_id"]))]
    assert len(successors) == len(recused)
    settled_by_then = successors[successors["created_at"] < pd.Timestamp("2026-11-16", tz="UTC")]
    assert set(settled_by_then.index) <= set(L.decision["task_id"])


def test_the_failures_the_desk_and_the_publisher_meet(L):
    assert {"needs-info", "stale-edit", "refused:-32011"} <= set(L.failure["category"])
    assert L.failure.loc[L.failure["source"] == "task", "linked"].all()
    assert (L.failure["source"] == "refusal").sum() == 3


def test_the_follow_up_question_is_answered_after_some_requests_for_changes(L):
    changes = in_the_work(L).query("choice == 'changes'")
    assert 0.2 < changes["answer"].notna().mean() < 0.6


def test_ratings_and_advice_are_judgements(L):
    j = L.judgement
    assert set(j["source"]) == {"rating", "vote"}
    advice = j[j["actor"] == "agent:triage"]
    assert len(advice) > 100 and advice["attributable"].all() and advice["consented"].all()
    assert (advice["ts"] >= pd.Timestamp("2026-08-03", tz="UTC")).all()
    assert j["comparable"].all()


def test_the_default_record_leaves_out_what_detailed_adds(L):
    work = in_the_work(L)
    assert L.override["scope"].isna().all()
    assert work.loc[work["choice"] == "approve", "reason"].isna().any()


def test_detailed_records_more_about_the_same_work(L):
    L2 = ledgers.extract(sample.intelligence_radar(detailed=True), ledgers.RADAR)
    for name, df in L:
        assert len(L2[name]) == len(df), name
    same = ["choice", "task_kind", "actor", "ts"]
    assert L2.decision[same].reset_index(drop=True).equals(L.decision[same].reset_index(drop=True))
    both = L.decision["reason"].notna().to_numpy()
    assert (L2.decision["reason"].to_numpy()[both] == L.decision["reason"].to_numpy()[both]).all()
    work = in_the_work(L2)
    assert L2.override["scope"].notna().all()
    assert work["reasoned"].all()
    notes = work.loc[work["choice"] != "abstain", "evidence"]
    assert notes.apply(lambda ev: any(str(e).startswith("review-notes:") for e in ev)).all()
    assert L2.failure.loc[L2.failure["source"] == "refusal", "consent"].notna().all()
    assert work.query("choice == 'changes'")["answer"].notna().mean() > 0.6


def test_the_store_and_the_json_lines_hold_the_same_record(tmp_path):
    db, lines = tmp_path / "radar.db", tmp_path / "radar.jsonl"
    chain = sample.intelligence_radar(months=2, db=str(db), jsonl=str(lines))
    stored = from_sqlite(str(db), workspace=sample.RADAR_WORKSPACE)
    a = ledgers.extract(chain, ledgers.RADAR)
    b = ledgers.extract(stored, ledgers.RADAR)
    for name, df in a:
        assert list(df["entry_hash"]) == list(b[name]["entry_hash"]), name
    assert b.verify()["ok"].all()
    assert len(lines.read_text(encoding="utf-8").splitlines()) == len(chain.events)
    assert not [name for name in os.listdir(tmp_path) if "partial" in name]
    with pytest.raises(FileExistsError):
        sample.intelligence_radar(months=1, db=str(db))
    with pytest.raises(FileExistsError):
        sample.intelligence_radar(months=1, jsonl=str(lines))
    with pytest.raises(ValueError):
        sample.intelligence_radar(months=1, db=str(tmp_path / "x"), jsonl=str(tmp_path / "x"))


def test_a_run_that_fails_leaves_no_file(tmp_path, monkeypatch):
    def broken(self):
        raise RuntimeError("the edition failed")

    monkeypatch.setattr(_radar.Radar, "edition", broken)
    with pytest.raises(RuntimeError):
        sample.intelligence_radar(months=2, db=str(tmp_path / "r.db"), jsonl=str(tmp_path / "r.jsonl"))
    assert os.listdir(tmp_path) == []
    monkeypatch.undo()
    with pytest.raises(ValueError):
        sample.intelligence_radar(months="6", db=str(tmp_path / "r.db"))
    with pytest.raises(ValueError):
        sample.intelligence_radar(months=True, db=str(tmp_path / "r.db"))
    assert os.listdir(tmp_path) == []
    # A json lines path in a folder that does not exist fails the run, and
    # takes the store it had written with it.
    with pytest.raises(OSError):
        sample.intelligence_radar(months=1, db=str(tmp_path / "r.db"), jsonl=str(tmp_path / "none" / "r.jsonl"))
    assert os.listdir(tmp_path) == []


def test_a_shorter_run_stops_at_its_end():
    L2 = ledgers.extract(sample.intelligence_radar(months=2), ledgers.RADAR)
    assert L2.decision["ts"].max() < pd.Timestamp("2026-08-05", tz="UTC")
    assert L2.decision["on_change"].sum() == 1
