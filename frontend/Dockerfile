FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
ARG VITE_API_URL=
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build
FROM nginx:1.27-alpine

# BACKEND_UPSTREAM is the backend's onrender.com subdomain. The Blueprint
# (deploy/render/render.yaml) wires it with a fromService reference to the
# backend's RENDER_EXTERNAL_HOSTNAME, and Render passes it into this build as
# an ARG. We substitute it into the nginx config here so the /api, /admin and
# /health proxy rules point at the live backend with no manual edits.
ARG BACKEND_UPSTREAM
ENV BACKEND_UPSTREAM=${BACKEND_UPSTREAM}

# nginx config, with the backend upstream substituted in.
COPY nginx/default.conf /etc/nginx/conf.d/default.conf
RUN sed -i "s#BACKEND_UPSTREAM#${BACKEND_UPSTREAM}#g" /etc/nginx/conf.d/default.conf

# dist/ ships the committed admin panel (control/) and 404.html; the build
# above only overwrites the game's own files, so the admin panel survives.
COPY --from=build /app/dist /usr/share/nginx/html

