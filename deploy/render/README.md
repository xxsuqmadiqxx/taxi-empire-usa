# Deploy TAXI EMPIRE USA to Render (free tier, no interstitial)

This folder holds everything Render needs:

- `render.yaml` — a Blueprint that provisions all four services at once.
- `nginx/` — the Docker image that serves the **built** React SPA and proxies
  `/api`, `/admin`, `/health` to the backend service.
- `../infra/local/nginx.render.conf` — the same routing, kept for reference.

Render's free `*.onrender.com` subdomains show a **warning interstitial** that
breaks the Telegram Mini App, so you **must** serve the frontend on a
**custom `onrender.com` domain** with a valid TLS cert. That is the only way to
get a clean, interstitial-free HTTPS URL on the free tier.

> Cost note: the free plan gives you **1 free web service**, **1 free worker**,
> and **1 free 250 MB Postgres** per team. The **backend** and the **frontend
> nginx host** are *both* web services, so on a fresh free account one of them
> may move to "free spin-down" (sleeps after ~15 min idle) — fine for a test
> launch, not for heavy 24/7 traffic. Redis isn't on the free list, so rate
| limiting degrades gracefully (the backend already handles a missing Redis for
> the SQLite path). For a real launch use the VPS + Docker Compose path in the
> repo root `INSTALL.md`.

---

## 1. Push the code to GitHub

```powershell
cd C:\bob\projects\TAXI_EMPIRE_USA_source_v1.3\taxi-empire-usa

# (one-time) create an empty repo named "taxi-empire-usa" on GitHub first, then:
git remote add origin https://github.com/<YOUR_GITHUB_USER>/taxi-empire-usa.git
git add .
git commit -m "feat: Render deployment (backend, bot, nginx frontend, render.yaml)"
git branch -M main
git push -u origin main
```

If you don't have the `gh` CLI, create the empty repo on
<https://github.com/new> (name it `taxi-empire-usa`, **no** README) before
`git push`. The `.gitignore` already excludes `.env`, secrets, DB files,
`node_modules`, `dist`, and the local tunnel-manager artifacts.

---

## 2. Deploy the Blueprint

1. Go to <https://dashboard.render.com>.
2. **New → Blueprint**. Pick your GitHub repo.
3. Render shows the four services from `render.yaml`
   (`taxi-empire-db`, `taxi-empire-backend`, `taxi-empire-bot`,
   `taxi-empire-front`). Click **Create**.
4. When prompted for the **Postgres** name, accept the default. Render prints
   the **connection string**
   (e.g. `postgresql://taxi:***@host.render.com:5432/taxi_empire?sslmode=require`).

> Prefer manual control? Skip the Blueprint and create each service one by one
> (New → Web Service / Worker / Postgres). The Blueprint just saves clicks.

---

## 3. Configure the Backend service

Open **taxi-empire-backend → Environment** and set:

| Key | Value |
|---|---|
| `DATABASE_URL` | `postgresql+psycopg://taxi:RENDER_PW@host/DBNAME?sslmode=require` (note **`+psycopg`**, not plain `postgresql`) |
| `REDIS_URL` | leave blank (rate limiting auto-degrades) or set a free Redis |
| `TELEGRAM_BOT_TOKEN` | your real bot token |
| `TELEGRAM_BOT_USERNAME` | `TaxiEmpireBot` |
| `ADMIN_API_KEY` | a 32+ char secret (from your `.env`) |
| `ADMIN_TOTP_SECRET` | your Base32 TOTP secret (from your `.env`) |
| `APP_SECRET` | a 64-char secret |
| `TON_NETWORK` | `mainnet` |
| `CORS_ORIGINS` | `https://<your-domain>` (the custom domain from step 6) |

**Deploy** the backend and confirm `https://<backend>.onrender.com/health`
returns `{"status":"ok","service":"taxi-empire-api"}`.

> The backend runs `Base.metadata.create_all` + `seed()` on boot, so the
> Postgres schema and seed data are created automatically — no manual steps.

---

## 4. Configure the Bot service

Open **taxi-empire-bot → Environment** and set:

| Key | Value |
|---|---|
| `TELEGRAM_BOT_TOKEN` | your real bot token |
| `WEBAPP_URL` | `https://<your-domain>` (the **custom domain**, not a subdomain) |

Deploy / start the worker. The logs should show the menu button being set.

---

## 5. Build & upload the frontend assets

The nginx image does **not** build React; it serves a pre-built `dist`.

### Option A (recommended, no Docker) — a Render Static Site
1. **New → Static Site** named `taxi-empire-front-static`.
   - Root Directory: `frontend`
   - Build Command: `npm install && npm run build`
   - Publish Directory: `dist`
   - **Environment:** `VITE_API_URL` = *(empty)* → the app calls **relative**
     `/api/*` paths (same-origin / interstitial-free).
2. Attach your custom `onrender.com` domain (step 6) to this static site.
3. Add **Routing rules** on the static site that forward `/api/*` and
   `/admin/*` to the backend, so the API stays same-origin behind the
   frontend domain. With this option you can **drop the nginx web service**.

### Option B — upload a built `dist` to the nginx Docker service
If you keep `taxi-empire-front` instead:
```powershell
cd C:\bob\projects\TAXI_EMPIRE_USA_source_v1.3\taxi-empire-usa\frontend
npm install
$env:VITE_API_URL=""; npm run build     # relative /api, no interstitial
# frontend/dist now has index.html + assets/
```
Upload the `dist` folder (or a zip) to the `taxi-empire-front` service as a
release asset. `deploy/render/nginx/start.sh` copies `/app/dist` into the nginx
root at boot and proxies the API to `BACKEND_URL`. Set
**taxi-empire-front → Environment → `BACKEND_URL`** to
`http://<backend-subdomain>.onrender.com` (no trailing slash).

> Either option works for a test launch. Option A (pure static site) has the
> fewest moving parts and is what most Render Telegram mini apps use.

---

## 6. Claim the custom domain (removes the interstitial)

1. Render → **Regions → Domains** → **New Domain** → `onrender.com` (free) →
   pick an available name, e.g. `taxi-empire-usa.onrender.com`.
2. Attach that domain to the **frontend** (static site or nginx service) under
   **Settings → Custom Domains**. Render auto-issues and renews a TLS cert.
3. Wait a couple of minutes for the cert, then
   `https://taxi-empire-usa.onrender.com` should load the game with
   **no interstitial**.

---

## 7. Point Telegram at the domain

1. In **@BotFather** → `/setdomain` → your bot → set it to
   `taxi-empire-usa.onrender.com` (no `https://`).
2. Make sure the bot's `WEBAPP_URL` (step 4) is exactly
   `https://taxi-empire-usa.onrender.com`.
3. Open your bot in Telegram and press **Open Taxi Empire**.

---

## Verifying

```powershell
curl https://<backend>.onrender.com/health          # {"status":"ok",...}
curl -I https://taxi-empire-usa.onrender.com/       # SPA, no interstitial
# open in Telegram and confirm the menu button works
```

## Free-tier limitations

- **Free web services sleep** after ~15 min without traffic; a request wakes
  them in a few seconds. Fine for testing, not for a live audience.
- **Free Postgres is 250 MB** with a 7-day backup window (use `BACKUP.md`).
- **Redis** isn't free here; the backend handles its absence, so per-IP rate
  limiting is off in this deployment (auth is still enforced).
- The **admin panel** (`admin/` SPA) should be served at `/control/` on the
  same domain; backend `/admin/*` is already proxied. It needs the same
  "upload dist" treatment and uses `X-Admin-Key` + `X-Admin-TOTP` headers.

## If you'd rather not use Render

The repo root `INSTALL.md` documents the production path (VPS + Docker
Compose + Caddy + your own domain): no interstitial and no free-tier sleep.
Render here is purely to get a **quick, interstitial-free public URL for the
Telegram Mini App** during pre-launch.
