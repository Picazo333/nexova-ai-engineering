# `website`

El ticket nombra `/uis/website` como el sitio Next.js del puerto 3000. En este fork esa aplicación ya existe: es `uis/portal` (login, registro, restablecimiento y vistas internas). No se duplica el portal.

`npm run dev` en esta carpeta arranca el portal en `0.0.0.0:3000`. El Dockerfile instala las dependencias de esta carpeta y las de `uis/portal` por separado, y las de `uis/backoffice` en otro `npm ci`. `uis/start.sh` lanza este script y el backoffice en el puerto 3001 dentro del mismo contenedor.
# Nexova Website
# Nexova Website — Approved v0 Delivery Visual

This workspace contains the user-approved v0 visual implementation for the 4g-006 delivery.

## Run

From repository root:
- `npm run dev:website`
- `npm run typecheck`
- `npm run build`

Visual authority is governed by `docs/evidence/4g-006/WEBSITE_DELIVERY_VISUAL_LOCK.md`.
Do not redesign or substitute assets after the lock.
