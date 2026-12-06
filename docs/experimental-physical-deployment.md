# Despliegue experimental físico aislado · Fase 9.1.6

## Límite de esta fase

Este documento es un diseño. No se crearon bases, contenedores, usuarios, volúmenes ni puertos en los dispositivos físicos. El entorno final debe usar las Raspberry reales; los contenedores locales de Angela solo validaron los instrumentos.

## Topología propuesta

| Dispositivo | Proyecto Compose experimental | Servicios | Puertos propuestos | Volúmenes/datos |
|---|---|---|---|---|
| Angela-Dell | `yachayrepo-exp-coordinator` | coordinador, frontend, monitor, reparador, reconciliador | API `19000`, frontend `15173` | sin bytes documentales; configuración separada |
| Raspberry 1 | `yachayrepo-exp-bio-phy` | Bio, Física | `19001`, `19002` | `yachayrepo_exp_node_bio_data`, `yachayrepo_exp_node_phy_data` |
| Raspberry 2 | `yachayrepo-exp-math` | Matemáticas | `19003` | `yachayrepo_exp_node_math_data` |
| Raspberry 3 | `yachayrepo-exp-chem-earth` | Química, Tierra | `19004`, `19005` | `yachayrepo_exp_node_chem_data`, `yachayrepo_exp_node_earth_data` |
| IdeaPad-5 | `yachayrepo-exp-catalog-agro` | Agro y catálogo experimental | Agro `19006`, PostgreSQL sugerido `55434` limitado a la LAN | `yachayrepo_exp_node_agro_data`; base PostgreSQL independiente |

Antes de reservarlos, ejecutar `ss -ltn` en cada host. Los puertos internos pueden seguir siendo 8000; solo cambia la publicación del host. Los nombres de nodos y hosts pueden conservarse porque la base es independiente; nunca deben apuntar a URLs o volúmenes del despliegue original.

## Aislamiento

- Base `yachayrepo_experiment`, propietario `yachayrepo_experiment`, sin permisos sobre `yachayrepo_physical` y con respaldo/migraciones propios.
- Archivos `.env.experimental.example` por dispositivo, sin secretos. Las copias reales permanecen ignoradas. Generar JWT y tokens internos nuevos.
- Proyecto, red, contenedores y volúmenes con prefijo experimental. Prohibido reutilizar mounts o volúmenes físicos.
- El coordinador experimental solo recibe URLs `http://IP:19001` a `:19006`; los nodos solo reciben el callback experimental `http://IP_ANGELA:19000`.
- Verificar `docker compose config`, nombres, mounts, `DATABASE_URL` sin mostrar contraseñas y `current_database() = 'yachayrepo_experiment'` antes de publicar.

## Recursos y preflight

El piloto local completo observó aproximadamente 565 MiB de RAM: coordinador 80 MiB, workers 64–72 MiB cada uno, PostgreSQL 45 MiB y nodos 38–40 MiB cada uno. Es referencia x86 de laboratorio, no garantía ARM. Las imágenes locales ocupaban 557.6 MB y los volúmenes 233.9 MB, pero el dataset final cambiará el requisito.

En cada Raspberry/IdeaPad registrar `free -h`, `df -h / /var/lib/docker`, `docker system df`, `docker stats --no-stream`, `nproc`, temperatura/throttling y `ss -ltn`. Como criterio conservador, exigir RAM libre mayor que dos veces el pico del servicio y disco libre mayor que imágenes + tres veces el dataset RF3 + 20%. No afirmar capacidad hasta medir cada host.

La coexistencia duplica procesos, E/S de microSD y tráfico WiFi. Rechazar la corrida si hay swap sostenido, throttling, pérdida, disco >80% o latencia base inestable. Si hay interferencia, solicitar una ventana para `docker compose stop` de los proyectos originales, sin `down`, sin `-v` y sin detener PostgreSQL físico; luego usar `start`. Ese procedimiento no está autorizado ni se ejecutó.

## Inicialización y restauración

1. Confirmar NTP (`timedatectl show -p NTPSynchronized`) y registrar offset con una fuente común. Incluir esa incertidumbre en M2/M3.
2. Crear usuario/base experimental, aplicar Alembic y seed solo contra esa URL; confirmar base y head.
3. Crear volúmenes y levantar nodos experimentales; comprobar `/health`, mounts y puertos originales sin cambios.
4. Levantar coordinador/workers experimentales, crear cuentas experimentales y probar un PDF centinela.
5. Al terminar, usar `docker compose stop`. Conservar base/volúmenes hasta validar CSV, manifiestos y logs. Eliminarlos requiere autorización expresa.
6. Ante error, detener solo el proyecto experimental y restaurar su respaldo y volúmenes; nunca restaurar sobre datos físicos.

## Procedimiento RF=1 frente a RF=3

La ejecución será secuencial sobre los mismos dispositivos y cliente. Mantener commit, dataset/semilla 9101, orden, repeticiones, intervalos, timeouts, red y ubicación. Etiquetar documentos `RF1-<run_id>` o `RF3-<run_id>` y publicar versiones nuevas; nunca editar `target_replicas`.

1. Partir de una instantánea limpia y configurar `REPLICATION_FACTOR=1`.
2. Recrear solo coordinador, reparador y reconciliador experimentales. Confirmar RF efectivo y ejecutar RF1.
3. Exportar evidencia y detener. Restaurar la misma instantánea base en otro juego de base/volúmenes equivalente para evitar interferencia.
4. Configurar RF=3, recrear los mismos tres servicios, confirmar el valor y publicar documentos nuevos equivalentes.
5. Comparar solo corridas equivalentes. El cambio global no modifica `target_replicas` de versiones previas.

Se recomiendan dos bases/volúmenes derivados de la misma instantánea (`yachayrepo_experiment_rf1` y `_rf3`) usados secuencialmente.

## Cliente, colocación y autorizaciones

Se prefiere un cliente independiente que no aloje coordinador, PostgreSQL ni nodos. Si solo está Angela-Dell, mantenerla como cliente en todas las corridas y registrar el sesgo potencial. La colocación actual prioriza la escuela, ordena secundarias por `node_id`, garantiza antiafinidad física y no considera utilización de almacenamiento; no se cambia en esta fase.

La Fase 9.2 requiere autorización para crear la base/usuario, desplegar en dispositivos físicos, abrir puertos, publicar el dataset, detener nodos reales, cambiar RF experimental, pausar servicios originales o eliminar datos. Nada de eso se realizó en 9.1.6.
