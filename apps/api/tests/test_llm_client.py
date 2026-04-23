from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pydantic import BaseModel

from app.agents import llm_client


class _EchoModel(BaseModel):
    value: str


class LLMClientCacheTest(unittest.TestCase):
    def test_structured_call_uses_cache_for_same_task_and_prompt(self) -> None:
        llm_client._STRUCTURED_RESULT_CACHE.clear()
        llm_client._ROUTE_CACHE.clear()
        fake_llm = SimpleNamespace(invoke=lambda prompt: SimpleNamespace(content='{"value":"ok"}', response_metadata={}))

        with (
            patch("app.agents.llm_client.get_agent_llm", return_value=fake_llm),
            patch(
                "app.agents.llm_client._plan_primary_config",
                return_value=llm_client.ResolvedLLMConfig(
                    source="env_fallback",
                    provider_name="primary",
                    provider_kind="openai_compatible",
                    transport_kind="openai_compatible",
                    endpoint_type="chat_completions",
                    base_url="https://example.com/v1",
                    api_key="key",
                    model="test-model",
                    timeout_seconds=20,
                    max_retries=1,
                    policy_code=None,
                ),
            ),
        ):
            result1 = llm_client.invoke_structured_json_with_raw(_EchoModel, "same prompt", task="simulation_plan")
            result2 = llm_client.invoke_structured_json_with_raw(_EchoModel, "same prompt", task="simulation_plan")

        self.assertEqual(result1.parsed.value, "ok")
        self.assertEqual(result2.parsed.value, "ok")
        self.assertEqual(len(llm_client._STRUCTURED_RESULT_CACHE), 1)

    def test_build_provider_metadata_uses_task_provider_map(self) -> None:
        with patch(
            "app.agents.llm_client._plan_primary_config",
            return_value=llm_client.ResolvedLLMConfig(
                source="database_policy",
                provider_name="fast",
                provider_kind="openai_compatible",
                transport_kind="openai_compatible",
                endpoint_type="chat_completions",
                base_url="https://example.com/v1",
                api_key="key",
                model="fast-model",
                timeout_seconds=18,
                max_retries=1,
                policy_code="db-fast-simulation",
            ),
        ):
            metadata = llm_client.build_provider_metadata("simulation_decision")

        self.assertEqual(metadata["provider"], "fast")
        self.assertEqual(metadata["provider_kind"], "openai_compatible")
        self.assertEqual(metadata["model"], "fast-model")
        self.assertEqual(metadata["base_url_host"], "example.com")
        self.assertEqual(metadata["policy_code"], "db-fast-simulation")


if __name__ == "__main__":
    unittest.main()
