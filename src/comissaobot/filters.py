from __future__ import annotations

import re

from .config import Settings
from .models import Offer, OfferLearningStats

STOPWORDS = {
    "de",
    "do",
    "da",
    "dos",
    "das",
    "com",
    "sem",
    "para",
    "por",
    "na",
    "no",
    "e",
    "em",
    "a",
    "o",
    "os",
    "as",
}


def detect_category_from_text(text: str, settings: Settings) -> str:
    haystack = text.lower()
    for category, keywords in settings.category_keywords.items():
        if any(keyword in haystack for keyword in keywords):
            return category
    return "geral"


def detect_category(offer: Offer, settings: Settings) -> str:
    return detect_category_from_text(f"{offer.keyword} {offer.title}", settings)


def prioritize_search_terms(search_terms: list[str], settings: Settings) -> list[str]:
    def sort_key(term: str) -> tuple[int, int, str]:
        category = detect_category_from_text(term, settings)
        priority = settings.category_priorities.get(category, 999)
        # Prefer longer, more specific terms inside the same category.
        specificity = -len(term.strip())
        return (priority, specificity, term.lower())

    return sorted(search_terms, key=sort_key)


def build_fingerprint(offer: Offer) -> str:
    normalized = re.sub(r"[^a-z0-9 ]+", " ", offer.title.lower())
    tokens = [token for token in normalized.split() if token and token not in STOPWORDS]
    compact = []
    for token in tokens:
        if token not in compact:
            compact.append(token)
        if len(compact) >= 8:
            break
    return f"{offer.source}:{'-'.join(compact)}"


def _category_profile(category: str) -> dict[str, float]:
    profiles = {
        "informatica": {"min_discount": 12, "min_score": 42, "max_price": 900, "conversion_weight": 1.02},
        "casa": {"min_discount": 18, "min_score": 45, "max_price": 600, "conversion_weight": 1.03},
        "limpeza": {"min_discount": 15, "min_score": 40, "max_price": 220, "conversion_weight": 0.98},
        "beleza": {"min_discount": 20, "min_score": 45, "max_price": 350, "conversion_weight": 1.08},
        "moda": {"min_discount": 20, "min_score": 45, "max_price": 400, "conversion_weight": 1.05},
        "suplementos": {"min_discount": 10, "min_score": 40, "max_price": 350, "conversion_weight": 1.09},
        "audio": {"min_discount": 18, "min_score": 45, "max_price": 500, "conversion_weight": 1.12},
        "bebes": {"min_discount": 12, "min_score": 40, "max_price": 500, "conversion_weight": 1.01},
        "pets": {"min_discount": 12, "min_score": 40, "max_price": 350, "conversion_weight": 1.02},
        "celulares": {"min_discount": 15, "min_score": 42, "max_price": 700, "conversion_weight": 1.1},
        "eletroportateis": {"min_discount": 15, "min_score": 42, "max_price": 500, "conversion_weight": 1.0},
        "geral": {"min_discount": 20, "min_score": 45, "max_price": 250, "conversion_weight": 0.95},
    }
    return profiles.get(category, profiles["geral"])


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

    if offer.historical_score:
        score += offer.historical_score

    category_profile = _category_profile(offer.category or "geral")
    score *= category_profile["conversion_weight"]

    return round(min(score, 100), 1)


def build_learning_score(stats: OfferLearningStats) -> float:
    if stats.reviewed_count <= 0:
        return 0.0

    approval_rate = stats.approved_count / stats.reviewed_count
    rejection_rate = stats.rejected_count / stats.reviewed_count
    score = (approval_rate * 14) - (rejection_rate * 10)
    if stats.approved_count >= 3:
        score += 3
    return round(score, 1)


def assign_trust_badge(offer: Offer, stats: OfferLearningStats) -> None:
    if offer.score is None:
        offer.trust_badge = None
        return

    if offer.score >= 82 and stats.approved_count >= 2:
        offer.trust_badge = "Curadoria forte"
        return
    if offer.score >= 70:
        offer.trust_badge = "Alta chance"
        return
    if stats.approved_count >= 1:
        offer.trust_badge = "Historico bom"
        return
    offer.trust_badge = None


def finalize_offer_ranking(
    offer: Offer,
    settings: Settings,
    stats: OfferLearningStats,
) -> float:
    offer.historical_score = build_learning_score(stats)
    score = estimate_offer_score(offer, settings)
    offer.score = score
    offer.rank_score = round(score + offer.historical_score, 1)
    assign_trust_badge(offer, stats)
    return score


def prepare_offer(offer: Offer, settings: Settings) -> None:
    offer.category = detect_category(offer, settings)
    offer.fingerprint = build_fingerprint(offer)


def is_offer_candidate(
    offer: Offer,
    settings: Settings,
    stats: OfferLearningStats | None = None,
) -> bool:
    prepare_offer(offer, settings)
    profile = _category_profile(offer.category or "geral")

    if offer.current_price < settings.min_price:
        return False
    max_price = min(settings.max_price, profile["max_price"])
    if offer.current_price > max_price:
        return False
    min_discount = min(settings.min_discount_percent, profile["min_discount"])
    if offer.discount_percent < min_discount:
        return False
    score = finalize_offer_ranking(offer, settings, stats or OfferLearningStats(0, 0, 0))
    min_score = min(settings.min_offer_score, profile["min_score"])
    if score < min_score:
        return False
    return True
