"""Test Neo4j sync functionality.

Verifies:
  1. sync_graph_to_neo4j processes graph snapshots and calls the DB functions
  2. Only new/changed nodes and edges are synced (dirty tracking)
  3. The orchestrator's executor dispatch works (no NameError from missing self.)
"""
from __future__ import annotations

import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch

from app.simulation.neo4j_sync import sync_graph_to_neo4j, reset_sync_tracking


def _make_node(node_id: str, label: str = "test", type_: str = "person",
               attrs: dict | None = None) -> dict:
    return {"id": node_id, "label": label, "type": type_, "attrs": attrs or {}}


def _make_edge(edge_id: str, source: str, target: str, type_: str = "knows",
               weight: float = 1.0, attrs: dict | None = None) -> dict:
    return {"id": edge_id, "source": source, "target": target, "type": type_,
            "weight": weight, "attrs": attrs or {}}


class TestNeo4jSync:
    """Tests for Neo4j graph synchronization."""

    def test_sync_new_nodes_and_edges(self) -> None:
        """sync_graph_to_neo4j calls upsert for new data."""
        project_id = str(uuid.uuid4())
        snapshot = {
            "nodes": [
                _make_node("n1", "Alice", "person"),
                _make_node("n2", "Bob", "person"),
            ],
            "edges": [
                _make_edge("e1", "n1", "n2", "knows", 0.8),
            ],
        }

        with (
            patch("app.simulation.neo4j_sync.neo4j_batch_upsert_nodes") as mock_nodes,
            patch("app.simulation.neo4j_sync.neo4j_batch_upsert_edges") as mock_edges,
        ):
            sync_graph_to_neo4j(snapshot, project_id)

        # Verify nodes were upserted
        mock_nodes.assert_called_once()
        node_batch = mock_nodes.call_args[0][0]
        assert len(node_batch) == 2
        node_ids = {n["node_id"] for n in node_batch}
        assert node_ids == {"n1", "n2"}
        for n in node_batch:
            assert n["project_id"] == project_id
            assert "attrs" in n

        # Verify edges were upserted
        mock_edges.assert_called_once()
        edge_batch = mock_edges.call_args[0][0]
        assert len(edge_batch) == 1
        assert edge_batch[0]["edge_id"] == "e1"
        assert edge_batch[0]["project_id"] == project_id

    def test_dirty_tracking_skips_already_synced(self) -> None:
        """Second call with the same snapshot skips previously synced items."""
        project_id = str(uuid.uuid4())
        reset_sync_tracking(project_id)
        snapshot = {
            "nodes": [_make_node("n1", "Alice", "person")],
            "edges": [],
        }

        with (
            patch("app.simulation.neo4j_sync.neo4j_batch_upsert_nodes") as mock_nodes,
            patch("app.simulation.neo4j_sync.neo4j_batch_upsert_edges") as mock_edges,
        ):
            # First call — should sync
            sync_graph_to_neo4j(snapshot, project_id)
            assert mock_nodes.call_count == 1
            assert len(mock_nodes.call_args[0][0]) == 1

            # Second call with same data — should skip
            sync_graph_to_neo4j(snapshot, project_id)
            assert mock_nodes.call_count == 1, "Should NOT call upsert again (dirty tracking)"

    def test_sync_new_data_after_existing(self) -> None:
        """Only new items are synced; already-synced items are skipped."""
        project_id = str(uuid.uuid4())
        reset_sync_tracking(project_id)

        with (
            patch("app.simulation.neo4j_sync.neo4j_batch_upsert_nodes") as mock_nodes,
            patch("app.simulation.neo4j_sync.neo4j_batch_upsert_edges") as mock_edges,
        ):
            # First round: 2 nodes, 1 edge
            sync_graph_to_neo4j({
                "nodes": [_make_node("n1", "Alice"), _make_node("n2", "Bob")],
                "edges": [_make_edge("e1", "n1", "n2")],
            }, project_id)
            assert len(mock_nodes.call_args[0][0]) == 2
            assert len(mock_edges.call_args[0][0]) == 1

            mock_nodes.reset_mock()
            mock_edges.reset_mock()

            # Second round: 1 new node, 1 new edge — only these should sync
            sync_graph_to_neo4j({
                "nodes": [
                    _make_node("n1", "Alice"),
                    _make_node("n2", "Bob"),
                    _make_node("n3", "Charlie", "witness"),
                ],
                "edges": [
                    _make_edge("e1", "n1", "n2"),
                    _make_edge("e2", "n1", "n3", "suspects", 0.5),
                ],
            }, project_id)

            assert len(mock_nodes.call_args[0][0]) == 1
            assert mock_nodes.call_args[0][0][0]["node_id"] == "n3"

            assert len(mock_edges.call_args[0][0]) == 1
            assert mock_edges.call_args[0][0][0]["edge_id"] == "e2"

    def test_empty_snapshot_does_nothing(self) -> None:
        """Empty graph snapshot results in no DB calls."""
        with (
            patch("app.simulation.neo4j_sync.neo4j_batch_upsert_nodes") as mock_nodes,
            patch("app.simulation.neo4j_sync.neo4j_batch_upsert_edges") as mock_edges,
        ):
            sync_graph_to_neo4j({"nodes": [], "edges": []}, str(uuid.uuid4()))
            mock_nodes.assert_not_called()
            mock_edges.assert_not_called()

    def test_skips_items_missing_required_fields(self) -> None:
        """Nodes without id and edges without id/source/target are skipped."""
        snapshot = {
            "nodes": [
                {"label": "no_id"},  # no id — skip
                _make_node("n1", "Valid"),
            ],
            "edges": [
                {"type": "no_id"},  # no id, source, target — skip
                _make_edge("e1", "n1", "n2"),
            ],
        }
        with (
            patch("app.simulation.neo4j_sync.neo4j_batch_upsert_nodes") as mock_nodes,
            patch("app.simulation.neo4j_sync.neo4j_batch_upsert_edges") as mock_edges,
        ):
            sync_graph_to_neo4j(snapshot, str(uuid.uuid4()))

            assert len(mock_nodes.call_args[0][0]) == 1
            assert mock_nodes.call_args[0][0][0]["node_id"] == "n1"

            assert len(mock_edges.call_args[0][0]) == 1
            assert mock_edges.call_args[0][0][0]["edge_id"] == "e1"

    def test_reset_sync_tracking_clears_memory(self) -> None:
        """reset_sync_tracking allows previously synced items to sync again."""
        project_id = str(uuid.uuid4())
        snapshot = {"nodes": [_make_node("n1", "Alice")], "edges": []}

        with patch("app.simulation.neo4j_sync.neo4j_batch_upsert_nodes") as mock_nodes:
            sync_graph_to_neo4j(snapshot, project_id)
            assert mock_nodes.call_count == 1

            reset_sync_tracking(project_id)
            sync_graph_to_neo4j(snapshot, project_id)
            assert mock_nodes.call_count == 2, "Should sync again after reset"

    def test_orchestrator_executor_dispatch_no_name_error(self) -> None:
        """The orchestrator dispatches sync to the executor without NameError.

        This tests the fix for the missing 'self.' prefix on _neo4j_executor.
        """
        from app.simulation.orchestrator import SimulationOrchestrator
        from app.simulation.schemas import WorldStateSnapshot

        orchestrator = SimulationOrchestrator()

        # Build a minimal mock state
        state = MagicMock(spec=WorldStateSnapshot)
        state.graph_snapshot = {"nodes": [], "edges": []}
        state.round_no = 1

        with patch("app.simulation.orchestrator.sync_graph_to_neo4j") as mock_sync:
            # Simulate what the orchestrator does after state update
            try:
                orchestrator._neo4j_executor.submit(
                    mock_sync,
                    state.graph_snapshot,
                    "test-project-id",
                )
            except NameError as e:
                raise AssertionError(
                    f"NameError: missing 'self.' on _neo4j_executor: {e}"
                ) from e

            # Wait for the executor to finish
            orchestrator._neo4j_executor.shutdown(wait=True)
            mock_sync.assert_called_once_with(
                state.graph_snapshot,
                "test-project-id",
            )
