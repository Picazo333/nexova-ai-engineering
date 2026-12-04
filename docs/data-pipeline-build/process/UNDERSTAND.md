# UNDERSTAND — 030

Hay que implementar el diseño de 029: un flow de Prefect 3 que lee `telemetry_events` y hace upsert en `reporting.weekly_office_program_performance`, más el log `reporting.pipeline_runs`, más tres endpoints en `services/reporting/` que importan `data/pipelines/`.

La cadencia es el lunes a las 06:00 UTC. El comando es `python data/pipelines/pipeline.py`.

`services/telemetry/analysis.py` y `GET /telemetry/report` no se tocan. La extracción no escribe en `telemetry_events`.

`total_cost_minor` sigue fuera del allowlist de captura. El pipeline lo suma cuando el tag ya es un entero y cuenta el resto como `missing_total_cost_minor`. La semilla local inserta hechos ya guardados, no pasa por `POST /telemetry/events`.

La base de esta ejecución es Postgres 16 en la VM. El bloque Prefect `nexova-postgres` es la conexión prevista. Si no está, se usa `DATABASE_URL`. La URL no se escribe en el repo.

No hay Prefect Cloud. El servidor efímero de Prefect 3.8 no arranca con FastAPI 0.162 porque `Body` ya no acepta `min_items`. El arreglo está en `data/pipelines/fastapi_compat.py` y `sitecustomize.py`, y no cambia las rutas de Nexova.
