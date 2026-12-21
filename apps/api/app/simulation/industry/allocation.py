"""Priority-ordered, quantity-preserving allocation.

The engine deliberately knows nothing about a client's input position.  Every
unit is allocated once and no order receives more than its remaining demand.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence


def allocate_by_priority(
    demands: Sequence[Mapping[str, object]], available: int
) -> list[dict[str, object]]:
    """Allocate an integer quantity to demands sorted by priority.

    Each demand mapping must contain ``order_id``, ``client``, ``priority`` and
    ``demand``. Priority is ascending (1 is most important); original position
    is only a deterministic tie-breaker for equal priorities.
    """
    if isinstance(available, bool) or not isinstance(available, int) or available < 0:
        raise ValueError("available must be a non-negative integer")
    indexed = list(enumerate(demands))
    try:
        indexed.sort(key=lambda item: (int(item[1]["priority"]), item[0]))
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("each demand needs an integer priority") from exc
    remaining = available
    rows: list[dict[str, object]] = []
    for position, item in indexed:
        demand = item["demand"]
        if isinstance(demand, bool) or not isinstance(demand, int) or demand < 0:
            raise ValueError("demand must be a non-negative integer")
        allocated = min(demand, remaining)
        remaining -= allocated
        rows.append(
            {
                "order_id": str(item.get("order_id") or f"O-{position + 1}"),
                "client": str(item.get("client") or f"订单 {position + 1}"),
                "priority": int(item["priority"]),
                "demand": demand,
                "allocated": allocated,
                "gap": demand - allocated,
            }
        )
    return rows
