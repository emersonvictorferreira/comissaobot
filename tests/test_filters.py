from pathlib import Path

from comissaobot.config import Settings
from comissaobot.affiliate import build_affiliate_url
from comissaobot.filters import (
    build_fingerprint,
    build_learning_score,
    detect_category,
    detect_category_from_text,
    estimate_offer_score,
    finalize_offer_ranking,
    is_offer_candidate,
    prioritize_search_terms,
)
from comissaobot.models import Offer, OfferLearningStats


def _settings() -> Settings:
    return Settings(
        telegram_bot_token="token",
        telegram_review_chat_id="1",
        telegram_publish_chat_id="2",
        whatsapp_enabled=False,
        whatsapp_access_token="",
        whatsapp_phone_number_id="",
        whatsapp_recipients=[],
        shortener_base_url="",
        shortener_host="127.0.0.1",
        shortener_port=8787,
        marketplaces=["mercadolivre"],
        search_terms=["fone bluetooth"],
        category_keywords={"audio": ["fone bluetooth"], "geral": []},
        category_priorities={"audio": 1, "geral": 99},
        min_discount_percent=20,
        min_offer_score=45,
        min_price=25,
        max_price=250,
        preferred_min_price=39,
        preferred_max_price=199,
        max_results_per_source=10,
        scan_interval_seconds=900,
        pending_ttl_hours=48,
        headless=True,
        browser_channel="chrome",
        shopee_min_delay_ms=1800,
        shopee_max_delay_ms=4200,
        shopee_user_data_dir=Path("data/shopee-profile"),
        affiliate_templates={"mercadolivre": "{item_id}", "amazon": "{asin}", "shopee": "{item_id}"},
        database_path=Path("data/offers.db"),
    )


def test_offer_with_valid_discount_and_price_is_candidate() -> None:
    offer = Offer(
        source="mercadolivre",
        title="Produto Teste",
        product_url="https://example.com/item",
        image_url=None,
        current_price=99.90,
        original_price=149.90,
        discount_percent=33,
        keyword="fone bluetooth",
        rating=4.8,
    )
    assert is_offer_candidate(offer, _settings()) is True


def test_offer_outside_price_range_is_rejected() -> None:
    offer = Offer(
        source="mercadolivre",
        title="Produto Teste",
        product_url="https://example.com/item",
        image_url=None,
        current_price=19.90,
        original_price=39.90,
        discount_percent=50,
        keyword="fone bluetooth",
    )
    assert is_offer_candidate(offer, _settings()) is False


def test_offer_score_rewards_discount_and_good_price_band() -> None:
    offer = Offer(
        source="mercadolivre",
        title="Produto Teste",
        product_url="https://example.com/item",
        image_url=None,
        current_price=79.90,
        original_price=149.90,
        discount_percent=46,
        keyword="fone bluetooth",
        rating=4.7,
    )
    offer.category = "audio"
    assert estimate_offer_score(offer, _settings()) >= 45


def test_category_and_fingerprint_are_computed() -> None:
    offer = Offer(
        source="mercadolivre",
        title="Fone Bluetooth Gamer Preto",
        product_url="https://example.com/item",
        image_url=None,
        current_price=79.90,
        original_price=149.90,
        discount_percent=46,
        keyword="fone bluetooth",
    )
    assert detect_category(offer, _settings()) == "audio"
    assert build_fingerprint(offer).startswith("mercadolivre:")


def test_affiliate_url_supports_marketplace_specific_placeholders() -> None:
    url = "https://produto.mercadolivre.com.br/MLB123456789-exemplo"
    assert build_affiliate_url("mercadolivre", url, _settings().affiliate_templates) == "MLB123456789"


def test_amazon_affiliate_url_uses_tag_with_canonical_dp_link() -> None:
    templates = _settings().affiliate_templates | {
        "amazon": "https://www.amazon.com.br/dp/{asin}?tag=radardeof097f-20"
    }
    url = "https://www.amazon.com.br/dp/B0AAQL8VU4/ref=something"

    assert build_affiliate_url("amazon", url, templates) == (
        "https://www.amazon.com.br/dp/B0AAQL8VU4?tag=radardeof097f-20"
    )


def test_amazon_affiliate_url_falls_back_to_original_url_with_tag() -> None:
    templates = _settings().affiliate_templates | {
        "amazon": "https://www.amazon.com.br/dp/{asin}?tag=radardeof097f-20"
    }
    url = "https://www.amazon.com.br/gp/slredirect/picassoRedirect.html?url=%2Fsomewhere"

    assert "tag=radardeof097f-20" in build_affiliate_url("amazon", url, templates)


def test_term_priority_favors_more_commercial_categories_first() -> None:
    settings = _settings()
    settings.category_keywords = {
        "audio": ["fone bluetooth"],
        "casa": ["air fryer"],
        "limpeza": ["sabao liquido"],
        "geral": [],
    }
    settings.category_priorities = {
        "audio": 1,
        "casa": 2,
        "limpeza": 3,
        "geral": 99,
    }
    terms = ["sabao liquido", "air fryer", "fone bluetooth"]

    assert prioritize_search_terms(terms, settings) == [
        "fone bluetooth",
        "air fryer",
        "sabao liquido",
    ]


def test_detect_category_from_text_uses_keyword_map() -> None:
    assert detect_category_from_text("oferta de fone bluetooth gamer", _settings()) == "audio"


def test_learning_score_rewards_approval_history() -> None:
    stats = OfferLearningStats(reviewed_count=5, approved_count=4, rejected_count=1)

    assert build_learning_score(stats) > 0


def test_finalize_offer_ranking_sets_badge_and_rank_score() -> None:
    offer = Offer(
        source="mercadolivre",
        title="Fone Bluetooth Premium",
        product_url="https://example.com/item",
        image_url=None,
        current_price=89.90,
        original_price=169.90,
        discount_percent=47,
        keyword="fone bluetooth",
        rating=4.8,
        category="audio",
    )
    stats = OfferLearningStats(reviewed_count=4, approved_count=3, rejected_count=1)

    score = finalize_offer_ranking(offer, _settings(), stats)

    assert score >= 45
    assert offer.rank_score is not None
    assert offer.trust_badge is not None
