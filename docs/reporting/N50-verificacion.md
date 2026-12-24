# N50 · Informe semanal y panel

Código ensayado en [a171974](https://github.com/Picazo333/nexova-ai-engineering/commit/a1719748940e83d25921a8c197e37da43ab49b03). Se verificaron las once fuentes del proceso por su identificador de Git. Pruebas con datos de ejemplo en PostgreSQL 16.2 de uso temporal y Prefect local.

## Proceso de negocio

`data/pipelines/pipeline.py` llama al flujo `weekly_office_program_performance` de `data/pipelines/weekly_office_program.py`. La extracción, el cálculo y la carga se ejecutan como subflujos distintos. La escritura de la evaluación es opcional.

| Comando desde la raíz | Resultado observado |
| --- | --- |
| `python -m pytest tests/pipelines/test_pipeline.py -q` | Seis pruebas superadas |
| `python data/pipelines/pipeline.py --week-start 2026-11-09` | Código 0, 15 registros leídos y tres filas cargadas de las 18 muestras iniciales |
| `python data/pipelines/pipeline.py` | Código 0. La ventana calculada del 7 al 21 de diciembre de 2026 no contenía registros del ejemplo |

## Pantalla

En `/reporting?week_start=2026-11-09`, comparar un kit de Miami con uno de Valencia. Los importes están en USD y EUR respectivamente. Los gráficos se agrupan por moneda y se evita sumar magnitudes incompatibles. En móvil, cada oficina y programa tiene su tarjeta. Los cuatro indicadores mantienen sus etiquetas.

Se comprobó la ruta Next.js de forma aislada, con su componente, estilos, lector y el GET real contra PostgreSQL temporal. Se utilizó un adaptador local para la URL y un layout mínimo. En Firefox a 390 y 1280 px se ensayaron la semana válida, una fecha distinta del lunes, una semana vacía y un fallo 503 inducido seguido de un reintento. Los datos válidos conservan su fecha durante un error. La navegación corporativa completa queda fuera de esta prueba.
