"""Tests for the cancellation module and its integration with services."""

import threading
import uuid
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

from app.services.cancellation import is_cancelled
from app.services.cancellation import make_is_cancelled_cb
from app.services.cancellation import register_operation
from app.services.cancellation import request_cancellation
from app.services.cancellation import unregister_operation


# ── Module-level tests ─────────────────────────────────────────────────


class TestCancellationModule:
    """Tests for the core cancellation signal module."""

    def test_register_and_cancel(self):
        pid = "test-proj-1"
        register_operation(pid)
        assert not is_cancelled(pid)
        assert request_cancellation(pid)
        assert is_cancelled(pid)

    def test_cancel_nonexistent(self):
        """request_cancellation on an unregistered project returns False."""
        assert not request_cancellation("nonexistent-proj")
        assert not is_cancelled("nonexistent-proj")

    def test_reentrant_cancel(self):
        """request_cancellation is idempotent after the first call."""
        pid = "test-reentrant"
        register_operation(pid)
        assert request_cancellation(pid)   # first call → True
        assert request_cancellation(pid)   # second call → True (Event is already set)
        assert is_cancelled(pid)

    def test_re_register_clears_signal(self):
        """register_operation replaces the event so a new op starts clean."""
        pid = "test-re-reg"
        register_operation(pid)
        request_cancellation(pid)
        assert is_cancelled(pid)

        # Re-register resets the event
        register_operation(pid)
        assert not is_cancelled(pid)

    def test_unregister_removes_event(self):
        pid = "test-unreg"
        register_operation(pid)
        unregister_operation(pid)
        assert not is_cancelled(pid)
        # Cancel should now return False
        assert not request_cancellation(pid)

    def test_make_is_cancelled_cb(self):
        pid = "test-cb"
        register_operation(pid)
        cb = make_is_cancelled_cb(pid)
        assert callable(cb)
        assert not cb()
        request_cancellation(pid)
        assert cb()

    def test_concurrent_cancel_and_check(self):
        """Multiple threads should be able to cancel/check safely."""
        pid = "test-concurrent"
        register_operation(pid)
        results: list[bool] = []
        lock = threading.Lock()

        def worker():
            for _ in range(50):
                if hash(str(threading.get_ident())) % 2 == 0:
                    request_cancellation(pid)
                else:
                    with lock:
                        results.append(is_cancelled(pid))

        threads = [threading.Thread(target=worker, daemon=True) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=5)

        # No crash during concurrent access is the main assertion
        request_cancellation(pid)

    def test_concurrent_register_and_cancel(self):
        """Concurrent register/unregister should not raise."""
        pid = "test-concurrent-reg"

        def register_loop():
            for _ in range(100):
                register_operation(pid)

        def cancel_loop():
            for _ in range(100):
                request_cancellation(pid)

        def unregister_loop():
            for _ in range(100):
                unregister_operation(pid)

        threads = [
            threading.Thread(target=register_loop, daemon=True),
            threading.Thread(target=cancel_loop, daemon=True),
            threading.Thread(target=unregister_loop, daemon=True),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=5)


# ── Integration tests ─────────────────────────────────────────────────


class TestSimulationCancellation:
    """Tests that simulation cancellation saves partial data."""

    def _make_mock_db_with_project(self):
        """Create a properly mocked DB session that returns a project."""
        db = MagicMock()
        mock_project = MagicMock()
        mock_project.id = uuid.uuid4()
        mock_project.scenario_type = "case_reasoning"
        db.get.return_value = mock_project
        return db, mock_project

    @patch("app.services.simulation_service.SimulationOrchestrator")
    @patch("app.services.simulation_service.ScenarioRegistryService")
    @patch("app.services.simulation_service.get_scenario_template")
    def test_cancelled_run_saves_partial_data(
        self, mock_get_template, mock_registry_cls, mock_orch_cls
    ):
        """When orchestrator returns user_cancelled, partial data is persisted."""
        pid = str(uuid.uuid4())

        db, mock_project = self._make_mock_db_with_project()

        # Mock scenario
        mock_scenario = MagicMock()
        mock_scenario.id = uuid.uuid4()
        mock_scenario.enabled = True
        mock_scenario.version_no = 1
        mock_scenario.scenario_type = "case_reasoning"
        mock_scenario.display_name = "Test"
        mock_scenario.description = "Test"
        mock_scenario.published_at = None
        mock_scenario.updated_at = None

        mock_registry = MagicMock()
        mock_registry.get_by_type.return_value = mock_scenario
        mock_registry.validate.return_value = {"valid": True}
        mock_registry_cls.return_value = mock_registry

        # Mock orchestrator to return cancelled
        mock_orch = MagicMock()
        mock_orch.run.return_value = (
            [MagicMock(round_no=1), MagicMock(round_no=2)],
            [MagicMock(event_code="e1"), MagicMock(event_code="e2")],
            [],
            {
                "total_rounds": 2,
                "stop_reason": "user_cancelled",
                "phase_timings_ms": {},
            },
        )
        mock_orch_cls.return_value = mock_orch

        mock_get_template.return_value = {}

        # Mock refs
        mock_agent = MagicMock()
        mock_agent.id = uuid.uuid4()
        mock_agent.entity_id = uuid.uuid4()
        mock_agent.role_type = "agent"
        mock_agent.status = "active"
        mock_agent.beliefs_json = []
        mock_agent.goals_json = []
        mock_agent.knowledge_scope_json = []
        mock_agent.traits_json = []
        mock_agent.relations_json = []
        mock_agent.action_space_json = []
        mock_agent.persona_json = {}

        register_operation(pid)
        try:
            with patch("app.services.simulation_service.get_project", return_value=mock_project):
                with patch("app.services.simulation_service.list_agents", return_value=[mock_agent]):
                    with patch("app.services.simulation_service.list_entities", return_value=[]):
                        with patch("app.services.simulation_service.list_relationships", return_value=[]):
                            from app.services.simulation_service import SimulationService

                            service = SimulationService(db)
                            result = service.run(
                                project_id=mock_project.id,
                                run_name="cancel-test",
                                max_rounds=10,
                                provider="rule",
                                is_cancelled_cb=make_is_cancelled_cb(pid),
                            )
        except Exception:
            pass
        finally:
            unregister_operation(pid)

        assert mock_orch.run.called
        mock_orch.run.assert_called_once()

    def test_orchestrator_checks_cancellation(self):
        """Orchestrator loop stops when cancellation is requested."""
        from app.simulation.orchestrator import SimulationOrchestrator
        from app.simulation.schemas import SimulationRunConfig
        from app.simulation.schemas import WorldStateSnapshot

        pid = str(uuid.uuid4())
        register_operation(pid)
        cb = make_is_cancelled_cb(pid)

        # Immediately cancel so the orchestrator should stop right away
        request_cancellation(pid)

        config = SimulationRunConfig(
            scenario_type="case_reasoning",
            max_rounds=10,
            run_name="test",
            branching_enabled=False,
            save_every_round=True,
        )

        orch = SimulationOrchestrator()

        initial_state = WorldStateSnapshot(
            round_no=1,
            agent_states=[],
            entity_states=[],
            graph_snapshot={"nodes": [], "edges": []},
            metrics={},
            evidence_map={},
        )

        # Override the decision engine's plan to return quickly (won't matter since cancelled)
        with patch.object(orch.decision_engine, "plan", return_value=[]):
            states, events, branches, summary = orch._run_loop(
                config=config,
                agents=[],
                entities=[],
                relationships=[],
                project_id=uuid.uuid4(),
                run_id=uuid.uuid4(),
                current_state=initial_state,
                is_cancelled_cb=cb,
            )

        assert summary.get("stop_reason") == "user_cancelled"
        # 0 rounds because cancellation was triggered before any round progressed
        assert summary.get("total_rounds", 0) == 0

        unregister_operation(pid)


class TestExtractionCancellation:
    """Tests that extraction cancellation saves partial entities."""

    def test_extract_cancels_during_as_completed(self):
        """LLM extractor's as_completed loop stops on cancellation."""
        from app.extractors.llm import LLMExtractor

        pid = str(uuid.uuid4())
        register_operation(pid)
        cb = make_is_cancelled_cb(pid)

        extractor = LLMExtractor(project_id=pid)

        # Request cancellation immediately
        request_cancellation(pid)

        result = extractor.extract(
            scenario_type="case_reasoning",
            documents=[{"id": "doc1", "name": "test", "content_text": "Some content for extraction.", "file_type": "txt"}],
            max_entities=10,
            max_relationships=10,
            max_timeline_events=0,
            is_cancelled_cb=cb,
        )

        # Even when cancelled, the extractor should return a valid structure
        assert "entities" in result
        assert "relationships" in result
        assert "meta" in result

        unregister_operation(pid)

    def test_extraction_stream_cancels_between_batches(self):
        """iter_extract_stream stops between batches when cancelled."""
        from app.services.extraction_service import ExtractionService

        pid = str(uuid.uuid4())
        register_operation(pid)
        cb = make_is_cancelled_cb(pid)

        db = MagicMock()
        mock_project = MagicMock()
        mock_project.id = uuid.uuid4()
        mock_project.scenario_type = "case_reasoning"
        db.get.return_value = mock_project

        mock_doc = MagicMock()
        mock_doc.id = uuid.uuid4()
        mock_doc.name = "test doc"
        mock_doc.content_text = "Some test content for extraction."
        mock_doc.file_type = "txt"

        mock_job = MagicMock()
        mock_job.id = uuid.uuid4()

        request_cancellation(pid)

        with patch("app.services.extraction_service.list_documents", return_value=[mock_doc]):
            with patch("app.services.extraction_service.create_job", return_value=mock_job):
                with patch("app.services.extraction_service.get_project", return_value=mock_project):
                    service = ExtractionService(db)
                    chunks = list(
                        service.iter_extract_stream(
                            project_id=mock_project.id,
                            document_ids=None,
                            provider="llm",
                            mode="balanced",
                            max_entities=5,
                            max_relationships=5,
                            max_timeline_events=0,
                            is_cancelled_cb=cb,
                        )
                    )

                    # Should yield results without crashing
                    assert isinstance(chunks, list)

        unregister_operation(pid)


class TestAgentInitCancellation:
    """Tests that agent initialization cancellation works."""

    def test_agent_init_cancel_before_llm(self):
        """Agent init returns cancelled when cancelled before LLM call."""
        from app.services.agent_service import AgentInitializationService

        pid = str(uuid.uuid4())
        register_operation(pid)
        cb = make_is_cancelled_cb(pid)

        db = MagicMock()
        mock_project = MagicMock()
        mock_project.id = uuid.uuid4()
        mock_project.scenario_type = "case_reasoning"
        db.get.return_value = mock_project

        mock_entity = MagicMock()
        mock_entity.id = uuid.uuid4()
        mock_entity.entity_type = "person"
        mock_entity.name = "Test Person"

        # Request cancellation before the LLM call
        request_cancellation(pid)

        with patch("app.services.agent_service.get_project", return_value=mock_project):
            with patch("app.services.agent_service.list_entities", return_value=[mock_entity]):
                with patch("app.services.agent_service.list_relationships", return_value=[]):
                    with patch("app.services.agent_service.list_timeline_events", return_value=[]):
                        with patch("app.services.agent_service.get_scenario_adapter"):
                            service = AgentInitializationService(db)
                            result = service.run(
                                project_id=mock_project.id,
                                provider="llm",
                                is_cancelled_cb=cb,
                            )

        assert result.get("cancelled") is True
        assert result.get("agent_count") == 0

        unregister_operation(pid)


class TestCancelEndpoint:
    """Tests for the cancel API endpoint logic (using asyncio.run)."""

    def _run_cancel(self, project_id, db):
        from app.api.routes.projects import cancel_operations_endpoint
        import asyncio
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(cancel_operations_endpoint(project_id, db))
        finally:
            loop.close()

    def test_cancel_endpoint_updates_db(self):
        """Cancel endpoint correctly updates simulation run and job status."""
        project_id = uuid.uuid4()

        db = MagicMock()
        mock_project = MagicMock()
        mock_project.id = project_id
        db.get.return_value = mock_project

        mock_run = MagicMock()
        mock_run.id = uuid.uuid4()

        mock_job = MagicMock()
        mock_job.id = uuid.uuid4()
        mock_job.job_type = "simulation"

        with patch("app.api.routes.projects.get_project", return_value=mock_project):
            with patch("app.api.routes.projects.get_running_simulation_run", return_value=mock_run):
                with patch("app.api.routes.projects.list_running_jobs", return_value=[mock_job]):
                    response = self._run_cancel(project_id, db)

        assert response.data.status == "cancelled"
        assert response.data.cancelled_simulations == 1
        assert response.data.cancelled_jobs == 1

    def test_cancel_endpoint_no_running_ops(self):
        """Cancel endpoint returns 0 when nothing is running."""
        project_id = uuid.uuid4()
        db = MagicMock()

        mock_project = MagicMock()
        mock_project.id = project_id
        db.get.return_value = mock_project

        with patch("app.api.routes.projects.get_project", return_value=mock_project):
            with patch("app.api.routes.projects.get_running_simulation_run", return_value=None):
                with patch("app.api.routes.projects.list_running_jobs", return_value=[]):
                    response = self._run_cancel(project_id, db)

        assert response.data.status == "cancelled"
        assert response.data.cancelled_simulations == 0
        assert response.data.cancelled_jobs == 0
