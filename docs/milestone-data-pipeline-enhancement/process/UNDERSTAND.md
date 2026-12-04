# UNDERSTAND — 031

Partimos de `feature/data-pipeline-build` (`7b387bb`). El flow `weekly_office_program_performance` ya extrae `telemetry_events`, agrega los cuatro KPI del briefing y hace upsert en `reporting.weekly_office_program_performance`. El comando sigue siendo `python data/pipelines/pipeline.py`.

Esta parte parte el flow en subflows. El principal coordina. La extracción, la transformación y la carga no viven dentro de su cuerpo. Cada subflow recibe argumentos y devuelve su resultado. El snapshot opcional de `data/eval/` pasa a ser un subflow llamado con `return_state=True`.

Las tasks de 030 se conservan: reintentos, caché de una hora y candado. Dentro de la transformación hay cuatro tasks con el nombre del KPI: `total_material_cost`, `kits_delivered_count`, `shortage_events_count` y `cost_variance_events_count`. Calculan sobre filas en memoria. El subflow no devuelve el grano si esas tasks no coinciden con el payload que va a la carga.

Los tests nuevos están en `tests/pipelines/test_pipeline.py`. No abren Postgres. Los tests de 030 se vuelven a correr.

La página `/reporting` del backoffice lee `GET /reporting/weekly-office-program-performance`. El HTML de la primera respuesta ya trae las cifras. Cambiar de semana vuelve a llamar al endpoint desde el navegador. Los nombres visibles son los del briefing: Material Cost per Office/Programme, Kits Delivered, Shortage Frequency y Cost Variance Frequency. El periodo es la semana que empieza el lunes.

Las preguntas de diseño (dedup, reintento, candado, heartbeat, snapshot) ya estaban hechas en 030. No se añade otro mecanismo.
