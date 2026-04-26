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
    whatsapp_enabled: bool
    whatsapp_access_token: str
    whatsapp_phone_number_id: str
    whatsapp_recipients: list[str]
    shortener_base_url: str
    shortener_host: str
    shortener_port: int
    marketplaces: list[str]
    search_terms: list[str]
    category_keywords: dict[str, list[str]]
    category_priorities: dict[str, int]
    min_discount_percent: float
    min_offer_score: float
    min_price: float
    max_price: float
    preferred_min_price: float
    preferred_max_price: float
    max_results_per_source: int
    scan_interval_seconds: int
    pending_ttl_hours: int
    headless: bool
    browser_channel: str
    chrome_user_data_dir: Path | None
    chrome_profile_directory: str
    shopee_min_delay_ms: int
    shopee_max_delay_ms: int
    shopee_user_data_dir: Path
    affiliate_templates: dict[str, str]
    database_path: Path


def _default_category_keywords() -> dict[str, list[str]]:
    return {
        "informatica": [
            "memoria ram",
            "ssd",
            "nvme",
            "fonte",
            "placa mae",
            "kit upgrade",
            "monitor",
            "teclado",
            "mouse",
            "headset",
            "notebook",
            "gabinete",
            "processador",
        ],
        "casa": [
            "air fryer",
            "aspirador",
            "organizador",
            "panela",
            "cafeteira",
            "liquidificador",
            "fritadeira",
            "cozinha",
            "lavadora",
            "cadeira escritorio",
        ],
        "limpeza": [
            "produto de limpeza",
            "kit limpeza",
            "limpeza",
            "lava roupas",
            "desinfetante",
            "amaciante",
            "sabao",
            "sabao liquido",
        ],
        "beleza": [
            "perfume",
            "hidratante",
            "protetor solar",
            "creme",
            "maquiagem",
            "skincare",
        ],
        "moda": [
            "tenis",
            "academia",
            "camiseta",
            "short",
            "legging",
            "dry fit",
            "fitness",
        ],
        "suplementos": [
            "whey",
            "creatina",
            "suplement",
            "pre treino",
            "vitamina",
            "protein",
        ],
        "audio": [
            "fone bluetooth",
            "caixa de som",
            "jbl",
            "earbuds",
            "speaker",
        ],
        "bebes": [
            "fralda",
            "lenco umedecido",
            "mamadeira",
            "carrinho bebe",
            "cadeira alimentacao",
            "bebe",
        ],
        "pets": [
            "racao cachorro",
            "racao gato",
            "tapete higienico",
            "caixa de areia",
            "brinquedo pet",
            "pet",
            "areia gato",
        ],
        "celulares": [
            "capinha celular",
            "carregador turbo",
            "smartwatch",
            "power bank",
            "celular",
            "iphone",
            "android",
        ],
        "eletroportateis": [
            "ventilador",
            "escova secadora",
            "ferro de passar",
            "secador",
            "sanduicheira",
            "eletroportatil",
        ],
    }


def _default_category_priorities() -> dict[str, int]:
    ordered_categories = [
        "audio",
        "celulares",
        "beleza",
        "suplementos",
        "moda",
        "casa",
        "informatica",
        "pets",
        "limpeza",
        "bebes",
        "eletroportateis",
        "geral",
    ]
    return {
        category: index
        for index, category in enumerate(ordered_categories, start=1)
    }


def _load_category_priorities(defaults: dict[str, int]) -> dict[str, int]:
    raw_value = os.getenv("CATEGORY_PRIORITIES", "").strip()
    if not raw_value:
        return defaults

    ordered_categories = [
        category.strip().lower()
        for category in raw_value.split(",")
        if category.strip()
    ]
    if not ordered_categories:
        return defaults

    priorities = defaults.copy()
    for index, category in enumerate(ordered_categories, start=1):
        priorities[category] = index
    return priorities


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
    whatsapp_recipients = [
        phone.strip()
        for phone in os.getenv("WHATSAPP_RECIPIENTS", "").split(",")
        if phone.strip()
    ]
    if not search_terms:
        search_terms = ["fone bluetooth", "air fryer", "caixa de som"]
    if not marketplaces:
        marketplaces = ["mercadolivre", "shopee"]
    category_keywords = _default_category_keywords()
    category_priorities = _load_category_priorities(_default_category_priorities())

    database_path = Path(os.getenv("DATABASE_PATH", "data/offers.db"))
    database_path.parent.mkdir(parents=True, exist_ok=True)
    shopee_user_data_dir = Path(
        os.getenv("SHOPEE_USER_DATA_DIR", "data/shopee-profile")
    )
    shopee_user_data_dir.mkdir(parents=True, exist_ok=True)
    chrome_user_data_dir_raw = os.getenv("CHROME_USER_DATA_DIR", "").strip()
    chrome_user_data_dir = Path(chrome_user_data_dir_raw) if chrome_user_data_dir_raw else None

    return Settings(
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        telegram_review_chat_id=os.getenv("TELEGRAM_REVIEW_CHAT_ID", ""),
        telegram_publish_chat_id=os.getenv("TELEGRAM_PUBLISH_CHAT_ID", ""),
        whatsapp_enabled=_as_bool(os.getenv("WHATSAPP_ENABLED"), False),
        whatsapp_access_token=os.getenv("WHATSAPP_ACCESS_TOKEN", ""),
        whatsapp_phone_number_id=os.getenv("WHATSAPP_PHONE_NUMBER_ID", ""),
        whatsapp_recipients=whatsapp_recipients,
        shortener_base_url=os.getenv("SHORTENER_BASE_URL", "").rstrip("/"),
        shortener_host=os.getenv("SHORTENER_HOST", "127.0.0.1"),
        shortener_port=_as_int(os.getenv("SHORTENER_PORT"), 8787),
        marketplaces=marketplaces,
        search_terms=search_terms,
        category_keywords=category_keywords,
        category_priorities=category_priorities,
        min_discount_percent=_as_float(os.getenv("MIN_DISCOUNT_PERCENT"), 20.0),
        min_offer_score=_as_float(os.getenv("MIN_OFFER_SCORE"), 45.0),
        min_price=_as_float(os.getenv("MIN_PRICE"), 25.0),
        max_price=_as_float(os.getenv("MAX_PRICE"), 250.0),
        preferred_min_price=_as_float(os.getenv("PREFERRED_MIN_PRICE"), 39.0),
        preferred_max_price=_as_float(os.getenv("PREFERRED_MAX_PRICE"), 199.0),
        max_results_per_source=_as_int(os.getenv("MAX_RESULTS_PER_SOURCE"), 10),
        scan_interval_seconds=_as_int(os.getenv("SCAN_INTERVAL_SECONDS"), 900),
        pending_ttl_hours=_as_int(os.getenv("PENDING_TTL_HOURS"), 48),
        headless=_as_bool(os.getenv("HEADLESS"), True),
        browser_channel=os.getenv("BROWSER_CHANNEL", "chrome").strip().lower(),
        chrome_user_data_dir=chrome_user_data_dir,
        chrome_profile_directory=os.getenv("CHROME_PROFILE_DIRECTORY", "Default").strip(),
        shopee_min_delay_ms=_as_int(os.getenv("SHOPEE_MIN_DELAY_MS"), 1800),
        shopee_max_delay_ms=_as_int(os.getenv("SHOPEE_MAX_DELAY_MS"), 4200),
        shopee_user_data_dir=shopee_user_data_dir,
        affiliate_templates={
            "mercadolivre": os.getenv("AFFILIATE_MERCADOLIVRE_TEMPLATE", "{url}"),
            "amazon": os.getenv("AFFILIATE_AMAZON_TEMPLATE", "{url}"),
            "shopee": os.getenv("AFFILIATE_SHOPEE_TEMPLATE", "{url}"),
        },
        database_path=database_path,
    )
