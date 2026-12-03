import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from mtp.quotes import LogisticQuoteModel
from mtp.research_results import STUDIES

APP = Path(__file__).resolve().parents[1] / "app.py"


def page(name="Overview"):
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.get_by_key("view").set_value(name)
    app.run()
    assert not app.exception
    return app


def bundle_json(app):
    return json.dumps(app.session_state["demo_bundle"], sort_keys=True, allow_nan=False)


def event_frame(app):
    return next(frame.value for frame in app.dataframe if "event_index" in frame.value.columns)


def test_overview_loads_without_running_a_simulation():
    app = page()
    assert app.title[0].value == "RFQ market making"
    assert app.session_state.get("demo_bundle") is None
    assert any("same attained quality service" in block.value for block in app.markdown)


def test_overview_serves_the_report_without_an_unmerged_main_branch_link():
    app = page()
    report = next(
        item for item in app.get("download_button") if item.proto.label == "Research report"
    )
    assert report.proto.url
    assert not report.proto.url.startswith("https://github.com/")
    assert not any("blob/main/docs/research-report.md" in block.value for block in app.markdown)


@pytest.mark.parametrize("name", ["Quote lab", "RFQ replay", "Research evidence"])
def test_each_view_loads_with_real_models_and_saved_data(name):
    app = page(name)
    assert not app.exception
    assert app.session_state.get("demo_bundle") is None


def test_quote_controls_change_fill_probability_and_revenue():
    app = page("Quote lab")
    original = {metric.label: metric.value for metric in app.metric}
    app.get_by_key("quote_offset").set_value(1.5)
    app.run()
    changed = {metric.label: metric.value for metric in app.metric}
    assert changed["Fill probability"] != original["Fill probability"]
    assert changed["Expected spread revenue"] != original["Expected spread revenue"]
    assert not app.exception


def test_quote_offset_can_reach_the_optimum_and_remains_valid_when_the_range_shrinks():
    app = page("Quote lab")
    app.get_by_key("quote_alpha").set_value(-2.0)
    app.get_by_key("quote_beta").set_value(0.2)
    app.run()
    model = LogisticQuoteModel(-2.0, 0.2)
    optimum = model.optimal_offset()
    assert app.get_by_key("quote_offset").proto.max >= optimum
    app.get_by_key("quote_offset").set_value(optimum)
    app.run()
    assert not app.exception
    revenue = next(
        metric.value for metric in app.metric if metric.label == "Expected spread revenue"
    )
    assert revenue == f"{float(model.expected_revenue(optimum)):.5f}"
    app.get_by_key("quote_beta").set_value(2.0)
    app.run()
    assert not app.exception
    offset = app.get_by_key("quote_offset")
    assert offset.proto.min <= offset.value <= offset.proto.max


def test_replay_changes_only_on_run_and_steps_through_saved_prefixes():
    app = page("RFQ replay")
    app.get_by_key("demo_run").click()
    app.run()
    assert not app.exception
    saved = bundle_json(app)
    assert app.session_state["replay_cursor"] == 0
    assert len(event_frame(app)) == 1
    app.get_by_key("demo_seed").set_value(2027)
    app.get_by_key("demo_risk").set_value(0.1)
    app.run()
    assert bundle_json(app) == saved
    assert app.session_state["demo_bundle"]["parameters"]["seed"] == 2026
    app.get_by_key("replay_next").click()
    app.run()
    assert app.session_state["replay_cursor"] == 1
    assert len(event_frame(app)) == 2
    app.get_by_key("replay_policy").set_value("quality_target")
    app.run()
    assert bundle_json(app) == saved
    assert event_frame(app)["event_index"].max() == 1
    app.get_by_key("replay_previous").click()
    app.run()
    assert app.session_state["replay_cursor"] == 0
    app.get_by_key("replay_next").click()
    app.run()
    app.get_by_key("replay_reset").click()
    app.run()
    assert app.session_state["replay_cursor"] == 0
    assert not app.session_state["replay_playing"]
    app.get_by_key("demo_run").click()
    app.run()
    assert app.session_state["demo_bundle"]["parameters"]["seed"] == 2027
    assert app.session_state["demo_bundle"]["parameters"]["risk_aversion"] == 0.1
    assert bundle_json(app) != saved
    assert not app.exception


def test_play_pause_and_end_stop_reuse_the_applied_bundle():
    app = page("RFQ replay")
    app.get_by_key("demo_run").click()
    app.run()
    saved = bundle_json(app)
    app.get_by_key("replay_play").click()
    app.run()
    assert app.session_state["replay_playing"]
    cursor = app.session_state["replay_cursor"]
    assert cursor > 0
    app.get_by_key("replay_play").click()
    app.run()
    assert not app.session_state["replay_playing"]
    assert app.session_state["replay_cursor"] == cursor
    last = len(app.session_state["demo_bundle"]["tape"]) - 1
    app.session_state["replay_cursor"] = last - 1
    app.session_state["replay_playing"] = True
    app.run()
    assert app.session_state["replay_cursor"] == last
    assert not app.session_state["replay_playing"]
    assert len(event_frame(app)) == last + 1
    assert bundle_json(app) == saved
    assert not app.exception


def test_previous_is_available_after_starting_playback_at_zero():
    app = page("RFQ replay")
    app.get_by_key("demo_run").click()
    app.run()
    saved = bundle_json(app)
    app.get_by_key("replay_reset").click()
    app.run()
    assert app.session_state["replay_cursor"] == 0
    assert app.get_by_key("replay_previous").disabled
    app.get_by_key("replay_play").click()
    app.run()
    cursor = app.session_state["replay_cursor"]
    assert cursor > 0
    assert not app.get_by_key("replay_previous").disabled
    app.get_by_key("replay_previous").click()
    app.run()
    assert app.session_state["replay_cursor"] == cursor - 1
    assert not app.session_state["replay_playing"]
    assert bundle_json(app) == saved
    assert not app.exception


def test_replay_accepts_the_advertised_minimum_preferred_target():
    app = page("RFQ replay")
    target = app.get_by_key("demo_target")
    minimum = target.proto.min
    target.set_value(minimum)
    app.get_by_key("demo_run").click()
    app.run()
    assert not app.exception
    assert app.session_state["demo_bundle"]["parameters"]["target"] == minimum


@pytest.mark.parametrize("control, amount", [("replay_next", 1), ("replay_previous", -1)])
def test_manual_replay_step_pauses_playback_without_skipping_events(control, amount):
    app = page("RFQ replay")
    app.get_by_key("demo_run").click()
    app.run()
    saved = bundle_json(app)
    app.session_state["replay_cursor"] = 10
    app.get_by_key("replay_play").click()
    app.run()
    assert app.session_state["replay_playing"]
    cursor = app.session_state["replay_cursor"]
    app.get_by_key(control).click()
    app.run()
    assert app.session_state["replay_cursor"] == cursor + amount
    assert not app.session_state["replay_playing"]
    assert len(event_frame(app)) == cursor + amount + 1
    assert bundle_json(app) == saved
    assert not app.exception


@pytest.mark.parametrize("slug", list(STUDIES))
def test_research_study_selection_preserves_source_status_and_artifacts(slug):
    app = page("Research evidence")
    app.get_by_key("research_study").set_value(slug)
    app.run()
    visible = "\n".join(block.value for block in (*app.markdown, *app.caption))
    assert STUDIES[slug]["source"] in visible
    assert STUDIES[slug]["status"] in visible
    assert not app.exception


def test_empty_saved_source_comparison_is_reported_without_an_exception():
    app = page("Research evidence")
    app.get_by_key("research_study").set_value("two-bond-comparison")
    app.run()
    app.get_by_key("table_two-bond-comparison").set_value("source-comparison.csv")
    app.run()
    assert not app.exception
    assert any("no tabular data" in message.value.lower() for message in app.info)


def test_estimation_robustness_view_shows_the_sampled_break_even_and_adverse_region():
    app = page("Research evidence")
    app.get_by_key("research_study").set_value("estimation-robustness")
    app.run()

    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["True high-flow cost"] == "0.8000"
    assert metrics["Interpolated crossing"] == "1.2868"
    frame = next(
        item.value for item in app.dataframe if "estimated_high_cost" in item.value.columns
    )
    assert list(frame["estimated_high_cost"]) == [0, 0.4, 0.8, 1.2, 1.6, 2]
    assert frame.iloc[-1]["economic_difference"] < 0
    visible = "\n".join(block.value for block in (*app.markdown, *app.caption, *app.info))
    assert "unit-weight reduction" in visible
    assert "not a confidence interval" in visible
    assert not app.exception


def test_matched_research_filter_keeps_neutral_and_adverse_evidence():
    app = page("Research evidence")
    app.get_by_key("research_study").set_value("service-frontiers")
    app.run()
    app.get_by_key("research_case").set_value("equal_costs")
    app.run()
    frame = next(f.value for f in app.dataframe if "economic_difference" in f.value.columns)
    assert set(frame["case"]) == {"equal_costs"}
    assert frame.iloc[0]["economic_difference"] == 0
    app.get_by_key("research_case").set_value("overestimated_cost")
    app.run()
    frame = next(f.value for f in app.dataframe if "economic_difference" in f.value.columns)
    assert set(frame["case"]) == {"overestimated_cost"}
    assert frame.iloc[0]["paired_lower"] < 0 < frame.iloc[0]["paired_upper"]
    assert {
        "raw_physical_service",
        "quality_service_low",
        "raw_flow_cost",
        "quality_inventory_exposure",
    } <= set(frame.columns)
    assert not app.exception
