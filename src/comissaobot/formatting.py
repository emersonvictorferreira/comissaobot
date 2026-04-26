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


def _headline_for_category(category: str | None) -> str:
    headlines = {
        "audio": "Achadinho de audio que chama atencao",
        "celulares": "Achadinho quente para celular e acessorios",
        "beleza": "Achadinho de beleza com cara de viral",
        "suplementos": "Achadinho fitness que merece clique",
        "moda": "Achadinho fitness com preco chamativo",
        "casa": "Achadinho util para casa",
        "informatica": "Achadinho bom para setup",
        "pets": "Achadinho pet que vale olhar",
        "limpeza": "Achadinho do dia a dia",
        "bebes": "Achadinho bom para quem economiza nessa categoria",
        "eletroportateis": "Achadinho util que pode sumir rapido",
        "geral": "Achadinho selecionado pelo Radar",
    }
    return headlines.get(category or "geral", headlines["geral"])


def _cta_for_category(category: str | None) -> str:
    ctas = {
        "audio": "Abre logo e confere se ainda esta nesse valor.",
        "celulares": "Corre pra ver antes que esse preco mude.",
        "beleza": "Vale abrir agora porque esse tipo chama clique rapido.",
        "suplementos": "Se curte achadinho fitness, esse merece atencao.",
        "moda": "Preco com cara de oportunidade rapida.",
        "casa": "Achadinho util que vale conferir agora.",
        "informatica": "Se voce gosta de setup, abre esse antes que vire.",
        "pets": "Quem compra pra pet sabe quando o preco compensa.",
        "limpeza": "Preco bom em item do dia a dia costuma sumir rapido.",
        "bebes": "Categoria sensivel a preco, entao vale olhar cedo.",
        "eletroportateis": "Abre e confere se ainda esta valendo assim.",
        "geral": "Abre a oferta e veja se ainda esta nesse preco.",
    }
    return ctas.get(category or "geral", ctas["geral"])


def _promo_headline(offer: Offer) -> str:
    if offer.discount_percent >= 50:
        return "ACHADINHO VIRAL DO DIA"
    if offer.score and offer.score >= 80:
        return "ACHADINHO QUENTE"
    if offer.category in {"audio", "celulares", "beleza", "suplementos"}:
        return "OLHA ESSE ACHADINHO"
    return "ACHADINHO DO DIA"


def _urgency_line(offer: Offer) -> str:
    if offer.discount_percent >= 50:
        return "Esse preco esta muito fora da curva hoje."
    if offer.current_price <= 59.9:
        return "Faixa de preco que costuma chamar clique rapido."
    if offer.category in {"celulares", "audio", "beleza"}:
        return "Tem cara de achado que viraliza facil se o preco segurar."
    return "Vale abrir agora porque esse tipo de oferta muda rapido."


def build_offer_message(offer: Offer, affiliate_url: str) -> str:
    original = format_currency(offer.original_price)
    current = format_currency(offer.current_price)
    discount = f"{offer.discount_percent:.0f}%"
    title = escape(_shorten(offer.title, 96))
    promo_headline = escape(_promo_headline(offer))
    savings = None
    if offer.original_price and offer.original_price > offer.current_price:
        savings = offer.original_price - offer.current_price

    return (
        f"<b>{promo_headline}</b>\n\n"
        f"{title}\n\n"
        f"<b>Por:</b> {current}\n"
        f"<b>De:</b> {original}\n"
        f"<b>Desconto:</b> {discount}\n"
        f"<b>Economia:</b> {format_currency(savings)}\n"
        f"<b>Achadinho selecionado pelo Radar.</b>\n\n"
        f"{escape(_urgency_line(offer))}\n"
        f"{escape(_cta_for_category(offer.category))}"
    )


def build_review_caption(offer: Offer, affiliate_url: str) -> str:
    seller = escape(offer.seller or "Nao informado")
    source = escape(offer.source.title())
    keyword = escape(offer.keyword)
    category = escape((offer.category or "geral").title())
    trust_badge = escape(offer.trust_badge or "Em analise")
    return (
        f"<b>NOVA OFERTA PARA REVISAR</b>\n\n"
        f"{build_offer_message(offer, affiliate_url)}\n\n"
        f"<b>Nota da oferta:</b> {_format_score(offer.score)}\n"
        f"<b>Selo:</b> {trust_badge}\n"
        f"<b>Busca:</b> {keyword}\n"
        f"<b>Loja:</b> {seller}\n"
        f"<b>Marketplace tecnico:</b> {source}\n"
        f"<b>Categoria tecnica:</b> {category}"
    )
