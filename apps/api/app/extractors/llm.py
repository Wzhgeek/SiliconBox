from app.extractors.base import BaseExtractor


class LLMExtractor(BaseExtractor):
    provider_name = "llm"

    def extract(self, *, scenario_type: str, documents: list[dict]) -> dict:
        raise NotImplementedError("LLM extractor is not implemented yet, but should return entities, relationships, and timeline_events")
