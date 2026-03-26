from __future__ import annotations

from app.simulation.scenario_adapters import get_scenario_adapter


def get_scenario_template(scenario_type: str) -> dict:
    adapter = get_scenario_adapter(scenario_type)
    template = adapter.to_template()
    if scenario_type != adapter.scenario_type and adapter.scenario_type == "default":
        template.update(
            {
                "code": f"{scenario_type}_default_v1",
                "name": f"{scenario_type} 默认模板",
            }
        )
    return template
