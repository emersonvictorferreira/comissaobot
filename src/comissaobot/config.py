from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _as_float(value: str | None, default: float) -> float:
    if not value:
        return default
    return float(value)


def _as_int(value: str | None, default: int) -> int:
    if not value:
        return default
    return int(value)


@dataclass(slots=True)
class Settings:
    telegram_bot_token: str
    telegram_review_chat_id: str
    telegram_publish_chat_id: str
    shortener_base_url: str
    shortener_host: str
    shortener_port: int
    marketplaces: list[str]
    search_terms: list[str]
    min_discount_percent: float
    min_offer_score: float
    min_price: float
    max_price: float
    preferred_min_price: float
    preferred_max_price: float
    max_results_per_source: int
    scan_interval_seconds: int
    headless: bool
    shopee_user_data_dir: Path
    affiliate_templates: dict[str, str]
    database_path: Path


def load_settings() -> Settings:
    load_dotenv()
    search_terms = [
        term.strip()
        for term in os.getenv("SEARCH_TERMS", "").split(",")
        if term.strip()
    ]
    marketplaces = [
        source.strip().lower()
        for source in os.getenv("MARKETPLACES", "mercadolivre,shopee").split(",")
        if source.strip()
    ]
    if not search_terms:
        search_terms = ["fone bluetooth", "air fryer", "caixa de som"]
    if not marketplaces:
        marketplaces = ["mercadolivre", "shopee"]

    database_path = Path(os.getenv("DATABASE_PATH", "data/offers.db"))
    database_path.parent.mkdir(parents=True, exist_ok=True)
    shopee_user_data_dir = Path(
        os.getenv("SHOPEE_USER_DATA_DIR", "data/shopee-profile")
    )
    shopee_user_data_dir.mkdir(parents=True, exist_ok=True)

    return Settings(
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        telegram_review_chat_id=os.getenv("TELEGRAM_REVIEW_CHAT_ID", ""),
        telegram_publish_chat_id=os.getenv("TELEGRAM_PUBLISH_CHAT_ID", ""),
        shortener_base_url=os.getenv("SHORTENER_BASE_URL", "").rstrip("/"),
        shortener_host=os.getenv("SHORTENER_HOST", "127.0.0.1"),
        shortener_port=_as_int(os.getenv("SHORTENER_PORT"), 8787),
        marketplaces=marketplaces,
        search_terms=search_terms,
        min_discount_percent=_as_float(os.getenv("MIN_DISCOUNT_PERCENT"), 20.0),
        min_offer_score=_as_float(os.getenv("MIN_OFFER_SCORE"), 45.0),
        min_price=_as_float(os.getenv("MIN_PRICE"), 25.0),
        max_price=_as_float(os.getenv("MAX_PRICE"), 250.0),
        preferred_min_price=_as_float(os.getenv("PREFERRED_MIN_PRICE"), 39.0),
        preferred_max_price=_as_float(os.getenv("PREFERRED_MAX_PRICE"), 199.0),
        max_results_per_source=_as_int(os.getenv("MAX_RESULTS_PER_SOURCE"), 10),
        scan_interval_seconds=_as_int(os.getenv("SCAN_INTERVAL_SECONDS"), 900),
        headless=_as_bool(os.getenv("HEADLESS"), True),
        shopee_user_data_dir=shopee_user_data_dir,
        affiliate_templates={
            "mercadolivre": os.getenv("AFFILIATE_MERCADOLIVRE_TEMPLATE", "{url}"),
            "shopee": os.getenv("AFFILIATE_SHOPEE_TEMPLATE", "{url}"),
        },
        database_path=database_path,
    )
