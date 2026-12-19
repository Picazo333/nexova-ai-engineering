# N49 · Prueba de recuperación del informe semanal

Revisión ensayada [004eb62](https://github.com/Picazo333/nexova-ai-engineering/commit/004eb62e9f41d1214d931c386e07e32c22e89265). Entorno de desarrollo aislado con PostgreSQL 16.2, Prefect, pandas 2.2.3 y FastAPI TestClient. Sólo datos sintéticos del repositorio.

## Reproducción

1. Usar una base desechable vacía. Ejecutar la migración de `services/reporting/sql` y la carga de ejemplo de `data/pipelines/local_seed.py` en esa base. Las 18 muestras incluyen fechas fuera de la semana solicitada.
2. Ejecutar `python -m pytest tests/pipelines/test_weekly_timestamp_formats.py` para comprobar el lunes UTC tanto con fechas de distinta precisión y zona como con objetos datetime. Las dos entradas de 125 y 75 céntimos producen 2,00 en ambos órdenes. La salida cuenta un kit.
3. Montar el router de `services/reporting/router.py` en FastAPI. Enviar `POST /reporting/pipeline-runs` con `{"week_start":"2026-11-09"}` y consultar `GET /reporting/pipeline-runs/latest`. Comprobar los tres grupos en `GET /reporting/weekly-office-program-performance?week_start=2026-11-09`.
4. En una prueba local, apuntar temporalmente la evaluación opcional a un archivo cuyo padre es otro archivo. Repetir el POST con la misma semana. La escritura auxiliar debe fallar y quedar registrada. Confirmar que se conservan los tres grupos y sus valores.
5. Para el martes 10, la consulta semanal debe devolver 422.

## Resultado observado

Ambas invocaciones devolvieron 202 y las dos lecturas de estado indicaron `completed` con tres grupos. Hubo dos ejecuciones registradas. La segunda registró el fallo de la evaluación opcional. Los resultados antes y después fueron idénticos, incluido Valencia / b2b-sales con 1.240,50 EUR, un kit, dos faltantes y una variación. La consulta del martes devolvió 422. Se verificó el motor y el contrato HTTP en un entorno efímero.
