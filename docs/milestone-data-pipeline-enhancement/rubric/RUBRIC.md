# Rúbrica — 031 subflows, tests y dashboard

Required = sí cuenta para el cierre. HITL_ENVIO_MIGUEL no resta. Un mock no es PASS.

El enunciado está en `source/OFFICIAL_README.md`. Los nombres salen de `data/pipelines/PIPELINE_DESIGN.md` y del briefing de Nexova: Material Cost per Office/Programme, Kits Delivered, Shortage Frequency, Cost Variance Frequency. La tabla es `reporting.weekly_office_program_performance`.

| ID | Required | Criterio |
| --- | --- | --- |
| R01 | sí | El flow principal de `data/pipelines/pipeline.py` invoca al menos tres subflows `@flow` y no contiene su lógica. |
| R02 | sí | Cada subflow tiene entradas y salidas explícitas, sin variables globales entre ellos, y puede ejecutarse solo. |
| R03 | sí | El paso opcional (el snapshot de `data/eval/`) es un subflow invocado con `return_state=True`. |
| R04 | sí | Existe `tests/pipelines/test_pipeline.py` con al menos tres tests de tasks de transformación. |
| R05 | sí | Esos tests usan datos en memoria con la forma de los eventos del briefing. No abren base ni llaman a una API externa. |
| R06 | sí | Al menos un test comprueba el comportamiento defensivo ante entrada inválida (nulo o tipo incorrecto). |
| R07 | sí | Al menos un test comprueba un KPI calculado contra la definición del briefing, con una entrada hecha a mano. |
| R08 | sí | `python -m pytest tests/pipelines/test_pipeline.py` termina sin errores. |
| R09 | sí | Después del refactor, `python data/pipelines/pipeline.py` sigue corriendo el ETL. El entrypoint de la parte 2 se conserva. |
| R10 | sí | Los nombres de subflows, tasks y tests usan el vocabulario y los KPI del briefing y de `PIPELINE_DESIGN.md`. |
| R11 | sí | `telemetry_events` no se escribe y `services/telemetry/analysis.py` no se modifica. `GET /telemetry/report` tampoco. |
| R12 | sí | Hay una página en `uis/backoffice/` que muestra los cuatro KPI, con el nombre del briefing y la semana, leyendo el endpoint de `services/reporting/`. |
| R13 | sí | Esa página se lee sin traducir los nombres de los KPI. El lector es Laura (CEO) y Elena (L&D). EUR y USD no se suman. |
| R14 | no | Mejora opcional de las preguntas de diseño. Solo si el diseño la pedía y aún no estaba. |
| U01 | sí | Capturas reales a 390, 768 y 1280 de la página con datos, y de carga, vacío y error. |
| U02 | sí | Contraste de los tokens y axe sin violaciones serious o critical en éxito y vacío. |
| U03 | sí | `prefers-reduced-motion: reduce` deja la barra en su estado final, sin la animación `kpi-grow`. |
| U04 | sí | El lockup del footer es el byte del paquete SIGNAL. El hash coincide con `MANIFEST.json`. |
| U05 | sí | Lighthouse en el build de producción: móvil 390×844, RTT 150 ms, 1638.4 kbps, CPU ×4; escritorio RTT 40 ms, 10240 kbps, CPU ×1. Tres corridas. Mediana y peor de LCP, CLS y TBT. |
| U06 | sí | Vídeo real del recorrido, entre 5 y 10 segundos. |
| U07 | sí | Sin overflow horizontal del documento a 390, 768 y 1280. La 404 de una ruta inexistente responde 404. |
| H01 | HITL_ENVIO_MIGUEL | Compartir la URL del PR con el tech lead o enviarla al LMS. |
| H02 | HITL_ENVIO_MIGUEL | Merge a `main` después de que el PR se apruebe. Esta ejecución no hace merge. |
