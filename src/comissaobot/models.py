from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True)
class Offer:
    source: str
    title: str
    product_url: str
    image_url: str | None
    current_price: float
    original_price: float | None
    discount_percent: float
    keyword: str
    seller: str | None = None
    rating: float | None = None
    review_count: int | None = None
    score: float | None = None
    category: str | None = None
    fingerprint: str | None = None
    historical_score: float = 0.0
    rank_score: float | None = None
    trust_badge: str | None = None


@dataclass(slots=True)
class StoredOffer:
    id: int
    source: str
    title: str
    product_url: str
    affiliate_url: str
    short_code: str | None
    short_url: str | None
    image_url: str | None
    current_price: float
    original_price: float | None
    discount_percent: float
    keyword: str
    category: str | None
    fingerprint: str | None
    status: str
    message_text: str
    created_at: datetime
    review_message_id: int | None
    decision_at: datetime | None = None
    historical_score: float = 0.0
    rank_score: float | None = None


@dataclass(slots=True)
class OfferLearningStats:
    reviewed_count: int
    approved_count: int
    rejected_count: int


@dataclass(slots=True)
class RankedOffer:
    title: str
    source: str
    category: str | None
    keyword: str
    approval_rate: float
    approved_count: int
    average_score: float
