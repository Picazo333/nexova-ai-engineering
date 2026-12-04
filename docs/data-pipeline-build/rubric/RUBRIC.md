# Rúbrica — 030 pipeline de desempeño

Required = sí cuenta para el cierre. HITL y BLOCKED_HITL no restan. Un mock no es PASS. Postgres local no es PASS de un criterio que exige el proyecto Supabase.

El texto oficial está en `source/OFFICIAL_README.md`. La tabla y los KPI son los de `data/pipelines/PIPELINE_DESIGN.md` (actividad 029), tomados del BRIEFING de Nexova: `reporting.weekly_office_program_performance`.

| ID | Required | Criterio |
| --- | --- | --- |
| R01 | sí | `data/pipelines/pipeline.py` existe y define al menos un flow con tres o más tasks. |
| R02 | sí | Extracción, transformación y carga son tasks independientes, con entradas y salidas explícitas. |
| R03 | sí | Hay un paso opcional, no crítico, invocado con `return_state=True`. Si falla, el flow extract → transform → load sigue. |
| R04 | sí | Cada task que toca la base tiene `retries` mayor que cero y `retry_delay_seconds`. Un comentario justifica el número. |
| R05 | sí | Una task de transformación tiene `cache_key_fn` y `cache_expiration`. Un comentario dice qué forma la clave y cuánto vale (una hora). |
| R06 | sí | La carga es idempotente. Dos corridas sobre el mismo rango no duplican filas en la tabla del BRIEFING. El upsert usa `(office, programme_id, week_start)`. |
| R07 | sí | Cada corrida guarda inicio, fin, registros procesados, estado y error, en la base. |
| R08 | sí | `python data/pipelines/pipeline.py` corre el ETL completo sin error. |
| R09 | sí | El comando y la cadencia (`0 6 * * 1` UTC) están en `data/pipelines/PIPELINE_DESIGN.md` o en comentarios. |
| R10 | sí | La salida es `reporting.weekly_office_program_performance`. No se escribe en `telemetry_events`. No se modifica `services/telemetry/analysis.py` ni `GET /telemetry/report`. |
| R11 | sí | `GET /reporting/pipeline-runs/latest` devuelve el estado de la última corrida: estado, inicio, fin y registros. |
| R12 | sí | `POST /reporting/pipeline-runs` dispara el flow importando la función desde `data/pipelines/`, sin copiar la lógica. |
| R13 | sí | `GET /reporting/weekly-office-program-performance` devuelve las filas KPI de la tabla de destino. |
| R14 | sí | Los KPI coinciden con el diseño: costo = suma de `total_cost_minor / 100` en `inbound_order_created`; kits = conteo de `outbound_order_created`; escasez = conteo de `stock_threshold_triggered`; variación = conteo de `kit_cost_variance_detected`. La cantidad no se suma al conteo de kits. La variación no entra en el costo. |
| R15 | sí | Nombres de flow y tasks, log `reporting.pipeline_runs`, candado, bloque `nexova-postgres` y deduplicación por `eventId` y `order_id` coinciden con el diseño. |
| R16 | sí | Hay una migración del esquema `reporting` y de las dos tablas. |
| R17 | sí | Prefect es `>= 3`. No hay Prefect Cloud. La transformación reutilizable está en `data/process/`. La semilla local está en `data/raw/`. El snapshot opcional va a `data/eval/`. |
| R18 | sí | Los endpoints siguen la convención de `GET /telemetry/report`: JSON, sin bearer, 503 si no hay base, 409 si ya hay una corrida, 422 si `week_start` no es lunes. |
| R19 | sí | No hay secretos en el repo ni autoría inventada. La procedencia del enunciado se conserva. |
| R20 | sí | Hay tests de idempotencia, de reintentos y de los endpoints, y se ejecutaron. |
| H01 | HITL_ENVIO_MIGUEL | Compartir la URL con el tech lead o enviarla al LMS. |
| H02 | BLOCKED_HITL | Correr contra el proyecto Supabase que ya usa Nexova. Las notas de lanzamiento lo nombran. El enunciado evaluable no lo nombra. Esta ejecución usó Postgres local con el esquema `telemetry_events`. No se buscaron credenciales. |
| N01 | no | Lockup, capturas 390/768/1280, vídeo, Lighthouse y `DESIGN-QA.md`. No hay UI nueva. |
