# ComissaoBot

Bot semi-autonomo para captar ofertas, filtrar oportunidades com mais potencial e publicar no Telegram com aprovacao manual antes da postagem final.

Hoje o fluxo mais estavel esta focado em `Mercado Livre` e `Amazon`. A estrutura para `Shopee` continua no projeto, mas a coleta automatica pode sofrer bloqueios anti-bot.

## Funcionalidades

- Coleta ofertas por palavra-chave.
- Aplica filtros por desconto, preco e score da oferta.
- Aprende com aprovacoes e rejeicoes para ajustar a curadoria.
- Detecta categoria automaticamente e usa filtros por categoria.
- Salva historico em SQLite.
- Mantem ranking interno dos produtos que mais performam na sua revisao.
- Gera mensagem pronta para Telegram.
- Envia para revisao com botoes de aprovar ou rejeitar.
- Publica no grupo/canal final apos aprovacao.
- Tem encurtador interno de links, pronto para virar web publica em servidor.
- Pode disparar em paralelo para numeros no WhatsApp Cloud API quando configurado.

## Estrutura

- `src/comissaobot/collectors/mercadolivre.py`: coleta HTML publico do Mercado Livre.
- `src/comissaobot/collectors/amazon.py`: coleta busca da Amazon com Playwright.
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
WHATSAPP_ENABLED=false
WHATSAPP_ACCESS_TOKEN=
WHATSAPP_PHONE_NUMBER_ID=
WHATSAPP_RECIPIENTS=5511999999999,5511888888888
SHORTENER_BASE_URL=
SHORTENER_HOST=127.0.0.1
SHORTENER_PORT=8787
MARKETPLACES=mercadolivre,amazon
SEARCH_TERMS=fone bluetooth,air fryer,caixa de som
MIN_DISCOUNT_PERCENT=20
MIN_OFFER_SCORE=45
MIN_PRICE=25
MAX_PRICE=250
PREFERRED_MIN_PRICE=39
PREFERRED_MAX_PRICE=199
PENDING_TTL_HOURS=48
SHOPEE_USER_DATA_DIR=data/shopee-profile
```

Os templates de afiliado sao opcionais. Se voce ainda nao tiver o link final de afiliado, o bot usa a URL original:

```env
AFFILIATE_MERCADOLIVRE_TEMPLATE={url}
AFFILIATE_AMAZON_TEMPLATE={url}
AFFILIATE_SHOPEE_TEMPLATE={url}
```

Quando voce tiver seu formato de afiliacao, troque pelo template adequado. Exemplo generico:

```env
AFFILIATE_SHOPEE_TEMPLATE=https://seu-redirecionador.com/?url={url}
```

Placeholders disponiveis:

- `{url}`: URL original do produto
- `{encoded_url}`: URL codificada para query string
- `{item_id}`: identificador do produto quando extraivel
- `{asin}`: ASIN na Amazon
- `{source}`: nome do marketplace

Template opcional da Amazon:

```env
AFFILIATE_AMAZON_TEMPLATE={url}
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

Ranking interno no Telegram:

```text
/ranking
```

Oferta semi-manual por link no chat de revisao:

```text
/manual <link> [palavra-chave opcional]
```

Ou simplesmente cole o link no chat de revisao do bot:

```text
https://shopee.com.br/...
```

Se a Shopee nao entregar o preco automaticamente, voce pode colar junto:

```text
https://shopee.com.br/...
por 52,99
de 150,00
fone bluetooth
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
- Para a Shopee, prefira `BROWSER_CHANNEL=chrome` com `HEADLESS=false` no primeiro login e reaproveite o perfil em `SHOPEE_USER_DATA_DIR`.
- Se quiser tentar a Shopee com seu perfil real do Chrome, configure `CHROME_USER_DATA_DIR` e `CHROME_PROFILE_DIRECTORY`, feche completamente o Chrome e rode `comissaobot login-shopee`. O bot agora cria uma copia local desse perfil em `data/chrome-shopee-profile` para evitar o bloqueio do Chrome contra automacao no perfil padrao.
- A Shopee agora aplica pequenos atrasos configuraveis (`SHOPEE_MIN_DELAY_MS` e `SHOPEE_MAX_DELAY_MS`) para reduzir sinais de automacao.
- O Mercado Livre hoje responde bem com HTML publico, mas seletores podem mudar no futuro.
- O bot nasce semi-autonomo por seguranca. A publicacao direta so acontece depois da sua aprovacao.
- O robô agora ignora encurtador local no fluxo normal. Ele só usa link curto quando `SHORTENER_BASE_URL` apontar para uma URL pública real.
- Pendencias de revisao com mais de 48 horas sao limpas automaticamente por padrao e marcadas como `expired`.
- A integracao oficial com WhatsApp Cloud API envia para numeros configurados. Ela nao publica em grupos comuns do WhatsApp.
- Fora da janela de 24 horas ou para mensagens de marketing, a Meta pode exigir templates aprovados.
