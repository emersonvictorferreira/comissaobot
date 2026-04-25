from __future__ import annotations

import asyncio
import logging

from .affiliate import build_affiliate_url
from .config import Settings
from .filters import is_offer_candidate
from .formatting import build_offer_message, build_review_caption
from .models import Offer
from .repository import OfferRepository
from .shortener import build_short_url, encode_offer_id
from .telegram_bot import TelegramReviewBot

logger = logging.getLogger(__name__)


class OfferWorkflow:
    def __init__(
        self,
        settings: Settings,
        repository: OfferRepository,
        collectors: list,
        telegram_bot: TelegramReviewBot,
    ) -> None:
        self.settings = settings
        self.repository = repository
        self.collectors = collectors
        self.telegram_bot = telegram_bot

    async def scan_once(self) -> int:
        created = 0
        for collector in self.collectors:
            for keyword in self.settings.search_terms:
                try:
                    offers = await asyncio.to_thread(
                        collector.search,
                        keyword,
                        self.settings.max_results_per_source,
                    )
                except Exception as exc:
                    logger.exception(
                        "Falha ao coletar ofertas em %s para '%s': %s",
                        collector.source,
                        keyword,
                        exc,
                    )
                    continue

                for offer in offers:
                    if not self._should_queue(offer):
                        continue

                    affiliate_url = build_affiliate_url(
                        offer.source, offer.product_url, self.settings.affiliate_templates
                    )
                    message_text = build_offer_message(offer, affiliate_url)
                    offer_id = self.repository.add_pending(offer, affiliate_url, message_text)
                    short_code = encode_offer_id(offer_id)
                    short_url = build_short_url(self.settings.shortener_base_url, short_code)
                    if short_url:
                        self.repository.set_short_link(offer_id, short_code, short_url)
                        message_text = build_offer_message(offer, short_url)
                        self.repository.update_affiliate_payload(
                            offer_id=offer_id,
                            affiliate_url=affiliate_url,
                            message_text=message_text,
                        )
                        review_caption = build_review_caption(offer, short_url)
                        button_url = short_url
                    else:
                        review_caption = build_review_caption(offer, affiliate_url)
                        button_url = affiliate_url
                    message_id = await self.telegram_bot.send_review(
                        offer_id=offer_id,
                        text=review_caption,
                        affiliate_url=button_url,
                        image_url=offer.image_url,
                    )
                    self.repository.set_review_message_id(offer_id, message_id)
                    created += 1
        return created

    def _should_queue(self, offer: Offer) -> bool:
        if self.repository.exists_by_url(offer.product_url):
            return False
        return is_offer_candidate(offer, self.settings)

    async def run_forever(self) -> None:
        while True:
            created = await self.scan_once()
            logger.info("Varredura concluida. %s ofertas novas enfileiradas.", created)
            await asyncio.sleep(self.settings.scan_interval_seconds)
