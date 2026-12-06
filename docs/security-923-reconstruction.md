# Reconstrucción del despliegue físico para 9.2.3

## Incidencia de aplicación

El intento autorizado de rotación encontró conflictos de nombres: Compose intentó crear node-bio/node-phy en vez de adoptar los contenedores existentes. La recuperación Compose también encontró conflictos en los cuatro hosts; el paquete no debe considerarse un rollback ejecutable validado. Los seis nodos originales continuaron activos. Se restauró el .env central anterior, coordinador y monitor; se verificaron seis UP, cero déficits y las descargas de las versiones activas antes de reactivar reparador/reconciliador. El token comprometido sigue activo y la rotación permanece pendiente. Los env candidatos remotos contienen un token nuevo no aplicado; no deben usarse hasta resolver la adopción y el rollback. No afirmar autenticación nueva ni mantenimiento completo.

Las definiciones protegidas están en `experiments/backups/security-923/reconstructed/{bio-phy,math,chem-earth,cristian}/`. Cada carpeta contiene `compose.json`, un `.env` por nodo, `current-inspect.json`, `resolved.json` y `comparison.json`. Estos archivos permanecen ignorados por Git. Los directorios tienen permisos 0700 y los archivos con variables tienen permisos 0600.

Se contrastaron los inspect actuales con los respaldados: Image, Config, HostConfig y Mounts coinciden para los seis contenedores. Los nombres de servicios registrados coinciden con node-bio, node-phy, node-math, node-chem, node-earth y node-agro. Se conserva el proyecto yachayrepo-physical-lab.

## Configuración conservada

Se fijan las imágenes por su Image ID local y `pull_policy: never`. Se conservan command, entrypoint, environment, user, working directory, puertos, logging, restart policy, shm_size, IPC y healthcheck cuando existe. Agro tiene healthcheck; los otros cinco nodos no lo tienen y no se añade uno.

Los seis montajes son volúmenes locales con destino `/data` y escritura habilitada: `yachayrepo-physical-lab_bio`, `_phy`, `_math`, `_chem`, `_earth`, `_agro`. Se declararon externos y se comprobó su existencia en cada host. No hay bind mounts ni volúmenes anónimos en los inspect analizados. La red es la bridge predeterminada, preservada mediante `network_mode: bridge`.

Las referencias VolumesFrom apuntan a contenedores de respaldo históricos. Se sustituyen por montajes explícitos equivalentes; no deben reutilizarse esos nombres como dependencia de arranque. ConsoleSize, PID, timestamps e IP asignada son propiedades dinámicas. Las etiquetas de gestión Compose se regenerarán; se preservan las etiquetas ajenas a Compose.

## Validación y límite pendiente

Los cuatro Compose pasan `docker compose config`; los originales siguen activos. No se crearon contenedores ni volúmenes para validar.

Antes de aplicar debe completarse una comparación automática campo por campo entre `resolved.json` y el inspect: variables exactas, puertos IPv4/IPv6 efectivos, defaults de runtime runc, cgroup namespace privado, listas MaskedPaths/ReadonlyPaths y valores de seguridad heredados del daemon. Las definiciones aún no se consideran aprobadas para aplicación mientras esa comparación no cierre. No inferir equivalencia de seguridad solo porque ambos lados omitan opciones.

## Rollback preparado

No usar stop + rename + compose up como respaldo: el contenedor renombrado conserva etiquetas de proyecto/servicio y Compose puede localizarlo y recrearlo. Conservarlo por nombre no garantiza su supervivencia.

La recuperación debe usar el inspect protegido y una definición anterior con la misma imagen y environment original. Durante el mantenimiento, respaldar por host el Compose y env anterior como `rollback/`, validar su config y existencia de imágenes y volúmenes, y conservar sus hashes. Ante error, mantener reparador y reconciliador pausados, restaurar las variables originales en todos los nodos afectados y aplicar la definición original con `--pull never --no-build`. Nunca usar down -v. Después comprobar mounts, salud, autenticación y hashes antes de reactivar workers. Esta ruta de rollback está diseñada; su paquete ejecutable definitivo queda condicionado a cerrar la comparación pendiente.

## Plan de rotación (no ejecutado)

1. Confirmar equivalencia, respaldo SQL vigente y 33 copias verificadas; copiar definiciones protegidas a cada host y validar allí sin imprimir config.
2. Abrir mantenimiento: detener API para bloquear publicaciones y pausar los tres workers; PostgreSQL continúa operativo.
3. Generar token con fuente criptográfica y actualizar únicamente REPAIR_INTERNAL_TOKEN en los env protegidos centrales y remotos. Conservar STORAGE_INTERNAL_TOKEN y JWT.
4. Recrear los seis nodos con imágenes locales y volúmenes originales. Comparar inspect posterior con el anterior; la única diferencia funcional autorizada será el token.
5. Autenticación no destructiva: PUT /internal/repair con UUID inexistente, metadatos válidos y PDF deliberadamente inválido. El token anterior debe recibir 403 y el nuevo debe superar la autorización y recibir rechazo de contenido. Validar primero contra el código que esa ruta no persiste contenido inválido; si no se puede garantizar, reportar la limitación y no ejecutarla.
6. Recrear coordinador y monitor para coherencia de variables y levantar primero esos servicios. Esperar seis UP y cero déficits. Después recrear reparador y reconciliador con el token nuevo.
7. Verificar 33 SHA-256, diez descargas activas, 404 del documento borrado, tres hosts por versión y ausencia de excedentes/trabajos pendientes.

Tiempo de mantenimiento estimado: 5–15 minutos, condicionado a SSH, velocidad de red y verificación de archivos. Es una estimación, no una medición. No se autoriza la aplicación por este documento.
