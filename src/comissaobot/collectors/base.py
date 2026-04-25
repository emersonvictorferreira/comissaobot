from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import Offer


class OfferCollector(ABC):
    source: str

    @abstractmethod
    def search(self, keyword: str, limit: int) -> list[Offer]:
        raise NotImplementedError
