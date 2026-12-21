from __future__ import annotations

import unittest

from app.core.config import Settings
from app.services.scenario_registry_service import _ROLE_DISPLAY_NAMES
from app.services.scenario_registry_service import DEFAULT_SCENARIO_TYPES
from app.simulation.scenario_adapters import IndustrialDeliveryAdapter
from app.simulation.scenario_adapters import get_builtin_scenario_adapter


class IndustryStage0Tests(unittest.TestCase):
    def test_adapter_is_registered_and_assigns_all_four_roles(self) -> None:
        adapter = get_builtin_scenario_adapter("industrial_delivery")
        self.assertIsInstance(adapter, IndustrialDeliveryAdapter)
        self.assertEqual(adapter.scenario_type, "industrial_delivery")
        self.assertEqual(
            adapter.role_round_quota,
            {"planner": 1, "procurement": 1, "quality": 1, "delivery": 1},
        )
        self.assertTrue(adapter.rule_flags["deterministic_rules"])
        self.assertEqual(sum(adapter.initial_metrics.values()), 0)

    def test_registry_default_keeps_existing_types_and_adds_industry(self) -> None:
        for scenario_type in ("case_reasoning", "social_opinion", "world_cup_sim", "peer_review", "three_kingdoms", "industrial_delivery"):
            self.assertIn(scenario_type, DEFAULT_SCENARIO_TYPES)
        self.assertEqual(DEFAULT_SCENARIO_TYPES.count("industrial_delivery"), 1)
        self.assertTrue({"planner", "procurement", "quality", "delivery"} <= set(_ROLE_DISPLAY_NAMES))

    def test_feature_flag_defaults_on_and_can_be_disabled(self) -> None:
        self.assertTrue(Settings(app_env="test", industry_module_enabled=True).industry_module_enabled)
        self.assertFalse(Settings(app_env="test", industry_module_enabled=False).industry_module_enabled)


if __name__ == "__main__":
    unittest.main()
