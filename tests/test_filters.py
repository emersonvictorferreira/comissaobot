from pathlib import Path

from comissaobot.config import Settings
from comissaobot.filters import estimate_offer_score, is_offer_candidate
from comissaobot.models import Offer


def _settings() -> Settings:
    return Settings(
        telegram_bot_token="token",
        telegram_review_chat_id="1",
        telegram_publish_chat_id="2",
        marketplaces=["mercadolivre"],
        search_terms=["fone bluetooth"],
        min_discount_percent=20,
        min_offer_score=45,
        min_price=25,
        max_price=250,
        preferred_min_price=39,
        preferred_max_price=199,
        max_results_per_source=10,
        scan_interval_seconds=900,
        headless=True,
        shopee_user_data_dir=Path("data/shopee-profile"),
        affiliate_templates={"mercadolivre": "{url}", "shopee": "{url}"},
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
    assert estimate_offer_score(offer, _settings()) >= 45
