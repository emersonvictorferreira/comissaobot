from __future__ import annotations

from urllib.parse import quote_plus


def build_affiliate_url(source: str, url: str, templates: dict[str, str]) -> str:
    template = templates.get(source, "{url}")
    try:
        return template.format(
            url=url,
            encoded_url=quote_plus(url),
            source=source,
        )
    except KeyError:
        return url
