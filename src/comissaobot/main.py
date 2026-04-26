from __future__ import annotations

import argparse
import asyncio
import logging
import sys


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="ComissaoBot")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("login-shopee", help="Abre uma sessao manual da Shopee para login")
    subparsers.add_parser("serve-links", help="Sobe o redirecionador dos links curtos")
    subparsers.add_parser("scan", help="Roda uma varredura unica")
    subparsers.add_parser("bot", help="Roda apenas o bot de aprovacao do Telegram")
    worker = subparsers.add_parser("worker", help="Roda bot e varredura em loop")
    worker.add_argument(
        "--interval",
        type=int,
        default=None,
        help="Intervalo entre varreduras em segundos",
    )
    return parser


def validate_runtime_settings() -> None:
    from .config import load_settings

    settings = load_settings()
    missing = []
    if not settings.telegram_bot_token:
        missing.append("TELEGRAM_BOT_TOKEN")
    if not settings.telegram_review_chat_id:
        missing.append("TELEGRAM_REVIEW_CHAT_ID")
    if not settings.telegram_publish_chat_id:
        missing.append("TELEGRAM_PUBLISH_CHAT_ID")
    if missing:
        joined = ", ".join(missing)
        raise SystemExit(f"Variaveis ausentes no .env: {joined}")


async def run_scan(interval_override: int | None = None) -> None:
    from .collectors.amazon import AmazonCollector
    from .collectors.mercadolivre import MercadoLivreCollector
    from .collectors.shopee import ShopeeCollector
    from .config import load_settings
    from .repository import OfferRepository
    from .telegram_bot import TelegramReviewBot
    from .whatsapp import WhatsAppPublisher
    from .workflow import OfferWorkflow

    settings = load_settings()
    if interval_override is not None:
        settings.scan_interval_seconds = interval_override

    repository = OfferRepository(settings.database_path)
    whatsapp_publisher = WhatsAppPublisher(
        access_token=settings.whatsapp_access_token,
        phone_number_id=settings.whatsapp_phone_number_id,
        recipients=settings.whatsapp_recipients,
    )
    telegram_bot = TelegramReviewBot(
        settings=settings,
        token=settings.telegram_bot_token,
        review_chat_id=settings.telegram_review_chat_id,
        publish_chat_id=settings.telegram_publish_chat_id,
        repository=repository,
        whatsapp_publisher=whatsapp_publisher,
    )
    collectors = []
    if "mercadolivre" in settings.marketplaces:
        collectors.append(MercadoLivreCollector())
    if "amazon" in settings.marketplaces:
        collectors.append(AmazonCollector(headless=settings.headless))
    if "shopee" in settings.marketplaces:
        collectors.append(
            ShopeeCollector(
                headless=settings.headless,
                user_data_dir=settings.chrome_user_data_dir or settings.shopee_user_data_dir,
                browser_channel=settings.browser_channel,
                chrome_profile_directory=settings.chrome_profile_directory,
                min_delay_ms=settings.shopee_min_delay_ms,
                max_delay_ms=settings.shopee_max_delay_ms,
            )
        )
    workflow = OfferWorkflow(
        settings=settings,
        repository=repository,
        collectors=collectors,
        telegram_bot=telegram_bot,
    )
    created = await workflow.scan_once()
    logging.getLogger(__name__).info("Scan finalizado com %s ofertas.", created)


def run_bot() -> None:
    from .config import load_settings
    from .repository import OfferRepository
    from .telegram_bot import TelegramReviewBot
    from .whatsapp import WhatsAppPublisher

    settings = load_settings()
    repository = OfferRepository(settings.database_path)
    whatsapp_publisher = WhatsAppPublisher(
        access_token=settings.whatsapp_access_token,
        phone_number_id=settings.whatsapp_phone_number_id,
        recipients=settings.whatsapp_recipients,
    )
    telegram_bot = TelegramReviewBot(
        settings=settings,
        token=settings.telegram_bot_token,
        review_chat_id=settings.telegram_review_chat_id,
        publish_chat_id=settings.telegram_publish_chat_id,
        repository=repository,
        whatsapp_publisher=whatsapp_publisher,
    )
    telegram_bot.run()


def run_shortener() -> None:
    from .config import load_settings
    from .repository import OfferRepository
    from .shortener import serve_shortener

    settings = load_settings()
    repository = OfferRepository(settings.database_path)
    serve_shortener(
        repository=repository,
        host=settings.shortener_host,
        port=settings.shortener_port,
    )


def run_login_shopee() -> None:
    from .collectors.shopee import ShopeeCollector
    from .config import load_settings

    settings = load_settings()
    collector = ShopeeCollector(
        headless=False,
        user_data_dir=settings.chrome_user_data_dir or settings.shopee_user_data_dir,
        browser_channel=settings.browser_channel,
        chrome_profile_directory=settings.chrome_profile_directory,
        min_delay_ms=settings.shopee_min_delay_ms,
        max_delay_ms=settings.shopee_max_delay_ms,
    )
    collector.open_login_session()


async def run_worker(interval_override: int | None = None) -> None:
    from .collectors.amazon import AmazonCollector
    from .collectors.mercadolivre import MercadoLivreCollector
    from .collectors.shopee import ShopeeCollector
    from .config import load_settings
    from .repository import OfferRepository
    from .telegram_bot import TelegramReviewBot
    from .whatsapp import WhatsAppPublisher
    from .workflow import OfferWorkflow

    settings = load_settings()
    if interval_override is not None:
        settings.scan_interval_seconds = interval_override

    repository = OfferRepository(settings.database_path)
    whatsapp_publisher = WhatsAppPublisher(
        access_token=settings.whatsapp_access_token,
        phone_number_id=settings.whatsapp_phone_number_id,
        recipients=settings.whatsapp_recipients,
    )
    telegram_bot = TelegramReviewBot(
        settings=settings,
        token=settings.telegram_bot_token,
        review_chat_id=settings.telegram_review_chat_id,
        publish_chat_id=settings.telegram_publish_chat_id,
        repository=repository,
        whatsapp_publisher=whatsapp_publisher,
    )
    collectors = []
    if "mercadolivre" in settings.marketplaces:
        collectors.append(MercadoLivreCollector())
    if "amazon" in settings.marketplaces:
        collectors.append(AmazonCollector(headless=settings.headless))
    if "shopee" in settings.marketplaces:
        collectors.append(
            ShopeeCollector(
                headless=settings.headless,
                user_data_dir=settings.chrome_user_data_dir or settings.shopee_user_data_dir,
                browser_channel=settings.browser_channel,
                chrome_profile_directory=settings.chrome_profile_directory,
                min_delay_ms=settings.shopee_min_delay_ms,
                max_delay_ms=settings.shopee_max_delay_ms,
            )
        )
    workflow = OfferWorkflow(
        settings=settings,
        repository=repository,
        collectors=collectors,
        telegram_bot=telegram_bot,
    )

    await telegram_bot.application.initialize()
    await telegram_bot.application.start()
    await telegram_bot.application.updater.start_polling(drop_pending_updates=False)
    try:
        await workflow.run_forever()
    finally:
        await telegram_bot.application.updater.stop()
        await telegram_bot.application.stop()
        await telegram_bot.application.shutdown()


def main(argv: list[str] | None = None) -> None:
    configure_logging()

    parser = build_parser()
    args = parser.parse_args(argv or sys.argv[1:])
    validate_runtime_settings()

    if args.command == "scan":
        asyncio.run(run_scan())
        return
    if args.command == "serve-links":
        run_shortener()
        return
    if args.command == "login-shopee":
        run_login_shopee()
        return
    if args.command == "bot":
        run_bot()
        return
    if args.command == "worker":
        asyncio.run(run_worker(args.interval))
        return

    parser.error("Comando invalido.")


if __name__ == "__main__":
    main()
