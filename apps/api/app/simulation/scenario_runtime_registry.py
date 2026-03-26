from __future__ import annotations

from copy import deepcopy


_SCENARIO_RUNTIME_REGISTRY: dict[str, dict] = {}


def get_runtime_scenario_config(scenario_type: str) -> dict | None:
    config = _SCENARIO_RUNTIME_REGISTRY.get(scenario_type)
    return deepcopy(config) if config is not None else None


def set_runtime_scenario_configs(items: dict[str, dict]) -> None:
    _SCENARIO_RUNTIME_REGISTRY.clear()
    _SCENARIO_RUNTIME_REGISTRY.update({key: deepcopy(value) for key, value in items.items()})


def clear_runtime_scenario_configs() -> None:
    _SCENARIO_RUNTIME_REGISTRY.clear()


def list_runtime_scenario_types() -> list[str]:
    return sorted(_SCENARIO_RUNTIME_REGISTRY.keys())
