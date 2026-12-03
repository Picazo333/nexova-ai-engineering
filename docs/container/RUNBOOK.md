# Runbook — producción en el VPS

Este documento no inventa una URL pública. Los comandos de abajo se ejecutan, en este orden, en el VPS de Miguel. No se pega ningún secreto en el repositorio: el `.env` de producción se crea en el VPS y se queda allí.

El 3 dic 2026 se corrigió la resolución de `@nexova/design-system` dentro de la imagen (el paquete local no aparecía en los package-lock ni en el contexto de Docker). Hay que usar la rama de esa corrección, o `main` después de que Miguel haga el merge.

## 1. Requisitos en el servidor

- Docker Engine y Docker Compose v2 (`docker compose version`).
- Un usuario con permiso para usar el socket de Docker.
- El checkout de este repositorio en la rama que se vaya a desplegar.
- Puertos libres en el host: 3000 (portal), 3001 (backoffice) y 8000 (API). 6333 lo usa Qdrant.

## 2. Código

```bash
cd /ruta/al/repo/nexova-ai-engineering
git fetch origin
git checkout entrega/34-docker-design-system
git pull origin entrega/34-docker-design-system
```

Después del merge, sustituye la rama por `main`.

## 3. Variables

```bash
cp .env.example .env
chmod 600 .env
python3 scripts/ensure_compose_env.py
```

Abre `.env` en el servidor y sustituye:

- `JWT_SECRET` por un valor nuevo, de al menos 16 caracteres, generado en el servidor (`python3 -c "import secrets; print(secrets.token_urlsafe(32))"`). No lo copies al portátil ni al chat.
- `PUBLIC_APP_URL` por el origen con el que las personas abren el portal. Si todavía no hay un nombre de dominio, usa el origen del host publicado, no `http://services:8000`.
- `NEXT_PUBLIC_PORTAL_URL` y `NEXT_PUBLIC_API_ORIGIN` con esos mismos orígenes de navegador.
- Deja `API_INTERNAL_URL=http://services:8000` y `QDRANT_URL=http://qdrant:6333`. Esos nombres solo resuelven dentro de la red `monorepo-dev`.
- `RESEND_API_KEY` y `SENDGRID_API_KEY` vacías hasta que exista una cuenta del proveedor. Un mock no cuenta como envío real.
- `EMBEDDING_*` y `GENERATION_*` vacías hasta tener los modelos. No inventes una clave.

## 4. Arranque

El override de producción quita el reload de Uvicorn, construye el target `prod` de la UI (sin montar el código fuente de `uis/`) y reinicia los contenedores si el proceso muere.

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
docker compose ps
```

Comprobaciones en el propio servidor, no desde un nombre público:

```bash
wget -q -O - http://127.0.0.1:8000/health
wget -q -O /dev/null http://127.0.0.1:3000/login && echo portal
wget -q -O /dev/null http://127.0.0.1:3001/ && echo backoffice
docker compose exec uis wget -q -O - http://services:8000/health
```

La última línea tiene que responder `{"status":"ok"}`. Si el host de esa URL es `localhost`, el despliegue no vale.

## 5. Qué no hacer

- No commitear `.env`.
- No publicar una URL de producción en el README hasta que el servidor responda de verdad y Miguel confirme el nombre.
- No abrir el puerto 6333 a internet. Qdrant se queda en la red Docker. Si el firewall del VPS publica 6333, ciérralo.
- `docker-compose.prod.yml` quita los puertos de Qdrant (`ports: !reset []`, Compose v2.24 o posterior). En local, `docker-compose.yml` los publica solo en `127.0.0.1`. Compruébalo antes de desplegar: `docker compose -f docker-compose.yml -f docker-compose.prod.yml config --format json` no debe listar `ports` en `qdrant`, y `python3 scripts/check_qdrant_ports.py` debe terminar en 0.
- No usar `EMAIL_TRANSPORT=mock` como prueba de entrega del correo.

## 6. Parada

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml down
```

El volumen `qdrant_storage` se conserva. `down -v` lo borra.
