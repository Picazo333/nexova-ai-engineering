# UNDERSTAND — 029

El entregable de esta parte es `data/pipelines/PIPELINE_DESIGN.md`. No hay flow de Prefect ni migración en esta parte.

La pregunta de negocio es el reporte semanal de Laura y Elena: costo de material, kits entregados, escasez y variación de costo, por oficina y programa, con grano semanal. La tabla exacta es `reporting.weekly_office_program_performance`.

El informe técnico de 028 sigue respondiendo volumen, errores y latencia. No se toca.

`inbound_order_created` todavía no trae costo. `value` guarda `quantity`. El diseño nombra `total_cost_minor` como propiedad aditiva y no la añade al esquema: la columna de costo de inventario no existe.

Los cuatro eventos de origen ya están en el catálogo y sus propiedades de oficina, programa y moneda ya viajan en `tags`.
