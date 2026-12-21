from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from app.simulation.industry import DeliveryValidationError, allocate_by_priority, compute_comparison, validate_scenario

FIXTURES = json.loads(
    (Path(__file__).resolve().parents[3] / "plan" / "industry-51020" / "fixtures.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("entry", FIXTURES, ids=[entry["scenario"]["code"] for entry in FIXTURES])
@pytest.mark.parametrize("checkpoint_index", [0, 1])
def test_all_four_cases_match_both_reference_checkpoints(entry, checkpoint_index):
    scenario = copy.deepcopy(entry["scenario"])
    checkpoint = entry["checkpoints"][checkpoint_index]
    # Deliberately pass only scenario + conditions; checkpoints are used here,
    # in the test, as the expected value and are never given to the engine.
    result = compute_comparison(
        scenario,
        budget_fen=checkpoint["budget"] * 100,
        active_event_ids=["E05"] if checkpoint["shock"] else [],
    )
    assert result["recommended"] == checkpoint["recommendation"]
    assert result["basis"]["demand"] == sum(scenario["orders"])
    assert len(result["options"]) == 3
    for expected in checkpoint["expected"]:
        actual = next(option for option in result["options"] if option["fixed_index"] == expected["i"])
        assert actual["title"] == expected["title"]
        assert actual["incremental_quantity"] == expected["add"]
        assert actual["cost_yuan"] == expected["cost"]
        assert actual["new_output"] == expected["produced"]
        assert actual["delivery"] == expected["delivery"]
        assert [row["allocated"] for row in actual["allocation"]] == expected["allocation"]
        assert actual["gap"] == expected["gap"]
        assert actual["eligible"] is expected["valid"]
        assert sum(row["allocated"] for row in actual["allocation"]) == actual["delivery"]
        assert sum(row["gap"] for row in actual["allocation"]) == actual["gap"]


def hb01():
    return copy.deepcopy(FIXTURES[0]["scenario"])


@pytest.mark.parametrize(
    ("budget_yuan", "expected"),
    [(0, "A"), (8900, "A"), (8999, "A"), (9000, "C"), (19100, "C"), (19199, "C"), (19200, "B"), (25000, "B")],
)
def test_budget_boundaries_are_computed_not_hardcoded(budget_yuan, expected):
    result = compute_comparison(hb01(), budget_fen=budget_yuan * 100, active_event_ids=[])
    assert result["recommended"] == expected
    eligible = {option["code"] for option in result["options"] if option["eligible"]}
    assert result["recommended"] in eligible
    for option in result["options"]:
        assert option["blocked_by_budget"] is (option["cost_fen"] > budget_yuan * 100)


def test_zero_budget_falls_back_to_baseline_and_keeps_overbudget_rows_visible():
    result = compute_comparison(hb01(), budget_fen=0, active_event_ids=[])
    by_code = {option["code"]: option for option in result["options"]}
    assert result["recommended"] == "A"
    assert by_code["A"]["eligible"] is True
    assert by_code["B"]["eligible"] is False
    assert by_code["C"]["eligible"] is False
    assert by_code["B"]["delivery"] == 1200
    assert "budget_exceeded" == by_code["B"]["reasons"][0]["code"]


def test_event_toggle_b_c_b_and_no_mutation_of_frozen_scenario():
    scenario = hb01()
    before = copy.deepcopy(scenario)
    g1 = compute_comparison(scenario, budget_fen=2_000_000, active_event_ids=[])
    g2 = compute_comparison(scenario, budget_fen=2_000_000, active_event_ids=["E05"])
    back = compute_comparison(scenario, budget_fen=2_000_000, active_event_ids=[])
    assert (g1["recommended"], g2["recommended"], back["recommended"]) == ("B", "C", "B")
    assert {o["code"]: o["delivery"] for o in g1["options"]} == {"A": 960, "B": 1200, "C": 1140}
    assert {o["code"]: o["delivery"] for o in g2["options"]} == {"A": 960, "B": 1080, "C": 1140}
    assert back == g1
    assert scenario == before
    assert g1["conditions"]["event_ids"] == []


def test_event_after_budget_30000_still_recommends_c():
    result = compute_comparison(hb01(), budget_fen=3_000_000, active_event_ids=["E05"])
    assert result["recommended"] == "C"
    by_code = {option["code"]: option for option in result["options"]}
    assert by_code["B"]["incremental_quantity"] == 120
    assert by_code["B"]["gap"] == 120
    assert by_code["C"]["gap"] == 60
    assert by_code["C"]["cost_fen"] == 900_000


def test_blocked_change_affects_only_new_snapshot_and_not_old_result():
    old_scenario = hb01()
    old_result = compute_comparison(old_scenario, budget_fen=0, active_event_ids=[])
    new_scenario = hb01()
    new_scenario["blocked"] = 180
    new_result = compute_comparison(new_scenario, budget_fen=0, active_event_ids=[])
    old_a = next(o for o in old_result["options"] if o["code"] == "A")
    new_a = next(o for o in new_result["options"] if o["code"] == "A")
    assert old_a["delivery"] == 960
    assert new_a["delivery"] == 900
    assert old_scenario["blocked"] == 120
    assert new_scenario["blocked"] == 180


def test_priority_order_not_input_position():
    scenario = hb01()
    scenario["orders"] = [
        {
            "id": "O-102",
            "client": scenario["clients"][1],
            "demand": scenario["orders"][1],
            "priority": 2,
            "unit": scenario["unit"],
        },
        {
            "id": "O-101",
            "client": scenario["clients"][0],
            "demand": scenario["orders"][0],
            "priority": 1,
            "unit": scenario["unit"],
        },
    ]
    result = compute_comparison(scenario, budget_fen=0, active_event_ids=[])
    allocation = next(o for o in result["options"] if o["code"] == "A")["allocation"]
    # The 400-demand client is listed first now, but priority 1 must still
    # receive its full 800 first and priority 2 receives the remaining 160.
    assert [(row["priority"], row["allocated"]) for row in allocation] == [(1, 800), (2, 160)]
    assert allocation[0]["client"] == "襄阳整车厂"
    assert allocation[1]["gap"] == 240
    assert sum(row["allocated"] for row in allocation) == 960


def test_finished_greater_than_demand_cannot_overship():
    scenario = hb01()
    scenario["finished"] = 5000
    result = compute_comparison(scenario, budget_fen=0, active_event_ids=[])
    for option in result["options"]:
        assert option["delivery"] == 1200
        assert option["gap"] == 0
        assert sum(row["allocated"] for row in option["allocation"]) == 1200
        assert [row["allocated"] for row in option["allocation"]] == [800, 400]


def test_same_cost_tie_breaks_by_gap_then_fixed_code():
    scenario = hb01()
    scenario["price"] = [50, 50]
    scenario["offer"] = [240, 240]
    result = compute_comparison(scenario, budget_fen=2_000_000, active_event_ids=[])
    ranked = sorted([o for o in result["options"] if o["eligible"]], key=lambda o: o["rank"])
    # B and C close the whole gap at the same cost, so the fixed code decides.
    assert [o["code"] for o in ranked] == ["B", "C", "A"]
    assert ranked[0]["cost_fen"] == ranked[1]["cost_fen"]
    assert ranked[0]["gap"] == ranked[1]["gap"] == 0


def test_formulas_are_structured_and_contain_server_numbers():
    result = compute_comparison(hb01(), budget_fen=2_000_000, active_event_ids=["E05"])
    b = next(o for o in result["options"] if o["code"] == "B")
    formulas = {row["label"]: row for row in b["formulas"]}
    assert formulas["本轮可用增补"]["value"] == 120
    assert formulas["增量费用"]["value"] == 9600
    assert formulas["到期可交量"]["value"] == 1080
    assert formulas["缺口"]["value"] == 120
    assert b["cost_fen"] == 960_000
    assert b["rank"] == 2


@pytest.mark.parametrize(
    ("mutation", "code", "path"),
    [
        (lambda s: s.update(book=-1), "non_negative_integer_required", "book"),
        (lambda s: s.update(blocked=700), "blocked_exceeds_book", "blocked"),
        (lambda s: s.update(rate=0), None, None),
        (lambda s: s["orders"].__setitem__(0, -2), "positive_integer_required", "orders[0].demand"),
        (lambda s: s["offer"].__setitem__(0, -1), "invalid_offer", "offer"),
        (lambda s: s.update(unit="吨"), "unit_mismatch", "orders[0].unit"),
    ],
)
def test_invalid_input_is_rejected_with_field_path(mutation, code, path):
    scenario = hb01()
    if code is None:
        # rate=0 is valid but produces zero additional output.
        result = compute_comparison(scenario | {"rate": 0}, budget_fen=0, active_event_ids=[])
        assert all(o["new_output"] == 0 for o in result["options"])
        return
    if code == "unit_mismatch":
        scenario["orders"] = [{"order_id": "O-1", "client": "甲", "demand": 100, "priority": 1, "unit": "片"}]
    scenario["orders"] = scenario["orders"] if isinstance(scenario["orders"][0], dict) else scenario["orders"]
    mutation(scenario)
    issues = validate_scenario(scenario)
    assert any(i.code == code and i.path == path for i in issues), issues


def test_validate_scenario_checks_events_and_budget_argument():
    scenario = hb01()
    scenario["events"] = [{"id": "E1", "target": "A", "quantity": 2}]
    assert any(i.code == "unsupported_target" for i in validate_scenario(scenario))
    with pytest.raises(DeliveryValidationError) as exc:
        compute_comparison(hb01(), budget_fen=2_000_000, active_event_ids=["missing"])
    assert exc.value.as_detail()["issues"][0]["code"] == "unknown_event"
    with pytest.raises(DeliveryValidationError):
        compute_comparison(hb01(), budget_fen=-1, active_event_ids=[])


def test_allocation_preserves_quantity_and_never_over_allocates():
    rows = allocate_by_priority(
        [
            {"order_id": "b", "client": "B", "priority": 2, "demand": 50},
            {"order_id": "a", "client": "A", "priority": 1, "demand": 80},
        ],
        100,
    )
    assert [r["order_id"] for r in rows] == ["a", "b"]
    assert sum(r["allocated"] for r in rows) == 100
    assert rows[1]["allocated"] == 20
    zero = allocate_by_priority([{"order_id": "x", "priority": 1, "demand": 10}], 0)
    assert zero[0]["allocated"] == 0 and zero[0]["gap"] == 10
