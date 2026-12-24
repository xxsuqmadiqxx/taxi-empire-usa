#!/usr/bin/env python3
"""
Tunnel manager (PC side) for the TAXI EMPIRE USA free local launch.

Adapted from the `actual-pc` project. What it does:
  1. Runs a Cloudflare quick tunnel (cloudflared) in front of the local
     frontend dev server (default http://localhost:5173). The Vite dev
     server proxies /api and /admin to the backend on :8000, so the whole
     game is reachable through the single tunnel URL.
  2. Writes the live https URL to status.json (for manage.ps1 to read).
  3. Optional bot push: if config.json has `telegram_bot_endpoint` and
     `telegram_bot_secret` set, it pushes the live URL to the bot's update
     endpoint via
     POST /update {secret, url} and re-asserts it periodically so a free-tier
     spin-down can never leave a stale button. Left OFF by default -- the
     local aiogram bot reads WEBAPP_URL from .env.
  4. Self-heal: restarts cloudflared if the process dies.
  5. Keep-alive: rechecks that the tunnel host is reachable each poll.

Config is read from config.json next to this script.
"""
import json
import os
import re
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(BASE, "config.json"), "r", encoding="utf-8") as fh:
    cfg = json.load(fh)

LOCAL_PORT = int(cfg.get("local_port", 5173))
LOCAL_URL = f"http://localhost:{LOCAL_PORT}"
CF_PATH = cfg.get("cloudflared") or ""
TUNNEL_CMD = cfg.get("tunnel_command",
                     ["tunnel", "--no-autoupdate", "--url", LOCAL_URL])
POLL_INTERVAL = int(cfg.get("poll_interval", 10))
REASSERT_INTERVAL = int(cfg.get("reassert_interval", 300))
BOT_URL = (cfg.get("telegram_bot_endpoint") or "").rstrip("/")
BOT_SECRET = cfg.get("telegram_bot_secret", "")
LOG_PATH = os.path.join(BASE, cfg.get("log_file", "manager.log"))
STATUS_PATH = os.path.join(BASE, cfg.get("status_file", "status.json"))
CF_ENV = dict(os.environ)
if cfg.get("proxies"):
    CF_ENV["https_proxy"] = CF_ENV["HTTPS_PROXY"] = cfg["proxies"]

CF_LOG = CF_PATH + ".log"
TUNNEL_URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
_child = None


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def curl(url, method="GET", data=None, timeout=20):
    body = data.encode() if isinstance(data, str) else data
    req = urllib.request.Request(url, data=body, method=method)
    if body:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.read().decode("utf-8", "replace")
    except Exception as e:
        return f"__ERR__ {e}"


def write_status(url, alive):
    try:
        with open(STATUS_PATH, "w", encoding="utf-8") as fh:
            json.dump({"url": url, "alive": bool(alive), "ts": int(time.time())}, fh)
    except OSError:
        pass


def get_tunnel_url():
    """Extract the live quick-tunnel URL from cloudflared's log."""
    for _ in range(30):
        try:
            with open(CF_LOG, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            text = ""
        matches = TUNNEL_URL_RE.findall(text)
        if matches:
            return matches[-1]  # most recent URL in the log
        time.sleep(1)
    return None


def bot_state():
    if not BOT_URL:
        return False, None
    r = curl(BOT_URL + "/")
    if "__ERR__" in r:
        return False, None
    try:
        j = json.loads(r)
    except Exception:
        return False, None
    return bool(j.get("ok")), j.get("url")


def push_url(current):
    """Push the live URL to the bot (optional)."""
    if not (BOT_URL and BOT_SECRET and current):
        log("skip push (no bot url/secret set)")
        return False
    r = curl(BOT_URL + "/update", method="POST",
             data=json.dumps({"secret": BOT_SECRET, "url": current}))
    try:
        j = json.loads(r)
        ok = bool(j.get("ok"))
        log(f"update -> bot url={j.get('url')}  {r[:120]}")
        return ok
    except Exception:
        log(f"update -> bad response: {r[:120]}")
        return False


def reassert(current):
    if not BOT_URL:
        return
    alive, cur = bot_state()
    if alive and cur and cur != current:
        log(f"bot url changed ({cur}); re-asserting {current}")
        push_url(current)


def _spawn():
    out = open(CF_LOG, "a", encoding="utf-8")
    p = subprocess.Popen(
        [CF_PATH] + TUNNEL_CMD,
        stdout=out, stderr=subprocess.STDOUT,
        env=CF_ENV,
        creationflags=0x08000000 | 0x00000008,  # CREATE_NO_WINDOW | DETACHED_PROCESS
    )
    log(f"cloudflared started (pid={p.pid})")
    return p


def _signal(signum, frame):
    log("shutting down")
    try:
        if _child and _child.poll() is None:
            _child.terminate()
    except Exception:
        pass
    os._exit(0)


def main():
    global _child
    signal.signal(signal.SIGTERM, _signal)
    signal.signal(signal.SIGINT, _signal)
    log("=== tunnel manager starting ===")
    log(f"tunnel->{LOCAL_URL} cloudflared={CF_PATH} bot={BOT_URL or '(off)'}")
    if not os.path.exists(CF_PATH):
        log(f"FATAL: cloudflared not found at {CF_PATH}")
        return
    write_status(None, False)

    _child = _spawn()
    current = get_tunnel_url()
    if current:
        log(f"tunnel URL: {current}")
        write_status(current, True)
        push_url(current)
    else:
        log("WARN: no tunnel URL in 30s")
        write_status(None, False)

    last_reassert = time.time()
    while True:
        time.sleep(POLL_INTERVAL)
        if _child is not None and _child.poll() is not None:
            log("cloudflared exited; restarting in 3s")
            time.sleep(3)
            _child = _spawn()
            new = get_tunnel_url()
            if new:
                current = new
                write_status(current, True)
                push_url(current)
            continue
        alive = False
        if current:
            try:
                host = current.split("://", 1)[1].split("/", 1)[0]
                socket.create_connection((host, 443), timeout=8).close()
                alive = True
            except Exception:
                alive = False
        write_status(current, alive)
        now = time.time()
        if now - last_reassert >= REASSERT_INTERVAL:
            reassert(current)
            last_reassert = now


if __name__ == "__main__":
    main()
