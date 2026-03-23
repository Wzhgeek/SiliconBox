from abc import ABC
from abc import abstractmethod


class BaseExtractor(ABC):
    provider_name: str = "base"

    @abstractmethod
    def extract(self, *, scenario_type: str, documents: list[dict]) -> dict:
        raise NotImplementedError

