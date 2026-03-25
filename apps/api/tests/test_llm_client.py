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
        fake_llm = SimpleNamespace(invoke=lambda prompt: SimpleNamespace(content='{"value":"ok"}'))

        with patch("app.agents.llm_client.get_agent_llm", return_value=fake_llm):
            result1 = llm_client.invoke_structured_json_with_raw(_EchoModel, "same prompt", task="simulation_plan")
            result2 = llm_client.invoke_structured_json_with_raw(_EchoModel, "same prompt", task="simulation_plan")

        self.assertEqual(result1.parsed.value, "ok")
        self.assertEqual(result2.parsed.value, "ok")
        self.assertEqual(len(llm_client._STRUCTURED_RESULT_CACHE), 1)


if __name__ == "__main__":
    unittest.main()
