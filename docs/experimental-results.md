# Resultados experimentales consolidados · Fase 9

## Alcance y trazabilidad

La evaluación final consolida evidencia existente; no ejecutó el plan físico extensivo de 800 solicitudes y 10 repeticiones por fallo. No se modificaron servicios, PostgreSQL, documentos ni réplicas. Cada fila derivada incluye `evidence_type`:

- `observed_pilot`: medición original del piloto Docker aislado del 3 de diciembre de 2026.
- `observed_historical`: resultado E2E previamente registrado en las guías del proyecto.
- `observed_historical_proxy`: experimento histórico de intercambio JSON; ilustra efecto del tamaño y comunicación, pero no equivale a descarga RF del sistema actual.
- `theoretical`: resultado de la definición de RF y antiafinidad; no es observación.

Los originales permanecen en `pilot-*.csv`, `experiments/json-interchange/experiments/results/` y las guías citadas. Los derivados reproducibles se generan con `python3 -m experiments.scripts.consolidate_results`.

## Metodología disponible

El piloto usó el mismo PDF de 100 KiB para RF1 y RF3, tres descargas por condición, verificación de tamaño y SHA-256, cliente en Angela-Dell y contenedores locales aislados. La falla controlada detuvo `node-bio-test`; el monitor tuvo sondeo de 250 ms en el instrumento, umbral de tres fallos y el reparador una gracia de cuatro segundos. Los resultados históricos del 23 de noviembre usaron ciclo de monitor de un segundo y entorno Docker local.

Para M1 se resumen solo solicitudes exitosas con n, media, mediana, desviación estándar, mínimo, máximo, percentil empírico 95 e intervalo t de 95%. Con n=3, el intervalo es extremadamente ancho y puede cruzar cero; se conserva como evidencia de imprecisión, no como rango físicamente plausible. No se calculan intervalos inferenciales para observaciones únicas ni para teoría.

## E1 · Normal Operation

| RF | n | Mean (ms) | Median (ms) | SD (ms) | Min–Max (ms) | SR |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 3 | 25.097 | 18.119 | 12.435 | 17.718–39.453 | 100% |
| 3 | 3 | 17.500 | 15.215 | 4.633 | 14.454–22.831 | 100% |

RF3 fue 7.597 ms menor en media en esta muestra, pero n=3, el calentamiento y la ejecución en un solo host impiden atribuir superioridad a RF3. La lectura usa una réplica; RF incrementa opciones de disponibilidad, no reduce necesariamente el coste de una transferencia normal.

La curva por tamaño usa exclusivamente el proxy histórico JSON (20 repeticiones por 1, 10, 100 y 1024 KiB) y está rotulada como tal. No debe citarse como latencia RF1/RF3 actual.

## E2 · Single-Node Failure

- RF3 durante la falla: 3/3 descargas íntegras, media 15.520 ms, mediana 15.232 ms y SR 100%.
- Detección piloto: 3119.460 ms, incertidumbre de observación 250 ms.
- Detección histórica: aproximadamente 3019 ms con ciclo de un segundo.
- RF1 con su única réplica inaccesible tiene SR teórica 0%; esa condición no se midió.

La similitud de los dos tiempos de detección concuerda con el umbral de tres fallos, pero no constituye una distribución experimental.

## E3 · Automatic Replica Recovery

El piloto restauró tres copias accesibles en hosts distintos en 15.964 s desde la orden de falla y 13.093 s desde DOWN. El log separó una transferencia Math→Chem de 71.8 ms; el resto corresponde a detección, gracia, planificación y sondeo.

Resultados históricos: reparación secundaria 5.13 s, reparación del origen 4.53 s, ausencia confirmada 0.47 s y corrupción confirmada 0.39 s. No son repeticiones homogéneas: representan rutas de recuperación diferentes y no se agregan en una sola media.

## E4 · Multiple-Node Failures

No se ejecutaron fallos múltiples. El archivo `E4_fault_tolerance_theoretical.csv` modela una réplica por host distinto, con coordinador y PostgreSQL disponibles:

- RF1 pierde disponibilidad al fallar el host de su única copia.
- RF3 conserva al menos una fuente tras uno o dos hosts de réplica fallidos.
- RF3 queda sin fuente al fallar los tres hosts que contienen sus copias; no puede repararse sin una fuente íntegra.

Esto expresa el límite del modelo, no una tasa de disponibilidad medida. Dos nodos lógicos pueden compartir Raspberry, por lo que fallar nodos y fallar hosts no son equivalentes.

## E5 · Replication Comparison

M5 se verificó para contenido: RF1 almacenó 102,400 bytes y obtuvo 0% de sobrecosto; RF3 almacenó 307,200 bytes y obtuvo 200%. Para el dataset completo de 94,986,240 bytes, el cálculo teórico es 94,986,240 bytes con RF1 y 284,958,720 con RF3. No se midió asignación real del filesystem, capas Docker ni metadatos PostgreSQL.

La evidencia respalda el intercambio esperado: RF3 consume tres veces los bytes de contenido y permitió lectura/reparación ante una falla; RF1 minimiza almacenamiento pero no ofrece otra fuente si su copia falla. No respalda conclusiones sobre rendimiento estadístico relativo.

## Artefactos

- Datos individuales y resúmenes: `experiments/results/E1-E5_*.csv` y archivos por métrica.
- Tablas IEEE: `table_metric_summary.tex`, `table_scenario_summary.tex` y `table_storage_overhead.tex`.
- Figuras: ocho pares PNG/PDF bajo `experiments/plots/`, con nomenclatura E1–E5/M1–M5.

## Amenazas a la validez

La muestra principal tiene n=3, un tamaño, un solo fallo y un cliente que comparte host con la infraestructura del piloto. No hubo aleatorización, repetición física, fallos múltiples, medición de filesystem ni control cuantitativo de WiFi. Los logs históricos tienen configuraciones distintas y resolución temporal limitada. El proxy JSON pertenece a otro protocolo. El coordinador y PostgreSQL siguen siendo puntos únicos de fallo; seis nodos lógicos ocupan cuatro hosts. La colocación es determinista, aplica antiafinidad y no balancea por uso de almacenamiento.

Por estas razones los resultados describen validación funcional y costes teóricos, no caracterización estadística definitiva de una infraestructura Raspberry sobre WiFi.
