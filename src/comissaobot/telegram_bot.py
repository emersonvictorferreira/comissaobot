from __future__ import annotations

import asyncio
import re

from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from .affiliate import build_affiliate_url
from .config import Settings
from .filters import finalize_offer_ranking, prepare_offer
from .formatting import build_offer_message, build_review_caption
from .manual_offers import extract_manual_offer
from .models import Offer
from .repository import OfferRepository
from .shortener import build_short_url, encode_offer_id, is_public_base_url
from .whatsapp import WhatsAppPublisher


class TelegramReviewBot:
    def __init__(
        self,
        settings: Settings,
        token: str,
        review_chat_id: str,
        publish_chat_id: str,
        repository: OfferRepository,
        whatsapp_publisher: WhatsAppPublisher | None = None,
    ) -> None:
        self.settings = settings
        self.token = token
        self.review_chat_id = review_chat_id
        self.publish_chat_id = publish_chat_id
        self.repository = repository
        self.whatsapp_publisher = whatsapp_publisher
        self.bot = Bot(token=token)
        self.application = Application.builder().token(token).build()
        self.application.add_handler(CommandHandler("start", self.start))
        self.application.add_handler(CommandHandler("manual", self.manual_offer))
        self.application.add_handler(CommandHandler("ranking", self.ranking))
        self.application.add_handler(
            MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_pasted_link)
        )
        self.application.add_handler(CallbackQueryHandler(self.handle_action))

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if update.message:
            await update.message.reply_text(
                "ComissaoBot ativo. As ofertas novas vao chegar aqui para revisao."
            )

    async def ranking(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.message:
            return
        top_offers = self.repository.top_ranked_offers(limit=7)
        if not top_offers:
            await update.message.reply_text("Ainda nao ha historico suficiente para montar o ranking.")
            return

        lines = ["Ranking interno de ofertas aprovadas:\n"]
        for index, ranked in enumerate(top_offers, start=1):
            category = ranked.category or "geral"
            lines.append(
                f"{index}. {ranked.title}\n"
                f"Marketplace: {ranked.source.title()} | Categoria: {category}\n"
                f"Aprovacoes: {ranked.approved_count} | Taxa: {ranked.approval_rate * 100:.0f}% | Nota media: {ranked.average_score:.0f}\n"
            )
        await update.message.reply_text("\n".join(lines))

    async def manual_offer(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.message:
            return
        if not context.args:
            await update.message.reply_text("Use assim: /manual <link> [palavra-chave opcional]")
            return
        url = context.args[0].strip()
        keyword = " ".join(context.args[1:]).strip() or None
        await self._handle_manual_offer_request(update, url, keyword)

    async def handle_pasted_link(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not update.message or not update.message.text:
            return
        parsed = _extract_message_payload(update.message.text)
        if parsed is None:
            return
        await self._handle_manual_offer_request(update, **parsed)

    async def _handle_manual_offer_request(
        self,
        update: Update,
        url: str,
        keyword: str | None,
        fallback_current_price: float | None = None,
        fallback_original_price: float | None = None,
    ) -> None:
        if not update.message:
            return
        if str(update.message.chat_id) != str(self.review_chat_id):
            await update.message.reply_text("Use esse envio de link no chat de revisao do bot.")
            return
        try:
            result = await asyncio.to_thread(
                extract_manual_offer,
                url,
                keyword,
                fallback_current_price,
                fallback_original_price,
            )
        except Exception as exc:
            await update.message.reply_text(f"Nao consegui montar a oferta manual: {exc}")
            return

        offer = result.offer
        prepare_offer(offer, self.settings)
        if self.repository.exists_by_url(offer.product_url):
            await update.message.reply_text("Esse link ja entrou no historico do bot.")
            return

        stats = self.repository.get_learning_stats(offer.fingerprint, offer.category)
        finalize_offer_ranking(offer, self.settings, stats)
        offer.trust_badge = "Selecao manual"

        message_id = await self._queue_offer_for_review(offer)
        warning_text = ""
        if result.warnings:
            warning_text = "\n" + "\n".join(f"- {item}" for item in result.warnings)
        await update.message.reply_text(
            f"Oferta manual enviada para revisao com sucesso. Mensagem {message_id}.{warning_text}"
        )

    async def send_review(
        self,
        offer_id: int,
        text: str,
        affiliate_url: str,
        image_url: str | None = None,
    ) -> int:
        keyboard = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton("Abrir oferta", url=affiliate_url),
                ],
                [
                    InlineKeyboardButton("Aprovar", callback_data=f"approve:{offer_id}"),
                    InlineKeyboardButton("Rejeitar", callback_data=f"reject:{offer_id}"),
                ]
            ]
        )
        message = await self._send_with_optional_photo(
            chat_id=self.review_chat_id,
            text=text,
            image_url=image_url,
            reply_markup=keyboard,
        )
        return message.message_id

    async def handle_action(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        if query is None or query.data is None or query.message is None:
            return
        await query.answer()

        action, raw_offer_id = query.data.split(":", maxsplit=1)
        offer_id = int(raw_offer_id)
        offer = self.repository.get(offer_id)
        if offer is None:
            await query.edit_message_reply_markup(reply_markup=None)
            await query.message.reply_text("Oferta nao encontrada.")
            return

        if action == "approve":
            self.repository.update_status(offer_id, "approved")
            button_url = offer.short_url or offer.affiliate_url
            await self._send_with_optional_photo(
                chat_id=self.publish_chat_id,
                text=offer.message_text,
                image_url=offer.image_url,
                reply_markup=InlineKeyboardMarkup(
                    [[InlineKeyboardButton("Abrir oferta", url=button_url)]]
                ),
            )
            if self.whatsapp_publisher and self.whatsapp_publisher.is_configured():
                await asyncio.to_thread(
                    self.whatsapp_publisher.publish_offer,
                    offer.message_text,
                    offer.image_url,
                )
            await query.edit_message_reply_markup(reply_markup=None)
            await query.message.reply_text(f"Oferta {offer_id} aprovada e publicada.")
            return

        self.repository.update_status(offer_id, "rejected")
        await query.edit_message_reply_markup(reply_markup=None)
        await query.message.reply_text(f"Oferta {offer_id} rejeitada.")

    def run(self) -> None:
        self.application.run_polling(drop_pending_updates=False)

    async def delete_review_message(self, message_id: int | None) -> bool:
        if not message_id:
            return False
        try:
            await self.bot.delete_message(
                chat_id=self.review_chat_id,
                message_id=message_id,
            )
            return True
        except BadRequest:
            return False

    async def _send_with_optional_photo(
        self,
        chat_id: str,
        text: str,
        image_url: str | None = None,
        reply_markup: InlineKeyboardMarkup | None = None,
    ):
        if image_url and len(text) <= 1024:
            try:
                return await self.bot.send_photo(
                    chat_id=chat_id,
                    photo=image_url,
                    caption=text,
                    parse_mode="HTML",
                    reply_markup=reply_markup,
                )
            except BadRequest:
                pass

        return await self.bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode="HTML",
            reply_markup=reply_markup,
            disable_web_page_preview=True,
        )

    async def _queue_offer_for_review(self, offer: Offer) -> int:
        affiliate_url = build_affiliate_url(
            offer.source,
            offer.product_url,
            self.settings.affiliate_templates,
        )
        message_text = build_offer_message(offer, affiliate_url)
        offer_id = self.repository.add_pending(offer, affiliate_url, message_text)

        button_url = affiliate_url
        short_code = encode_offer_id(offer_id)
        if is_public_base_url(self.settings.shortener_base_url):
            short_url = build_short_url(self.settings.shortener_base_url, short_code)
            self.repository.set_short_link(offer_id, short_code, short_url)
            message_text = build_offer_message(offer, short_url)
            self.repository.update_affiliate_payload(
                offer_id=offer_id,
                affiliate_url=affiliate_url,
                message_text=message_text,
            )
            button_url = short_url

        review_caption = build_review_caption(offer, button_url)
        message = await self._send_with_optional_photo(
            chat_id=self.review_chat_id,
            text=review_caption,
            image_url=offer.image_url,
            reply_markup=InlineKeyboardMarkup(
                [
                    [InlineKeyboardButton("Abrir oferta", url=button_url)],
                    [
                        InlineKeyboardButton("Aprovar", callback_data=f"approve:{offer_id}"),
                        InlineKeyboardButton("Rejeitar", callback_data=f"reject:{offer_id}"),
                    ],
                ]
            ),
        )
        self.repository.set_review_message_id(offer_id, message.message_id)
        return message.message_id


def _extract_message_payload(text: str) -> dict[str, str | float | None] | None:
    match = re.search(r"(https?://\S+)", text)
    if not match:
        return None
    url = match.group(1).strip()
    remaining = (text[: match.start()] + " " + text[match.end() :]).strip()
    fallback_current_price, fallback_original_price = _extract_prices_from_text(remaining)
    keyword = _cleanup_keyword_text(remaining)
    return {
        "url": url,
        "keyword": keyword,
        "fallback_current_price": fallback_current_price,
        "fallback_original_price": fallback_original_price,
    }


def _extract_prices_from_text(text: str) -> tuple[float | None, float | None]:
    current_patterns = [
        r"(?:por|preco|preço|atual)\s*:?\s*R?\$?\s*(\d{1,3}(?:\.\d{3})*,\d{2})",
    ]
    original_patterns = [
        r"(?:de|antes)\s*:?\s*R?\$?\s*(\d{1,3}(?:\.\d{3})*,\d{2})",
    ]
    current_price = _first_price_match(text, current_patterns)
    original_price = _first_price_match(text, original_patterns)
    return current_price, original_price


def _first_price_match(text: str, patterns: list[str]) -> float | None:
    for pattern in patterns:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            return _parse_ptbr_price(match.group(1))
    return None


def _cleanup_keyword_text(text: str) -> str | None:
    cleaned = re.sub(
        r"(?:por|preco|preço|atual|de|antes)\s*:?\s*R?\$?\s*\d{1,3}(?:\.\d{3})*,\d{2}",
        "",
        text,
        flags=re.IGNORECASE,
    )
    cleaned = " ".join(cleaned.split())
    return cleaned or None


def _parse_ptbr_price(value: str) -> float | None:
    normalized = value.replace(".", "").replace(",", ".").strip()
    try:
        return float(normalized)
    except ValueError:
        return None
