# ComissaoBot

Bot semi-autonomo para captar ofertas, filtrar oportunidades com mais potencial e publicar no Telegram com aprovacao manual antes da postagem final.

Hoje o fluxo mais estavel esta focado em `Mercado Livre`. A estrutura para `Shopee` continua no projeto, mas a coleta automatica pode sofrer bloqueios anti-bot.

## Funcionalidades

- Coleta ofertas por palavra-chave.
- Aplica filtros por desconto, preco e score da oferta.
- Salva historico em SQLite.
- Gera mensagem pronta para Telegram.
- Envia para revisao com botoes de aprovar ou rejeitar.
- Publica no grupo/canal final apos aprovacao.
- Tem encurtador interno de links, pronto para virar web publica em servidor.

## Estrutura

- `src/comissaobot/collectors/mercadolivre.py`: coleta HTML publico do Mercado Livre.
- `src/comissaobot/collectors/shopee.py`: coletor experimental da Shopee com Playwright.
- `src/comissaobot/repository.py`: banco SQLite e historico.
- `src/comissaobot/workflow.py`: pipeline principal de coleta e envio.
- `src/comissaobot/telegram_bot.py`: bot de revisao e publicacao.
- `src/comissaobot/shortener.py`: redirecionador local para links curtos.

## Requisitos

- Python 3.12+
- Token do bot do Telegram
- `chat_id` do canal e do chat de aprovacao

## Instalacao

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
python -m playwright install chromium
Copy-Item .env.example .env
```

## Configuracao

Preencha o arquivo `.env`:

```env
TELEGRAM_BOT_TOKEN=seu_token
TELEGRAM_REVIEW_CHAT_ID=123456789
TELEGRAM_PUBLISH_CHAT_ID=@seu_canal
SHORTENER_BASE_URL=http://127.0.0.1:8787
SHORTENER_HOST=127.0.0.1
SHORTENER_PORT=8787
MARKETPLACES=mercadolivre,shopee
SEARCH_TERMS=fone bluetooth,air fryer,caixa de som
MIN_DISCOUNT_PERCENT=20
MIN_OFFER_SCORE=45
MIN_PRICE=25
MAX_PRICE=250
PREFERRED_MIN_PRICE=39
PREFERRED_MAX_PRICE=199
SHOPEE_USER_DATA_DIR=data/shopee-profile
```

Os templates de afiliado sao opcionais. Se voce ainda nao tiver o link final de afiliado, o bot usa a URL original:

```env
AFFILIATE_MERCADOLIVRE_TEMPLATE={url}
AFFILIATE_SHOPEE_TEMPLATE={url}
```

Quando voce tiver seu formato de afiliacao, troque pelo template adequado. Exemplo generico:

```env
AFFILIATE_SHOPEE_TEMPLATE=https://seu-redirecionador.com/?url={url}
```

## Comandos

Varredura unica:

```powershell
comissaobot scan
```

Bot do Telegram:

```powershell
comissaobot bot
```

Redirecionador local para links curtos:

```powershell
comissaobot serve-links
```

Login manual na Shopee para salvar a sessao:

```powershell
comissaobot login-shopee
```

Fluxo completo em loop:

```powershell
comissaobot worker --interval 900
```

## Observacoes

- A Shopee costuma endurecer contra chamadas diretas, por isso o coletor usa Playwright.
- Se a Shopee abrir tela de verificacao de trafego, rode com `HEADLESS=false` e reaproveite o perfil em `SHOPEE_USER_DATA_DIR`.
- O Mercado Livre hoje responde bem com HTML publico, mas seletores podem mudar no futuro.
- O bot nasce semi-autonomo por seguranca. A publicacao direta so acontece depois da sua aprovacao.
- O encurtador local funciona bem no mesmo computador. Para links curtos abrirem no celular, depois precisamos publicar esse redirect em um dominio ou VPS.
