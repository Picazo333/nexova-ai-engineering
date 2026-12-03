# Rúbrica — 028 informe técnico de telemetría

Required = sí cuenta para el cierre. HITL no resta. Un mock no es PASS. Postgres local no es PASS de un criterio que nombra Supabase.

El texto oficial está en `source/OFFICIAL_README.md`. El dashboard y la métrica de autenticación son actividades adicionales. Esta ejecución no los hace.

| ID | Required | Criterio |
| --- | --- | --- |
| R01 | sí | `services/telemetry/analysis.py` existe y tiene al menos tres funciones de métrica independientes. |
| R02 | sí | Cada función sigue cargar (SQL) → refinar (Pandas) → convertir tipos → agrupar → agregar. |
| R03 | sí | `timestamp` pasa a `datetime` con `utc=True` antes de cualquier `groupby` temporal. |
| R04 | sí | No hay bucles para calcular métricas. Solo operaciones de Pandas. |
| R05 | sí | Cada función devuelve una lista de dicts serializable a JSON. |
| R06 | sí | `GET /telemetry/report` acepta `start_date` y `end_date` opcionales. Si faltan, el periodo es los últimos 7 días. La ventana la resuelve el endpoint. |
| R07 | sí | La respuesta es `{ "period": {...}, "metrics": {...} }`. |
| R08 | sí | Hay caché en memoria con TTL de 60 segundos. La misma ventana no recalcula dentro del TTL. |
| R09 | sí | Las métricas responden preguntas técnicas u operacionales, no de negocio. |
| R10 | sí | Cada métrica tiene dimensión de agrupación. No es un número global. |
| R11 | sí | El rango de `timestamp` (inicio inclusivo, fin exclusivo) y `event_type` se filtran en SQL. La dimensión de `tags` se extrae en Pandas. |
| R12 | sí | Las funciones son independientes y no escriben ni cachean. |
| R13 | sí | En Postgres local hay al menos 20 filas variadas, con evento técnico, insertadas por `POST /telemetry/events`. |
| R14 | sí | No se reescribe la captura ni el almacenamiento. El catálogo sigue en 1.1.0. |
| R15 | sí | Pytest de `services/api` y el validador de esquemas pasan. |
| R16 | sí | No hay secretos ni autoría inventada. Se conservan licencias y procedencia. No se toca `.github/workflows`. |
| R17 | sí | No hay merge a `main`, ni force-push, ni envío al LMS, ni deploy, ni push al repo público. |
| H01 | HITL | El informe lee `telemetry_events` en Supabase. |
| H02 | HITL | Supabase tiene al menos 20 filas generadas desde el backoffice desplegado, una técnica y variedad de `event_type`. |
| H03 | HITL | Entrega al instructor o al LMS. |
| H04 | HITL | Merge a `main`. Este encargo lo prohíbe. |
| H05 | HITL | Push de `feature/telemetry-report` y PR contra `feature/telemetry-storage` en el repo privado que indique Miguel. |
| N01 | no | Dashboard en `uis/backoffice`. Actividad adicional. Fuera de este alcance. |
| N02 | no | Lockup, capturas 390/768/1280, vídeo, axe y reduced-motion. No hay UI. |
| N03 | no | `auth_failure_rate`. Actividad adicional. Fuera de este alcance. |
