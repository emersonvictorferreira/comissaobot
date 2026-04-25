from __future__ import annotations

from html import escape

from .models import Offer


def _shorten(text: str, limit: int = 90) -> str:
    clean = " ".join(text.split())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 3].rstrip() + "..."


def format_currency(value: float | None) -> str:
    if value is None:
        return "-"
    formatted = f"{value:,.2f}"
    return "R$ " + formatted.replace(",", "X").replace(".", ",").replace("X", ".")


def _format_score(score: float | None) -> str:
    if score is None:
        return "-"
    return f"{score:.0f}/100"


def build_offer_message(offer: Offer, affiliate_url: str) -> str:
    original = format_currency(offer.original_price)
    current = format_currency(offer.current_price)
    discount = f"{offer.discount_percent:.0f}%"
    seller = escape(offer.seller or "Nao informado")
    title = escape(_shorten(offer.title, 110))
    source = escape(offer.source.title())
    keyword = escape(offer.keyword)
    savings = None
    if offer.original_price and offer.original_price > offer.current_price:
        savings = offer.original_price - offer.current_price

    return (
        f"<b>OFERTA DO DIA</b>\n\n"
        f"{title}\n\n"
        f"<b>Por:</b> {current}\n"
        f"<b>De:</b> {original}\n"
        f"<b>Desconto:</b> {discount}\n"
        f"<b>Economia:</b> {format_currency(savings)}\n"
        f"<b>Nota da oferta:</b> {_format_score(offer.score)}\n"
        f"<b>Marketplace:</b> {source}\n"
        f"<b>Busca:</b> {keyword}\n"
        f"<b>Loja:</b> {seller}\n\n"
        f"Toque no botao abaixo para abrir a oferta."
    )


def build_review_caption(offer: Offer, affiliate_url: str) -> str:
    return (
        f"<b>NOVA OFERTA PARA REVISAR</b>\n\n"
        f"{build_offer_message(offer, affiliate_url)}"
    )
