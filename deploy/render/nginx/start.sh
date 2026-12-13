#!/bin/sh
set -e

# Point the nginx proxy at the Render backend service. The Render env var
# BACKEND_URL should be set to http://<backend-service>.onrender.com
# (without trailing slash). It is injected into the nginx config as the
# $BACKEND_URL variable via the render-nginx.conf proxy_pass directive.
export BACKEND_URL="${BACKEND_URL:-http://localhost:8000}"

# Copy the built frontend (uploaded as /app/dist) into the nginx root.
# If dist is absent the server still starts and serves the nginx default
# page, which helps debugging a missing upload.
if [ -d /app/dist ]; then
    cp -a /app/dist/. /usr/share/nginx/html/
else
    echo "WARNING: /app/dist not found - frontend build assets were not uploaded."
fi

# Run nginx in the foreground (Render expects the start command to stay up).
exec nginx -g 'daemon off;'
