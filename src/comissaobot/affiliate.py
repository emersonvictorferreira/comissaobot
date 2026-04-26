from __future__ import annotations

import re
from urllib.parse import parse_qsl, quote_plus, urlencode, urlparse, urlunparse


def build_affiliate_url(source: str, url: str, templates: dict[str, str]) -> str:
    template = templates.get(source, "{url}")
    item_id = _extract_item_id(source, url)
    if source == "amazon":
        return _build_amazon_affiliate_url(url, template, item_id)
    try:
        return template.format(
            url=url,
            encoded_url=quote_plus(url),
            source=source,
            item_id=item_id,
            asin=item_id,
        )
    except KeyError:
        return url


def _build_amazon_affiliate_url(url: str, template: str, asin: str) -> str:
    if template == "{url}":
        return url

    tag = _extract_amazon_tag(template)
    if not tag:
        try:
            return template.format(
                url=url,
                encoded_url=quote_plus(url),
                source="amazon",
                item_id=asin,
                asin=asin,
            )
        except KeyError:
            return url

    if re.fullmatch(r"[A-Z0-9]{10}", asin):
        return f"https://www.amazon.com.br/dp/{asin}?tag={tag}"

    parsed = urlparse(url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query["tag"] = tag
    return urlunparse(parsed._replace(query=urlencode(query)))


def _extract_amazon_tag(template: str) -> str | None:
    parsed = urlparse(template)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    tag = query.get("tag")
    if tag:
        return tag

    match = re.search(r"tag=([A-Za-z0-9-]+)", template)
    if match:
        return match.group(1)
    return None


def _extract_item_id(source: str, url: str) -> str:
    if source == "mercadolivre":
        match = re.search(r"/(MLB\d+)", url)
        if match:
            return match.group(1)
    if source == "amazon":
        match = re.search(r"/dp/([A-Z0-9]{10})", url)
        if match:
            return match.group(1)
        match = re.search(r"/gp/product/([A-Z0-9]{10})", url)
        if match:
            return match.group(1)
    if source == "shopee":
        match = re.search(r"i\.(\d+\.\d+)", url)
        if match:
            return match.group(1)

    parsed = urlparse(url)
    return parsed.path.strip("/")
