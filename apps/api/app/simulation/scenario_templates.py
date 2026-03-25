from __future__ import annotations

SCENARIO_TEMPLATES: dict[str, dict] = {
    "case_reasoning": {
        "code": "case_reasoning_core_v1",
        "name": "案件推理基础模板",
        "description": "强调调查推进、证词可信度和嫌疑暴露度的基础规则模板。",
        "initial_metrics": {
            "tension_level": 0.1,
            "suspicion_score": 0.0,
            "investigation_progress": 0,
            "witness_cooperation": 0.15,
        },
        "role_round_quota": {
            "investigator": 3,
            "witness": 2,
            "suspect": 2,
        },
        "rule_flags": {
            "witness_requires_progress_to_speak": True,
            "suspect_hide_window_closes_at_progress": 4,
        },
        "termination_rules": {
            "min_information_gain": 0,
            "goal_metric": "investigation_progress",
            "goal_threshold": 8,
        },
    },
    "social_opinion": {
        "code": "social_opinion_core_v1",
        "name": "社会舆情基础模板",
        "description": "强调舆情关注度、官方响应时机和传播链路的基础规则模板。",
        "initial_metrics": {
            "tension_level": 0.1,
            "public_sentiment": 0.0,
            "attention_level": 0,
        },
        "role_round_quota": {
            "official": 2,
            "opinion_leader": 2,
            "spreader": 3,
        },
        "rule_flags": {
            "official_response_min_sentiment": 0.15,
        },
        "termination_rules": {
            "min_information_gain": 0,
            "goal_metric": "attention_level",
            "goal_threshold": 12,
        },
    },
}


def get_scenario_template(scenario_type: str) -> dict:
    return SCENARIO_TEMPLATES.get(
        scenario_type,
        {
            "code": f"{scenario_type}_default_v1",
            "name": f"{scenario_type} 默认模板",
            "description": "默认场景模板。",
            "initial_metrics": {"tension_level": 0.1},
            "role_round_quota": {},
            "rule_flags": {},
            "termination_rules": {
                "min_information_gain": 0,
            },
        },
    )
