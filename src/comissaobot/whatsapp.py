from __future__ import annotations

import logging

import requests

logger = logging.getLogger(__name__)


class WhatsAppPublisher:
    def __init__(
        self,
        access_token: str,
        phone_number_id: str,
        recipients: list[str],
    ) -> None:
        self.access_token = access_token
        self.phone_number_id = phone_number_id
        self.recipients = recipients
        self.base_url = f"https://graph.facebook.com/v23.0/{phone_number_id}/messages"
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            }
        )

    def is_configured(self) -> bool:
        return bool(self.access_token and self.phone_number_id and self.recipients)

    def publish_offer(self, text: str, image_url: str | None = None) -> int:
        sent = 0
        for recipient in self.recipients:
            if image_url:
                try:
                    self._send_image(recipient, image_url, text)
                    sent += 1
                    continue
                except requests.RequestException:
                    logger.exception("Falha ao enviar imagem no WhatsApp para %s", recipient)

            self._send_text(recipient, text)
            sent += 1
        return sent

    def _send_text(self, recipient: str, text: str) -> None:
        payload = {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "text",
            "text": {
                "preview_url": False,
                "body": _strip_html(text),
            },
        }
        response = self.session.post(self.base_url, json=payload, timeout=30)
        response.raise_for_status()

    def _send_image(self, recipient: str, image_url: str, caption: str) -> None:
        payload = {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "image",
            "image": {
                "link": image_url,
                "caption": _truncate_caption(_strip_html(caption)),
            },
        }
        response = self.session.post(self.base_url, json=payload, timeout=30)
        response.raise_for_status()


def _strip_html(text: str) -> str:
    cleaned = (
        text.replace("<b>", "")
        .replace("</b>", "")
        .replace("<br>", "\n")
        .replace("<br/>", "\n")
        .replace("<br />", "\n")
    )
    return cleaned.replace("&amp;", "&")


def _truncate_caption(text: str, limit: int = 1024) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."
