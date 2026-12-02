# Auditoría final — 015 ai-eng-company-monorepo-container

Estado: **PENDIENTE_REVISION_ORQUESTADOR**. No es READY_TO_SUBMIT. No hubo merge.

PR: https://github.com/Picazo333/nexova-ai-engineering/pull/22 contra `feature/user-authentication-restore`.

## Resultado

30/30 criterios que cuentan: PASS.

| ID | Estado | Evidencia |
| --- | --- | --- |
| V01 | PASS | 1 correo real, Resend HTTP 200, id `01a1d1be-6006-77ab-ad3c-26f86f632b58`, 2026-11-12 15:51 CST. `evidence/resend-live/send-result.json`. |

No cuentan y quedan pendientes:

| ID | Estado | Qué falta |
| --- | --- | --- |
| P01 | BLOCKED_HITL | Contenedores en marcha en el VPS. No hay SSH ni autorización. |
| D02 | BLOCKED_HITL | Evidencia de ese VPS (SSH o URL). No se inventa la URL. |
| D03 | HITL_ENVIO_MIGUEL | Compartir el PR con el tech lead o el instructor. |
| D04 | HITL_MIGUEL | Merge a `main` cuando el PR esté aprobado. |
| H01 | HITL_MIGUEL | Confirmar el acceso SSH y autorizar el despliegue. |
| U09 | NO_APLICA | SEO de landing pública. El panel es interno. |
| D01 | HITL_ENVIO_MIGUEL | Entrega al instructor o al LMS. |
| D02 | HITL_MIGUEL | Merge a `main` cuando el PR esté aprobado. |
| H01 | HITL_MIGUEL | Crear la cuenta del proveedor y definir `RESEND_API_KEY` (o `SENDGRID_API_KEY` si se cambia el transporte). |
| U09 | NO_APLICA | SEO de landing pública. El portal es interno. |

Extras X01 y X02: PASS. Están en `quality/EXCELLENCE_REVIEW.md`.

## Checklist de Miguel

1. Revisar el PR contra `feature/user-authentication-restore`. No hay merge automático.
2. Si el VPS debe demostrarse: seguir `docs/container/RUNBOOK.md` en el servidor, con un `.env` que no sale del servidor. Hasta entonces P01 y D02 siguen BLOCKED_HITL.
3. Entregar al instructor o al LMS, si toca. D03.
4. Merge a `main` solo después de aprobar. D04.
1. Revisar el PR contra `feature/langgraph-external-tools`. No merge automático.
2. V01 está en PASS: 1 correo real, Resend HTTP 200, id `01a1d1be-6006-77ab-ad3c-26f86f632b58`, 2026-11-12 15:51 CST. Evidencia: `evidence/resend-live/send-result.json`. La clave no está en el repositorio.
3. Entregar al instructor o al LMS, si toca. D01.
4. Merge a `main` solo después de aprobar. D02.

## Qué se volvió a ejecutar

- `services/api`: `uv run pytest` → 157 passed. La línea de partida era 156. La prueba nueva es `tests/test_health.py`.
- La misma suite dentro del contenedor `services` → 157 passed en 7,03 s.
- Raíz: `uv run python -m pytest tests packages/incident_analysis/tests` → 64 passed, 1 skipped. El skip ya existía (generación en vivo). Las 7 nuevas son el contrato de Compose.
- Portal: `tsc --noEmit`, Jest 20 passed, Playwright 14 passed.
- `docker compose up -d --wait` con los tres servicios. UI y API `healthy`. `wget http://services:8000/health` desde el contenedor de interfaces respondió `{"status":"ok"}`.
- Recarga en caliente de la UI y de la API sin reconstruir.
- Capturas y axe contra el `next start` de producción del panel.
- Lighthouse 6 corridas. `configSettings` comprobado.

## Límites

- No se abrió SSH. No hay URL de producción.
- El `.env` local se generó en la máquina y no se versiona. El secreto no está en el informe.
- En esta VM el reenvío entre contenedores no pasaba por las reglas legacy de iptables. Se dejó `net.bridge.bridge-nf-call-iptables=0` en el host de la verificación. Un Docker de escritorio con un solo backend de iptables no necesita ese ajuste. No forma parte del repositorio.
- El primer `typescript.js` del backoffice dentro de la imagen salió truncado. El Dockerfile ahora corta el build si el fichero pesa menos de 8 MB, y `start.sh` copia los módulos de la imagen cuando el montaje está corto.
- Se envió 1 correo real el 2026-11-12 15:51 CST (Resend HTTP 200, id `01a1d1be-6006-77ab-ad3c-26f86f632b58`). Evidencia: `evidence/resend-live/send-result.json`. La clave no está en el repositorio.
- El mock escribe el enlace en `PASSWORD_RESET_CAPTURE_FILE` solo si esa variable está puesta y el transporte es `mock`. Las pruebas del portal la usan en `/tmp`. No es un buzón.
- Con Resend de verdad, el tiempo de respuesta puede diferir entre un correo que existe y uno que no, porque la llamada solo se hace si hay cuenta activa. El cuerpo HTTP no cambia. Queda anotado en la revisión de excelencia.
- El JWT de sesión no se anula al cambiar la contraseña. Los enlaces de restablecimiento sí.

## Reparaciones de esta pasada

1. Dos enlaces pedidos en el mismo segundo salían iguales. Se añadió `jti`.
2. La captura de la carga cumplía la ruta dos veces y Playwright abortaba. La espera termina cuando el `fulfill` acaba.
3. El vídeo pedía ffmpeg de Playwright. Se instaló y la toma quedó en 5,52 s.
4. La captura del enlace caducado repetía el título en el párrafo. El párrafo usa la frase de la API.
