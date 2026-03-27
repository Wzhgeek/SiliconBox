from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.repositories.observability import get_llm_call_trace
from app.repositories.observability import get_simulation_run_metric
from app.repositories.observability import list_llm_call_traces
from app.repositories.observability import list_scenario_config_errors


class ObservabilityService:
    def __init__(self, db: Session):
        self.db = db

    def list_llm_calls(self, *, limit: int = 100):
        return list_llm_call_traces(self.db, limit=limit)

    def get_llm_call(self, trace_id: uuid.UUID):
        item = get_llm_call_trace(self.db, trace_id)
        if item is None:
            raise ValueError("llm trace not found")
        return item

    def get_simulation_metrics(self, run_id: uuid.UUID):
        item = get_simulation_run_metric(self.db, run_id)
        if item is None:
            raise ValueError("simulation metrics not found")
        return item

    def list_scenario_errors(self, *, limit: int = 100):
        return list_scenario_config_errors(self.db, limit=limit)
