# Evaluación técnica del pronóstico de ingresos

Ticket: ¿el modelo tiene underfitting, overfitting o está bien ajustado? ¿Qué tan estable es si cambia el tramo de entrenamiento? ¿Qué acción correctiva concreta corresponde?

Clasificación explícita: overfitting.

No es underfitting ni bien ajustado. La etiqueta sale de la curva de aprendizaje y de la validación cruzada temporal de este archivo, no de una frase suelta.

## Respuestas

1. Patrón: Hay una brecha amplia y persistente: el error de entrenamiento queda bajo y el de validación no se le acerca. Razón en el último tramo: 2.92. Brecha amplia: sí. Brecha cerrada: no. Persistente: sí. Validación por debajo del 90 % de y(t−12): no. Clasificación explícita: overfitting.
2. Estabilidad: el RMSE de validación en 5 folds es 66,941.06 ± 8,398.02 USD. La desviación es el 12.55 % de la media (desviación muestral, ddof=1). Lectura: moderada.
3. Acción: ver la sección final. No se aplica en este cambio. El bosque de 035 queda como está.

## Qué se reutiliza

Se conservan los 96 meses. El bosque admite los rezagos sin historia como valores ausentes. La referencia de entrenamiento y(t−12) solo se calcula cuando existe observación del año anterior. Cada predicción de validación utiliza la historia observada hasta el mes anterior.

El protocolo usa el mismo `RandomForestRegressor` que `pipelines/train_sales_model.py`: 400 árboles, max_depth=6, min_samples_leaf=2, max_features='sqrt', random_state=42, n_jobs=1. El escalador es `StandardScaler` ajustado solo con las filas de entrenamiento de cada ventana. Las features son las de `FEATURE_COLUMNS`: lags, rolling causal y calendario. El corte es el de `split_train_test`: 8 años de entrenamiento y 2 de prueba, con origen en el primer año de `data/raw/nexova_sales.csv`.

Esta corrida no modifica hiperparámetros, no reescribe el CSV y no mete 2024-01-01–2025-12-01 en ningún fold. El entrenamiento disponible va de 2016-01-01 a 2023-12-01. En `output/metrics.md` el mismo bosque, sin reajuste, tiene en 2024–2025 un RMSE de 70,184.16 USD. Esos 24 meses no se recalculan aquí y no entran en los folds. El objetivo sigue siendo `revenue_usd` de `business_line=consolidated`. Las otras columnas del briefing son `month`, `active_contracts` y `avg_contract_value_usd`.

## Validación cruzada

`sklearn.model_selection.TimeSeriesSplit` con n_splits=5 y gap=0 sobre las filas de entrenamiento ya ordenadas por `month`. No se usa `KFold` ni `ShuffleSplit`. Cada fold es un bloque contiguo: el entrenamiento es el prefijo y la validación son los 16 meses siguientes. Un índice de validación de un fold posterior no aparece antes que uno de un fold anterior. Dentro de cada fold, el máximo índice de entrenamiento es menor que el mínimo de validación.

Las features de lag y rolling se construyen con `shift` antes del corte, igual que en el ajuste. Para cada fold se vuelve a construir la matriz después de poner a nulo `revenue_usd`, `active_contracts` y `avg_contract_value_usd` desde el primer mes de validación en adelante. Las features de las filas de entrenamiento no cambian. Eso es el control de fuga: si un lag o un rolling del entrenamiento mirara el bloque siguiente, el nulo lo movería. El control pasó en los 5 folds.

La referencia de cada fold es y(t−12): el `revenue_usd` del mismo mes un año antes, leído de la serie cruda. Coincide con la columna `revenue_lag_12`. No es un segundo modelo. En esta evaluación se agrega una referencia anual. El pronóstico de 035 informa la comparación a un mes.

| Fold | Entrenamiento | Validación | RMSE entreno / validación | MAE entreno / validación | RMSE y(t−12) | MAE y(t−12) | Sesgo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 2016-01-01–2017-04-01 (16) | 2017-05-01–2018-08-01 (16) | 37,066.35 / 63,801.70 | 27,302.89 / 47,461.68 | 41,355.12 | 30,454.48 | 11,813.87 |
| 2 | 2016-01-01–2018-08-01 (32) | 2018-09-01–2019-12-01 (16) | 28,310.06 / 64,298.71 | 22,058.34 / 55,989.50 | 52,708.02 | 41,597.31 | -43,989.49 |
| 3 | 2016-01-01–2019-12-01 (48) | 2020-01-01–2021-04-01 (16) | 26,316.68 / 75,814.91 | 19,498.66 / 58,942.10 | 40,621.19 | 35,167.19 | -33,936.78 |
| 4 | 2016-01-01–2021-04-01 (64) | 2021-05-01–2022-08-01 (16) | 25,457.10 / 55,862.33 | 19,277.75 / 46,478.90 | 57,983.12 | 45,301.44 | -41,191.05 |
| 5 | 2016-01-01–2022-08-01 (80) | 2022-09-01–2023-12-01 (16) | 25,631.70 / 74,927.66 | 19,866.61 / 63,928.46 | 64,095.89 | 53,983.08 | -47,823.27 |

Sesgo = media de (pronóstico − real) en la validación del fold. Positivo: el bosque sobreestima.

| Métrica | Entrenamiento | Validación del bosque | Validación de y(t−12) |
| --- | --- | --- | --- |
| RMSE | 28,556.38 ± 4,890.19 USD | 66,941.06 ± 8,398.02 USD | 51,352.67 ± 10,287.19 USD |
| MAE | 21,600.85 ± 3,374.39 USD | 54,560.13 ± 7,495.07 USD | 41,300.70 ± 9,113.14 USD |

Métrica principal: RMSE. Media ± desviación estándar en validación: 66,941.06 ± 8,398.02 USD.

El bosque pierde contra y(t−12) en la media del RMSE de validación (66,941.06 frente a 51,352.67).

## Curva de aprendizaje

Cada punto entrena con un prefijo cronológico y valida los 16 meses inmediatamente posteriores. Esos meses siguen dentro de 2016-01-01–2023-12-01. Los tamaños que coinciden con un fold reutilizan ese ajuste. No hay barajado. La figura está en `data/eval/learning_curve.png`.

| Meses de entrenamiento | Validación | RMSE entrenamiento | RMSE validación | RMSE y(t−12) | MAE entrenamiento | MAE validación | MAE y(t−12) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 16 | 2017-05-01–2018-08-01 | 37,066.35 | 63,801.70 | 41,355.12 | 27,302.89 | 47,461.68 | 30,454.48 |
| 24 | 2018-01-01–2019-04-01 | 36,684.67 | 68,115.38 | 38,860.00 | 25,845.70 | 50,521.91 | 28,512.56 |
| 32 | 2018-09-01–2019-12-01 | 28,310.06 | 64,298.71 | 52,708.02 | 22,058.34 | 55,989.50 | 41,597.31 |
| 40 | 2019-05-01–2020-08-01 | 27,798.81 | 57,451.04 | 43,986.05 | 20,136.27 | 49,653.12 | 34,498.47 |
| 48 | 2020-01-01–2021-04-01 | 26,316.68 | 75,814.91 | 40,621.19 | 19,498.66 | 58,942.10 | 35,167.19 |
| 56 | 2020-09-01–2021-12-01 | 25,358.09 | 69,337.65 | 62,065.48 | 19,332.91 | 58,571.71 | 55,084.94 |
| 64 | 2021-05-01–2022-08-01 | 25,457.10 | 55,862.33 | 57,983.12 | 19,277.75 | 46,478.90 | 45,301.44 |
| 72 | 2022-01-01–2023-04-01 | 25,876.67 | 68,591.59 | 46,028.88 | 19,422.47 | 53,539.56 | 35,109.51 |
| 80 | 2022-09-01–2023-12-01 | 25,631.70 | 74,927.66 | 64,095.89 | 19,866.61 | 63,928.46 | 53,983.08 |

En el último punto (80 meses, validación 2022-09-01 a 2023-12-01) la razón RMSE de validación / RMSE de entrenamiento es 2.92. y(t−12) en esa ventana tiene RMSE 64,095.89 USD. Umbrales de la regla: brecha amplia si la razón es mayor o igual que 1.75; brecha cerrada si es menor o igual que 1.50; la brecha se considera persistente si los tres últimos puntos siguen en razón mayor o igual que 1.50 y el hueco en dólares del último punto conserva al menos el 70 % del hueco del primero de esos tres. Error de validación alto si no baja de y(t−12); bajo si queda en 90 % o menos del RMSE de y(t−12). Error de entrenamiento alto si no baja del 85 % del RMSE de y(t−12) en esas mismas filas.

Hay una brecha amplia y persistente: el error de entrenamiento queda bajo y el de validación no se le acerca. Razón en el último tramo: 2.92. Brecha amplia: sí. Brecha cerrada: no. Persistente: sí. Validación por debajo del 90 % de y(t−12): no.

## Métrica principal y costo para Nexova

El briefing de ventas (`data/raw/nexova-BRIEFING.es.md`, sección 1) dice que Laura necesita el ingreso de los próximos meses antes de comprometer presupuesto. No asigna un dólar distinto al signo del error. La decisión que el pronóstico desbloquea es ese compromiso. Sobreestimar el ingreso compromete capacidad que el mes no va a cubrir. Subestimar retrasa el compromiso y se puede corregir cuando cierra el mes. Entre los dos signos, sobreestimar es el más caro. La sección 4 hace ese error concreto en agosto: el ingreso cae 15–25 % respecto al promedio. Tratar agosto como un mes normal sobreestima justo el mes en que Javier ve parada la contratación.

Entre MAE y RMSE, la principal es RMSE. La sección 3 pide el MSE en USD² y como porcentaje del ingreso mensual promedio: el error cuadrático ya es la lectura que el briefing da a Marcos y a Laura. El MAE trata igual cada dólar, así que un agosto desviado un 15–25 % pesa, dólar a dólar, como un mes ordinario de ±5 %. El RMSE eleva al cuadrado el error en dólares y deja que esos meses dominen. Ni el MAE ni el RMSE miran el signo. El sesgo medio va al lado para no esconderlo.

En el conjunto de las validaciones el sesgo medio (pronóstico − real) es -31,025.34 USD: el bosque subestima. Es material frente al MAE de validación. En los 7 agostos de la validación el sesgo medio es 72,729.55 USD: el bosque sobreestima agosto.

## Diagnóstico

Clasificación explícita: overfitting.

Respaldo: la tabla de la curva, la figura `data/eval/learning_curve.png` y la media ± desviación de los 5 folds. Hay una brecha amplia y persistente: el error de entrenamiento queda bajo y el de validación no se le acerca. Razón en el último tramo: 2.92. Brecha amplia: sí. Brecha cerrada: no. Persistente: sí. Validación por debajo del 90 % de y(t−12): no. La estabilidad de esa validación es moderada (66,941.06 ± 8,398.02 USD).

## Acción correctiva

En el último tramo el RMSE de entrenamiento es 25,631.70 USD y el de validación es 74,927.66 USD (razón 2.92). En los 5 folds el RMSE de validación del bosque es 66,941.06 ± 8,398.02 USD y el de y(t−12) es 51,352.67 ± 10,287.19 USD. La brecha es de overfitting: el bosque se ajusta a los meses que ya vio y no sostiene ese error en el bloque siguiente. A la vez pierde contra y(t−12). Un árbol predice la media de una hoja de entrenamiento y no puede seguir el nivel cuando el año siguiente crece, que es lo que ya muestra el pronóstico de 035 en 2024–2025. Subir max_depth o n_estimators no está en esta acción: apretaría el entrenamiento y no crea extrapolación. La acción es cambiar el objetivo del mismo RandomForestRegressor (n_estimators=400, max_depth=6, max_features='sqrt', random_state=42) al residuo revenue_usd − y(t−12), publicar el pronóstico como y(t−12) más ese residuo, quitar revenue_lag_12 de las features de ese residuo, y subir min_samples_leaf de 2 a 8 para que una hoja no memorice un solo mes del residuo. Se acepta solo si, en estos mismos 5 folds, la media del RMSE de validación queda por debajo de la media de y(t−12) y la razón validación/entrenamiento del último tramo baja de 1.5. No se usa 2024–2025 para elegir ese cambio.

Esta entrega no aplica el cambio. El modelo, las features y el split de 035 siguen iguales.

## Cómo reproducir

```bash
python3.12 -m venv .venv-eval
.venv-eval/bin/python -m pip install -r data/eval/requirements.txt
.venv-eval/bin/python scripts/evaluate_regression_model.py
.venv-eval/bin/python -m pytest -q tests/pipelines/test_temporal_cv.py
```

Salidas: `data/eval/evaluation_report.md`, `data/eval/learning_curve.png` y `data/eval/cv_stability.png`. No se guarda una matriz de features. El script la recalcula.
