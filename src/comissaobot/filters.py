from __future__ import annotations

from .config import Settings
from .models import Offer


def estimate_offer_score(offer: Offer, settings: Settings) -> float:
    score = 0.0

    score += min(offer.discount_percent, 70) * 0.7

    if offer.original_price and offer.original_price > offer.current_price:
        savings = offer.original_price - offer.current_price
        score += min(savings, 150) * 0.18

    if settings.preferred_min_price <= offer.current_price <= settings.preferred_max_price:
        score += 12
    elif offer.current_price < settings.preferred_min_price:
        score += 4

    if offer.rating is not None:
        score += max(offer.rating - 3.5, 0) * 8

    if offer.review_count is not None:
        score += min(offer.review_count, 500) * 0.03

    if offer.seller:
        score += 5

    return round(min(score, 100), 1)


def is_offer_candidate(offer: Offer, settings: Settings) -> bool:
    if offer.current_price < settings.min_price:
        return False
    if offer.current_price > settings.max_price:
        return False
    if offer.discount_percent < settings.min_discount_percent:
        return False
    score = estimate_offer_score(offer, settings)
    offer.score = score
    if score < settings.min_offer_score:
        return False
    return True
