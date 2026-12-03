# Plan de despliegue, hotfix y recuperación

## Objetivo y estado de la decisión

Este plan cubre el apartado F de la consigna para la aplicación monolítica
FastAPI descrita en `docs/arquitectura.md`. La API, `login.html`, el catálogo,
la circulación, los informes y las recomendaciones se publican como una sola
unidad; PostgreSQL permanece administrado en Supabase, dentro del esquema
`biblioteca`.

> **Decisión pendiente:** todavía no se eligió el alojamiento de FastAPI. Antes
> del primer despliegue se debe confirmar proveedor, región, modalidad de
> despliegue, límites de conexiones, logs, gestión de secretos, health checks,
> estrategia de releases y capacidades de rollback, rolling release,
> blue/green o canary. Google Colab y la ejecución local fueron medios de
> verificación, no un alojamiento de producción.

El procedimiento no presupone una función que el proveedor aún no haya sido
confirmado que ofrece. Donde se mencionan snapshots, PITR, despliegues
inmutables o tráfico gradual, se debe comprobar primero su disponibilidad y
retención en los planes contratados de Supabase y del alojamiento elegido.

## Componentes y responsabilidades

| Componente | Responsabilidad operativa |
|---|---|
| FastAPI | Servir vista, archivos estáticos y API; validar JWT y permisos; ejecutar reglas y transacciones. |
| Supabase PostgreSQL | Persistir datos, restricciones, índices, grants y RLS del esquema `biblioteca`. |
| Rol administrativo de migración | Aplicar SQL versionado y comprobar esquema, roles, grants y políticas. No se usa para atender solicitudes. |
| `fastapi_app` | Conexión exclusiva de la aplicación, con `LOGIN`, sin privilegios elevados ni `BYPASSRLS`, y permisos mínimos. |
| GitHub Actions | Validar cada commit con PostgreSQL 17, pytest-cov y Bandit antes de promoverlo. No accede a Supabase. |

## Preparación del entorno FastAPI

### Requisitos

- artefacto construido desde un commit identificado de `main` cuyo workflow
  haya terminado correctamente;
- Python 3.12, según `.python-version`;
- dependencias reproducibles desde `uv.lock`, instaladas con
  `uv sync --locked --no-dev` para excluir herramientas de desarrollo;
- salida HTTPS pública y conectividad TLS desde el alojamiento hacia el
  endpoint PostgreSQL de Supabase;
- certificado CA disponible en el entorno cuando la conexión use
  `sslmode=verify-full`;
- logs de aplicación y plataforma sin contraseñas, URI de base ni JWT.

La imagen o artefacto debe incluir `src/tp_final/templates/login.html` y
`src/tp_final/static/`. Antes de promoverlo se comprueba que `GET /login`
entregue la vista y que sus recursos respondan sin errores.

### Variables y secretos

| Variable | Contenido | Tratamiento |
|---|---|---|
| `DATABASE_URL` | URI PostgreSQL de Supabase autenticada como `fastapi_app`, preferentemente mediante Session pooler y TLS verificado. | Secreto del alojamiento. No usar el rol de migración ni incluirla en imagen, logs o Git. |
| `JWT_SECRET` | Valor aleatorio de al menos 32 bytes para HS256. | Secreto estable compartido por todas las réplicas. Una rotación invalida los tokens existentes y requiere una ventana planificada. |
| `PORT` | Puerto asignado por el alojamiento. | Configuración de plataforma usada por el comando de inicio; no es una opción de negocio de la aplicación. |

`JWT_ALGORITHM` y `JWT_EXPIRATION_MINUTES` no se exponen actualmente como
variables: la versión vigente fija HS256 y 30 minutos. Si se decide hacerlos
configurables, se implementará y probará antes de documentarlos como secretos
o configuración de producción.

La contraseña de `fastapi_app` se asigna o rota por un canal seguro y no forma
parte de ninguna migración. La URI administrativa se entrega sólo al operador
durante la ventana de migración y nunca al proceso FastAPI.

### Construcción e inicio

Desde el commit aprobado:

```bash
uv sync --locked --no-dev
uv run uvicorn tp_final.api:create_app \
  --factory \
  --host 0.0.0.0 \
  --port "$PORT"
```

El script `uv run tp-final` vigente escucha en `127.0.0.1:8000` y es adecuado
para desarrollo local, no para un contenedor público. El comando del proveedor
debe usar `0.0.0.0` y su puerto asignado. La terminación TLS puede quedar en el
proxy del alojamiento; la URL visible para usuarios debe ser HTTPS.

No existe todavía un endpoint específico de salud. Para la primera versión,
`GET /login` puede comprobar vida y entrega del artefacto sin tocar datos. Si
el proveedor exige separar liveness de readiness, queda pendiente implementar
un endpoint que verifique el proceso y, de forma acotada, la base sin exponer
detalles internos.

## Migraciones en Supabase

### Cadena vigente

Los scripts ejecutables se aplican en este orden estricto:

1. `001_esquema_inicial.sql`: crea el esquema y las tablas base. No es
   repetible; en una base existente no se vuelve a ejecutar.
2. `003_fastapi_role_rls.sql`: crea o valida `fastapi_app`, concede el acceso
   inicial y habilita RLS.
3. `004_catalogo_role_rls.sql`: agrega permisos por columna y políticas del
   catálogo y el inventario.
4. `006_circulacion_role_rls.sql`: limita las escrituras de préstamos y sus
   transiciones.
5. `007_recomendaciones_role_rls.sql`: crea favoritos y sus políticas aisladas
   por cuenta.

`002_verificar_esquema.sql` es una verificación transaccional y
`005_diagnostico_isbn.sql` es un diagnóstico de sólo lectura. No son
migraciones ni alteran la numeración pendiente.

En una base nueva se aplica toda la cadena una vez. En el proyecto Supabase
existente se deben inventariar primero los objetos y migraciones ya aplicadas y
ejecutar sólo las pendientes. Como todavía no hay una tabla de control de
migraciones, el operador debe guardar en la evidencia de release los scripts,
el commit y la hora aplicados. Crear un historial automatizado de migraciones
queda como mejora posterior.

### Comprobaciones previas

Antes de ejecutar SQL:

1. identificar commit a desplegar y confirmar Pytest y Bandit verdes;
2. validar la cadena completa en PostgreSQL 17 desechable con
   `ON_ERROR_STOP=1` y `fastapi_app`;
3. comprobar que la migración es compatible tanto con la versión desplegada
   como con la nueva durante toda la ventana;
4. relevar `current_database()`, `current_user`, objetos esperados, versión de
   PostgreSQL, filas relevantes y migraciones ya aplicadas;
5. diagnosticar datos que puedan violar nuevas restricciones, incluidos
   registros inactivos;
6. confirmar backup o punto de recuperación, retención, RPO/RTO y procedimiento
   de restauración disponible en el plan de Supabase;
7. anunciar ventana de cambio, responsable, criterio de aborto y, si la
   migración puede bloquear o reescribir datos, modo de mantenimiento.

El rol de migración es el administrador PostgreSQL proporcionado por Supabase,
con los privilegios limitados pero suficientes para la cadena aprobada. Debe
ser distinto de `fastapi_app`. Se conecta con TLS y aplica cada archivo con
`psql -v ON_ERROR_STOP=1`; cada script ejecutable vigente usa una transacción.

### Comprobaciones posteriores

Antes de iniciar la nueva versión se verifica:

- presencia de tablas, índices, restricciones y secuencias esperadas;
- `fastapi_app` con `LOGIN`, `NOINHERIT`, `NOSUPERUSER`, `NOCREATEDB`,
  `NOCREATEROLE`, `NOREPLICATION` y `NOBYPASSRLS`;
- RLS habilitado y políticas esperadas en `pg_policies`;
- grants de tabla, secuencia y columnas comparados con las migraciones;
- conexión separada como `fastapi_app` con `current_user = 'fastapi_app'` y
  `row_security = on`;
- operaciones permitidas y rechazos esperados dentro de una transacción que
  termine en `ROLLBACK`;
- ausencia de locks prolongados, errores SQL y degradación anormal de
  conexiones.

La contraseña se asigna fuera de los scripts. FastAPI recibe después la URI de
`fastapi_app`; nunca se prueba la aplicación con el propietario del esquema,
porque ese rol no demuestra que RLS y los permisos mínimos funcionen.

Para cambios futuros se prefiere el patrón expandir–migrar–contraer: primero
agregar estructuras compatibles, luego desplegar código que soporte ambos
estados, completar datos y retirar lo anterior en otro release. Una eliminación
o cambio incompatible no se combina con el despliegue que empieza a usarlo.

## Despliegue y verificaciones funcionales

### Secuencia

1. Elegir el commit aprobado y registrar su SHA completo.
2. Crear un artefacto inmutable y configurar secretos sin copiarlos al
   repositorio.
3. Aplicar primero sólo las migraciones compatibles requeridas y ejecutar sus
   comprobaciones.
4. Desplegar FastAPI sin enviar tráfico, si el proveedor lo permite.
5. Ejecutar health check y smoke tests sobre la nueva instancia.
6. Habilitar tráfico de forma gradual si existe canary/blue-green; si no,
   usar una ventana breve y conservar lista la versión anterior.
7. Observar logs, latencia, respuestas 5xx y conexiones durante la ventana
   acordada; registrar resultado y cerrar el cambio.

### Smoke tests

Se usan cuentas de prueba identificables, sin registrar contraseñas ni tokens
en la evidencia:

1. `GET /login` responde `200`, carga HTML y recursos estáticos.
2. `POST /login` con credenciales válidas devuelve un `access_token`; una
   contraseña incorrecta devuelve `401` sin revelar si la cuenta existe.
3. `GET /catalogo` sin token devuelve `401`; con el Bearer anterior devuelve
   `200` y conserva el contrato de sólo lectura.
4. Con una cuenta vinculada, `GET /me/autores-favoritos` y
   `GET /me/recomendaciones` devuelven `200`. Una cuenta sin ficha devuelve
   `403` en rutas `/me`.
5. Dos cuentas de prueba consultadas consecutivamente no ven favoritos ajenos;
   esto comprueba que `biblioteca.id_user` queda local a cada transacción.
6. La recomendación refleja sólo libros disponibles y no duplica títulos que
   coinciden con varios autores.

Las verificaciones destructivas o de circulación se reservan a datos de prueba
controlados. Los tokens se conservan sólo en memoria, igual que en
`login.html`, y se descartan al terminar.

### Avanzar o abortar

Se avanza cuando:

- el SHA desplegado coincide con el aprobado y ambos jobs de CI están verdes;
- todas las migraciones previstas y comprobaciones de rol/RLS finalizan bien;
- los smoke tests anteriores pasan;
- no aparecen errores 5xx, fallos de autenticación inesperados, agotamiento de
  conexiones ni degradación fuera del umbral acordado con el proveedor.

Se detiene la promoción o se vuelve a la versión anterior ante un fallo de
migración, diferencia de esquema, pérdida de aislamiento, regresión de login,
catálogo o recomendaciones, incompatibilidad del artefacto o degradación
sostenida. Los umbrales numéricos de latencia, errores, RTO y RPO quedan
pendientes hasta elegir alojamiento y nivel de servicio.

## Hotfix de punta a punta

1. **Contener y registrar.** Identificar síntoma, impacto, hora, versión y SHA
   desplegado; preservar logs sanitizados y decidir si se limita tráfico o se
   vuelve inmediatamente a la versión anterior.
2. **Reproducir.** Partir del SHA desplegado, no de cambios locales posteriores.
   Reproducir el fallo con datos anonimizados en PostgreSQL 17 desechable y
   agregar una prueba enfocada que falle por la causa correcta.
3. **Corregir.** Crear una rama de hotfix desde ese SHA, aplicar el cambio
   mínimo y evitar refactorizaciones ajenas. Si necesita SQL, diseñar primero
   una migración compatible y su recuperación.
4. **Validar.** Ejecutar la prueba enfocada, la suite completa con
   `fastapi_app`, cobertura mínima del 80 %, Ruff, Bandit y
   `git diff --check`. Hacer push para que GitHub Actions ejecute ambos jobs.
5. **Identificar.** Revisar y fusionar el hotfix; anotar el nuevo SHA de `main`,
   el SHA anterior y los resultados de CI. Construir el artefacto sólo desde el
   nuevo commit.
6. **Redesplegar.** Aplicar una eventual migración con el procedimiento
   anterior, desplegar el artefacto inmutable y promoverlo de forma gradual si
   el alojamiento lo permite.
7. **Verificar y cerrar.** Repetir primero la prueba que reproducía el fallo y
   después los smoke tests. Observar métricas y logs, documentar el resultado y
   abrir una tarea posterior para la causa raíz. Si falla, ejecutar el plan de
   retorno aplicable.

## Retorno de aplicación y recuperación de base

### Volver sólo FastAPI

El rollback de aplicación consiste en redesplegar el artefacto inmutable del
SHA anterior conocido como sano, manteniendo `JWT_SECRET` y configuración
compatibles. Es válido cuando el esquema nuevo sigue siendo compatible con la
versión anterior. No se usa `git reset` sobre el repositorio compartido ni se
reconstruye una versión sin identificar su commit.

Si el proveedor ofrece blue/green, canary o revisiones, se conserva la revisión
anterior y se cambia el tráfico. Si sólo admite reemplazo, se guarda el
artefacto previo y se realiza el cambio en ventana de mantenimiento. Después
se repiten login, catálogo y recomendaciones y se observa la conexión a base.

Volver FastAPI **no** revierte una migración. Si la versión anterior requiere
columnas eliminadas o contratos cambiados, no se le envía tráfico hasta
recuperar compatibilidad.

### Recuperar PostgreSQL

Ante una migración incompatible:

1. detener nuevas escrituras o activar mantenimiento para acotar la pérdida;
2. preservar el estado y tomar un snapshot adicional antes de otra acción;
3. preferir una migración correctiva hacia adelante cuando conserve datos y
   sea más segura;
4. usar un script inverso sólo si fue escrito, revisado y ensayado con la
   migración original, y si no descarta datos necesarios;
5. si la corrección no es viable, restaurar el backup o punto temporal previo
   mediante la capacidad confirmada de Supabase, preferentemente en una
   instancia o rama separada;
6. validar integridad, conteos, restricciones, grants, RLS y smoke tests sobre
   la restauración antes de cambiar `DATABASE_URL` o promoverla;
7. reconciliar por un procedimiento aprobado las transacciones posteriores al
   punto restaurado. No se copian filas manualmente sin trazabilidad.

Una restauración puede cambiar endpoint, credenciales y certificados. Se
actualizan los secretos del alojamiento y se rotan credenciales expuestas antes
de desplegar la versión compatible. El RPO real determina qué datos posteriores
al backup podrían perderse; el RTO incluye restauración, validación y cambio de
tráfico. Ambos valores son decisiones pendientes del servicio contratado.

### Limitar el impacto

Hasta elegir alojamiento, se adoptan las medidas disponibles en cualquier
plataforma: cambios pequeños, backup previo, migraciones transaccionales,
`ON_ERROR_STOP`, compatibilidad hacia atrás, horario de bajo tráfico, monitoreo
y artefactos identificados por SHA. Una vez elegido el proveedor se completa
la matriz con:

- número y duración de revisiones conservadas;
- estrategia rolling, blue/green o canary y porcentaje inicial de tráfico;
- timeout, drenaje y cierre de conexiones SQLAlchemy;
- límites de réplicas y conexiones frente al Session pooler de Supabase;
- health checks, alertas, logs y procedimiento de mantenimiento;
- retención de backups/PITR y responsables autorizados para restaurar.

## Evidencia mínima de cada release

El registro de despliegue debe conservar: SHA y hora, responsable, resultados
de CI, migraciones aplicadas, backup o punto de recuperación, atributos de
`fastapi_app`, comprobación de RLS, smoke tests, decisión de avance y, si hubo
incidente, SHA de retorno y resultado del hotfix. No debe contener secretos,
URI completas, hashes de contraseña ni tokens JWT.
