FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
ARG VITE_API_URL=
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build
FROM nginx:1.27-alpine

# The /api, /admin and /health proxies in this config target the backend
# container directly (backend:8000) over the Docker Compose network, so there
# is no external upstream and no build-time substitution needed. This makes the
# image portable to any Compose/Cloudflare deployment.
COPY nginx/default.conf /etc/nginx/conf.d/default.conf

# dist/ ships the committed admin panel (control/) and 404.html; the build
# above only overwrites the game's own files, so the admin panel survives.
COPY --from=build /app/dist /usr/share/nginx/html

