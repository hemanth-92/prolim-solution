"""Offline tests for the dashboard's pure helpers (apps/ci_dashboard/ci_logic.py)."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "ci_dashboard"))
ci_logic = pytest.importorskip("ci_logic")


def test_colors_follow_entity_and_never_cycle():
    order = [f"C{i}" for i in range(10)] + ["Market (industry)"]
    light = ci_logic.competitor_colors(order, "light")
    assert light["C0"] == ci_logic.CATEGORICAL["light"][0]
    assert light["C7"] == ci_logic.CATEGORICAL["light"][7]
    assert light["C8"] == light["C9"] == ci_logic.MUTED          # 9th+ folds to muted, no new hue
    assert light["Market (industry)"] == ci_logic.MUTED
    assert ci_logic.competitor_colors(order, "dark")["C0"] == ci_logic.CATEGORICAL["dark"][0]


def test_competitor_order_uses_config_then_data_then_market():
    dim = pd.DataFrame({"competitor_id": ["airtel_dth", "tata_play", "market"],
                        "name": ["Airtel Digital TV", "Tata Play", "Market (industry)"],
                        "sort_order": [2, 1, 3]})
    names, order = ci_logic.competitor_order(dim, {"tata_play", "dd_free_dish", "market"})
    assert order == ["Tata Play", "Airtel Digital TV", "DD Free Dish", "Market (industry)"]
    assert names["dd_free_dish"] == "DD Free Dish"


@pytest.mark.parametrize("raw,expected", [
    ("Hindi Mega HD 6 Month Plan", "Hindi Mega HD"),
    ("Hindi Mega HD 1 Year Plan", "Hindi Mega HD"),
    ("Tamil Mega SD 12 Months", "Tamil Mega SD"),
    ("Netflix Basic", "Netflix Basic"),
    ("Value Pack (6 months)", "Value Pack"),
])
def test_plan_base_name(raw, expected):
    assert ci_logic.plan_base_name(raw) == expected


def test_value_flags_finds_longer_plans_costing_more_per_month():
    prices = pd.DataFrame({
        "competitor": ["Airtel"] * 3 + ["Tata"] * 2,
        "plan_name": ["Hindi Mega HD 1 Month Plan", "Hindi Mega HD 6 Month Plan", "Hindi Mega HD 1 Year Plan",
                      "Netflix Basic", "Netflix Basic 1 Year"],
        "price": [669, 6599, 7199, 199, 2000],
        "period_months": [1, 6, 12, 1, 12],
    })
    prices["price_per_month"] = prices["price"] / prices["period_months"]
    flags = ci_logic.value_flags(prices)
    assert flags["plan_name"].tolist() == ["Hindi Mega HD 6 Month Plan"]   # 1,099.8/mo vs 669
    assert flags["premium_pct"].iloc[0] == pytest.approx((6599 / 6 / 669 - 1) * 100)
    assert ci_logic.value_flags(prices.iloc[0:0]).empty


def test_as_list_handles_snowflake_shapes():
    assert ci_logic.as_list('["a", "b"]') == ["a", "b"]
    assert ci_logic.as_list(["a"]) == ["a"]
    assert ci_logic.as_list(None) == [] and ci_logic.as_list(float("nan")) == []
    assert ci_logic.as_list("plain") == ["plain"]


def test_week_window():
    now = pd.Timestamp("2026-11-20 15:00", tz="UTC")
    assert ci_logic.week_window(None, now) is None
    assert ci_logic.week_window(4, now) == pd.Timestamp("2026-10-23", tz="UTC")


def test_position_with_deltas_pairs_current_and_previous():
    pos = pd.DataFrame({
        "competitor": ["a", "b", "a", "b"],
        "period": ["current", "current", "previous", "previous"],
        "share_of_voice": [0.6, 0.4, 0.5, 0.5],
        "cx_index": [40.0, None, 35.0, 30.0],
    })
    out = ci_logic.position_with_deltas(pos).set_index("competitor")
    assert out.loc["a", "share_of_voice_delta"] == pytest.approx(0.1)
    assert out.loc["a", "cx_index_prev"] == 35.0
    assert pd.isna(out.loc["b", "cx_index_delta"])        # no current value -> no delta
    assert len(out) == 2                                   # one row per competitor


def test_market_leader():
    df = pd.DataFrame({"competitor_name": ["A", "B"], "cx_index": [30.0, 41.5]})
    assert ci_logic.market_leader(df, "cx_index") == ("B", 41.5)
    assert ci_logic.market_leader(df, "missing") == (None, None)
