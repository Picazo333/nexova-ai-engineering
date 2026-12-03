# EXCELLENCE REVIEW — 030

No hay UI. No hay `DESIGN-QA.md` ni lockup.

## IMPLEMENT

1. Visible. `python data/pipelines/pipeline.py` imprime un recibo: estado, ventana, los cinco campos de auditoría y una línea por grano con los cuatro KPI. `evidence/pipeline-run.txt` es esa salida de la corrida del 2026-11-13 contra Postgres local.
2. Técnico. Además de la idempotencia, los tests cubren el reintento real de la extracción (dos fallos y la tercera lectura), el candado, el `stale_lock` de dos horas, el fallo del snapshot opcional y el bloque `nexova-postgres`. `evidence/pytest.txt`: 17 passed.

## REJECT

1. Añadir `total_cost_minor` al allowlist de captura. El diseño lo deja para una parte posterior. El pipeline ya suma el tag cuando el hecho almacenado lo trae.
2. Sustituir FastAPI 0.162 para acomodar Prefect. El pin de la API es el del monorepo. El arreglo es `fastapi_compat.py`, no un cambio de versión.

## DEFER

El flow `backfill_weekly_office_program_performance`. El diseño lo deja fuera de la barra de la parte 1. Esta parte implementa el flow principal.

## Límites

1. `inbound_order_created` sigue sin aceptar `total_cost_minor` en `POST /telemetry/events`. La semilla local inserta el tag directo en `telemetry_events`.
2. Supabase no se usa. H02 queda BLOCKED_HITL.
3. Prefect 3.8 abre un servidor efímero local. No es Prefect Cloud. Hace falta `sitecustomize.py` porque ese servidor es otro proceso.

## Revisión

No es aprobación del dueño. Estado: `PENDIENTE_REVISION_ORQUESTADOR`. No es `READY_TO_SUBMIT`.
