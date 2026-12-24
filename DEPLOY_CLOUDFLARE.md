# Deploying TAXI EMPIRE USA to Cloudflare (free, stable domain, no bot on the cloud)

This is the **Cloudflare** path, replacing the old Render Blueprint. It uses the
existing Docker images and gives you a **fixed custom domain** (via a Cloudflare
*named tunnel*) instead of a random `*.trycloudflare.com` that changes on every
restart.

## Why a named tunnel (and not a quick tunnel)?

| | Quick tunnel | Named tunnel (used here) |
|---|---|---|
| Public URL | random `xyz.trycloudflare.com` | **your** `game.example.com` |
| Stable across restarts? | **No** (new subdomain each run) | **Yes** |
| TLS | auto (Cloudflare) | auto (Cloudflare, on your domain) |
| Good for a Telegram Mini App? | fragile (URL drifts; BotFather can't track it) | **ideal** |

The bot is a long-polling client that only sets the Mini App button and answers
`/start` and `/help`. It does **not** need a public URL and does **not** need a
Cloudflare route. We keep it running on your machine (or any always-on box you
control) so:

1. The bot token never touches a cloud host.
2. The button always points at the stable Cloudflare domain.
3. Cloudflare never sees the token (it only sees normal `/`, `/api`, `/admin`,
   `/health` traffic from players).

> **Ban/spam safety:** the bot only ever *receives* updates (long-poll) and sends
> at most one reply per `/start` or `/help`. It never mass-messages, never
> broadcasts, never edits other chats, and never uses a webhook. That profile is
> the most ban-resistant one Telegram offers — it cannot trigger the 15–60 min
> flood/spam throttle you were worried about.

## What's running where

| Component | Where | Notes |
|---|---|---|
| `db` (Postgres 16) | inside Docker (compose) | volume-backed; not host-exposed |
| `redis` (Redis 7) | inside Docker (compose) | volume-backed |
| `backend` (FastAPI) | inside Docker (compose) | `/api`, `/admin`, `/health` |
| `frontend` (nginx + SPA) | inside Docker (compose) | serves the game, proxies to `backend:8000` |
| `cloudflared` (named tunnel) | inside Docker (compose) | outbound-only to Cloudflare; no inbound ports |
| `bot` (aiogram) | **your PC** (or a $0 VM) | `manage.ps1` / `python bot/main.py` |

There are **no inbound ports** exposed by any service. Cloudflare reaches your
backend by the tunnel daemon *connecting out* on 443 — so it works behind NAT and
home routers with no port forwarding.

## One-time Cloudflare setup (do once)

1. **Add your domain to Cloudflare** (free plan) — if it isn't already.
2. **Create a tunnel:** Dashboard → **Network → Tunnels → Create tunnel** →
   choose **cloudflared** → give it a name (e.g. `taxi-empire`) → **Save**.
3. Copy the **token** Cloudflare shows you. That's `CF_TUNNEL_TOKEN`.
4. **Add a public hostname** on that tunnel:
   - Domain: `game.example.com` (or any subdomain you own)
   - Service: `frontend:80`
5. **Point your DNS** to the tunnel:
   - Dashboard → **DNS** → add a **CNAME** record:
     - Name: `game`  →  Target: `<tunnel-name>.cfargotunnel.com`
   - (Cloudflare will auto-issue TLS for the domain.)
6. **BotFather:** send `/setdomain`, pick your bot, enter `game.example.com`
   (no `https://`, no trailing slash).

## Configure `.env`

```ini
POSTGRES_PASSWORD=please-change-me-strong
TELEGRAM_BOT_TOKEN=123456789:AAFxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TELEGRAM_BOT_USERNAME=YourBotName
ADMIN_API_KEY=generate-a-64-char-random-string
ADMIN_TOTP_SECRET=base32-totp-secret
APP_SECRET=another-64-char-random-string
TON_NETWORK=mainnet
TON_RECIPIENT_ADDRESS=            # blank to skip TON
TONAPI_TOKEN=                     # blank to skip TON
CORS_ORIGINS=https://game.example.com
WEBAPP_URL=https://game.example.com
CF_TUNNEL_TOKEN=your-token-from-step-3
```

(Only `CF_TUNNEL_TOKEN` and the `POSTGRES_PASSWORD`/secrets are strictly
required for the compose file to start; `WEBAPP_URL` is what the bot reads on
your PC.)

## Deploy

```powershell
cd C:\bob\projects\TAXI_EMPIRE_USA_source_v1.3\taxi-empire-usa
docker compose -f docker-compose.cloudflare.yml up -d --build
docker compose -f docker-compose.cloudflare.yml ps        # all `healthy`
```

Wait for the tunnel to come up (a minute or two). Then:

```powershell
# From your PC (where the bot runs):
$env:WEBAPP_URL = "https://game.example.com"
python bot\main.py
```

You'll see the aiogram poll loop start and the WebApp menu button get set. Open
your bot in Telegram → press **Open Taxi Empire** → the game loads on the
Cloudflare domain, and `/api` calls go same-origin to the backend.

## Verifying

```bash
curl -sS https://game.example.com/health          # {"status":"ok",...}
curl -I  https://game.example.com/                # 200 (the SPA)
curl -I  https://game.example.com/control/        # 200 (admin panel)
```

## Stopping / tearing down

```powershell
docker compose -f docker-compose.cloudflare.yml down
```

Your Postgres/Redis data is on named volumes (`pgdata`, `redisdata`) and
survives `down`. To wipe everything, add `-v` to the `down`.

## If you want the bot on a $0 cloud instead of your PC

It's a plain outbound long-poll, so any always-on machine works. Cheapest
options that fit a single small Python process:

- **Oracle Cloud free-tier ARM VM** (1 free forever) — run `bot/main.py` with
  `WEBAPP_URL=https://game.example.com`.
- **Cloudflare Worker + Python shim** — overkill for aiogram; not recommended.
- **Any VPS** you already have.

Do **not** put the bot on a host that also serves the public game, and do **not**
give it a webhook URL — keep the outbound long-poll model so the token stays
out of Cloudflare's reach.

## What's NOT here (intentionally)

- No `deploy/render/` (removed — Render had no free worker for the bot).
- No `frontend/vercel.json` (removed — Cloudflare uses a named tunnel; the
  frontend's nginx proxies `/api` to `backend:8000` directly on the compose
  network, so no host-level rewrite is needed).
