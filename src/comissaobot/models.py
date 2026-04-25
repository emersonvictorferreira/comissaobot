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
    status: str
    message_text: str
    created_at: datetime
    review_message_id: int | None
