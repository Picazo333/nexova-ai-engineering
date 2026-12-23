# Consultas del agente · N59

La segunda parte ya está en main. Este PR reúne los resultados de su revisión independiente del resto del agente. El PR histórico #20 se cerró sobre una rama intermedia.

[Traza de consulta a la herramienta de incidencias y traza documental, lado a lado](https://github.com/Picazo333/nexova-ai-engineering/blob/cd99e7dd9aa296c254ca2f25d0db8d5484145654/docs/langgraph/traces-side-by-side.json) · [Criterios de enrutamiento](https://github.com/Picazo333/nexova-ai-engineering/blob/cd99e7dd9aa296c254ca2f25d0db8d5484145654/tests/pipelines/test_agent_routing.py)

La herramienta lee el gestor de incidencias del proyecto en el mismo proceso. El plazo configurado es de cuatro segundos. Una consulta que no obtiene datos confirmados devuelve una respuesta explícita de falta de información.

```text
tests/pipelines/test_agent_routing.py   9 passed
```

Se comprobó la ruta documental, el identificador de incidencia, la combinación de ambas fuentes, la consulta de lista, la falta de resultado en español e inglés, el tiempo de espera y la lectura de las trazas guardadas. La ejecución utiliza incidencias sintéticas, almacenamiento temporal, recuperación y generación simuladas. Se conservó el lector de la aplicación. La corrección de cinco expectativas de la suite de la primera parte se revisa en su propio PR N58. Asistencia de IA.

## Reproducción aislada

Desde la raíz, con el entorno del proyecto y datos de prueba, ejecutar `PYTHONPATH=.:services/api:packages/shared python -m pytest --noconftest -q tests/pipelines/test_agent_routing.py`. No requiere invocar al proveedor del modelo. Comparar los nodos de consulta de incidencia y de recuperación con las columnas del documento de trazas.

Base verificada `cd99e7dd9aa296c254ca2f25d0db8d5484145654`.
