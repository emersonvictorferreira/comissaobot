from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright

from ..models import Offer
from .base import OfferCollector


class ShopeeCollector(OfferCollector):
    source = "shopee"

    def __init__(self, headless: bool = True, user_data_dir: str | Path = "data/shopee-profile") -> None:
        self.headless = headless
        self.user_data_dir = Path(user_data_dir)

    def search(self, keyword: str, limit: int) -> list[Offer]:
        url = f"https://shopee.com.br/search?keyword={quote(keyword)}"
        offers: list[Offer] = []

        with sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(
                user_data_dir=str(self.user_data_dir),
                headless=self.headless,
                locale="pt-BR",
                timezone_id="America/Sao_Paulo",
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/135.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1440, "height": 900},
            )
            page = context.pages[0] if context.pages else context.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(5000)

            if "verify/traffic/error" in page.url:
                context.close()
                raise RuntimeError(
                    "Shopee bloqueou a coleta com verificacao de trafego. "
                    "Defina HEADLESS=false no .env, abra a Shopee uma vez no navegador "
                    "gerado e resolva a verificacao para salvar a sessao em SHOPEE_USER_DATA_DIR."
                )

            selectors = [
                '[data-sqe="item"]',
                '.shopee-search-item-result__item',
            ]
            page.wait_for_selector(",".join(selectors), timeout=30000)
            cards = page.locator(",".join(selectors))

            count = min(cards.count(), limit)
            for index in range(count):
                card = cards.nth(index)
                title = _first_text(card, ["[data-sqe='name']", ".line-clamp-2"])
                price_text = _first_text(card, [".font-medium", "[data-sqe='price']"])
                original_text = _first_text(card, [".truncate.text-shopee-black87"])
                discount_text = _first_text(card, [".shopee-discount-badge", "[data-sqe='discount']"])
                link = card.locator("a").first.get_attribute("href")
                image = card.locator("img").first.get_attribute("src")

                if not title or not price_text or not link:
                    continue

                current_price = _parse_shopee_price(price_text)
                original_price = _parse_shopee_price(original_text) if original_text else None
                discount_percent = _parse_shopee_discount(discount_text, current_price, original_price)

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
                    )
                )

            context.close()

        return offers

    def open_login_session(self) -> None:
        with sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(
                user_data_dir=str(self.user_data_dir),
                headless=False,
                locale="pt-BR",
                timezone_id="America/Sao_Paulo",
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/135.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1440, "height": 900},
            )
            page = context.pages[0] if context.pages else context.new_page()
            page.goto("https://shopee.com.br/", wait_until="domcontentloaded", timeout=45000)
            print(
                "Janela da Shopee aberta. Faça login e resolva qualquer verificacao. "
                "Quando terminar, volte ao terminal e pressione Enter para salvar a sessao."
            )
            input()
            context.close()


def _first_text(card, selectors: list[str]) -> str | None:
    for selector in selectors:
        locator = card.locator(selector).first
        if locator.count() == 0:
            continue
        text = locator.text_content()
        if text:
            cleaned = " ".join(text.split())
            if cleaned:
                return cleaned
    return None


def _parse_shopee_price(text: str) -> float:
    digits = "".join(ch for ch in text if ch.isdigit() or ch in ",.")
    digits = digits.replace(".", "").replace(",", ".")
    if not digits:
        return 0.0
    return float(digits)


def _parse_shopee_discount(label: str | None, current_price: float, original_price: float | None) -> float:
    if label:
        digits = "".join(ch for ch in label if ch.isdigit())
        if digits:
            return float(digits)
    if original_price and original_price > current_price:
        return round((1 - (current_price / original_price)) * 100, 2)
    return 0.0


def _absolute_url(link: str) -> str:
    if link.startswith("http"):
        return link
    return f"https://shopee.com.br{link}"
