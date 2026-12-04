# Bitácora de prompts

Registrá los intercambios que mejoren las respuestas de la IA mediante un refinamiento del pedido. La entrega final requiere tres casos reales. Al preparar el README, incorporá un resumen de los tres casos y enlazá esta bitácora.

## Caso 1 · Cierre del alcance de la biblioteca

- **Prompt original.** «ok, pasemos a etapa 2».
- **Respuesta inicial.** Definió roles, funciones y recomendaciones personalizadas.
- **Refinamiento real.** «algo más para etapa 2 antes de pasar a etapa 3?»
- **Cambio obtenido.** Precisó qué habilita una ficha de socio vinculada, qué datos necesita un catálogo vacío, qué entrega ofrece la interfaz y cómo se comportan las recomendaciones cuando no hay coincidencias. Además, incorporó un escenario completo desde la carga del ejemplar hasta la devolución.
- **Evidencia.** Estas precisiones quedaron plasmadas en RB-01 a RB-04, RB-10 y RB-18 a RB-20, además de sus casos de aceptación.
- **Validación humana.** El usuario indicó avanzar a la Etapa 3 después de recibir las precisiones.
- **Verificación posterior.** La revisión final comprobó que `docs/reglas_negocio.md` conserva RB-01 a RB-20 y que autenticación, permisos, catálogo y recomendaciones enlazan sus pruebas con esas reglas. La brecha inicialmente detectada en RB-02 se cerró con `GET /me/prestamos` y dos pruebas de integración sobre aislamiento e historial.

## Caso 2 · Refinamiento del plan de autenticación

- **Prompt original.** «Leé `AGENTS.md`, `docs/reglas_negocio.md`, `docs/arquitectura.md` y `sql/postgresql/001_esquema_inicial.sql`. Prepará `docs/plan_autenticacion.md` para implementar el registro y el login en FastAPI con PostgreSQL en Supabase.»
- **Respuesta inicial.** Propuso registro y login bajo `/auth`, Argon2id y un JWT de acceso corto, pero dejó pendientes la longitud de las contraseñas, el algoritmo y duración del token, el transporte del JWT y el procedimiento concurrente para vincular socios. Tampoco describía cómo reproducir y probar el RLS remoto.
- **Refinamiento real.** «Alineá las rutas con la consigna (`POST /register`, `POST /login` y `GET /login` para la vista), definí el flujo del token en memoria con carga del catálogo en la misma página, y agregá la actualización condicional y las pruebas de concurrencia para vincular socios. Documentá cómo reproducir el RLS ya aplicado en Supabase y cómo probar con el rol de FastAPI. Incorporá Argon2id, contraseñas de 15 a 128 caracteres y JWT HS256 de 30 minutos como decisiones propuestas para esta versión.»
- **Cambio obtenido.** Se fijaron los contratos de rutas, el token Bearer solo en memoria y la carga de `GET /catalogo` dentro de `login.html`. El plan incorporó una actualización condicional respaldada por la unicidad de `users.id_socio`, dos escenarios concurrentes, el inventario y reproducción del RLS y la verificación con un rol PostgreSQL sin privilegios de evasión. Argon2id, el intervalo de 15 a 128 caracteres y HS256 con vigencia de 30 minutos quedaron como propuestas explícitas.
- **Evidencia.** `docs/plan_autenticacion.md`, secciones «Registro público», «Inicio de sesión y emisión del JWT», «Cuenta de socio», «Flujo de login.html», «Reproducción y prueba de RLS en Supabase» y «Plan de pruebas»; reglas RB-01 a RB-04.
- **Validación humana.** El usuario definió las rutas y solicitó incorporar esas decisiones como propuestas para esta versión; su aprobación definitiva se realizará antes de implementar.
- **Verificación posterior.** `tests/test_auth_api.py` y `tests/test_permissions_and_links.py` comprobaron Argon2id, límites de contraseña, JSON en `/login`, JWT HS256 de 30 minutos, Bearer en Swagger, token inválido/vencido, permisos y las dos carreras de vinculación. Esos casos formaron parte de las 60 pruebas aprobadas por CI.

## Caso 3 · Refinamiento del plan de gestión del catálogo

- **Prompt original.** Se solicitó preparar el primer bloque de la Etapa 9 para gestionar libros y ejemplares, sin implementar ni migrar todavía, aplicando RB-03 y RB-05 a RB-10 e incluyendo contratos HTTP, baja lógica, coordinación futura con préstamos, análisis de RLS y pruebas.
- **Respuesta inicial.** `docs/plan_gestion_catalogo.md` propuso rutas, transacciones, bloqueos `libro → ejemplar`, permisos para `fastapi_app` y casos de prueba, pero dejó ocho decisiones pendientes: representación del ISBN, forma de autorías, homónimos, rango del año, operaciones bajo un libro inactivo, correcciones con historial, ampliación del catálogo y garantía de autor obligatorio.
- **Refinamiento real.** Se definió aceptar ISBN-10/13 y persistir ISBN-13, derivar el orden desde una lista de autores, admitir homónimos, limitar el año a 1–9999, precisar las operaciones de ejemplares bajo libros inactivos, mantener fijo `id_libro`, conservar `GET /catalogo`/`login.html` y garantizar autoría mediante servicio y transacción. También se pidió separar grants de `INSERT`/`UPDATE` y probar `FOR UPDATE` con `fastapi_app`.
- **Cambio obtenido.** El plan cerró las ocho decisiones, incorporó diagnóstico previo de ISBN inválidos y colisiones sobre filas activas e inactivas, rollback de altas/ediciones con autorías parciales, procedimiento de corrección de inventario, matriz RLS por columna y una prueba real de bloqueos con la futura migración 004. La carrera completa entre baja y préstamo se conservó para circulación.
- **Evidencia.** `docs/plan_gestion_catalogo.md`, secciones «Contratos propuestos», «Diagnóstico previo de ISBN existentes», «Transacciones e integridad», «Permisos y RLS», «Plan de pruebas» y «Decisiones cerradas en la revisión»; reglas RB-03 y RB-05 a RB-15.
- **Validación humana.** El usuario fijó explícitamente las ocho decisiones y mantuvo la implementación, las migraciones y Supabase fuera de este paso documental.
- **Verificación posterior.** `test_admin_catalog_api.py`, `test_inventory_api.py` y `test_circulation_api.py` comprobaron ISBN equivalente, autorías, rollback, códigos duplicados durante la baja, restauraciones, disponibilidad y concurrencia con PostgreSQL real. La suite final y GitHub Actions aprobaron esos escenarios.

## Registro técnico · Etapa 9.3, permisos de catálogo

- **Pedido.** Crear `sql/postgresql/004_catalogo_role_rls.sql` con grants por columna y políticas RLS reproducibles, conservar 003 y verificar la migración con el rol real `fastapi_app` en PostgreSQL desechable.
- **Cambio.** La 004 agrega las lecturas de `autor` y `libro_autor`; `INSERT` limitado por columna para editorial, autor, libro, autorías y ejemplares; `UPDATE` limitado para libro y ejemplar; `DELETE` sólo para reemplazar `libro_autor`; acceso a cinco secuencias; y políticas RLS con nombres explícitos. No incluye normalización de ISBN ni permisos de escritura sobre préstamos.
- **Verificación de migraciones.** En PostgreSQL 17.12 se aplicaron 001, 003 y 004 en orden con `ON_ERROR_STOP=1`; una segunda ejecución completa de 004 confirmó su repetibilidad.
- **Verificación positiva.** Una conexión TCP autenticada informó `current_user = fastapi_app`. Insertó editorial, dos autores, libro, dos autorías y ejemplar con IDs generados; actualizó metadatos, realizó baja/restauración lógica y reemplazó las autorías.
- **Verificación negativa.** PostgreSQL respondió `permission denied` para borrado físico de libro/ejemplar, modificación de `ejemplar.id_libro`, actualización de autor/editorial e `INSERT`, `UPDATE` y `DELETE` sobre `prestamo`.
- **Concurrencia.** Dos conexiones `fastapi_app` bloquearon libro y ejemplar en orden. La segunda permaneció esperando mientras la primera mantuvo `FOR UPDATE` y continuó al liberarse el bloqueo (`blocked=True`, aproximadamente 0,5 segundos).
- **Regresión.** La suite completa de Etapa 8 pasó contra la base ya migrada: 18 pruebas, cobertura total 92 %. Se conservó una advertencia de deprecación externa entre `fastapi.testclient` y `httpx`.
- **Alcance pendiente.** La aplicación de 004 en Supabase, la normalización/diagnóstico de ISBN y la API administrativa permanecen para pasos posteriores. La prueba completa concurrente baja–préstamo sigue reservada para circulación.

## Registro técnico · Etapa 9.4, diagnóstico de ISBN

- **Pedido.** Preparar una consulta de solo lectura para DBeaver que clasifique todos los ISBN de `biblioteca.libro`, valide sus dígitos de control, calcule ISBN-13 y detecte colisiones incluyendo libros inactivos.
- **Cambio.** `sql/postgresql/005_diagnostico_isbn.sql` devuelve una fila por libro con valor actual y compacto, formato detectado, validez del control, ISBN-13 resultante, clasificación, motivo, cantidad e IDs completos de la colisión y señal de revisión manual. Es un único `WITH ... SELECT`; no contiene DML ni DDL.
- **Verificación.** En PostgreSQL 17.12 se probaron `0-306-40615-2` y su equivalente `9780306406157` dado de baja, `9780306406158` con control inválido, `978-3-16-148410-0` con separadores y `9781861972712` canónico. La consulta produjo cinco filas: colisión `{1,2}` sobre `9780306406157`, dos normalizaciones, un inválido y dos ISBN-13 canónicos.
- **Interpretación.** Como se incluyen activos e inactivos, un resultado vacío significa que `biblioteca.libro` no tiene filas. Un catálogo sin problemas no queda vacío: muestra todos sus libros como `CANONICO`, sin colisiones ni revisión manual.
- **Alcance.** No se modificaron datos o esquema en Supabase. El saneamiento manual de inválidos/colisiones y la migración de normalización quedan para el paso posterior.

## Registro técnico · Etapa 9.5, primer bloque de la API administrativa

- **Estado previo en Supabase.** La migración 004 ya estaba aplicada y sus permisos se habían verificado con `fastapi_app`. La ejecución del diagnóstico de ISBN y un `COUNT(*)` sobre `biblioteca.libro` confirmaron que la tabla estaba vacía; por lo tanto, no hubo ISBN inválidos, normalizaciones ni colisiones que resolver antes de este bloque.
- **Pedido.** Implementar altas y búsquedas de autores y editoriales, más alta, listado, detalle y edición de libros, sin incorporar todavía bajas, restauraciones, ejemplares ni carga remota.
- **Cambio.** Se agregaron contratos, servicio y persistencia administrativa bajo `require_bibliotecario` (RB-03, RB-05 y RB-10). Una única función acepta ISBN-10/13 con espacios o guiones, valida el checksum y devuelve ISBN-13 canónico para altas, ediciones y filtros. El servicio deriva `orden_autoria` desde una lista de IDs única y no vacía, y confirma libro y autorías una sola vez.
- **Transacciones.** El alta inserta libro y asociaciones antes del único `commit`. La edición bloquea el libro con `FOR UPDATE`, actualiza sus datos y reemplaza `libro_autor` dentro de la misma transacción. Cualquier error revierte todas las escrituras; la unicidad del ISBN sigue incluyendo filas inactivas (RB-05 y RB-08).
- **Verificación local.** Se levantó PostgreSQL 17.12 en `/tmp`, se aplicaron 001, 003 y 004 con un administrador no superusuario con `CREATEROLE`, y FastAPI se conectó como `fastapi_app`. Pasaron las 15 pruebas específicas de permisos, homónimos, equivalencia y duplicación de ISBN, orden de autoría y rollback parcial de alta/edición. La suite completa pasó con 33 pruebas y cobertura total 91 %; sólo se conservó la advertencia externa de deprecación entre `fastapi.testclient` y `httpx`.
- **Alcance pendiente.** La baja y restauración de libros, la gestión de ejemplares y cualquier carga de datos en Supabase quedan para el bloque siguiente, como estaba previsto.

## Registro técnico · Etapa 9.6, inventario y baja lógica

- **Pedido.** Completar la API administrativa con alta, listado, detalle y edición de ejemplares; baja y restauración de libros y ejemplares; validación de préstamos pendientes; e integración con el catálogo, reutilizando la autorización y los permisos de la migración 004.
- **Rutas.** Se incorporaron `POST /admin/libros/{id_libro}/ejemplares`, `GET /admin/ejemplares`, `GET|PUT|DELETE /admin/ejemplares/{id_ejemplar}`, `POST /admin/ejemplares/{id_ejemplar}/restore`, `DELETE /admin/libros/{id_libro}` y `POST /admin/libros/{id_libro}/restore`. Todas dependen de `require_bibliotecario` (RB-03).
- **Reglas aplicadas.** El código de inventario permanece único durante la baja y `id_libro` no forma parte de la edición (RB-06 y RB-08). Las transiciones actualizan `is_active` y `deleted_at` juntas con hora de PostgreSQL, son idempotentes y no alteran el estado propio de los ejemplares al cambiar el libro. Bajo un libro inactivo se permiten consulta, edición y baja del ejemplar, pero se rechazan alta y restauración con `409`, incluso cuando el ejemplar ya estaba activo (RB-08, RB-09 y RB-15).
- **Transacciones y bloqueos.** Las operaciones resuelven y bloquean primero el libro y después el ejemplar. La baja de libro bloquea todos sus ejemplares por `id_ejemplar` ascendente. Antes de confirmar una baja se consulta `prestamo.fecha_devolucion IS NULL` dentro de la misma transacción; un pendiente produce `409`. La carrera completa con el futuro alta de préstamo permanece reservada para circulación (RB-07, RB-09, RB-11 y RB-12).
- **Verificación específica.** En PostgreSQL 17.12 desechable, con 001/003/004 aplicadas y FastAPI autenticado como `fastapi_app`, pasaron 7 pruebas de integración: permisos, CRUD y filtros, libro inmutable, código duplicado activo/inactivo, operaciones bajo libro inactivo, transiciones repetidas, preservación de estados, bloqueo por préstamo administrativo y secuencia de disponibilidad en `GET /catalogo`.
- **Regresión.** La suite completa pasó con 40 pruebas y cobertura total 89,23 %. `ruff check src tests` y `git diff --check` finalizaron sin errores. Se mantuvo únicamente la advertencia externa de deprecación entre `fastapi.testclient` y `httpx`.
- **Pendiente.** No se cargaron datos en Supabase. La prueba concurrente completa entre baja y alta de préstamo se mantiene para el bloque de circulación.

## Registro técnico · Etapa 9.7, verificación manual en Supabase

- **Alcance.** Se probó manualmente la API ya desplegada contra PostgreSQL en Supabase usando el libro `id_libro = 2` y el ejemplar `id_ejemplar = 3`, con la migración 004 y el rol `fastapi_app` vigentes.
- **Disponibilidad.** `GET /catalogo` reflejó el ejemplar operativo mientras libro y ejemplar estaban activos. Al dar de baja el ejemplar dejó de aportar disponibilidad y, al restaurarlo, la disponibilidad se volvió a evaluar sin cambiar el contrato del catálogo. La baja del libro lo quitó del catálogo y su restauración volvió a mostrarlo de acuerdo con el estado individual conservado del ejemplar (RB-07 a RB-09).
- **Baja lógica y restauración.** Las operaciones administrativas de baja y restauración funcionaron para el libro 2 y el ejemplar 3 sin borrado físico ni pérdida de sus relaciones. La transición del libro no reescribió el estado propio del ejemplar.
- **Verificación en DBeaver.** Después de cada baja se comprobó en las filas correspondientes `is_active = false` y `deleted_at` con fecha y hora; después de cada restauración se comprobó `is_active = true` y `deleted_at = NULL`. Los IDs 2 y 3 se conservaron durante todo el recorrido (RB-08 y RB-15).
- **Resultado.** La prueba manual confirmó en Supabase el mismo comportamiento validado localmente en 9.6 para disponibilidad, baja lógica, restauración y persistencia de `is_active/deleted_at`.

## Registro técnico · Circulación, plan cerrado y migración 006

- **Pedido.** Cerrar las decisiones de fecha y auditoría de la primera versión, y preparar permisos/RLS de circulación sin implementar todavía la API ni modificar Supabase.
- **Decisiones.** La zona operativa quedó fijada en `America/Argentina/Buenos_Aires`. El servidor asignará `fecha_prestamo` y `fecha_devolucion` con `CURRENT_DATE`; el alta sólo recibirá el vencimiento y la devolución sólo el ID de la ruta. La carga retroactiva y el registro separado del bibliotecario que recibe la devolución quedaron fuera de esta versión.
- **Migración.** Se confirmó `006_circulacion_role_rls.sql` después de 004 y del diagnóstico 005. La migración revoca escrituras previas sobre `prestamo`, concede `INSERT` únicamente sobre socio, ejemplar, bibliotecario, fecha de préstamo y ambos vencimientos, y `UPDATE` sólo sobre `fecha_devolucion`. RLS exige altas pendientes del día operativo, vencimientos válidos y una única transición de pendiente a devuelto en la fecha del servidor. No concede `DELETE` ni `UPDATE` sobre la secuencia.
- **Repetibilidad.** En PostgreSQL 17.12 desechable se aplicaron 001, 003, 004 y 006 con un administrador `CREATEROLE` no superusuario; 006 se ejecutó dos veces consecutivas sin error. La contraseña de prueba de `fastapi_app` se configuró por separado y no forma parte del SQL.
- **Verificación positiva.** Una conexión TCP autenticada informó `current_user = fastapi_app` y zona `America/Argentina/Buenos_Aires`. Insertó un préstamo pendiente y lo devolvió: el primer cierre produjo `UPDATE 1` y el segundo `UPDATE 0`, sin reescribir la fila.
- **Verificación negativa.** Un segundo pendiente para el mismo ejemplar fue rechazado por `uq_prestamo_ejemplar_pendiente`. PostgreSQL rechazó el borrado y los cambios de socio, ejemplar, vencimiento y bibliotecario por falta de privilegios; rechazó una devolución incluida en el alta por falta de privilegio de columna y un alta retroactiva por RLS.
- **Regresión de catálogo.** Los privilegios de 004 continuaron vigentes para altas y ediciones por columna, reemplazo de autorías y bloqueos `FOR UPDATE`; se ejecutaron un `INSERT` de editorial, un `UPDATE` de libro y un bloqueo dentro de una transacción revertida. El borrado físico de libro siguió sin permiso.
- **Alcance pendiente.** La API de préstamos/devoluciones y la aplicación de 006 en Supabase quedan para el paso posterior a la revisión de esta migración.

## Registro técnico · Implementación del bloque de circulación

- **Estado previo.** Las tres políticas aplicables a `prestamo` ya estaban verificadas en Supabase mediante la migración 006. La implementación y sus datos de prueba se mantuvieron en el repositorio y PostgreSQL local.
- **Rutas.** Se incorporaron `POST /admin/prestamos` y `POST /admin/prestamos/{id_prestamo}/devolucion`, ambas protegidas por `require_bibliotecario` (RB-03). El alta obtiene `id_bibliotecario` de la sesión, acepta socio, ejemplar y vencimiento; la devolución no recibe cuerpo.
- **Fecha operativa.** Las sesiones fijan `America/Argentina/Buenos_Aires` y la persistencia usa la misma expresión de fecha explícita que RLS 006 para préstamo y devolución. El vencimiento se valida contra esa fecha y ambos campos de vencimiento se guardan iguales (RB-13 y RB-14).
- **Transacciones.** El alta valida el socio y bloquea libro → ejemplar antes de releer actividad, estado físico y ausencia de pendientes. La devolución resuelve el ejemplar con una lectura simple, bloquea libro → ejemplar y ejecuta una actualización condicional sobre `fecha_devolucion IS NULL`. Si afecta cero filas, otra lectura simple distingue préstamo inexistente (`404`) de ya devuelto (`409`), sin inferir existencia desde un bloqueo sujeto a la política RLS de `UPDATE` (RB-07 y RB-11 a RB-15).
- **Pruebas específicas.** Pasaron 9 pruebas contra PostgreSQL 17.12 con conexiones de aplicación autenticadas como `fastapi_app`: permisos de cuenta común, contratos y validaciones, dos altas simultáneas, dos devoluciones simultáneas, disponibilidad en `GET /catalogo` y cuatro carreras baja–préstamo para libro/ejemplar en ambos órdenes. En cada carrera se verificó el estado final directamente en la base.
- **Regresión.** La suite completa pasó con 49 pruebas y cobertura total 89,76 % (`pytest --cov=tp_final --cov-fail-under=80`). `ruff check src tests` y `git diff --check` finalizaron sin errores. Se mantuvo una única advertencia externa de deprecación entre `fastapi.testclient` y `httpx`.

## Registro técnico · Prueba manual de circulación en Supabase

- **Datos.** La verificación manual utilizó el libro `id_libro = 2`, el ejemplar `id_ejemplar = 3` y la ficha `id_socio = 4`, con la migración 006 y el rol `fastapi_app` ya vigentes en Supabase.
- **Préstamo.** Un bibliotecario autenticado registró el préstamo para el socio 4 y el ejemplar 3. La fila conservó el libro asociado mediante el ejemplar, tomó el responsable desde la sesión y quedó pendiente con `fecha_devolucion = NULL`. `GET /catalogo` pasó a informar que el libro 2 no tenía ese ejemplar disponible (RB-03, RB-07 y RB-11 a RB-13).
- **Devolución.** La devolución completó la fecha operativa sin reemplazar socio, ejemplar, vencimiento ni bibliotecario. La fila permaneció como historial y `GET /catalogo` volvió a evaluar el ejemplar 3 como disponible. Un nuevo intento no reescribió la devolución (RB-14 y RB-15).
- **Verificación directa.** En DBeaver se comprobaron los vínculos con libro 2, ejemplar 3 y socio 4, la transición de pendiente a devuelto y la conservación de una única fila histórica. El recorrido confirmó en Supabase el comportamiento validado por las pruebas locales de circulación.

## Registro técnico · Informe de actividad por libro

- **Pedido.** Implementar `GET /admin/informes/actividad` con fechas obligatorias, extremos inclusivos, autorización de bibliotecario y la consulta analítica parametrizada prevista en el plan (RB-03, RB-16 y RB-17).
- **Implementación.** La ruta delega la validación del rango al servicio y la persistencia ejecuta un `JOIN` entre `prestamo`, `ejemplar` y `libro`, con `GROUP BY` por libro. Cuenta pendientes y devueltos según `fecha_prestamo`, no filtra actividad lógica y ordena por cantidad descendente, título ascendente e ID ascendente. Un rango invertido devuelve `422` y uno sin actividad devuelve `[]`.
- **Permisos.** No fue necesaria otra migración: las políticas y grants de lectura de 003 ya permiten a `fastapi_app` consultar las tres tablas, incluidas filas históricas activas e inactivas.
- **Pruebas específicas.** Pasaron 3 pruebas de integración contra PostgreSQL 17.12 con la aplicación autenticada como `fastapi_app`. Se cubrieron ambos extremos inclusivos, un préstamo fuera del rango, préstamos pendientes y devueltos, libro y ejemplar dados de baja, desempates por título e ID, rango vacío, parámetros obligatorios, rango invertido y cuenta común con `403`.
- **Regresión.** La suite completa pasó con 52 pruebas y cobertura total 90,10 %. `ruff check src tests` y `git diff --check` finalizaron sin errores. Se mantuvo únicamente la advertencia externa de deprecación entre `fastapi.testclient` y `httpx`.

## Registro técnico · Cierre de la Etapa 10 en Supabase

- **Prueba manual.** El informe `GET /admin/informes/actividad` se ejecutó contra Supabase para un rango que incluyó la fecha del préstamo ya devuelto usado en la verificación de circulación.
- **Resultado positivo.** La respuesta agrupó la actividad del libro para esa fecha, confirmando que el informe cuenta préstamos devueltos por `fecha_prestamo` y que los extremos del rango se aplican de forma inclusiva (RB-16 y RB-17).
- **Validación negativa.** Al enviar `fecha_desde` posterior a `fecha_hasta`, la API respondió `422 Unprocessable Entity`, sin ejecutar un informe con el rango invertido.
- **Cierre.** La prueba remota confirmó en Supabase los dos casos manuales previstos para cerrar la Etapa 10.

## Registro de planificación · Inicio de la Etapa 11

- **Pedido.** Diseñar, antes de implementar, la gestión de autores favoritos y las recomendaciones del socio según RB-02, RB-04, RB-07 y RB-18 a RB-20, incluyendo contratos HTTP, modelo relacional, aislamiento RLS, disponibilidad, popularidad y pruebas.
- **Propuesta.** `docs/plan_recomendaciones.md` define rutas bajo `/me`, obtiene siempre el socio de la cuenta autenticada, incorpora una relación única `socio_autor_favorito` y propone una futura migración 007 con privilegios mínimos y RLS ligada a un contexto de cuenta local a la transacción.
- **Recomendaciones.** El plan reutiliza el criterio de disponibilidad de `GET /catalogo`. Con favoritos elimina duplicados y ordena por título e ID; sin favoritos cuenta todo el historial mediante `LEFT JOIN`, incluye libros con cero préstamos y ordena por popularidad, título e ID.
- **Pruebas previstas.** Se documentaron aislamiento entre socios y conexiones, duplicados secuenciales y concurrentes, coincidencias por varios autores, transiciones reales de disponibilidad, ambos resultados vacíos y un recorrido manual con el socio 4.
- **Revisión pendiente.** Antes de implementar deben confirmarse la ruta de descubrimiento de autores para socios, la respuesta de un borrado repetido, la ausencia de historial de preferencias y la estrategia futura de paginación.

## Registro técnico · Etapa 11.2, favoritos y RLS

- **Decisiones cerradas.** Se confirmó `GET /autores` autenticado con búsqueda por nombre/apellido y paginación `limit=50`, máximo 100, más `offset=0`; el borrado de favoritos es idempotente con `204`; cada favorito vigente conserva `created_at` sin historial; favoritos y recomendaciones mantienen sus órdenes y no se paginan en este bloque.
- **Migración.** Se creó `sql/postgresql/007_recomendaciones_role_rls.sql`. La tabla `socio_autor_favorito` tiene PK compuesta socio–autor, FKs restrictivas y timestamp obligatorio por defecto. `fastapi_app` recibe `SELECT`, `INSERT` sólo sobre `id_socio/id_autor` y `DELETE`, sin `UPDATE` ni secuencia.
- **Identidad y RLS.** Las tres políticas resuelven el socio desde `users.id_socio` usando `biblioteca.id_user`, que FastAPI establecerá con `set_config(..., true)` a partir del `sub` del JWT validado y de la cuenta releída. El alcance local a la transacción impide que el contexto pase a otra solicitud al reutilizar una conexión.
- **Repetibilidad.** En PostgreSQL 17.12 desechable se aplicaron 001, 003, 004, 006 y 007; una segunda ejecución de 007 finalizó sin errores. La conexión de aplicación informó `current_user = fastapi_app`.
- **Aislamiento.** Dos cuentas vinculadas insertaron, listaron y borraron sus propios favoritos. Cada una vio sólo sus filas; un borrado dirigido a la asociación ajena afectó cero filas. Una cuenta sin vínculo y una sesión sin contexto vieron cero filas y no pudieron insertar.
- **Integridad y permisos.** En dos altas simultáneas de la misma pareja, la segunda esperó aproximadamente 3 segundos hasta el `COMMIT` de la primera, fue rechazada por `pk_socio_autor_favorito` y quedó una única asociación. `created_at` fue generado y no nulo. Un `UPDATE` directo fue rechazado por falta de permiso; se verificaron sólo las políticas de `SELECT`, `INSERT` y `DELETE`.
- **Pool y transacciones.** En una misma conexión física, después de `COMMIT` y después de `ROLLBACK`, `current_setting` quedó vacío y la siguiente transacción sin contexto no vio filas. Esto confirmó que el GUC local no hereda identidad entre solicitudes.
- **Pendiente.** Las rutas, modelos, servicios, consultas de recomendación y la aplicación de 007 en Supabase quedan para el paso posterior a la revisión de la migración.

## Registro técnico · Etapa 11.3, API de recomendaciones

- **Estado previo.** La migración 007 ya estaba aplicada en Supabase y sus políticas RLS de `SELECT`, `INSERT` y `DELETE` se habían verificado. La implementación y las pruebas usaron únicamente datos de PostgreSQL local.
- **Rutas.** Se implementaron `GET /autores`, `GET /me/autores-favoritos`, `POST /me/autores-favoritos/{id_autor}`, `DELETE /me/autores-favoritos/{id_autor}` y `GET /me/recomendaciones`. La consulta de autores requiere una cuenta autenticada; las cuatro rutas `/me` exigen una ficha vigente mediante `require_linked_socio` (RB-02, RB-04 y RB-18).
- **Contexto RLS.** `get_current_user` toma `id_user` del `sub` validado y relee la cuenta. Persistencia ejecuta `set_config('biblioteca.id_user', CAST(:id_user AS text), true)` con parámetro enlazado en la misma sesión y transacción que la consulta o escritura. Las lecturas terminan con el rollback de cierre y las escrituras con `commit`/`rollback`, por lo que el contexto local no pasa a otra solicitud.
- **Favoritos.** El alta comprueba la existencia del autor y traduce `pk_socio_autor_favorito` a `409`. El listado conserva apellido, nombre e ID. El borrado es idempotente con `204`, pero mantiene `404` para un autor inexistente. Ningún contrato acepta `id_socio` (RB-04 y RB-18).
- **Recomendaciones.** `GET /catalogo` y recomendaciones comparten una única expresión SQL de disponibilidad (RB-07). Con favoritos, la consulta usa autorías y `DISTINCT`, ordena por título/ID y devuelve el mensaje de RB-19 si no hay coincidencias disponibles. Sin favoritos, usa `LEFT JOIN` al historial, incluye conteo cero y ordena por cantidad, título e ID (RB-20).
- **Pruebas específicas.** `pytest -q tests/test_recommendations_api.py` pasó 8 pruebas con `fastapi_app`: búsqueda/paginación de autores, `403` sin vínculo, duplicado `409`, borrado repetido `204`, aislamiento entre dos socios, reutilización comprobada de una única conexión, libro con dos autores sin duplicación, popularidad con cero préstamos, préstamo/devolución y los dos resultados vacíos.
- **Regresión y calidad.** La suite completa pasó 60 pruebas con cobertura total 91,32 % (`pytest --cov=tp_final --cov-report=term-missing --cov-fail-under=80`). `ruff check src tests` y `git diff --check` finalizaron sin errores. Se mantuvo una advertencia externa de deprecación entre `fastapi.testclient` y `httpx`.
- **Swagger con socio 4.** Iniciar con `POST /login` usando la cuenta ya vinculada a `id_socio = 4`; copiar `access_token`; abrir **Authorize** y pegar sólo el token. Ejecutar `GET /autores` con `q`, elegir un `id_autor`, consultar `GET /me/autores-favoritos`, agregarlo con `POST /me/autores-favoritos/{id_autor}` y consultar `GET /me/recomendaciones`. Repetir el `POST` debe dar `409`; ejecutar dos veces el `DELETE` debe dar `204` ambas veces. Para observar cambios de disponibilidad, usar aparte un token de bibliotecario para prestar/devolver el último ejemplar coincidente y volver a consultar recomendaciones con el token del socio 4.
- **Pendiente.** Ejecutar ese recorrido manual de la API contra Supabase. No quedan cambios de esquema ni carga remota dentro de 11.3.

## Registro técnico · Etapa 12, suite integral y cobertura

- **Pedido.** Ejecutar la suite completa con cobertura sobre PostgreSQL local desechable, comprobar el umbral mínimo del 80 %, revisar los ejes funcionales acumulados y documentar un procedimiento independiente de Supabase. GitHub Actions queda expresamente reservado para la Etapa 13.
- **Base reproducible.** Se inicializó PostgreSQL 17 en un directorio temporal y se aplicaron, con `ON_ERROR_STOP=1`, `001_esquema_inicial.sql`, `003_fastapi_role_rls.sql`, `004_catalogo_role_rls.sql`, `006_circulacion_role_rls.sql` y `007_recomendaciones_role_rls.sql`, en ese orden. `002_verificar_esquema.sql` y `005_diagnostico_isbn.sql` se clasificaron correctamente como verificaciones auxiliares de sólo lectura, no como migraciones. La conexión de pruebas confirmó `current_user = fastapi_app` y `row_security = on`.
- **Comando y resultado.** `UV_CACHE_DIR=/tmp/uv-cache uv run pytest --cov=tp_final --cov-report=term-missing --cov-fail-under=80`, con `TEST_DATABASE_ADMIN_URL` y `TEST_DATABASE_URL` apuntando al clúster temporal, recolectó y aprobó 60 pruebas en 21,50 segundos: 60 pasaron, 0 fallaron y 0 se omitieron. No hubo omisiones que justificar. Se mantuvo una advertencia externa de deprecación de `fastapi.testclient`/`httpx`.
- **Cobertura.** `src/tp_final` alcanzó 91,32 % (1198 sentencias, 104 sin cubrir), por encima del mínimo en 11,32 puntos porcentuales. El umbral de pytest-cov se cumplió sin excepciones ni exclusiones nuevas.
- **Matriz revisada.** Autenticación cubre registro, login, JWT, token inválido/vencido, ausencia de credenciales y permisos `401/403`; catálogo cubre ISBN, autorías, duplicados, rollback, inventario, baja/restauración y disponibilidad; circulación cubre dos préstamos, bajas contra préstamos y dos devoluciones simultáneas con PostgreSQL real; informes cubren extremos inclusivos, historial, orden y rango vacío; recomendaciones cubren aislamiento RLS entre socios, reutilización de conexión, duplicados y cambios de disponibilidad. Las pruebas de `test_rls_role.py` confirman el rol real y sus restricciones.
- **Decisión sobre pruebas nuevas.** No se detectó un caso importante ausente dentro de los cinco ejes solicitados, por lo que no se agregó una prueba redundante ni se alteró comportamiento. RLS y concurrencia permanecieron en PostgreSQL real; los fixtures administrativos sólo prepararon datos.
- **Reproducción.** `README.md` documenta desde la creación del clúster temporal hasta las cinco migraciones, las dos URLs de prueba, pytest-cov, Ruff, `git diff --check` y la detención de PostgreSQL, sin credenciales ni dependencias de Supabase.

## Registro técnico · Etapa 13, integración continua y Bandit

- **Pedido.** Preparar un workflow para cada `push` con pytest-cov, PostgreSQL 17 y Bandit; mantener integración real con `fastapi_app`, auditar archivos sensibles y dejar GitHub Actions listo para revisión antes de publicar.
- **Workflow.** `.github/workflows/ci.yml` define permisos de sólo lectura y dos jobs independientes. `tests` levanta `postgres:17`, aplica 001, 003, 004, 006 y 007 como `ci_admin`, asigna fuera de las migraciones una contraseña efímera a `fastapi_app` y ejecuta pytest con el mínimo del 80 %. `security` ejecuta Bandit sobre `src/tp_final`. Ambos instalan Python desde `.python-version` y dependencias bloqueadas mediante `uv sync --locked --all-groups`; no usan Supabase.
- **Dependencias y seguridad.** Bandit 1.9.4 quedó declarado en el grupo de desarrollo y resuelto en `uv.lock`. Su primera ejecución detectó tres `assert` de producción, que se reemplazaron por validaciones explícitas. Los tres B608 restantes tienen confianza baja y corresponden a la composición de consultas con `AVAILABLE_BOOK_SQL`, una constante interna sin entrada del usuario; el control usa confianza mínima media, sin desactivar plugins ni agregar exclusiones `nosec`. El análisis final no informó hallazgos con esa política.
- **Simulación local de CI.** Se inicializó PostgreSQL 17 desechable, se creó `tp_final_test`, se aplicó la cadena completa y se probaron por TCP las URLs `ci_admin` y `fastapi_app` con credenciales exclusivas del clúster temporal. La suite recolectó 60 pruebas: 60 pasaron, 0 fallaron y 0 se omitieron; cobertura 91,09 % en 22,04 segundos. Las pruebas de RLS y concurrencia se ejecutaron, no se saltaron por configuración. Se conservó una advertencia externa de deprecación de `fastapi.testclient`/`httpx`.
- **Calidad local.** `bandit -r src/tp_final --confidence-level medium` finalizó sin hallazgos; `ruff check src tests`, la carga sintáctica del YAML y `git diff --check` finalizaron correctamente.
- **Archivos sensibles.** `.env` real continúa ignorado y no está versionado. `.gitignore` ahora cubre variantes `.env.*` —excepto la plantilla— y archivos `*.key`, `*.pem` y `*.crt`. Entre esos patrones, Git sólo sigue `.env.example`, que contiene marcadores y una advertencia para no versionar valores reales. Las claves visibles en el workflow son deliberadamente efímeras y sólo sirven al contenedor local del runner.
- **Pendiente remoto.** Falta publicar la rama y observar la primera ejecución real en GitHub Actions, incluida la disponibilidad de la imagen `postgres:17`, la instalación bloqueada por `setup-uv` y ambos checks del runner. No se realizó ningún push en este paso.

## Cierre de la Etapa 13 en GitHub Actions

- **Ejecución remota.** GitHub Actions ejecutó correctamente en `main` los jobs de Pytest con PostgreSQL 17 y Bandit correspondientes al commit `d387de1` (`Automatizar pruebas y análisis estático con GitHub Actions`). Quedó confirmada en el runner la automatización que antes se había simulado localmente.
- **Resultado.** Ambos controles terminaron con éxito, por lo que la Etapa 13 quedó cerrada con integración, cobertura, RLS y análisis estático activos en cada push.
- **Mantenimiento pendiente.** El runner mostró advertencias relacionadas con acciones que todavía usan Node.js 20. No bloquearon este workflow, pero se deben revisar y actualizar las versiones de las acciones cuando sus mantenedores publiquen o recomienden un runtime soportado, y volver a comprobar ambos jobs después del cambio.

## Registro de planificación · Etapa 14, despliegue y hotfix

- **Pedido.** Preparar el apartado F de la consigna con entorno, variables, despliegue FastAPI/Supabase, orden y control de migraciones, smoke tests, criterios de avance, hotfix completo y retorno diferenciado de aplicación y base.
- **Plan.** `docs/plan_despliegue.md` define una promoción por SHA inmutable, secretos externos, conexión TLS con `fastapi_app`, migraciones administrativas en orden 001/003/004/006/007, inventario previo, comprobación posterior de grants/RLS y pruebas de login, catálogo y recomendaciones.
- **Hotfix y recuperación.** El flujo parte del commit desplegado, reproduce el fallo, agrega una prueba, exige CI verde, identifica el nuevo SHA, redespliega y vuelve a verificar. El rollback de FastAPI reutiliza el artefacto sano anterior sólo si conserva compatibilidad; una migración incompatible requiere corrección hacia adelante, script inverso ensayado o restauración validada de Supabase.
- **Decisiones pendientes.** Aún se debe elegir el alojamiento de FastAPI y confirmar sus capacidades de releases, tráfico gradual, secretos, logs y health checks, además de RPO, RTO, retención de backups y PITR disponibles en el plan de Supabase. La etapa no ejecutó despliegues ni cambios remotos.

## Registro de cierre · Etapa 15, cotejo e informe final

- **Pedido.** Comparar el repositorio con la consigna punto por punto, verificar los tres prompts refinados, preparar el informe final y comprobar la visibilidad pública sin confundir planes con acciones ejecutadas.
- **Resultado.** `docs/informe_final.md` incorpora la matriz de cumplimiento, desarrollo, decisiones técnicas, uso de IA, resultados, limitaciones, enlace público y conclusión. `README.md` enlaza el repositorio, el informe, la arquitectura, las reglas y la bitácora.
- **Visibilidad verificada.** El 03/12/2026 la página del repositorio respondió HTTP 200 sin autenticación y la API pública de GitHub informó `private: false`, `visibility: public`, rama predeterminada `main`. La ejecución CI `47160834313` sobre el SHA completo `d387de1100f1cee61c005c0dbec791aae793653d` figuró `completed/success`.
- **Trazabilidad de IA.** Los Casos 1–3 ya mostraban prompt, refinamiento, cambio y evidencia; se añadió a cada uno la verificación posterior concreta mediante reglas, archivos de pruebas y CI.
- **Pendientes detectados.** La consulta pública confirmó después que `main` ya incluye el commit `2c22e39` de Etapa 14; falta publicar este cierre de Etapa 15, ejecutar y registrar Colab, confirmar o implementar el historial del socio declarado por RB-02 y completar la prueba manual de recomendaciones en Supabase. El alojamiento de FastAPI continúa como decisión pendiente del plan, no como despliegue ejecutado.

## Cierre funcional de la Etapa 15 · historial del socio

- **Pedido y reglas.** Se cerró el pendiente de RB-02, RB-04 y RB-15 mediante `GET /me/prestamos`. La ruta reutiliza `require_linked_socio`; una cuenta autenticada sin ficha vinculada recibe `403` y una solicitud sin token recibe `401`.
- **Contrato y persistencia.** La respuesta incluye `id_prestamo`, título y fechas de préstamo, vencimiento actual y devolución. `CirculationRepository` filtra por el `id_socio` obtenido de la dependencia, une `prestamo`, `ejemplar` y `libro` sin condiciones de actividad lógica e incluye pendientes y devueltos. El orden es `fecha_prestamo DESC, id_prestamo DESC`; sin filas devuelve `[]`. Los grants de lectura de 003 ya cubrían las tres tablas, por lo que no se agregó una migración.
- **Pruebas específicas.** En PostgreSQL 17.12 desechable se aplicaron 001, 003, 004, 006 y 007. La conexión de aplicación confirmó `current_user = fastapi_app` y `row_security = on`. `pytest -q tests/test_member_loan_history_api.py` aprobó 2 pruebas: aislamiento entre dos socios, historial pendiente/devuelto, orden por ID ante empate de fecha, respuesta vacía, `403` sin vínculo y conservación del título después de dar de baja ejemplar y libro.
- **Regresión.** La suite completa aprobó 62 pruebas, sin fallos ni omisiones, en 22,85 segundos. La cobertura fue 91,13 % sobre `src/tp_final`, por encima del umbral del 80 %. Se mantuvo una advertencia externa de deprecación de `fastapi.testclient`/`httpx`.
- **Google Colab y Supabase.** Ya se había confirmado desde Colab el commit `2c22e399ef7d0d843b740a05016a1bfe1dd1567c`: FastAPI se conectó a Supabase con `fastapi_app`, y `POST /login` y `GET /catalogo` respondieron HTTP `200`; el catálogo incluyó el libro de prueba.

## Cierre documental de la entrega

- **Publicación verificada.** La API pública de GitHub confirmó el commit `e9d8d6634e7403197ef7d3fcac9301b048debbd4` en `main`, con el mensaje `feat: agregar historial de préstamos del socio autenticado`. Ese commit incorpora la ruta, sus pruebas y el cierre funcional anterior.
- **Actions del mismo SHA.** La consulta pública de corridas filtrada por ese SHA devolvió cero resultados. Por lo tanto, no existe un enlace directo verificable ni se atribuyen resultados remotos de Pytest o Bandit a `e9d8d663…`. La corrida exitosa inmediatamente anterior pertenece a `b9d75b5dc276997389113775029ac2bf0b81bae2` y no reemplaza esa evidencia faltante.
- **Documentación de entrega.** Se contrastaron el README, `.env.example`, `src/tp_final/config.py`, `pyproject.toml`, `.python-version`, la cadena SQL y el punto de entrada. El README ahora incluye el recorrido desde un clon nuevo y enlaces relativos al informe, al diagrama Mermaid, a la bitácora y al plan de despliegue/hotfix/rollback.

## Revisión de type hints y contratos de funciones

- **Pedido.** Revisar todas las funciones de la aplicación Python y completar
  sus anotaciones de tipos y sus contratos con precondiciones y
  postcondiciones, sin alterar las reglas funcionales ya validadas.
- **Alcance y reglas.** Se auditó `src/tp_final` completo. Los contratos
  describen las validaciones, efectos transaccionales, aislamiento RLS y
  resultados de las funciones que implementan RB-01 a RB-20. Los casos de
  prueba se conservaron como especificaciones ejecutables y no se modificó su
  comportamiento.
- **Resultado.** Las 155 funciones y métodos de producción tienen anotaciones
  en todos sus parámetros y retornos, además de docstrings con secciones
  explícitas `Precondiciones:` y `Postcondiciones:`. Se completó el único tipo
  ausente: la expresión SQL de fecha operativa de circulación ahora retorna
  `ColumnElement[date]`.
- **Verificación.** Un análisis AST local informó cero funciones incompletas en
  `src/tp_final`; `ruff check src tests`, la compilación de los módulos y
  `git diff --check` finalizaron sin errores. La ejecución local de `pytest -q`
  recolectó las 62 pruebas, pero las omitió porque en esta sesión no había una
  instancia configurada mediante `TEST_DATABASE_ADMIN_URL` y
  `TEST_DATABASE_URL`; la última ejecución integral documentada con PostgreSQL
  real sigue siendo 62 aprobadas, 0 fallidas y 0 omitidas.
