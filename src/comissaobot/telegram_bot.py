from __future__ import annotations

from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import BadRequest
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

from .repository import OfferRepository


class TelegramReviewBot:
    def __init__(
        self,
        token: str,
        review_chat_id: str,
        publish_chat_id: str,
        repository: OfferRepository,
    ) -> None:
        self.token = token
        self.review_chat_id = review_chat_id
        self.publish_chat_id = publish_chat_id
        self.repository = repository
        self.bot = Bot(token=token)
        self.application = Application.builder().token(token).build()
        self.application.add_handler(CommandHandler("start", self.start))
        self.application.add_handler(CallbackQueryHandler(self.handle_action))

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if update.message:
            await update.message.reply_text(
                "ComissaoBot ativo. As ofertas novas vao chegar aqui para revisao."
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
            await query.edit_message_reply_markup(reply_markup=None)
            await query.message.reply_text(f"Oferta {offer_id} aprovada e publicada.")
            return

        self.repository.update_status(offer_id, "rejected")
        await query.edit_message_reply_markup(reply_markup=None)
        await query.message.reply_text(f"Oferta {offer_id} rejeitada.")

    def run(self) -> None:
        self.application.run_polling(drop_pending_updates=False)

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
