# Evaluación experimental física de YachayRepo

## Alcance y procedencia

Ejecución física del 6 de diciembre de 2026 (timestamps originales UTC). Todos los datos de este informe proceden de solicitudes reales a `http://192.168.1.34:8000`, lecturas del catálogo, logs de los workers y comprobaciones de archivos dentro de los nodos. Los resultados están separados de pilotos e históricos en `experiments/results/physical/` y `experiments/plots/physical/`.

Angela-Dell alojó coordinador, frontend y tres workers, además del cliente experimental. Bio/Phy estuvo en `192.168.1.10`, Math en `.33`, Chem/Earth en `.20`, e IdeaPad/Agro y PostgreSQL en `.32`. Se utilizaron seis nodos lógicos en cuatro hosts de almacenamiento, WiFi y los contenedores originales, sin crear ni recrear infraestructura.

## Dataset y publicación

Se generaron 100 PDF válidos con semilla 9101: 25 de 100 KiB, 25 de 1 MiB, 25 de 5 MiB y 25 de 9 MiB. Cada tamaño representa las seis escuelas; la distribución global es 17/17/17/17/16/16. El manifiesto `experiments/datasets/generated/physical-100/manifest.json` contiene dataset ID, nombre, escuela, bytes y SHA-256. Los 100 archivos pasaron `pdfinfo`.

Un profesor experimental con membresías activas en las seis escuelas publicó mediante la API real. Las 100 versiones quedaron disponibles, cada una con target_replicas=3 y tres copias en hosts distintos. Hubo un HTTP 503 durante la publicación de un archivo de 9 MiB; el reconciliador completó esa versión y la reanudación reutilizó el mismo documento. Las incidencias se conservan en `publication-reconciliation-incidents.json` y `final-state.json`.

RF1 no se publicó: REPLICATION_FACTOR se carga al arrancar y no existe mecanismo soportado de cambio en caliente. Las restricciones impedían recrear contenedores. Por tanto, E5 tiene evidencia física RF3 y comparación analítica RF1, sin presentar RF1 como medido.

## Método y control

Las descargas se ejecutaron secuencialmente, con concurrencia 1 y timeout HTTP de 180 segundos. La latencia M1 termina al completar la lectura del cuerpo; SHA-256 se cronometra separadamente. Solo HTTP 200 con bytes y hash correctos cuenta como éxito. Las solicitudes fallidas permanecen en el denominador de M4 y en un CSV propio; no se les asigna latencia exitosa ni se sustituyen valores faltantes por cero.

Los tiempos locales usan reloj monotónico. Los eventos UTC se correlacionan con PostgreSQL y logs Docker. Los cuatro hosts remotos reportaron NTP sincronizado, pero no se midió su offset; no se afirma incertidumbre de reloj nula. El instrumento sondeó DOWN cada 500 ms. La confirmación de indisponibilidad corresponde al retorno de `docker stop`, por lo que M2 es el intervalo desde esa confirmación hasta el timestamp persistido DOWN; la indisponibilidad efectiva ocurrió dentro de la ventana entre inicio y final del comando. Se conservan ambos hitos y command-to-DOWN como información adicional.

Se mantuvieron monitor de 5 s, timeout 2 s, umbrales 3/2, gracia de reparación de 60 s y ciclo de reparación de 10 s. No se modificó backend, frontend, imágenes ni configuración de seguridad. Los contenedores detenidos se identificaron por ID exacto y se restauraron con `docker start` en bloques finally.

## E1 — Normal Operation: M1 y M4

Se realizaron 100 solicitudes: una por documento, 25 por tamaño. Las 100 fueron íntegras; SR=100%.

| Size | n | Mean ms | Median ms | SD ms | Minimum ms | Maximum ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| 100 KiB | 25 | 393.742 | 363.939 | 110.577 | 280.716 | 793.554 | 640.629 |
| 1 MiB | 25 | 1077.652 | 882.179 | 819.887 | 627.793 | 4812.974 | 1628.174 |
| 5 MiB | 25 | 3202.539 | 2377.981 | 2057.668 | 1922.651 | 9990.331 | 8174.567 |
| 9 MiB | 25 | 5636.813 | 4182.698 | 3381.779 | 3585.953 | 17892.898 | 11767.592 |

Las medias mayores que las medianas muestran colas de latencia. El crecimiento con tamaño es compatible con el coste de transferir y verificar más bytes, pero esta ejecución no permite separar CPU, WiFi, caché y almacenamiento.

## E2 — Single-Node Failure: M1, M2 y M4

Se seleccionó un PDF de Matemáticas de 100 KiB con copias en Bio, Math y Agro. Se detuvo únicamente node-math. La lectura anterior a DOWN terminó en 455.679 ms y la posterior a DOWN, antes de reparación, en 326.313 ms. Ambas devolvieron HTTP 200 y SHA-256 correcto: SR=2/2.

M2 fue 9.927 s desde la confirmación de detención hasta DOWN. La observación monotónica desde el comienzo de la orden hasta observar DOWN fue 11.556 s. Esta diferencia refleja el tiempo de ejecutar la orden y el sondeo; no se mezclan ambos orígenes temporales.

## E3 — Automatic Replica Recovery: M2 y M3

Se realizaron tres repeticiones con node-math, restaurando seis UP y cero déficits/excedentes entre ellas. Replica Repair permaneció activo. La restauración del documento de referencia se declaró solo después de comprobar por SHA-256 tres copias accesibles en hosts distintos.

| Repetition | Failure command to RF restored s | DOWN to RF restored s | Transfer Agro → Chem ms |
|---|---:|---:|---:|
| 1 | 128.386 | 115.724 | 769.8 |
| 2 | 93.448 | 78.908 | 1137.2 |
| 3 | 114.417 | 101.794 | 2170.9 |

M3 total tuvo media 112.083 s, mediana 114.417 s y desviación estándar 17.585 s. Desde DOWN la media fue 98.808 s. El tiempo total incluye detección, gracia, ciclos y cola; las transferencias del documento fueron mucho menores. El fallo afectó también a otras versiones y sus reparaciones generaron carga real concurrente. Tras cada recuperación el nodo original volvió y el reparador limpió copias temporales.

Las cuatro observaciones M2 (E2 y tres E3) fueron 9.927, 11.459, 13.346 y 11.399 s: media 11.533 s, mediana 11.429 s y SD 1.401 s. El CSV mantiene el escenario de cada observación; estas cuatro muestras no constituyen una caracterización amplia del monitor.

## E4 — Multiple-Node Failures: M1 y M4

Se pausaron Replica Repair y Upload Reconciliation durante estas condiciones para que no cambiasen la distribución. Monitor, coordinador y PostgreSQL permanecieron activos. Se detuvieron los contenedores originales Bio, Math y Agro según la condición y se restauraron entre condiciones. Esto representa indisponibilidad de copias en nodos lógicos ubicados en distintos hosts; ninguna computadora se apagó y Phy siguió ejecutándose en el host Bio/Phy.

| Unavailable copies | Requests | Successes | SR | Mean successful latency ms |
|---|---:|---:|---:|---:|
| 1 | 3 | 3 | 100% | 344.443 |
| 2 | 3 | 3 | 100% | 412.245 |
| 3 | 3 | 0 | 0% | Not applicable |

Las tres solicitudes sin ninguna fuente devolvieron HTTP 503 y se conservaron en `M1_failed_requests.csv`. No se afirmó recuperación sin fuente íntegra. Todos los contenedores y workers fueron restaurados al finalizar.

## E5 — Replication Comparison y M5

La verificación física midió 395,776,000 bytes originales y 1,187,328,000 bytes en 300 réplicas experimentales: SO=200%. Los bloques de contenido asignados a esas copias también sumaron 1,187,328,000 bytes en esta ejecución. `node-filesystem-content.csv` registra por separado el contenido y el uso total aparente/asignado de `/data`, incluidos documentos anteriores y metadatos. No se atribuye ese total compartido únicamente al experimento ni se incluye como sobrecosto de PostgreSQL.

Analíticamente, RF1 para los mismos archivos requeriría 395,776,000 bytes de contenido y 0% de sobrecosto; no se midieron su latencia ni su tasa de éxito. RF3 permitió leer con dos copias inaccesibles y recuperar copias desde fuentes válidas, a cambio de triplicar los bytes de contenido. No existe evidencia de esta ejecución para afirmar superioridad de latencia RF3 frente a RF1.

## Restauración e incidencias finales

Los seis nodos volvieron a UP; RF=3, Alembic=20261127_07 y PostgreSQL operativo. Coordinador saludable, frontend HTTP 200 y los tres workers activos. Se conservaron los IDs de los 10 documentos, 11 versiones y 33 réplicas anteriores. Las 333 copias actuales pasaron SHA-256: 300 experimentales y 33 preexistentes. Las diez versiones activas anteriores descargaron íntegramente; la versión borrada lógicamente siguió respondiendo HTTP 404 y sus copias físicas permanecieron íntegras.

Conteos finales: 110 documentos, 111 versiones, 333 réplicas, cuatro hosts, cero déficits, cero excedentes y cero reconciliaciones activas. Quedó un job histórico de esta publicación marcado failed, aunque su versión está available con tres copias verificadas; no se modificó manualmente para ocultar la incidencia. La rotación del token comprometido permanece aplazada por instrucción del usuario; no se aplicaron archivos candidatos.

## Artefactos y limitaciones

Se midieron 117 solicitudes, con 114 éxitos y tres fallos esperados en E4. No deben agregarse todos los escenarios como una tasa representativa de producción. El CSV individual contiene escenario, fase, tamaño, HTTP, bytes, latencia, hashes e integridad. `M2_detection.csv`, `M3_recovery.csv`, `M3_transfer_events.csv`, `M2-M3_summary.csv`, `M5_storage.csv`, `events.json` y los logs originales conservan la trazabilidad. Las tablas están en `physical-results.tex`, `table-M2-M3.tex` y `table-M5.tex`. Las cinco figuras M1–M5 se exportaron en PNG a 300 dpi y PDF.

El cliente compartió Angela con el coordinador. Se ejecutó una pasada por documento, pocos fallos y tres recuperaciones; las solicitudes comparten WiFi, cachés y carga y no se asumen independientes. No hubo comparación RF1 física, apagados de host, fallos del coordinador ni de PostgreSQL. Ambos servicios centrales siguen siendo puntos únicos de fallo. La colocación es determinista y no considera utilización de almacenamiento. Los resultados representan esta infraestructura académica y estas condiciones, no garantías generales ni resultados del piloto.

## Results and Discussion — English

Physical RF3 evaluation completed 100 integrity-checked normal-operation retrievals with a 100% successful request rate. Mean latency increased from 393.74 ms at 100 KiB to 5636.81 ms at 9 MiB. Three recovery trials restored three accessible replicas on distinct hosts in 112.08 s on average from the failure command, including detection, the unchanged 60 s grace period, scheduling and competing repairs. Mean detection time across four observations was 11.53 s from confirmed stop completion. Controlled loss of one or two replica-bearing logical nodes preserved all three retrievals per condition, whereas loss of all three sources produced three HTTP 503 responses. Measured content overhead was 200%, with 1,187,328,000 replicated bytes for 395,776,000 original bytes. RF1 was not physically evaluated because changing the configured factor required container recreation, which was outside the permitted procedure. These observations demonstrate integrity-preserving failover and automatic recovery under the tested conditions, but the limited failure samples, shared client host, WiFi contention and central coordinator/PostgreSQL dependencies restrict generalization.
