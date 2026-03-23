import uuid

from sqlalchemy.orm import Session

from app.models.simulation import WorldState
from app.models.timeline import TimelineEvent
from app.repositories.agent import list_agents
from app.repositories.project import get_project
from app.repositories.simulation import create_simulation_run
from app.repositories.simulation import create_simulation_timeline_events
from app.repositories.simulation import create_world_states
from app.repositories.simulation import get_simulation_run
from app.repositories.simulation import list_run_timeline_events
from app.repositories.simulation import list_world_states


class SimulationService:
    def __init__(self, db: Session):
        self.db = db

    def run(
        self,
        *,
        project_id: uuid.UUID,
        run_name: str | None,
        max_rounds: int,
        provider: str | None,
        parent_run_id: uuid.UUID | None = None,
        based_on_branch_id: uuid.UUID | None = None,
        intervention_context: dict | None = None,
        autocommit: bool = True,
    ) -> dict:
        if provider and provider != "rule":
            raise NotImplementedError("simulation provider is not implemented yet")

        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")

        agents = list_agents(self.db, project_id)
        if not agents:
            raise ValueError("no agents available; run agents/init first")

        run = create_simulation_run(
            self.db,
            project_id=project.id,
            run_name=run_name or "主世界线_v1",
            scenario_type=project.scenario_type,
            max_rounds=max_rounds,
            config_json={
                "provider": "rule",
                "intervention_context": intervention_context or {},
                "parent_run_id": str(parent_run_id) if parent_run_id else None,
                "based_on_branch_id": str(based_on_branch_id) if based_on_branch_id else None,
            },
            summary_json={},
            current_round=max_rounds,
            stop_reason="completed",
            parent_run_id=parent_run_id,
            based_on_branch_id=based_on_branch_id,
            commit=False,
        )

        states: list[WorldState] = []
        events: list[TimelineEvent] = []
        for round_no in range(1, max_rounds + 1):
            round_events = self._events_for_round(project.scenario_type, agents, round_no)
            event_ids: list[str] = []
            for index, event in enumerate(round_events, start=1):
                description = event["description"]
                if intervention_context and intervention_context.get("target_round_no") == round_no:
                    description = f"{description} 干预生效：{intervention_context.get('title')}。"
                event_code = f"sim_{str(run.id).replace('-', '')[:8]}_{round_no:02d}_{index:02d}"
                event_row = TimelineEvent(
                    id=uuid.uuid4(),
                    project_id=project.id,
                    run_id=run.id,
                    event_code=event_code,
                    event_type="simulated",
                    title=event["title"],
                    description=description,
                    happened_at_label=f"第{round_no}轮",
                    round_no=round_no,
                    importance_score=event["importance_score"],
                    related_entity_ids=event["related_entity_ids"],
                    payload_json={
                        "source_method": "rule",
                        "actor_role": event["actor_role"],
                        "intervention_context": intervention_context or {},
                    },
                )
                events.append(event_row)
                event_ids.append(str(event_row.id))

            states.append(
                WorldState(
                    id=uuid.uuid4(),
                    project_id=project.id,
                    run_id=run.id,
                    round_no=round_no,
                    snapshot_json={
                        "round_no": round_no,
                        "agent_count": len(agents),
                        "recent_event_ids": event_ids,
                        "agent_roles": [agent.role_type for agent in agents],
                        "metrics": {"active_agents": len(agents)},
                    },
                    state_hash=f"run-{run.id}-round-{round_no}",
                    is_checkpoint=True,
                )
            )

        create_simulation_timeline_events(self.db, events, commit=False)
        create_world_states(self.db, states, commit=False)
        run.summary_json = {
            "total_rounds": max_rounds,
            "total_events": len(events),
            "agent_count": len(agents),
        }
        if autocommit:
            self.db.commit()
            self.db.refresh(run)
        else:
            self.db.flush()
        return {
            "run_id": run.id,
            "status": run.status,
            "current_round": run.current_round,
            "total_events": len(events),
        }

    def get_run_detail(self, run_id: uuid.UUID) -> dict:
        run = get_simulation_run(self.db, run_id)
        if not run:
            raise ValueError("simulation run not found")
        return {
            "run": run,
            "states": list_world_states(self.db, run_id),
            "events": list_run_timeline_events(self.db, run_id),
        }

    def _events_for_round(self, scenario_type: str, agents: list, round_no: int) -> list[dict]:
        if scenario_type == "social_opinion":
            return self._social_round_events(agents, round_no)
        return self._case_round_events(agents, round_no)

    def _case_round_events(self, agents: list, round_no: int) -> list[dict]:
        events: list[dict] = []
        for agent in agents:
            if agent.role_type == "investigator":
                events.append(
                    {
                        "title": f"调查者推进取证 第{round_no}轮",
                        "description": "调查者继续核验证据与证词。",
                        "importance_score": 0.82,
                        "related_entity_ids": [str(agent.entity_id)],
                        "actor_role": agent.role_type,
                    }
                )
            elif agent.role_type == "witness":
                events.append(
                    {
                        "title": f"证人补充陈述 第{round_no}轮",
                        "description": "证人基于当前压力提供部分线索。",
                        "importance_score": 0.68,
                        "related_entity_ids": [str(agent.entity_id)],
                        "actor_role": agent.role_type,
                    }
                )
            elif agent.role_type == "suspect":
                events.append(
                    {
                        "title": f"嫌疑对象尝试规避 第{round_no}轮",
                        "description": "嫌疑对象采取防御性行动以降低暴露风险。",
                        "importance_score": 0.77,
                        "related_entity_ids": [str(agent.entity_id)],
                        "actor_role": agent.role_type,
                    }
                )
        return events

    def _social_round_events(self, agents: list, round_no: int) -> list[dict]:
        events: list[dict] = []
        for agent in agents:
            events.append(
                {
                    "title": f"{agent.role_type} 触发传播动作 第{round_no}轮",
                    "description": "角色根据当前立场进行传播或回应。",
                    "importance_score": 0.7,
                    "related_entity_ids": [str(agent.entity_id)],
                    "actor_role": agent.role_type,
                }
            )
        return events
