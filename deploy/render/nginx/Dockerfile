# TAXI EMPIRE USA - Render nginx frontend host.
#
# Serves the pre-built React SPA (uploaded into /app/dist as a release asset)
# and reverse-proxies /api, /admin and /health to the Render backend service.
# Build this with the Render Docker Web Service (no Docker Build args needed).
FROM nginx:1.27-alpine

# nginx config that routes static files and proxies the API to $BACKEND_URL.
COPY nginx/render-nginx.conf /etc/nginx/conf.d/default.conf

# Runtime bootstrap: point $BACKEND_URL at the backend subdomain (from the
# Render BACKEND_URL env var), copy the built frontend into the nginx root,
# then exec nginx in the foreground (required by Render's start command).
COPY start.sh /start.sh
RUN chmod +x /start.sh

EXPOSE 80

CMD ["/start.sh"]
