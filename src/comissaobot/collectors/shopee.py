from __future__ import annotations

import random
import shutil
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from ..models import Offer
from .base import OfferCollector


class ShopeeCollector(OfferCollector):
    source = "shopee"

    def __init__(
        self,
        headless: bool = True,
        user_data_dir: str | Path = "data/shopee-profile",
        browser_channel: str = "chrome",
        chrome_profile_directory: str = "Default",
        min_delay_ms: int = 1800,
        max_delay_ms: int = 4200,
    ) -> None:
        self.headless = headless
        self.user_data_dir = Path(user_data_dir)
        self.browser_channel = browser_channel or "chrome"
        self.chrome_profile_directory = chrome_profile_directory or "Default"
        self.min_delay_ms = min_delay_ms
        self.max_delay_ms = max(max_delay_ms, min_delay_ms)

    def search(self, keyword: str, limit: int) -> list[Offer]:
        url = f"https://shopee.com.br/search?keyword={quote(keyword)}"
        offers: list[Offer] = []

        with sync_playwright() as playwright:
            context = _launch_context(
                playwright=playwright,
                user_data_dir=self.user_data_dir,
                headless=self.headless,
                browser_channel=self.browser_channel,
                chrome_profile_directory=self.chrome_profile_directory,
            )
            page = context.pages[0] if context.pages else context.new_page()
            _prepare_page(page)

            page.goto("https://shopee.com.br/", wait_until="domcontentloaded", timeout=45000)
            _wait_like_human(page, self.min_delay_ms, self.max_delay_ms)

            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            _wait_like_human(page, self.min_delay_ms, self.max_delay_ms)

            if _is_verification_url(page.url):
                context.close()
                raise RuntimeError(
                    "Shopee bloqueou a coleta com verificacao de trafego. "
                    "Defina HEADLESS=false no .env, use BROWSER_CHANNEL=chrome e rode "
                    "`comissaobot login-shopee` para salvar uma sessao valida."
                )

            selectors = [
                '[data-sqe="item"]',
                ".shopee-search-item-result__item",
            ]
            try:
                page.wait_for_selector(",".join(selectors), timeout=30000)
            except PlaywrightTimeoutError as exc:
                current_url = page.url
                context.close()
                if _is_verification_url(current_url):
                    raise RuntimeError(
                        "Shopee redirecionou a busca para verificacao anti-bot. "
                        "Use login-shopee com HEADLESS=false, faca login e teste uma busca manual "
                        "antes de rodar o worker novamente."
                    ) from exc
                raise RuntimeError(
                    "Shopee nao retornou a lista de produtos. Pode ter havido bloqueio ou mudanca no layout."
                ) from exc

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
            context = _launch_context(
                playwright=playwright,
                user_data_dir=self.user_data_dir,
                headless=False,
                browser_channel=self.browser_channel,
                chrome_profile_directory=self.chrome_profile_directory,
            )
            page = context.pages[0] if context.pages else context.new_page()
            _prepare_page(page)
            page.goto("https://shopee.com.br/", wait_until="domcontentloaded", timeout=45000)
            print(
                "Janela da Shopee aberta. Faca login, resolva qualquer verificacao e teste "
                "uma busca manual. Quando terminar, feche a janela do Chrome para salvar a sessao.",
                flush=True,
            )
            page.wait_for_event("close", timeout=0)
            if context.browser:
                context.browser.close()


def _launch_context(
    playwright,
    user_data_dir: Path,
    headless: bool,
    browser_channel: str,
    chrome_profile_directory: str,
):
    launch_user_data_dir, launch_profile_directory = _prepare_launch_profile(
        user_data_dir=user_data_dir,
        chrome_profile_directory=chrome_profile_directory,
    )
    launch_kwargs = {
        "user_data_dir": str(launch_user_data_dir),
        "channel": browser_channel,
        "headless": headless,
        "locale": "pt-BR",
        "timezone_id": "America/Sao_Paulo",
        "user_agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/135.0.0.0 Safari/537.36"
        ),
        "viewport": {"width": 1440, "height": 900},
        "args": [
            "--disable-blink-features=AutomationControlled",
            "--disable-dev-shm-usage",
            "--disable-gpu",
            "--disable-software-rasterizer",
            "--no-first-run",
            "--no-default-browser-check",
        ],
    }
    if launch_profile_directory and launch_profile_directory != "Default":
        launch_kwargs["args"].append(
            f"--profile-directory={launch_profile_directory}"
        )

    return playwright.chromium.launch_persistent_context(
        **launch_kwargs,
    )


def _prepare_launch_profile(
    user_data_dir: Path,
    chrome_profile_directory: str,
) -> tuple[Path, str]:
    # Chrome blocks automation against the default live user-data directory.
    # When the user points to their real Chrome profile, clone it into a local
    # working directory and launch from that snapshot instead.
    if not _looks_like_real_chrome_user_data_dir(user_data_dir):
        return user_data_dir, chrome_profile_directory

    snapshot_root = Path("data/chrome-shopee-profile")
    snapshot_root.mkdir(parents=True, exist_ok=True)

    local_state = user_data_dir / "Local State"
    if local_state.exists():
        shutil.copy2(local_state, snapshot_root / "Local State")

    source_profile_dir = user_data_dir / chrome_profile_directory
    target_profile_dir = snapshot_root / chrome_profile_directory
    if target_profile_dir.exists():
        shutil.rmtree(target_profile_dir)
    shutil.copytree(source_profile_dir, target_profile_dir, dirs_exist_ok=True)

    for maybe_dir in ("Default", "Profile 1", "Profile 2"):
        source_dir = user_data_dir / maybe_dir
        target_dir = snapshot_root / maybe_dir
        if maybe_dir == chrome_profile_directory or not source_dir.exists():
            continue
        if target_dir.exists():
            shutil.rmtree(target_dir)
        shutil.copytree(source_dir, target_dir, dirs_exist_ok=True)

    return snapshot_root, chrome_profile_directory


def _looks_like_real_chrome_user_data_dir(user_data_dir: Path) -> bool:
    normalized = str(user_data_dir).lower().replace("/", "\\")
    return normalized.endswith("\\google\\chrome\\user data")


def _prepare_page(page) -> None:
    page.add_init_script(
        """
        Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        window.chrome = window.chrome || { runtime: {} };
        Object.defineProperty(navigator, 'languages', { get: () => ['pt-BR', 'pt', 'en-US', 'en'] });
        Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4] });
        """
    )
    page.set_extra_http_headers(
        {
            "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
            "Upgrade-Insecure-Requests": "1",
        }
    )


def _wait_like_human(page, min_delay_ms: int, max_delay_ms: int) -> None:
    page.wait_for_timeout(random.randint(min_delay_ms, max_delay_ms))


def _is_verification_url(url: str) -> bool:
    lowered = url.lower()
    return "verify/traffic" in lowered or "verify/captcha" in lowered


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
