import uuid
from collections import Counter
from collections.abc import Callable
from datetime import datetime
from datetime import timezone

from sqlalchemy.orm import Session

from app.agents.contracts import AgentInitializationLLMOutput
from app.agents.llm_client import invoke_structured_json_with_raw
from app.agents.prompts import build_agent_initialization_prompt
from app.models.agent import Agent
from app.repositories.agent import clear_project_agents
from app.repositories.agent import create_agents
from app.repositories.extraction import list_entities
from app.repositories.extraction import list_relationships
from app.repositories.extraction import list_timeline_events
from app.repositories.project import create_job
from app.repositories.project import get_project
from app.repositories.project import update_job_status
from app.services.cancellation import register_operation
from app.services.cancellation import unregister_operation
from app.simulation.scenario_adapters import get_scenario_adapter


class AgentInitializationService:
    def __init__(self, db: Session):
        self.db = db

    def run(
        self,
        *,
        project_id: uuid.UUID,
        provider: str | None,
        mode: str | None = None,
        max_agents: int | None = None,
        is_cancelled_cb: Callable[[], bool] | None = None,
    ) -> dict:
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")

        entities = list_entities(self.db, project_id)
        relationships = list_relationships(self.db, project_id)
        timeline = list_timeline_events(self.db, project_id)
        adapter = get_scenario_adapter(project.scenario_type)
        scenario_template = adapter.to_template()
        if not entities:
            raise ValueError("no extracted entities available; run extract first")

        prov = (provider or "llm").strip().lower()
        if prov not in {"llm", "default", ""}:
            raise ValueError(f"unsupported agent init provider {provider!r}; use llm")

        entity_id_to_name = {str(item.id): item.name for item in entities}
        relation_degree: Counter[str] = Counter()
        for rel in relationships:
            relation_degree[str(rel.from_entity_id)] += 1
            relation_degree[str(rel.to_entity_id)] += 1

        pid = str(project_id)
        register_operation(pid)
        try:
            return self._run_with_cancellation(
                project_id=project_id,
                project=project,
                entities=entities,
                relationships=relationships,
                timeline=timeline,
                adapter=adapter,
                scenario_template=scenario_template,
                entity_id_to_name=entity_id_to_name,
                relation_degree=relation_degree,
                prov=prov,
                mode=mode,
                max_agents=max_agents,
                is_cancelled_cb=is_cancelled_cb,
            )
        finally:
            unregister_operation(pid)

    def _run_with_cancellation(
        self,
        *,
        project_id: uuid.UUID,
        project,
        entities: list,
        relationships: list,
        timeline: list,
        adapter,
        scenario_template: dict,
        entity_id_to_name: dict,
        relation_degree: Counter,
        prov: str,
        mode: str | None,
        max_agents: int | None,
        is_cancelled_cb: Callable[[], bool] | None,
    ) -> dict:
        # Create a Job record for observability
        agent_job = create_job(
            self.db,
            project_id=project_id,
            job_type="agent_init",
            status="running",
            request_json={
                "provider": prov,
                "mode": mode or "balanced",
                "max_agents": max_agents,
            },
            started_at=datetime.now(timezone.utc),
        )

        # Checkpoint #1: before LLM call
        if is_cancelled_cb is not None and is_cancelled_cb():
            update_job_status(
                self.db,
                job_id=agent_job.id,
                status="cancelled",
                finished_at=datetime.now(timezone.utc),
            )
            return {"cancelled": True, "agent_count": 0, "provider": prov, "roles": []}

        clear_project_agents(self.db, project_id)

        rels_by_entity: dict[str, list[dict]] = {}
        knowledge_by_entity: dict[str, list[str]] = {}
        timeline_mentions: Counter[str] = Counter()
        for rel in relationships:
            rels_by_entity.setdefault(str(rel.from_entity_id), []).append(
                {
                    "target_id": str(rel.to_entity_id),
                    "target_name": entity_id_to_name.get(str(rel.to_entity_id)),
                    "type": rel.relation_type,
                }
            )
        for event in timeline:
            for eid in event.related_entity_ids:
                knowledge_by_entity.setdefault(eid, []).append(event.event_code)
                timeline_mentions[eid] += 1

        entities_payload = [
            {
                "id": str(e.id),
                "entity_type": e.entity_type,
                "name": e.name,
                "summary": e.summary,
                "description": ((getattr(e, "description", None) or "")[:800] if getattr(e, "description", None) else None),
            }
            for e in entities
        ]
        relationships_payload = [
            {
                "from_name": entity_id_to_name.get(str(r.from_entity_id)),
                "to_name": entity_id_to_name.get(str(r.to_entity_id)),
                "relation_type": r.relation_type,
            }
            for r in relationships[:200]
        ]
        timeline_payload = [
            {
                "title": getattr(t, "title", None),
                "event_code": getattr(t, "event_code", None),
                "description": ((getattr(t, "description", None) or "")[:400] if getattr(t, "description", None) else None),
                "related_names": [entity_id_to_name.get(eid) for eid in (getattr(t, "related_entity_ids", None) or [])],
            }
            for t in timeline[:80]
        ]

        try:
            llm_result = invoke_structured_json_with_raw(
                AgentInitializationLLMOutput,
                build_agent_initialization_prompt(
                    scenario_type=project.scenario_type,
                    template_snapshot=scenario_template,
                    entities_payload=entities_payload,
                    relationships_payload=relationships_payload,
                    timeline_payload=timeline_payload,
                    max_agents=max_agents,
                ),
                task="agent_init",
                project_id=project_id,
                mode=mode,
            )
        except Exception as exc:
            msg = str(exc)
            agent_job.status = "failed"
            agent_job.error_message = f"{type(exc).__name__}: {exc}"
            agent_job.finished_at = datetime.now(timezone.utc)
            self.db.commit()
            if type(exc).__name__ in {"APITimeoutError", "TimeoutError"} or "Request timed out" in msg or "timed out" in msg:
                raise TimeoutError("agent_init_llm_timeout") from exc
            raise ValueError(f"agent_init_llm_failed: {type(exc).__name__}: {exc}") from exc

        # Checkpoint #2: after LLM call, before persistence
        if is_cancelled_cb is not None and is_cancelled_cb():
            update_job_status(
                self.db,
                job_id=agent_job.id,
                status="cancelled",
                finished_at=datetime.now(timezone.utc),
            )
            return {"cancelled": True, "agent_count": 0, "provider": prov, "roles": []}

        parsed = llm_result.parsed
        allowed_ids = {str(e.id) for e in entities}
        agent_rows: list[Agent] = []
        roles: list[str] = []
        seen_entity: set[str] = set()

        for item in parsed.agents:
            eid = (item.entity_id or "").strip()
            if eid not in allowed_ids or eid in seen_entity:
                continue
            seen_entity.add(eid)
            entity = next((e for e in entities if str(e.id) == eid), None)
            if not entity:
                continue
            block = item.persona
            role_type = (block.role_type or "agent").strip()[:64]
            if not role_type:
                continue
            roles.append(role_type)
            is_perp = bool(block.is_primary_perpetrator)

            persona_json = {
                "entity_name": entity.name,
                "summary": entity.summary,
                "scenario_type": project.scenario_type,
                "template_code": scenario_template.get("code"),
                "public_profile": {
                    "entity_name": entity.name,
                    "entity_type": entity.entity_type,
                    "summary": entity.summary,
                    "project_id": str(project_id),
                },
                "role_directive": block.role_directive or adapter.role_directive(role_type),
                "narrative_role": role_type,
                "investigation_objective": adapter.scenario_objective(role_type),
                "suspicion_profile": {
                    "relation_degree": relation_degree.get(str(entity.id), 0),
                    "timeline_mentions": timeline_mentions.get(str(entity.id), 0),
                    "is_primary_suspect": is_perp,
                },
                "private_truth": {
                    "is_perpetrator": is_perp,
                    "must_keep_hidden": is_perp,
                    "hidden_facts": list(block.hidden_facts or []),
                },
                "narrative_summary": block.narrative_summary,
            }

            agent_rows.append(
                Agent(
                    id=uuid.uuid4(),
                    project_id=project.id,
                    entity_id=entity.id,
                    role_type=role_type,
                    status="active",
                    goals_json=list(block.goals or [])[:24],
                    beliefs_json=list(block.beliefs or [])[:24],
                    traits_json=list(block.traits or [])[:16],
                    knowledge_scope_json=knowledge_by_entity.get(str(entity.id), []),
                    relations_json=rels_by_entity.get(str(entity.id), []),
                    action_space_json=list(block.actions or [])[:16],
                    persona_json=persona_json,
                    init_source="llm",
                )
            )

        if not agent_rows:
            agent_job.status = "failed"
            agent_job.error_message = "LLM returned no valid agents"
            agent_job.finished_at = datetime.now(timezone.utc)
            self.db.commit()
            raise ValueError("LLM returned no valid agents; check extraction quality and model output")

        # 若用户指定 max_agents：尽量保留主嫌（若存在），其余按 LLM 输出顺序截断
        if max_agents is not None:
            m = int(max_agents)
            if m > 0 and len(agent_rows) > m:
                perp = [a for a in agent_rows if (a.persona_json.get("private_truth") or {}).get("is_perpetrator")]
                kept: list[Agent] = []
                if perp:
                    kept.append(perp[0])
                for a in agent_rows:
                    if len(kept) >= m:
                        break
                    if a in kept:
                        continue
                    kept.append(a)
                agent_rows = kept

        create_agents(self.db, agent_rows)
        agent_job.status = "success"
        agent_job.finished_at = datetime.now(timezone.utc)
        agent_job.result_json = {
            "agent_count": len(agent_rows),
            "roles": sorted(set(roles)),
        }
        self.db.commit()
        return {
            "agent_count": len(agent_rows),
            "provider": "llm",
            "roles": sorted(set(roles)),
        }
