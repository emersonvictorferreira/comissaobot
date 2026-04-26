from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta

from .affiliate import build_affiliate_url
from .config import Settings
from .filters import is_offer_candidate, prepare_offer, prioritize_search_terms
from .formatting import build_offer_message, build_review_caption
from .models import Offer
from .repository import OfferRepository
from .shortener import build_short_url, encode_offer_id, is_public_base_url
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
        expired = await self.cleanup_expired_pending()
        if expired:
            logger.info("Limpeza automatica concluiu %s ofertas pendentes expiradas.", expired)
        created = 0
        ordered_terms = prioritize_search_terms(self.settings.search_terms, self.settings)
        logger.info("Ordem priorizada da varredura: %s", ", ".join(ordered_terms))
        for collector in self.collectors:
            for keyword in ordered_terms:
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
                    short_url = ""
                    if is_public_base_url(self.settings.shortener_base_url):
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
        prepare_offer(offer, self.settings)
        if self.repository.exists_by_url(offer.product_url):
            return False
        if self.repository.exists_by_fingerprint(offer.fingerprint):
            return False
        stats = self.repository.get_learning_stats(offer.fingerprint, offer.category)
        if not is_offer_candidate(offer, self.settings, stats):
            return False
        return True

    async def cleanup_expired_pending(self) -> int:
        cutoff = (datetime.utcnow() - timedelta(hours=self.settings.pending_ttl_hours)).isoformat()
        expired_offers = self.repository.get_expired_pending(cutoff)
        if not expired_offers:
            return 0

        deleted = 0
        for offer in expired_offers:
            if await self.telegram_bot.delete_review_message(offer.review_message_id):
                deleted += 1

        self.repository.bulk_update_status([offer.id for offer in expired_offers], "expired")
        logger.info(
            "Fila expirada: %s itens marcados como expired, %s mensagens removidas do Telegram.",
            len(expired_offers),
            deleted,
        )
        return len(expired_offers)

    async def run_forever(self) -> None:
        while True:
            created = await self.scan_once()
            logger.info("Varredura concluida. %s ofertas novas enfileiradas.", created)
            await asyncio.sleep(self.settings.scan_interval_seconds)
