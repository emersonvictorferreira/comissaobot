from __future__ import annotations

import re
from dataclasses import dataclass
from html import unescape
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from .models import Offer

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/135.0.0.0 Safari/537.36"
)


@dataclass(slots=True)
class ManualOfferResult:
    offer: Offer
    warnings: list[str]


def extract_manual_offer(
    url: str,
    keyword: str | None = None,
    fallback_current_price: float | None = None,
    fallback_original_price: float | None = None,
) -> ManualOfferResult:
    source = _detect_source(url)
    if source is None:
        raise ValueError("Link nao suportado. Envie um link de Shopee, Amazon ou Mercado Livre.")

    response = requests.get(
        url,
        headers={"User-Agent": USER_AGENT, "Accept-Language": "pt-BR,pt;q=0.9"},
        timeout=25,
    )
    response.raise_for_status()

    title, image_url, current_price, original_price = _parse_product_page(
        response.text,
        url,
        fallback_current_price=fallback_current_price,
        fallback_original_price=fallback_original_price,
    )
    if not title:
        raise ValueError("Nao consegui extrair o titulo desse link.")
    if current_price is None:
        raise ValueError("Nao consegui extrair o preco atual desse link.")

    offer_keyword = keyword.strip() if keyword else _default_keyword(source, title)
    discount_percent = _estimate_discount(current_price, original_price)
    warnings: list[str] = []
    if original_price is None:
        warnings.append("Preco original nao identificado automaticamente.")
    if discount_percent <= 0:
        warnings.append("Desconto automatico nao identificado; oferta entrou como selecao manual.")

    offer = Offer(
        source=source,
        title=title,
        product_url=url,
        image_url=image_url,
        current_price=current_price,
        original_price=original_price,
        discount_percent=discount_percent,
        keyword=offer_keyword,
        seller=None,
    )
    offer.trust_badge = "Selecao manual"
    return ManualOfferResult(offer=offer, warnings=warnings)


def _detect_source(url: str) -> str | None:
    netloc = urlparse(url).netloc.lower()
    if "shopee" in netloc:
        return "shopee"
    if "amazon." in netloc:
        return "amazon"
    if "mercadolivre" in netloc or "mercadolibre" in netloc:
        return "mercadolivre"
    return None


def _parse_product_page(
    html: str,
    url: str | None = None,
    fallback_current_price: float | None = None,
    fallback_original_price: float | None = None,
) -> tuple[str | None, str | None, float | None, float | None]:
    soup = BeautifulSoup(html, "html.parser")
    title = _first_meta_content(
        soup,
        ("property", "og:title"),
        ("name", "title"),
    ) or _clean_text(soup.title.string if soup.title else None)
    if not title and url:
        title = _title_from_product_url(url)
    image_url = _first_meta_content(
        soup,
        ("property", "og:image"),
        ("name", "twitter:image"),
    )

    current_price = _extract_meta_price(soup) or _extract_price_from_html(html) or fallback_current_price
    original_price = _extract_original_price(soup, html, current_price) or fallback_original_price
    return title, image_url, current_price, original_price


def _first_meta_content(soup: BeautifulSoup, *pairs: tuple[str, str]) -> str | None:
    for attribute, value in pairs:
        tag = soup.find("meta", attrs={attribute: value})
        if tag and tag.get("content"):
            return _clean_text(tag["content"])
    return None


def _extract_meta_price(soup: BeautifulSoup) -> float | None:
    selectors = [
        ("property", "product:price:amount"),
        ("name", "price"),
        ("itemprop", "price"),
    ]
    for attribute, value in selectors:
        if attribute == "itemprop":
            tag = soup.find(attrs={attribute: value})
            content = tag.get("content") if tag else None
        else:
            tag = soup.find("meta", attrs={attribute: value})
            content = tag.get("content") if tag else None
        parsed = _parse_price(content)
        if parsed is not None:
            return parsed
    return None


def _extract_price_from_html(html: str) -> float | None:
    patterns = [
        r'"price"\s*:\s*"?(?P<price>\d+[.,]\d{2})"?',
        r'"priceAmount"\s*:\s*"?(?P<price>\d+[.,]\d{2})"?',
        r'R\$\s*(?P<price>\d{1,3}(?:\.\d{3})*,\d{2})',
    ]
    for pattern in patterns:
        match = re.search(pattern, html, flags=re.IGNORECASE)
        if match:
            parsed = _parse_price(match.group("price"))
            if parsed is not None:
                return parsed
    return None


def _extract_original_price(
    soup: BeautifulSoup,
    html: str,
    current_price: float | None,
) -> float | None:
    candidates: list[float] = []
    meta_old = _first_meta_content(
        soup,
        ("property", "product:original_price:amount"),
    )
    parsed_meta = _parse_price(meta_old)
    if parsed_meta is not None:
        candidates.append(parsed_meta)

    patterns = [
        r'"price_before_discount"\s*:\s*"?(?P<price>\d+[.,]\d{2})"?',
        r'"originalPrice"\s*:\s*"?(?P<price>\d+[.,]\d{2})"?',
    ]
    for pattern in patterns:
        match = re.search(pattern, html, flags=re.IGNORECASE)
        if match:
            parsed = _parse_price(match.group("price"))
            if parsed is not None:
                candidates.append(parsed)

    candidates = [price for price in candidates if current_price is None or price > current_price]
    return max(candidates) if candidates else None


def _default_keyword(source: str, title: str) -> str:
    cleaned = re.sub(r"\s+", " ", title).strip()
    if len(cleaned) > 40:
        cleaned = cleaned[:40].rsplit(" ", 1)[0]
    return cleaned or source


def _title_from_product_url(url: str) -> str | None:
    path = urlparse(url).path.strip("/")
    if not path:
        return None

    slug = path.rsplit("/", 1)[-1]
    slug = re.sub(r"-i\.\d+\.\d+.*$", "", slug, flags=re.IGNORECASE)
    slug = re.sub(r"\?.*$", "", slug)
    slug = slug.replace("-", " ")
    slug = re.sub(r"\s+", " ", slug).strip()
    return slug or None


def _estimate_discount(current_price: float, original_price: float | None) -> float:
    if original_price and original_price > current_price:
        return round((1 - (current_price / original_price)) * 100, 2)
    return 0.0


def _parse_price(value: str | None) -> float | None:
    if not value:
        return None
    raw = unescape(value)
    digits = "".join(ch for ch in raw if ch.isdigit() or ch in ",.")
    if not digits:
        return None

    if "," in digits and "." in digits:
        digits = digits.replace(".", "").replace(",", ".")
    elif digits.count(",") == 1 and digits.count(".") == 0:
        digits = digits.replace(",", ".")
    elif digits.count(".") > 1:
        digits = digits.replace(".", "")

    try:
        return float(digits)
    except ValueError:
        return None


def _clean_text(value: str | None) -> str | None:
    if not value:
        return None
    clean = " ".join(unescape(value).split())
    return clean or None
