# Actividad 34 — qué hacer en el VPS

Pasos cortos para construir y arrancar el monorepo en tu VPS. No copies claves a ningún archivo del repositorio.

1. En el servidor: instala Docker Engine y Docker Compose v2, si no están.
2. Clona o actualiza el repositorio público y cámbiate a la rama `entrega/34-docker-design-system` (o a `main` cuando hayas hecho el merge).
3. Copia `.env.example` a `.env`, deja el archivo solo en el servidor (`chmod 600 .env`) y corre `python3 scripts/ensure_compose_env.py`.
4. Edita `.env` en el servidor: genera un `JWT_SECRET` nuevo ahí mismo; no lo pegues en el chat ni en el portátil. Deja vacías las claves de correo y de modelos hasta que las tengas.
5. Construye y arranca:
   `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build`
6. Comprueba, en el propio servidor:
   - `wget -q -O - http://127.0.0.1:8000/health`
   - el portal en `http://127.0.0.1:3000/login`
   - el backoffice en `http://127.0.0.1:3001/`
7. Cuando el arranque sea correcto, entrega en el LMS la URL del repositorio (el árbol de esta rama, o de `main` después del merge). La entrega la haces tú.

Si algo falla al construir, el mensaje suele citar el paquete de diseño o el package-lock: esa era la causa anterior; en esta rama ya queda resuelta.
