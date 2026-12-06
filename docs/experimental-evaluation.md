# Evaluación experimental · Fase 9.1.6

## Alcance y métricas

La infraestructura prepara E1 operación normal, E2 caída de un nodo, E3 reparación automática, E4 fallos múltiples y E5 comparación RF=1/RF=3. En 9.1.6 solo se ejecutó un piloto Docker local aislado; el despliegue físico no produjo estos resultados.

- M1 separa tiempo hasta recibir cabeceras, tiempo hasta consumir todos los bytes y tiempo de SHA-256; usa `time.perf_counter_ns()` y exige HTTP 200, tamaño y hash correctos.
- M2 distingue inicio/fin de la orden, primera indisponibilidad comprobada y observación de `DOWN`, y registra intervalo e incertidumbre de sondeo. El primer heartbeat fallido no está persistido ni expuesto por la API y queda vacío; debe correlacionarse con el log timestamped del monitor. `health_changed_at` registra la transición confirmada.
- M3 registra RF saludable del catálogo y RF accesible estimado usando nodo/host activos, salud distinta de DOWN y hosts físicos distintos. Acepta los timestamps UTC de fallo y DOWN producidos por M2 para calcular ambos intervalos, además del tiempo monotónico de observación y la gracia configurada. Los logs del reparador aportan `elapsed_ms` de transferencia, pero la API no lo persiste.
- M4 es `solicitudes íntegras / solicitudes totales * 100`; timeouts, HTTP no exitosos y hash incorrecto son fallos.
- M5 es `(bytes replicados - bytes originales) / bytes originales * 100`; se reportan por separado catálogo, bytes físicos verificados, exceso y uso de sistema de archivos cuando exista medición.

Variables independientes: escenario, RF, tamaño, nodo afectado y cantidad de fallos. Dependientes: latencia, detección, recuperación, tasa de éxito y sobrecarga. Se controlan contenido, SHA-256, orden de tamaños, repeticiones, timeouts, red, versión desplegada, intervalos del monitor/reparador y ausencia de cargas ajenas. Se recomiendan al menos 30 repeticiones por combinación, calentamiento separado y orden aleatorizado reproducible.

## Auditoría del sistema real

La autenticación usa `POST /auth/login`. La publicación usa `POST /documents` y nuevas versiones `POST /documents/{document_id}/versions`. La descarga exacta usa `GET /documents/{document_id}/versions/{version_number}/download`. Las mediciones operativas usan `GET /operations/nodes`, `/operations/hosts`, `/operations/replicas`, `/operations/deficits` y `/operations/reconciliation/jobs`; requieren administrador, y varias requieren superadministrador.

`REPLICATION_FACTOR` solo admite 1 o 3 y es configuración global del proceso. Al crear una versión se copia a `document_versions.target_replicas`; cambiar la variable después no altera versiones existentes. La selección filtra nodos y hosts activos, excluye DOWN, prioriza `home_school_id == school_id`, ordena por `node.id` y exige hosts distintos. No considera espacio libre, bytes usados ni cantidad previa de réplicas.

Los timestamps persistidos útiles son `document_versions.created_at/committed_at`, `document_replicas.created_at/stored_at/verified_at/repair_after`, `storage_nodes.last_seen_at/health_changed_at` y los tiempos de reconciliación. El monitor registra duración y fallos consecutivos solo en logs. La reparación registra `elapsed_ms` solo en logs. Por ello M2 y partes de M3 tienen precisión limitada por el intervalo de sondeo del instrumento, intervalos configurados, umbrales y latencia SQL.

## Dataset

`generate_dataset.py` produce 24 PDF válidos y deterministas: 100 KiB, 1 MiB, 5 MiB y 9 MiB para cada una de las seis escuelas. La semilla predeterminada es 9101. El manifiesto registra ID, escuela, nombre, bytes exactos, SHA-256, semilla y MIME. Los archivos no se publican automáticamente y `generated/` está ignorado por Git.

## CSV y precisión

La latencia registra run/experiment/document/version, RF, tamaño, HTTP, tiempo hasta cabeceras, descarga completa, verificación SHA-256 separada, bytes, ambos hashes, integridad, éxito, UTC y error. Detección registra los hitos observables y deja vacío el heartbeat no expuesto por API. Recuperación registra cada muestra, réplicas saludables/accesibles, hosts distintos y si el RF fue restaurado. Las duraciones locales usan `perf_counter_ns`; los UTC requieren registrar incertidumbre de sincronización entre hosts.

## Piloto local aislado del 3 de diciembre de 2026

Se usó `yachayrepo-phase916-pilot`, PostgreSQL `127.0.0.1:55433`, API `127.0.0.1:18000`, nodos `18001–18006`, red/volúmenes propios y credenciales temporales. Los puertos ligados a loopback impidieron exponerlo en la LAN. Estos resultados validan instrumentos y no son resultados finales del artículo.

- Dataset: 24 PDF deterministas, semilla 9101 y 94,986,240 bytes. Ambos RF usaron el mismo PDF de 102,400 bytes y SHA-256 `2af623eaccb0a8109dea604347599f2ad097db2fa6a2ab5078d0e9bac7d7d761`.
- RF1 conservó `target_replicas=1`; una versión nueva RF3 guardó `target_replicas=3` y tres hosts distintos. Cambiar el RF global no alteró RF1.
- Hubo 3/3 descargas íntegras por RF. RF1: media 25.096686 ms, mediana 18.118721 ms. RF3: media 17.499952 ms, mediana 15.214818 ms. La muestra es demasiado pequeña para inferencia.
- RF3 verificó 307,200 bytes para 102,400 originales: 200% de sobrecosto. No se midió la sobrecarga real del sistema de archivos.
- Al detener solo `node-bio-test`: primera indisponibilidad `06:20:32.829Z`, primer heartbeat fallido en log `06:20:33.142Z`, DOWN `06:20:35.165Z`, detección observada 3,119.460236 ms e incertidumbre de sondeo 250 ms.
- El reparador copió de Math a Chem a `06:20:39.784Z` y reportó 71.8 ms. El instrumento observó RF accesible en tres hosts a 15,963.517 ms desde la orden y 13,092.901 ms desde DOWN. Las 3/3 lecturas durante la falla fueron íntegras. Bio se restauró y volvió a UP a `06:21:14.678Z`.
- Tras reparar quedaron cuatro filas saludables en catálogo, pero solo tres copias accesibles mientras Bio estaba DOWN. M3 usa accesibilidad y antiafinidad, no el conteo bruto.

Los CSV quedan en `experiments/results/`, ignorados por Git.

## Procedimiento seguro RF=1 frente a RF=3

No modifiques `target_replicas` ni documentos existentes. Usa una base y proyecto Compose aislados, con volúmenes y puertos propios. Ejecuta primero RF=1, publica una copia del dataset, guarda resultados y destruye solo el entorno descartable autorizado. Repite con una base limpia equivalente y RF=3 usando exactamente el mismo commit, dataset, semilla, orden, repeticiones y condiciones. Cambiar RF requiere recrear coordinador, reparador y reconciliador del entorno aislado porque cargan la configuración al arrancar. No apliques este procedimiento al despliegue físico sin una ventana y autorización independientes.

## Seguridad y limitaciones

Las credenciales solo se leen de variables de entorno y el JWT permanece en memoria. La inyección está en dry-run; la ejecución requiere `--execute --authorization ALLOW_ISOLATED_NODE_STOP`. `node-agro` está bloqueado porque comparte IdeaPad-5 con PostgreSQL. No se debe usar `down -v`, modificar IP, catálogo físico, `.env` físico, migraciones o RF de datos existentes.

La accesibilidad es una estimación del catálogo más salud; no sustituye una descarga física. La sobrecarga del sistema de archivos requiere medición autorizada en cada host. Los relojes de hosts distintos necesitan sincronización para comparar timestamps UTC; las duraciones locales usan reloj monotónico. E4 no debe ejecutarse hasta definir qué hosts pueden fallar sin perder quorum de datos o servicios compartidos.

El algoritmo actual prioriza el nodo de la escuela, ordena secundarias por `node_id`, garantiza antiafinidad por host y no considera utilización de almacenamiento. Esta fase no lo modifica.

## Cliente experimental

Angela-Dell simplifica automatización, pero comparte CPU, memoria y red con coordinador/workers. Se prefiere un cliente independiente sin coordinador, PostgreSQL ni nodos para latencia extremo a extremo. Si no existe, se mantendrá Angela como cliente constante y se documentará el sesgo.

## Validación y fase siguiente

El bloqueo de Pytest provenía del override síncrono de `get_current_principal`: FastAPI/AnyIO lo enviaba al worker thread y Python 3.14 quedaba esperando el portal de AnyIO. Convertirlo en `async def` eliminó el offload. Se aprobaron 57 pruebas de configuración/nodos y 114 seleccionadas contra PostgreSQL aislado, sin considerar exitosos los timeouts.

La Fase 9.2 podrá ejecutar E1 con el [diseño físico aislado](experimental-physical-deployment.md). Publicar físicamente, cambiar RF, detener nodos reales, crear la base experimental o medir hosts remotos requiere autorización adicional.
