from __future__ import annotations

from app.simulation.schemas import BranchCandidate
from app.simulation.schemas import BranchEvaluationResult
from app.simulation.schemas import WorldStateSnapshot


class BranchEngine:
    def evaluate(
        self,
        *,
        scenario_type: str,
        world_state: WorldStateSnapshot,
        events: list[dict],
        branch_threshold: float,
        intervention_context: dict | None = None,
    ) -> BranchEvaluationResult:
        branches: list[BranchCandidate] = []

        if intervention_context:
            branches.append(
                BranchCandidate(
                    branch_name=f"{intervention_context.get('title', 'intervention')}_branch",
                    trigger_type="intervention",
                    trigger_reason=intervention_context.get("title", "intervention"),
                    probability_score=0.55,
                    risk_score=0.65,
                    branch_summary={"source": "intervention"},
                )
            )

        metrics = world_state.metrics
        if scenario_type == "social_opinion":
            attention = float(metrics.get("attention_level", 0))
            if attention >= max(1.0, branch_threshold * 10):
                branches.append(
                    BranchCandidate(
                        branch_name="舆情发酵分支",
                        trigger_type="threshold",
                        trigger_reason="attention_level exceeded threshold",
                        probability_score=0.62,
                        risk_score=0.72,
                        branch_summary={"attention_level": attention, "event_count": len(events)},
                    )
                )
        elif scenario_type == "world_cup_sim":
            heat = float(metrics.get("broadcast_heat", 0))
            if heat >= max(2.0, branch_threshold * 8):
                branches.append(
                    BranchCandidate(
                        branch_name="声浪引爆分支",
                        trigger_type="threshold",
                        trigger_reason="broadcast_heat crossed narrative threshold",
                        probability_score=0.6,
                        risk_score=0.55,
                        branch_summary={"broadcast_heat": heat, "event_count": len(events)},
                    )
                )
        elif scenario_type == "peer_review":
            depth = float(metrics.get("review_depth", 0))
            if depth >= max(2.0, branch_threshold * 6):
                branches.append(
                    BranchCandidate(
                        branch_name="审稿交锋分支",
                        trigger_type="threshold",
                        trigger_reason="review_depth reached narrative threshold",
                        probability_score=0.58,
                        risk_score=0.5,
                        branch_summary={"review_depth": depth, "event_count": len(events)},
                    )
                )
        elif scenario_type == "three_kingdoms":
            pm = float(metrics.get("plot_momentum", 0))
            if pm >= max(2.0, branch_threshold * 7):
                branches.append(
                    BranchCandidate(
                        branch_name="天下机变分支",
                        trigger_type="threshold",
                        trigger_reason="plot_momentum reached narrative threshold",
                        probability_score=0.61,
                        risk_score=0.66,
                        branch_summary={"plot_momentum": pm, "event_count": len(events)},
                    )
                )
        else:
            suspicion = float(metrics.get("suspicion_score", 0.0))
            if suspicion >= branch_threshold:
                branches.append(
                    BranchCandidate(
                        branch_name="嫌疑升级分支",
                        trigger_type="threshold",
                        trigger_reason="suspicion_score exceeded threshold",
                        probability_score=0.59,
                        risk_score=0.74,
                        branch_summary={"suspicion_score": suspicion, "event_count": len(events)},
                    )
                )

        limited = branches[:2]
        return BranchEvaluationResult(should_branch=bool(limited), branches=limited)
