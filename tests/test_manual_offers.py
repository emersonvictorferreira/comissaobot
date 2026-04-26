from comissaobot.manual_offers import _parse_product_page, _title_from_product_url


def test_parse_product_page_reads_meta_tags() -> None:
    html = """
    <html>
      <head>
        <title>Produto exemplo</title>
        <meta property="og:title" content="Fone Bluetooth Premium" />
        <meta property="og:image" content="https://example.com/image.jpg" />
        <meta property="product:price:amount" content="89.90" />
        <meta property="product:original_price:amount" content="149.90" />
      </head>
    </html>
    """

    title, image_url, current_price, original_price = _parse_product_page(html)

    assert title == "Fone Bluetooth Premium"
    assert image_url == "https://example.com/image.jpg"
    assert current_price == 89.90
    assert original_price == 149.90


def test_parse_product_page_falls_back_to_shopee_slug_title() -> None:
    html = "<html><head></head><body>R$ 52,99</body></html>"
    url = (
        "https://shopee.com.br/Fone-De-Ouvido-Bluetooth-AirPods-Pro-2-linha-Premium-"
        "Compativel-iPhone-android-i.445622356.8862363516"
    )

    title, image_url, current_price, original_price = _parse_product_page(html, url)

    assert title == "Fone De Ouvido Bluetooth AirPods Pro 2 linha Premium Compativel iPhone android"
    assert image_url is None
    assert current_price == 52.99
    assert original_price is None


def test_title_from_product_url_strips_shopee_item_suffix() -> None:
    url = (
        "https://shopee.com.br/Comfort-Amaciante-Concentrado-Puro-Cuidado-1-5L-"
        "i.123456789.9876543210?sp_atk=abc"
    )
    assert _title_from_product_url(url) == "Comfort Amaciante Concentrado Puro Cuidado 1 5L"
