from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from .repository import OfferRepository

ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyz"


def encode_offer_id(value: int) -> str:
    if value <= 0:
        return "0"
    encoded = []
    while value:
        value, remainder = divmod(value, len(ALPHABET))
        encoded.append(ALPHABET[remainder])
    return "".join(reversed(encoded))


def build_short_url(base_url: str, short_code: str) -> str:
    if not base_url:
        return ""
    return f"{base_url}/{short_code}"


def serve_shortener(
    repository: OfferRepository,
    host: str,
    port: int,
) -> None:
    class ShortenerHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            short_code = parsed.path.strip("/")
            if not short_code:
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.end_headers()
                self.wfile.write(b"ComissaoBot shortener online.")
                return

            offer = repository.get_by_short_code(short_code)
            if offer is None:
                self.send_response(HTTPStatus.NOT_FOUND)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.end_headers()
                self.wfile.write(b"Link nao encontrado.")
                return

            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", offer.affiliate_url)
            self.end_headers()

        def log_message(self, format: str, *args) -> None:  # noqa: A003
            return

    server = ThreadingHTTPServer((host, port), ShortenerHandler)
    try:
        server.serve_forever()
    finally:
        server.server_close()
