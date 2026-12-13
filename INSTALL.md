# Installation — TAXI EMPIRE USA

This guide deploys the game-only build. It does not configure TON deposits or payouts.
# Installation — TAXI EMPIRE USA

This guide deploys the game-only build. It does not configure TON deposits or payouts.

## 0. Quick start — FREE local launch (no VPS, no domain)

Test the full game publicly from your own machine, no server or domain required.
This mirrors the `actual-pc` pattern: Docker + Cloudflared quick tunnel.

```powershell
cd taxi-empire-usa
# .env is already present (or copy .env.example and fill TELEGRAM_BOT_TOKEN)
manage.ps1 start     # builds backend+bot+frontend+nginx, opens a trycloudflare tunnel
manage.ps1 status    # show every component + the live public URL
manage.ps1 stop      # tear it all down
```

`start` prints a live URL like `https://<random>.trycloudflare.com`. Open it in a
browser to play (it uses a demo login outside Telegram), or send `/start` to your
bot to open it as a Telegram Mini App.

Notes:
- The tunnel subdomain is random and changes on each `start`; `start` rebuilds the
  bot with the current URL automatically.
- Requires Docker Desktop running and a valid `TELEGRAM_BOT_TOKEN` in `.env`.
- This is for **testing/pre-launch**. For the real public launch use the VPS
  instructions below (stable domain + Caddy + Postgres + Redis).

## 1. Requirements

## 1. Requirements

- Ubuntu 24.04 VPS, recommended 2 vCPU / 4 GB RAM / 30 GB SSD for an initial launch.
- A domain with DNS A record pointing to the VPS IPv4. Add AAAA only if IPv6 is configured correctly.
- Telegram bot token from `@BotFather`.
- Docker Engine and Docker Compose plugin.

Open TCP ports 22, 80 and 443 in the VPS firewall. Do not expose PostgreSQL or Redis publicly.

## 2. Install Docker

```bash
sudo apt update
sudo apt install -y ca-certificates curl git openssl
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
newgrp docker
docker compose version
```

## 3. Upload and configure the project

Upload the ZIP to the server, then:

```bash
unzip TAXI_EMPIRE_USA_source_v1.3.zip
cd taxi-work
cp .env.example .env
```

Generate secrets:

```bash
openssl rand -hex 32
python3 -c "import base64,secrets; print(base64.b32encode(secrets.token_bytes(20)).decode().rstrip('='))"
```

Edit `.env`:

```env
DOMAIN=game.example.com
WEBAPP_URL=https://game.example.com
POSTGRES_PASSWORD=PUT_A_LONG_RANDOM_PASSWORD_HERE
TELEGRAM_BOT_TOKEN=123456:YOUR_BOT_TOKEN
ADMIN_API_KEY=PUT_A_DIFFERENT_RANDOM_SECRET_HERE
ADMIN_TOTP_SECRET=PUT_THE_GENERATED_BASE32_SECRET_HERE
APP_SECRET=PUT_ANOTHER_RANDOM_SECRET_HERE
CORS_ORIGINS=https://game.example.com
```

Keep the TON settings empty. They are not used by this game-only release.

### Configure administrator 2FA

Import the value of `ADMIN_TOTP_SECRET` into an authenticator app as a time-based one-time password (TOTP), 6 digits, 30-second period. Store the secret safely. The admin panel requires both `ADMIN_API_KEY` and the current authenticator code.

## 4. Configure Telegram

In `@BotFather`:

1. Select your bot and set its description/name if desired.
2. Use `/setdomain` and set `game.example.com`.
3. Keep the bot token private and place it only in `.env`.

The included bot uses long polling and sets both a `/start` inline launch button and the persistent Telegram menu button. It opens `WEBAPP_URL`.

## 5. Start services

```bash
chmod +x scripts/*.sh
docker compose config
docker compose up -d --build
docker compose ps
```

The first build may take several minutes while Docker downloads base images and npm packages. The build host must have outbound access to Docker registries and the npm registry. Check logs:

```bash
docker compose logs -f backend frontend admin bot caddy
```

Health check:

```bash
curl -fsS https://game.example.com/health
```

Open the bot in Telegram and press **Open Taxi Empire**.

## 6. Admin panel

Open:

```text
https://game.example.com/control/
```

Enter `ADMIN_API_KEY` and the current 6-digit TOTP code. Change catalog prices, fares, order rates, maintenance, salaries, vehicle image paths, city unlock costs and city multipliers. All supported mutations create audit entries.

## 7. Local development (without Telegram)

The backend defaults to SQLite for local testing and accepts a local JSON initData identity only when no Telegram bot token is configured. This bypass is only for local development; do not expose it publicly.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Admin local dev:

```bash
cd admin
npm install
npm run dev
```

The Vite dev servers proxy `/api` and `/admin` to `localhost:8000`.

## 8. Troubleshooting

- `Production startup blocked`: check `TELEGRAM_BOT_TOKEN`, `ADMIN_API_KEY`, and Base32 `ADMIN_TOTP_SECRET` in `.env`.
- Caddy certificate not issued: verify DNS points to this VPS and ports 80/443 are reachable.
- Bot does not open the Mini App: confirm `WEBAPP_URL` is HTTPS and BotFather domain is set to the same hostname.
- API returns 401 inside Telegram: open the Mini App from the bot, not as a plain browser URL; verify the bot token belongs to the same bot.
- A vehicle image is missing: ensure `/cars/*.webp` files are present in `frontend/public/cars/` and rebuild `frontend`.

## Release verification boundary

The backend automated test suite passed in the development workspace (12 tests). Frontend/admin production builds could not be verified in that workspace because npm registry access timed out. Build and verify both images on a network-enabled host before public launch. See `RELEASE_STATUS.md`.

## Important release boundary

This package is a game-only release. The UI and backend do not accept or send TON. Do not enable real-money purchases or payouts by merely adding wallet keys; a separate verified blockchain payment service and security review are required.
