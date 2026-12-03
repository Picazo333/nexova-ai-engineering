# syntax=docker/dockerfile:1
# Build context: repository root (see docker-compose.yml).
# @nexova/design-system is a local package (packages/design-system). The website
# and backoffice lockfiles pin it as file:../../packages/design-system. Stages
# reconstruct that layout and install with --install-links so the package is
# copied into node_modules (a symlink would break in later stages).

FROM node:22-alpine AS website-deps
WORKDIR /repo
COPY packages/design-system packages/design-system
COPY uis/website/package.json uis/website/package-lock.json uis/website/
WORKDIR /repo/uis/website
RUN npm ci --install-links

FROM node:22-alpine AS portal-deps
WORKDIR /src
COPY uis/portal/package.json uis/portal/package-lock.json ./
RUN npm ci

FROM node:22-alpine AS backoffice-deps
WORKDIR /repo
COPY packages/design-system packages/design-system
COPY uis/backoffice/package.json uis/backoffice/package-lock.json uis/backoffice/
WORKDIR /repo/uis/backoffice
RUN npm ci --install-links \
    && node -e "const fs=require('fs'); const n=fs.statSync('node_modules/typescript/lib/typescript.js').size; if(n<8000000){console.error('typescript.js truncated', n); process.exit(1)}"

FROM node:22-alpine AS dev
RUN apk add --no-cache wget
WORKDIR /app
COPY uis/website /app/website
COPY uis/portal /app/portal
COPY uis/backoffice /app/backoffice
COPY --from=website-deps /repo/uis/website/node_modules /opt/modules/website
COPY --from=portal-deps /src/node_modules /opt/modules/portal
COPY --from=backoffice-deps /repo/uis/backoffice/node_modules /opt/modules/backoffice
COPY --from=website-deps /repo/uis/website/node_modules /app/website/node_modules
COPY --from=portal-deps /src/node_modules /app/portal/node_modules
COPY --from=backoffice-deps /repo/uis/backoffice/node_modules /app/backoffice/node_modules
COPY uis/start.sh uis/start-prod.sh /app/
RUN chmod 755 /app/start.sh /app/start-prod.sh \
    && chown -R node:node /app /opt/modules
USER node
EXPOSE 3000 3001
CMD ["sh", "/app/start.sh"]

FROM dev AS prod
USER root
RUN cd /app/portal && npm run build \
    && cd /app/backoffice && npm run build \
    && chown -R node:node /app
USER node
CMD ["sh", "/app/start-prod.sh"]
