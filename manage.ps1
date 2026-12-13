# ============================================================================
#  manage.ps1 -- one-file control for the TAXI EMPIRE USA free local stack.
#
#  Usage:
#      manage.ps1 start     # Docker stack + cloudflared quick tunnel
#      manage.ps1 status    # show state of every component
#      manage.ps1 stop      # stop tunnel manager + cloudflared + Docker
#
#  Or via the thin launcher (double-click / cmd):  manage.bat <start|status|stop>
#
#  Architecture (free tier, mirrors the actual-pc pattern, no COI needed):
#      backend   FastAPI :8000      (SQLite for local; Postgres/Redis on the VPS)
#      bot       aiogram Telegram bot (long-polls; sets the mini-app button)
#      frontend  built SPA (serves the compiled game on :80)
#      nginx     reverse proxy :5007  ->  / : 80 (built frontend), /api & /admin & /health : 8000
#      tunnel    cloudflared quick tunnel -> :5007  =>  https://xxx.trycloudflare.com
#
#  One cloudflared quick tunnel fronts the nginx host, so the public URL serves
#  BOTH the frontend and the same-origin API. No COI/nginx-Sidecar is needed
#  (that was only for Actual Budget's SharedArrayBuffer).
#
#  The tunnel subdomain is RANDOM, so `start` rebuilds the bot with the current
#  WEBAPP_URL each run and prints the live link. Open the bot in Telegram and
#  press the button, or open the printed URL in a browser (demo login).
# ============================================================================
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$cfg  = (Get-Content (Join-Path $root 'config.json') -Raw | ConvertFrom-Json)

$py          = if ($cfg.python) { $cfg.python } else { 'python' }
$cloudflaredRaw = $cfg.cloudflared
$cloudflaredPath = if ([System.IO.Path]::IsPathRooted($cloudflaredRaw)) { $cloudflaredRaw } else { Join-Path $root $cloudflaredRaw }
$cloudflared = if ($cloudflaredRaw) { (Resolve-Path $cloudflaredPath).Path } else { '' }
$localPort   = [int]$cfg.local_port   # nginx reverse proxy (5007)
$pidFile     = Join-Path $root 'manager.pid'
$logFile     = Join-Path $root $cfg.log_file
$statusFile  = Join-Path $root $cfg.status_file
$script      = Join-Path $root 'tunnel_manager.py'
$action      = if ($args.Count -gt 0) { $args[0].ToString().ToLower() } else { 'status' }

function Get-Cloudflared { Get-Process -Name 'cloudflared' -ErrorAction SilentlyContinue }
function Get-ManagerProc {
    if (-not (Test-Path $pidFile)) { return $null }
    $mpid = (Get-Content $pidFile -ErrorAction SilentlyContinue | Select-Object -First 1).Trim()
    if (-not $mpid) { return $null }
    return (Get-Process -Id $mpid -ErrorAction SilentlyContinue)
}
function Read-Status {
    if (Test-Path $statusFile) {
        try { return (Get-Content $statusFile -Raw | ConvertFrom-Json) } catch { return $null }
    }
    return $null
}

# --- Docker: local free-tier stack (docker-compose.local.yml) -------------
function Docker-LocalUp {
    Push-Location $root
    try {
        docker compose -f docker-compose.local.yml --env-file .env up -d --build 2>&1
    } finally { Pop-Location }
}
function Docker-LocalDown {
    Push-Location $root
    try { docker compose -f docker-compose.local.yml down 2>&1 | Out-Null } finally { Pop-Location }
}
function Docker-LocalPs {
    Push-Location $root
    $out = docker compose -f docker-compose.local.yml ps --format '{{.Name}}  {{.State}}  {{.Status}}' 2>&1
    Pop-Location
    return $out
}

function Wait-Health {
    param([string]$url, [int]$tries = 25)
    for ($i = 0; $i -lt $tries; $i++) {
        try {
            $r = (Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop)
            if ($r.StatusCode -eq 200) { return $true }
        } catch { }
        Start-Sleep -Seconds 2
    }
    return $false
}

switch ($action) {
    'start' {
        Write-Host "`n=== START: TAXI EMPIRE free local stack ==="
        Write-Host "[1/4] Docker: backend + bot + frontend + nginx  (building images)"
        Docker-LocalUp
        # Recreate nginx if it's already running so a changed nginx.conf is picked
        # up (up -d does not re-copy a changed read-only bind mount into a live
        # container).
        if (docker ps --filter "name=taxi-empire-usa-nginx-1" --format "{{.Names}}" | Select-String 'nginx-1') {
            Push-Location $root
            try { docker compose -f docker-compose.local.yml --env-file .env up -d --force-recreate --no-deps nginx 2>&1 | Out-Null } finally { Pop-Location }
        }
        $backendUp = Wait-Health "http://localhost:8000/health" 20
        $nginxUp   = Wait-Health "http://localhost:$localPort/health" 25
        if ($backendUp) { Write-Host "   backend up on localhost:8000" } else { Write-Warning "   backend not responding yet (docker compose -f docker-compose.local.yml logs backend)" }
        if ($nginxUp)   { Write-Host "   nginx reverse proxy up on localhost:$localPort (frontend+API)" } else { Write-Warning "   nginx not responding yet (docker compose -f docker-compose.local.yml logs nginx)" }

        Write-Host "[2/4] Tunnel manager (cloudflared quick tunnel -> :$localPort)"
        $mp = Get-ManagerProc
        if ($mp) {
            Write-Host "   already running (pid $(Get-Content $pidFile))"
        } else {
            $cf = Get-Cloudflared
            if ($cf) { $cf | Stop-Process -Force -ErrorAction SilentlyContinue }
            if (Test-Path $pidFile) { Remove-Item $pidFile }
            Remove-Item (Join-Path $root $cfg.log_file) -ErrorAction SilentlyContinue
            Start-Sleep -Seconds 1
            $proc = Start-Process -FilePath $py -ArgumentList "`"$script`"" -WorkingDirectory $root `
                -WindowStyle Hidden -RedirectStandardOutput $logFile `
                -RedirectStandardError (Join-Path $root 'manager.err.log') -PassThru
            Set-Content -Path $pidFile -Value $proc.Id
            Write-Host "   started (pid $($proc.Id))"
        }
        $st = $null; $deadline = (Get-Date).AddSeconds(60)
        while ((Get-Date) -lt $deadline) { $st = Read-Status; if ($st -and $st.alive -and $st.url) { break }; Start-Sleep -Seconds 3 }
        $tunnelUrl = $st.url

        Write-Host "[3/4] Telegram bot (rebuild with the current tunnel URL)"
        if ($tunnelUrl) {
            # Keep .env consistent (WEBAPP_URL is informational; BOT_PUBLIC_URL
            # in .env is overridden by the process env var below).
            $envFile = Join-Path $root '.env'
            (Get-Content $envFile) | ForEach-Object {
                if ($_ -match '^WEBAPP_URL=')    { "WEBAPP_URL=$tunnelUrl" }
                elseif ($_ -match '^BOT_PUBLIC_URL=') { "BOT_PUBLIC_URL=$tunnelUrl" }
                else { $_ }
            } | Set-Content $envFile
            Push-Location $root
            try {
                # compose --env-file does NOT export vars into the substitution
                # scope, so pass the dynamic tunnel URL as a process env var.
                $env:BOT_PUBLIC_URL = $tunnelUrl
                Write-Host "   BOT_PUBLIC_URL=$tunnelUrl"
                docker compose -f docker-compose.local.yml --env-file $envFile up -d --force-recreate --no-deps bot 2>&1
                $env:BOT_PUBLIC_URL = $null
            } finally { Pop-Location }
            Write-Host "   bot rebuilt -> the Telegram menu button + /start now point at the live tunnel."
        } else {
            Write-Warning "   no tunnel URL yet; the bot button may be stale until the tunnel is up."
        }

        Write-Host "[4/4] Public URL"
        if ($st -and $st.url) {
            Write-Host "`nPublic URL : $($st.url)"
            Write-Host "Test       : open your bot in Telegram, send /start, press the button."
            Write-Host "           (Or open the URL above in a browser -- it uses a demo login outside Telegram.)"
        } else {
            Write-Warning "`nTunnel URL not ready yet. Check $logFile, then run: manage.ps1 status"
        }
    }
    'status' {
        Write-Host "`n=== STATUS: TAXI EMPIRE free local stack ==="
        $ps = Docker-LocalPs
        if ($ps) { Write-Host $ps } else { Write-Host "[Docker ] no containers" }
        try {
            $lr = (Invoke-WebRequest -Uri "http://localhost:8000/health" -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop).StatusCode
            Write-Host "[API    ] localhost:8000/health -> HTTP $lr"
        } catch { Write-Host "[API    ] localhost:8000/health -> DOWN" }
        try {
            $fr = (Invoke-WebRequest -Uri "http://localhost:$localPort/" -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop).StatusCode
            Write-Host "[Frontend] via nginx localhost:$localPort/ -> HTTP $fr"
        } catch { Write-Host "[Frontend] via nginx localhost:$localPort/ -> DOWN" }
        try {
            $nr = (Invoke-WebRequest -Uri "http://localhost:$localPort/health" -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop).StatusCode
            $np = (Invoke-WebRequest -Uri "http://localhost:$localPort/" -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop).StatusCode
            Write-Host "[Nginx  ] localhost:$localPort (reverse proxy) -> /health HTTP $nr | / HTTP $np"
        } catch { Write-Host "[Nginx  ] localhost:$localPort -> DOWN" }
        $mp = Get-ManagerProc
        if ($mp) { Write-Host "[Manager] RUNNING (pid $(Get-Content $pidFile))" } else { Write-Host "[Manager] STOPPED" }
        $cf = Get-Cloudflared
        if ($cf) { Write-Host "[Tunnel ] cloudflared running (pid $($cf.Id -join ','))" } else { Write-Host "[Tunnel ] cloudflared NOT running" }
        $st = Read-Status
        if ($st) { Write-Host "[Public ] $($st.url)  (alive=$($st.alive))" } else { Write-Host "[Public ] (no status.json)" }
    }
    'stop' {
        Write-Host "`n=== STOP: TAXI EMPIRE free local stack ==="
        $mp = Get-ManagerProc
        if ($mp) { Stop-Process -Id $mp.Id -Force -ErrorAction SilentlyContinue; Write-Host "[Manager] stopped (pid $($mp.Id))" } else { Write-Host "[Manager] not running" }
        $cf = Get-Cloudflared
        if ($cf) { $cf | Stop-Process -Force -ErrorAction SilentlyContinue; Write-Host "[Tunnel ] cloudflared stopped" } else { Write-Host "[Tunnel ] cloudflared not running" }
        if (Test-Path $pidFile) { Remove-Item $pidFile }
        Docker-LocalDown
        Write-Host "[Docker ] local stack stopped"
        Write-Host "`nAll local components stopped."
    }
    default {
        Write-Host "Usage: manage.ps1 <start|status|stop>"
        Write-Host "  start  - build + start Docker stack, then the cloudflared tunnel; rebuild the bot"
        Write-Host "  status - show state of every component"
        Write-Host "  stop   - stop tunnel manager + cloudflared + Docker"
    }
}
