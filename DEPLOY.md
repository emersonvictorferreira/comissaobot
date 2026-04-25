# Deploy em VPS

Este projeto ja esta pronto para rodar em uma VPS Linux com `worker` e `encurtador` como servicos separados.

## Recomendacao

Use `Ubuntu 24.04` em uma VPS simples.

Se quiser tentar gratis:

- `Oracle Cloud Always Free`: funciona em alguns casos, mas a disponibilidade pode variar e instancias podem ser recuperadas se ficarem ociosas. Fonte: [Oracle Always Free Resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)

Se quiser algo mais previsivel:

- VPS paga barata em `Hetzner`, `Contabo` ou `DigitalOcean`.

## Passo a passo

### 1. Instalar dependencias

```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip nginx
```

### 2. Clonar o projeto

```bash
sudo mkdir -p /opt/comissaobot
sudo chown $USER:$USER /opt/comissaobot
git clone https://github.com/emersonvictorferreira/comissaobot.git /opt/comissaobot
cd /opt/comissaobot
```

### 3. Criar ambiente virtual

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
python -m playwright install chromium
cp .env.example .env
```

### 4. Ajustar o `.env`

Pontos importantes para VPS:

```env
MARKETPLACES=mercadolivre
SHORTENER_BASE_URL=https://go.seudominio.com
SHORTENER_HOST=127.0.0.1
SHORTENER_PORT=8787
HEADLESS=true
```

Preencha tambem:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_REVIEW_CHAT_ID`
- `TELEGRAM_PUBLISH_CHAT_ID`
- `AFFILIATE_MERCADOLIVRE_TEMPLATE` quando tiver seu formato real

### 5. Configurar systemd

Copie os arquivos de servico:

```bash
sudo cp deploy/ubuntu/comissaobot-worker.service /etc/systemd/system/
sudo cp deploy/ubuntu/comissaobot-shortener.service /etc/systemd/system/
```

Se o usuario da VPS nao for `ubuntu`, edite os arquivos e troque o `User=`.

Depois:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now comissaobot-worker
sudo systemctl enable --now comissaobot-shortener
```

### 6. Configurar Nginx para o link curto

```bash
sudo cp deploy/ubuntu/nginx-shortener.conf /etc/nginx/sites-available/comissaobot-shortener
sudo ln -s /etc/nginx/sites-available/comissaobot-shortener /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

Antes disso, troque `go.seudominio.com` no arquivo por seu dominio real.

### 7. Colocar HTTPS

Se voce tiver dominio apontado para a VPS:

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d go.seudominio.com
```

## Comandos uteis

Ver status:

```bash
sudo systemctl status comissaobot-worker
sudo systemctl status comissaobot-shortener
```

Ver logs:

```bash
journalctl -u comissaobot-worker -f
journalctl -u comissaobot-shortener -f
```

Atualizar o projeto:

```bash
cd /opt/comissaobot
git pull
source .venv/bin/activate
python -m pip install -e .
sudo systemctl restart comissaobot-worker
sudo systemctl restart comissaobot-shortener
```

## Observacao importante

O encurtador local so vira link publico de verdade quando:

1. sua VPS estiver online
2. o dominio apontar para ela
3. `SHORTENER_BASE_URL` estiver com esse dominio publico

Exemplo final:

```env
SHORTENER_BASE_URL=https://go.seudominio.com
```
