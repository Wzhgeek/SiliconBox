def _lazy_import_plot_dev():
    from app.simulation.plot_development_engine import PlotDevelopmentEngine  # noqa: PLC0415
    return PlotDevelopmentEngine


def get_plot_development_engine():
    """Lazy factory to avoid circular import via app.agents.llm_client."""
    return _lazy_import_plot_dev()


__all__ = [
    "AgentContext",
    "BranchEvaluationResult",
    "CandidateAction",
    "DecisionResult",
    "Observation",
    "PlotDevelopmentEngine",
    "RuleCheckResult",
    "SimulationOrchestrator",
    "SimulationRunConfig",
    "SimulationStepResult",
    "TimelineEventPayload",
    "WorldStateSnapshot",
]
