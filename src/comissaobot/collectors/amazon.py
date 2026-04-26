from __future__ import annotations

from urllib.parse import quote

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from ..models import Offer
from .base import OfferCollector


class AmazonCollector(OfferCollector):
    source = "amazon"

    def __init__(self, headless: bool = True) -> None:
        self.headless = headless

    def search(self, keyword: str, limit: int) -> list[Offer]:
        url = f"https://www.amazon.com.br/s?k={quote(keyword)}"
        offers: list[Offer] = []

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                headless=self.headless,
                args=["--disable-blink-features=AutomationControlled"],
            )
            page = browser.new_page(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/135.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1440, "height": 900},
                locale="pt-BR",
                timezone_id="America/Sao_Paulo",
            )
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(3500)

            try:
                page.wait_for_selector(
                    'div[data-component-type="s-search-result"]',
                    timeout=20000,
                )
            except PlaywrightTimeoutError as exc:
                browser.close()
                raise RuntimeError(
                    "Amazon nao retornou a lista de produtos. Pode ter havido bloqueio ou mudanca no layout."
                ) from exc

            cards = page.locator('div[data-component-type="s-search-result"]')
            count = min(cards.count(), limit)
            for index in range(count):
                card = cards.nth(index)

                title = _first_text(card, ["h2 span", "a h2 span"])
                link = _first_attribute(
                    card,
                    [
                        "a.a-link-normal.s-no-outline",
                        "h2 a.a-link-normal",
                    ],
                    "href",
                )
                image = _first_attribute(card, ["img.s-image"], "src")
                price_current = _first_price(card)
                price_original = _original_price(card)
                rating = _parse_rating(_first_text(card, ["span.a-icon-alt"]))

                if not title or not link or price_current is None:
                    continue

                current_price = price_current
                original_price = price_original
                discount_percent = _estimate_discount(current_price, original_price)

                offers.append(
                    Offer(
                        source=self.source,
                        title=title,
                        product_url=_absolute_url(link),
                        image_url=image,
                        current_price=current_price,
                        original_price=original_price,
                        discount_percent=discount_percent,
                        keyword=keyword,
                        rating=rating,
                    )
                )

            browser.close()

        return offers


def _first_text(card, selectors: list[str]) -> str | None:
    for selector in selectors:
        locator = card.locator(selector).first
        if locator.count() == 0:
            continue
        text = locator.text_content()
        if text:
            clean = " ".join(text.split())
            if clean:
                return clean
    return None


def _first_attribute(card, selectors: list[str], attribute: str) -> str | None:
    for selector in selectors:
        locator = card.locator(selector).first
        if locator.count() == 0:
            continue
        value = locator.get_attribute(attribute)
        if value:
            return value
    return None


def _first_price(card) -> float | None:
    offscreen = card.locator("span.a-price span.a-offscreen").all_text_contents()
    for text in offscreen:
        value = _parse_brl_price(text)
        if value is not None:
            return value
    return None


def _original_price(card) -> float | None:
    offscreen = card.locator("span.a-price span.a-offscreen").all_text_contents()
    values = [_parse_brl_price(text) for text in offscreen]
    values = [value for value in values if value is not None]
    if len(values) >= 2 and values[1] > values[0]:
        return values[1]
    return None


def _parse_brl_price(text: str | None) -> float | None:
    if not text:
        return None
    digits = (
        text.replace("R$", "")
        .replace("\xa0", "")
        .replace(".", "")
        .replace(",", ".")
        .strip()
    )
    try:
        return float(digits)
    except ValueError:
        return None


def _parse_rating(text: str | None) -> float | None:
    if not text:
        return None
    value = text.split(" de ")[0].replace(",", ".").strip()
    try:
        return float(value)
    except ValueError:
        return None


def _estimate_discount(current_price: float, original_price: float | None) -> float:
    if original_price and original_price > current_price:
        return round((1 - (current_price / original_price)) * 100, 2)
    return 0.0


def _absolute_url(link: str) -> str:
    if link.startswith("http"):
        return link
    return f"https://www.amazon.com.br{link}"
