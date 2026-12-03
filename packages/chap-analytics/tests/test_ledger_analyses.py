"""
Reading the ledgers, and drawing them.

The analyses are checked twice: on a small workspace whose every number can
be counted by hand, and on the Radar sample, where each one has to find the
event planted for it. Every chart is checked as a well-formed specification
with its data, and compiled where Node is available.
"""
from __future__ import annotations

import pytest

pd = pytest.importorskip("pandas")
pytest.importorskip("chap_coordinator", reason="the fixtures drive a real coordinator")

from chap_coordinator import Coordinator, CoordinatorOptions  # noqa: E402

from chap_analytics import charts, from_coordinator, ledgers, sample  # noqa: E402
from chap_analytics.load import Chain  # noqa: E402

T = sample.RADAR_TIMELINE
MARKERS = {"guidance v2 released": T["guidance_release"], "model-b in": T["model_change"],
           "model-b withdrawn": T["model_withdrawn"]}


@pytest.fixture(scope="module")
def radar():
    return ledgers.extract(sample.intelligence_radar(), ledgers.RADAR)


@pytest.fixture(scope="module")
def counted():
    """Three reviewers, six tasks, decisions and tags chosen so every share is known."""
    profiles = ["core/1.0", "review/1.0"]
    coord = Coordinator(CoordinatorOptions(default_profiles=profiles, enable_chain=True,
                                           deterministic_clock=True))

    def call(method, actor, **params):
        res = coord.dispatch({"jsonrpc": "2.0", "id": 1, "method": method,
                              "params": {"workspace": "wsp_count", "from": actor, **params}})
        assert "error" not in res, res
        return res["result"]

    call("workspace.create", "service:desk", profiles=profiles)
    call("participant.join", "service:desk", type="service", role="desk")
    call("participant.join", "human:c", type="human", role="contributor")
    for r in ("human:a", "human:b"):
        call("participant.join", r, type="human", role="reviewer")
    plan = [("human:a", "approve", []), ("human:a", "changes", ["thin"]),
            ("human:a", "approve", ["thin"]), ("human:b", "changes", ["thin"]),
            ("human:b", "changes", []), ("human:b", "approve", [])]
    for who, choice, tags in plan:
        t = call("task.create", "service:desk", kind="k", assignee="human:c", input={})["task_id"]
        call("task.complete", "human:c", task_id=t, output={"a": 1})
        call("review.request", "service:desk", task_id=t, artefact={"a": 1}, to=[who])
        if choice == "approve":
            call("decide.approve", who, task_id=t, tags=tags, comment="ok")
        else:
            call("decide.reject", who, task_id=t, tags=tags, request_revision=True, comment="no")
    return ledgers.extract(from_coordinator(coord, workspace="wsp_count"))


# ------------------------------------------------------------ the numbers

def test_coverage_counts_each_property(counted):
    cov = ledgers.coverage(counted).set_index(["ledger", "property"])
    assert cov.loc[("decision", "comparable"), "share"] == 1.0
    assert cov.loc[("decision", "reasoned"), "rows"] == 6
    assert cov.loc[("decision", "grounded"), "holds"] == 0
    assert pd.isna(cov.loc[("override", "linked"), "share"])


def test_choices_share_each_period(counted):
    mix = ledgers.choices(counted, "W")
    assert mix.groupby("period")["share"].sum().round(9).eq(1).all()
    assert mix.groupby("choice")["n"].sum().to_dict() == {"approve": 3, "changes": 3}


def test_tag_shares_count_the_tagged_rows(counted):
    s = ledgers.tag_shares(counted, ["thin"], "W")
    assert int(s["tagged"].sum()) == 3 and int(s["rows"].sum()) == 6
    assert (s["low"] <= s["share"]).all() and (s["share"] <= s["high"]).all()


def test_by_actor_counts_each_decider(counted):
    by = ledgers.by_actor(counted, "changes").set_index("actor")
    assert by.loc["human:a", ["n", "k"]].tolist() == [3, 1]
    assert by.loc["human:b", ["n", "k"]].tolist() == [3, 2]
    assert by.index[0] == "human:b"


def test_volume_counts_every_row(counted):
    vol = ledgers.volume(counted, "W")
    assert vol.groupby("ledger")["rows"].sum().to_dict() == {"decision": 6}


def test_the_analyses_take_empty_ledgers():
    empty = ledgers.extract(Chain(workspace="w", events=[], state=None))
    assert ledgers.coverage(empty)["rows"].eq(0).all()
    for fn in (ledgers.volume, ledgers.choices, ledgers.failures,
               ledgers.judgements_against_decisions, ledgers.outcomes_against_decisions):
        assert fn(empty).empty, fn.__name__
    assert ledgers.tag_shares(empty).empty and ledgers.by_actor(empty).empty
    assert ledgers.by_assistant(empty, "x").empty and ledgers.overturns(empty).empty


# ------------------------------------------------------- the planted events

def test_a_recurring_reason_falls_after_the_guidance_changes(radar):
    s = ledgers.tag_shares(radar, ["source-not-independent"], "M")
    before = s[s["period"] < pd.Timestamp("2026-08-01", tz="UTC")]
    after = s[s["period"] >= pd.Timestamp("2026-08-01", tz="UTC")]
    assert before["tagged"].sum() / before["rows"].sum() > 2.5 * after["tagged"].sum() / after["rows"].sum()


def test_the_new_model_shows_by_assistant(radar):
    a = ledgers.by_assistant(radar, "source-misread", freq="M")
    totals = a.groupby("assistant")[["n", "k"]].sum()
    rate = totals["k"] / totals["n"]
    assert rate["model-b"] > 3 * rate["model-a"]
    assert a.loc[a["assistant"] == "model-b", "period"].min() >= pd.Timestamp("2026-09-01", tz="UTC")


def test_the_strict_reviewer_stands_apart(radar):
    by = ledgers.by_actor(radar, "changes", role="reviewer")
    top = by.iloc[0]
    rest = by.iloc[1:]
    assert top["actor"] == T["strict_reviewer"] and top["low"] > rest["share"].max() - 0.02


def test_judgements_foretell_the_decisions_after_them(radar):
    paired = ledgers.judgements_against_decisions(radar)
    assert (paired["days_before"] >= 0).all()
    changes = paired.groupby("assessment")["choice"].apply(lambda c: (c == "changes").mean())
    assert changes["recommend-changes"] > 0.8 > changes["recommend-approve"]
    assert changes["insufficient"] > changes["sufficient"]


def test_overturns_land_on_decisions_resting_on_a_vendor_benchmark(radar):
    joined = ledgers.outcomes_against_decisions(radar)
    vendor = joined["decision_evidence"].apply(lambda ev: bool(ev) and all("vendor-" in str(e) for e in ev))
    rates = ledgers.overturns(radar, vendor.map({True: "vendor benchmark alone", False: "other evidence"}))
    rates = rates.set_index("group")
    assert rates.loc["vendor benchmark alone", "share"] > 3 * rates.loc["other evidence", "share"]


def test_failures_are_counted_by_category_and_what_they_held_up(radar):
    fl = ledgers.failures(radar, "M")
    assert set(fl["category"]) >= {"needs-info", "stale-edit"}
    assert int(fl["n"].sum()) == len(radar.failure)


# ------------------------------------------------------------- the charts

def test_every_ledger_chart_is_a_well_formed_specification_with_its_data(radar):
    made = charts.ledger_charts(radar, markers=MARKERS, tags=["source-not-independent", "source-misread"],
                                assistant_tag="source-misread")
    assert set(made) == {"ledger_coverage", "ledger_volume", "decision_mix", "tag_trend",
                         "changes_by_actor", "judgement_decisions", "overturn_rates",
                         "failure_mix", "assistant_trend"}
    for name, chart in made.items():
        spec = chart.to_dict()
        assert spec["$schema"].startswith("https://vega.github.io/schema/vega-lite/"), name
        assert spec["data"]["values"], name
        assert chart.question and chart.decision, name


@pytest.mark.skipif(not charts.node_available(), reason="node is needed to compile the specifications")
def test_every_ledger_chart_compiles_and_renders(radar):
    made = charts.ledger_charts(radar, markers=MARKERS, assistant_tag="source-misread")
    svgs = charts.render_svg({k: v.spec for k, v in made.items()})
    for name, svg in svgs.items():
        assert svg.lstrip().startswith("<svg"), name


def test_empty_ledgers_give_placeholder_charts():
    empty = ledgers.extract(Chain(workspace="w", events=[], state=None))
    for name, chart in charts.ledger_charts(empty, assistant_tag="x").items():
        assert chart.to_dict()["data"]["values"] == [], name



# --------------------------------------------------------------- edge cases

def test_overturns_takes_a_series_on_the_joined_index(radar):
    joined = ledgers.outcomes_against_decisions(radar)
    by = joined["decision_actor"]
    assert ledgers.overturns(radar, by).equals(ledgers.overturns(radar, by.sample(frac=1, random_state=1)))
    with pytest.raises(ValueError):
        ledgers.overturns(radar, by.iloc[:3])


def test_failures_keep_rows_with_no_category(radar):
    trimmed = ledgers.Ledgers(**{n: radar[n] for n in ledgers.NAMES}, chain=radar.chain)
    trimmed.failure = radar.failure.assign(category=pd.NA)
    assert int(ledgers.failures(trimmed, "M")["n"].sum()) == len(radar.failure)


def test_an_assistant_s_line_breaks_where_it_did_no_work(radar):
    a = ledgers.by_assistant(radar, "source-misread", freq="W")
    model_a = a[a["assistant"] == "model-a"]
    assert model_a["share"].isna().any() and (model_a.loc[model_a["share"].isna(), "n"] == 0).all()


def test_periods_are_days_weeks_or_months(radar):
    assert set(ledgers.volume(radar, "MS")["period"]) == set(ledgers.volume(radar, "M")["period"])
    with pytest.raises(ValueError):
        ledgers.volume(radar, "2W")


def test_markers_outside_the_data_stay_off_the_chart(radar):
    chart = charts.tag_trend(ledgers.tag_shares(radar, ["source-misread"], "W"),
                             {"long after": "2030-01-01", **MARKERS})
    labels = [v["label"] for layer in chart.spec["layer"][1:] for v in layer["data"]["values"]]
    assert "long after" not in labels and "model-b in" in labels
    domain = chart.spec["layer"][0]["encoding"]["x"]["scale"]["domain"]
    assert domain[1] < "2027"


def test_tag_shares_read_only_the_string_tags():
    coord = Coordinator(CoordinatorOptions(default_profiles=["core/1.0"], enable_chain=True,
                                           deterministic_clock=True))

    def call(method, actor, **params):
        res = coord.dispatch({"jsonrpc": "2.0", "id": 1, "method": method,
                              "params": {"workspace": "wsp_tags", "from": actor, **params}})
        assert "error" not in res, res
        return res["result"]

    call("workspace.create", "service:desk", profiles=["core/1.0"])
    call("participant.join", "service:desk", type="service", role="desk")
    call("task.create", "service:desk", kind="failure", assignee="service:desk",
         input={"category": "x", "tags": [{"not": "a tag"}, "kept"]})
    L2 = ledgers.extract(from_coordinator(coord, workspace="wsp_tags"))
    shares = ledgers.tag_shares(L2, ledger="failure")
    assert list(shares["tag"]) == ["kept"] and int(shares["tagged"].sum()) == 1


def test_overturns_reads_a_series_on_the_outcome_ledger_s_rows(radar):
    unlinked = radar.outcome[radar.outcome["tests_seq"].isna()]
    by = radar.outcome["kind"]
    rates = ledgers.overturns(radar, by).set_index("group")
    moved = radar.outcome[(radar.outcome["kind"] == "label-moved") & radar.outcome["tests_seq"].notna()]
    assert rates.loc["label-moved", "n"] == len(moved) and rates.loc["label-moved", "share"] == 1.0
    assert len(unlinked) >= 0
