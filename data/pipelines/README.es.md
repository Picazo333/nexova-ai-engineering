# Carpeta `data/pipelines`

Esta carpeta agrupa **todos los pipelines de datos del monorepo** relacionados con la compañía: procesos de ingesta, ETL/ELT, limpieza, transformación y carga hacia sistemas analíticos o de producción.

Cada subcarpeta o archivo dentro de `data/pipelines/` debe representar **un pipeline o conjunto de jobs** (por ejemplo `sales-etl`, `telemetry-stream`, `customer-segmentation`) e incluir la configuración necesaria (scripts, orquestación, conectores, esquemas, etc.).

- **Propósito principal**: unificar en un único lugar la lógica de movimiento y transformación de datos que soporta las aplicaciones y analíticas de la compañía.
- **Recomendación**: documenta aquí los pipelines que vayas añadiendo, describiendo su objetivo, orígenes/destinos de datos, dependencias y cómo ejecutarlos en desarrollo, pruebas y producción.

## Pronóstico de ventas

El código importable de este pronóstico está en [`/pipelines`](../../pipelines) y el script de entrenamiento en [`/scripts/train_sales_forecast.py`](../../scripts/train_sales_forecast.py). El enunciado pide las pruebas en `tests/pipelines/` y el script en `scripts/`. Esta carpeta sigue siendo el sitio del monorepo para otros ETL.
## Desempeño semanal por oficina y programa

`pipeline.py` ejecuta `weekly_office_program_performance`. La cadencia es cron `0 6 * * 1` UTC.

```bash
python data/pipelines/pipeline.py
python data/pipelines/pipeline.py --week-start 2026-11-09
```

La conexión es el bloque Secret de Prefect `nexova-postgres`, o `DATABASE_URL` si ese bloque no está. La URL no se guarda en este repositorio. Diseño: [PIPELINE_DESIGN.md](./PIPELINE_DESIGN.md).

El flow principal llama a tres subflows: `extract_weekly_office_program_events`, `transform_weekly_office_program_kpis` y `load_weekly_office_program_performance_report`. La página de KPI es `/reporting` en `uis/backoffice/`.
