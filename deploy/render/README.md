# Deploy TAXI EMPIRE USA to Render (free, no interstitial)

Everything needed to get a **public, interstitial-free** Render deployment is in
`render.yaml`. It provisions four free services at once:

| Service | Type | What it does |
|---|---|---|
| `taxi-empire-db` | Postgres (free 250 MB) | game database |
| `taxi-empire-backend` | Web (Docker, FastAPI) | API `/api/*`, `/admin/*`, `/health`, `/ton/*` |
| `taxi-empire-bot` | Worker (Docker, aiogram) | Telegram bot + sets the WebApp menu button |
| `taxi-empire-front` | **Web** (Docker, nginx) | serves the game SPA **and** the admin panel, and proxies the API |

## How it's interstitial-free (the key)

Render's default `*.onrender.com` subdomains show a **warning interstitial**
that breaks a Telegram Mini App. The fix is to **claim a free `onrender.com`
domain** (e.g. `taxi-empire-usa.onrender.com`) and attach it to the frontend.
Render auto-issues/renews the TLS cert, so you get a clean HTTPS URL with no
interstitial — all on the free tier.

### Routing (built into the frontend image — no dashboard steps)

A Render "Static Site" has **no** Blueprint type, so the frontend is a normal
`web` service. Its Dockerfile (`frontend/Dockerfile`) builds the React game on
every deploy and ships an nginx config (`frontend/nginx/default.conf`) that:
- `/` → the **game** (React SPA, built from source — **nothing to upload**).
  The app calls **relative** `/api` and `/admin` paths (VITE_API_URL is
  intentionally empty), so it's same-origin behind this domain.
- `/control/` → the **admin panel** (a second React SPA, committed in the repo
  at `frontend/dist/control/`; the game rebuild never touches it).
- reverse-proxies `/api/*`, `/admin/*` and `/health` → `taxi-empire-backend`.

The backend's subdomain is wired automatically: `render.yaml` sets
`BACKEND_UPSTREAM` via a `fromService` reference to the backend's built-in
`RENDER_EXTERNAL_HOSTNAME` env var (e.g. `taxi-empire-backend.onrender.com`),
and the Dockerfile substitutes it into the nginx config at build time.
**You never add routing rules by hand.**
So the game, the admin panel, and the API all live on **one domain** — the
simplest, interstitial-free setup.

> **Cost:** free tier = 1 free web service, 1 free worker, 1 free 250 MB
> Postgres. The backend (web) + bot (worker) + frontend (web) all fit. Free web
> services sleep after ~15 min idle and wake in a few seconds — fine for a
> test/soft launch. For heavy 24/7 traffic use the VPS path in `INSTALL.md`.
> There's no free Redis, so per-IP rate limiting degrades gracefully; Telegram
> `initData` auth is still enforced by the backend.

---

## Step 1 — Code is on GitHub ✅
The repo is already pushed: **`xxsuqmadiqxx/taxi-empire-usa`** (branch `main`).
No action needed. (If you ever re-push, use a GitHub token or `gh auth login`.)

## Step 2 — Deploy the Blueprint
1. Go to <https://dashboard.render.com> and sign in (free account).
2. **New → Blueprint** → select repo **`taxi-empire-usa`** → **main**.
3. Render lists the resources from `render.yaml` (1 Postgres + 3 services) →
   click **Create**.
4. Render creates the Postgres database. Its **connection string is wired
   automatically** into the backend's `DATABASE_URL` via a `fromDatabase`
   reference in `render.yaml` — you do **not** need to copy it.

## Step 3 — Configure the **backend** service
Open **`taxi-empire-backend` → Environment**. `DATABASE_URL` is already wired
automatically from the Postgres database (via `fromDatabase` in `render.yaml`)
— **you usually do not need to touch it**. Set the secrets below:

| Key | Value |
|---|---|
| `DATABASE_URL` | *(auto-wired — leave as-is. The backend's settings.py accepts both `postgresql://` and `postgresql+psycopg://` URLs.)* |
| `REDIS_URL` | *(leave blank — rate limiting auto-degrades)* |
| `TELEGRAM_BOT_TOKEN` | your real bot token |
| `TELEGRAM_BOT_USERNAME` | `TaxiEmpireBot` (your bot's username, no `@`) |
| `ADMIN_API_KEY` | a random 32+ char secret (admin login) |
| `ADMIN_TOTP_SECRET` | a Base32 TOTP secret (2FA); generate one |
| `APP_SECRET` | another random 64-char secret |
| `TON_NETWORK` | `mainnet` |
| `TON_RECIPIENT_ADDRESS` | your TON **wallet** address (leave blank to skip TON) |
| `TONAPI_TOKEN` | a tonapi.io token (leave blank to skip TON) |
| `CORS_ORIGINS` | `https://taxi-empire-usa.onrender.com` |

Then **Deploy** the backend and confirm
`https://taxi-empire-backend.onrender.com/health` returns `{"status":"ok",...}`.
The backend runs `create_all` + `seed()` on boot, so the schema and seed data
are created automatically.

## Step 4 — Configure the **bot** service
Open **`taxi-empire-bot` → Environment**:

| Key | Value |
|---|---|
| `TELEGRAM_BOT_TOKEN` | your real bot token (same as the backend) |
| `WEBAPP_URL` | `https://taxi-empire-usa.onrender.com` (**custom domain**, HTTPS, no trailing slash) |

Deploy / start the worker. Logs should show the WebApp **menu button** being set.
> The bot **refuses to start** unless `WEBAPP_URL` is a valid `https://` URL,
> so set this before starting it.

## Step 5 — Claim the custom domain (removes the interstitial)
1. Render → **Regions → Domains** → **New Domain** → **`onrender.com`** (free)
   → pick an available name, e.g. **`taxi-empire-usa.onrender.com`**.
2. On the **`taxi-empire-front`** service → **Settings → Custom Domains** →
   attach that domain. Render auto-issues a TLS cert (wait a couple minutes).
3. `https://taxi-empire-usa.onrender.com` should now load the **game** with
   **no interstitial**.

> If the domain name `taxi-empire-usa` is taken, pick any available
> `onrender.com` name — just make it match exactly in Step 4 (`WEBAPP_URL`),
> Step 3 (`CORS_ORIGINS`), and Step 6 (BotFather).

## Step 6 — Point Telegram at the domain
1. **@BotFather** → `/setdomain` → your bot → set it to your custom domain
   (e.g. `taxi-empire-usa.onrender.com`, **no** `https://`).
2. Confirm the bot's `WEBAPP_URL` (Step 4) is exactly
   `https://<your-domain>`.
3. Open your bot in Telegram and press **Open Taxi Empire** — the Mini App
   should launch in the Telegram client.

## Admin panel
Visit **`https://<your-domain>/control/`** — enter the `ADMIN_API_KEY` and a
6-digit TOTP code (from `ADMIN_TOTP_SECRET`) to sign in. It calls the backend's
`/admin/*` endpoints, which are proxied to the backend by the routing rules.

## Verifying
```bash
curl https://taxi-empire-backend.onrender.com/health     # {"status":"ok",...}
curl -I  https://taxi-empire-usa.onrender.com/           # 200, the game (no interstitial)
curl -I  https://taxi-empire-usa.onrender.com/control/   # 200, admin panel
```
Open the bot in Telegram → **Open Taxi Empire** → play a few actions
(buy a car, hire a driver) and confirm balances persist.

## TON payments (optional)
`TON_RECIPIENT_ADDRESS` + `TONAPI_TOKEN` enable the TON side (payment intents,
server-side verification, withdrawals). **Leave both blank** to ship without
TON — the rest of the game is unaffected. The spec requires real confirmation
before crediting, so nothing is faked when these are unset.

## If something doesn't work
- **Backend `{"detail":"Not found"}` on a route** → you're hitting the frontend
  domain; the nginx `location` for that path is missing (check
  `frontend/nginx/default.conf`).
- **`/api` or `/admin` 502 / can't reach upstream** → the `BACKEND_UPSTREAM`
  value wasn't resolved. It's wired via `fromService` to the backend's
  `RENDER_EXTERNAL_HOSTNAME`; if it's empty, set `BACKEND_UPSTREAM` on the
  frontend service to the backend's `onrender.com` subdomain and redeploy.
- **Admin `/admin/*` 403 / auth errors** → wrong `ADMIN_API_KEY`/TOTP, or the
  `/admin/` nginx location isn't matching (re-save the Blueprint / rebuild).
- **Game shows a login/blank instead of the car list** → the backend isn't up or
  `DATABASE_URL` is wrong; check the backend's deploy + health.
- **Interstill appears again** → the custom domain isn't attached to the
  **frontend** service, or its TLS cert hasn't finished (wait, then refresh).
