from __future__ import annotations

from urllib.parse import quote

import requests
from bs4 import BeautifulSoup

from ..models import Offer
from .base import OfferCollector


class MercadoLivreCollector(OfferCollector):
    source = "mercadolivre"
    base_url = "https://lista.mercadolivre.com.br"

    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0 Safari/537.36"
                )
            }
        )

    def search(self, keyword: str, limit: int) -> list[Offer]:
        url = f"{self.base_url}/{quote(keyword.replace(' ', '-'))}"
        response = self.session.get(url, timeout=30)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        offers: list[Offer] = []
        cards = soup.select("li.ui-search-layout__item")
        for card in cards:
            if len(offers) >= limit:
                break

            link = card.select_one("a.poly-component__title")
            title = card.select_one(".poly-component__title")
            current_fraction = card.select_one(
                ".poly-price__current .andes-money-amount__fraction"
            )
            current_cents = card.select_one(
                ".poly-price__current .andes-money-amount__cents"
            )
            original_fraction = card.select_one(
                "s.andes-money-amount--previous .andes-money-amount__fraction"
            )
            original_cents = card.select_one(
                "s.andes-money-amount--previous .andes-money-amount__cents"
            )
            discount_node = card.select_one(".poly-price__disc_label")
            image = card.select_one("img.poly-component__picture")
            seller = card.select_one(".ui-search-official-store-label")
            rating_node = card.select_one(".poly-phrase-label")

            if not link or not title or not current_fraction:
                continue

            current_price = _parse_price(
                current_fraction.get_text(strip=True),
                current_cents.get_text(strip=True) if current_cents else None,
            )
            original_price = None
            if original_fraction:
                original_price = _parse_price(
                    original_fraction.get_text(strip=True),
                    original_cents.get_text(strip=True) if original_cents else None,
                )

            discount_percent = _parse_discount(
                discount_node.get_text(strip=True) if discount_node else None,
                current_price,
                original_price,
            )

            offers.append(
                Offer(
                    source=self.source,
                    title=title.get_text(" ", strip=True),
                    product_url=link.get("href", ""),
                    image_url=image.get("src") if image else None,
                    current_price=current_price,
                    original_price=original_price,
                    discount_percent=discount_percent,
                    keyword=keyword,
                    seller=seller.get_text(" ", strip=True) if seller else None,
                    rating=_parse_rating(rating_node.get_text(strip=True)) if rating_node else None,
                )
            )
        return offers


def _parse_price(fraction: str, cents: str | None) -> float:
    normalized_fraction = fraction.replace(".", "").replace(",", "")
    whole = int(normalized_fraction)
    decimal = int(cents) if cents else 0
    return float(f"{whole}.{decimal:02d}")


def _parse_discount(label: str | None, current_price: float, original_price: float | None) -> float:
    if label:
        digits = "".join(ch for ch in label if ch.isdigit())
        if digits:
            return float(digits)
    if original_price and original_price > current_price:
        return round((1 - (current_price / original_price)) * 100, 2)
    return 0.0


def _parse_rating(label: str) -> float | None:
    normalized = label.replace(",", ".").strip()
    try:
        return float(normalized)
    except ValueError:
        return None
