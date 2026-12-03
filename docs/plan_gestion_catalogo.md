# Etapa 9 · Plan de gestión de libros y ejemplares

## Estado y alcance

Este documento define el primer bloque de la Etapa 9 antes de escribir código. El alcance es la gestión administrativa de libros y ejemplares, las altas y consultas auxiliares de autores y editoriales, su integración con `GET /catalogo` y la preparación de permisos PostgreSQL/RLS. Se apoya en RB-03 y RB-05 a RB-10, en la arquitectura **ruta → servicio → persistencia** y en las migraciones 001 a 003.

La Etapa 8 ya aporta autenticación JWT, `get_current_user`, `require_bibliotecario`, el catálogo de solo lectura y una conexión con el rol `fastapi_app`. Las ocho decisiones de negocio que estaban abiertas fueron cerradas en la revisión de este plan. En este paso no se implementan rutas ni modelos, no se crean migraciones y no se modifica Supabase.

## Revisión de reglas, esquema e implementación vigente

| Regla | Evidencia actual | Estado | Ajuste propuesto |
|---|---|---|---|
| RB-03 | `require_bibliotecario` relee `users.id_bibliotecario` en cada solicitud y devuelve `403` si falta. | cumple | Reutilizar esa dependencia en todas las rutas administrativas de este bloque. El identificador de bibliotecario no vendrá del cliente. |
| RB-05 | `libro.isbn` es `NOT NULL UNIQUE`; `id_editorial` es una FK obligatoria. `libro_autor` impide repetir autor y orden dentro de un libro y exige orden positivo. | brecha | Canonizar todo ISBN válido a ISBN-13. Recibir una lista ordenada y no vacía de IDs de autores, derivar el orden y guardar libro y autorías en una transacción con pruebas de rollback. |
| RB-06 | `ejemplar.codigo_inventario` es `NOT NULL UNIQUE`; la FK a libro es obligatoria y `chk_ejemplar_estado` admite sólo `operativo` y `en_reparacion`. | cumple | Validar el mismo vocabulario en Pydantic y traducir las restricciones de PostgreSQL a errores estables. |
| RB-07 | `CatalogRepository` filtra libros activos y calcula disponibilidad con ejemplar activo, operativo y sin préstamo pendiente. | cumple | Mantener una sola definición de disponibilidad y hacer que las altas, ediciones, bajas y restauraciones se reflejen en la misma consulta. |
| RB-08 | ISBN y código son únicos sin condición por actividad. `chk_libro_baja` y `chk_ejemplar_baja` vinculan `is_active` con `deleted_at`. | cumple | Actualizar ambos campos juntos y conservar las filas; nunca liberar claves naturales mediante borrado físico. |
| RB-09 | Existen `prestamo.fecha_devolucion` y el índice de pendientes, pero ninguna restricción actual bloquea la baja con un préstamo abierto ni la restauración del ejemplar bajo un libro inactivo. | brecha | Aplicar esas precondiciones en servicios transaccionales y coordinar sus bloqueos con el futuro servicio de préstamos. |
| RB-10 | Existen `autor` y `editorial`, pero la API no permite crearlos/consultarlos. La migración 003 tampoco permite que `fastapi_app` consulte `autor` o `libro_autor`. | brecha | Incorporar altas y consultas administrativas, y ampliar grants y políticas mediante una migración posterior. No incluir baja, restauración ni edición de estas entidades. |

Los modelos SQLAlchemy actuales sólo representan `Libro`, no `Ejemplar`, `Autor` ni `LibroAutor`, y `CatalogRepository` usa SQL textual. En la implementación siguiente se completará la capa de persistencia sin trasladar reglas de negocio a las rutas.

## Criterios generales de la API

- Todas las rutas de este bloque son privadas. Las administrativas dependen de `require_bibliotecario` (RB-03); `GET /catalogo` conserva `get_current_user` para cualquier cuenta autenticada.
- Token ausente, inválido o vencido: `401 Unauthorized` con `WWW-Authenticate: Bearer`. Cuenta autenticada sin vínculo de bibliotecario: `403 Forbidden`.
- Entradas mal formadas, identificadores no positivos, listas vacías o valores fuera de longitud/rango: `422 Unprocessable Entity`.
- Recurso principal o referencia inexistente: `404 Not Found`. Conflictos de unicidad o de estado de negocio: `409 Conflict`.
- Las respuestas nunca exponen información de cuentas ni hashes. Los timestamps se serializan en ISO 8601 con zona horaria.
- Las listas administrativas se ordenan de forma estable y aceptan `limit` (propuesta: 1 a 100, valor 50) y `offset` (desde 0). Los filtros se envían como parámetros, nunca se interpolan en SQL.

## Contratos propuestos

### Autores y editoriales auxiliares

RB-05 exige referencias existentes y RB-10 permite al bibliotecario crearlas y consultarlas. Sin estas rutas no se puede cargar el primer libro de un catálogo vacío.

| Método y ruta | Entrada | Respuesta de éxito | Errores específicos |
|---|---|---|---|
| `POST /admin/autores` | JSON `nombre` (1–80) y `apellido` (1–80), recortados en los extremos. | `201` con `id_autor`, `nombre`, `apellido`. Se admiten homónimos. | Los nombres repetidos no producen conflicto. |
| `GET /admin/autores` | Query opcional `q`, `limit`, `offset`. | `200` con autores ordenados por apellido, nombre e identificador. | `422` por paginación inválida. |
| `POST /admin/editoriales` | JSON `nombre` (1–120), recortado en los extremos. | `201` con `id_editorial` y `nombre`. Se admiten homónimos. | Los nombres repetidos no producen conflicto. |
| `GET /admin/editoriales` | Query opcional `q`, `limit`, `offset`. | `200` con editoriales ordenadas por nombre e identificador. | `422` por paginación inválida. |

No se proponen `PUT`, `DELETE` ni restauración para autores/editoriales porque RB-10 los deja fuera de la primera versión. Las búsquedas deben escapar los comodines de `ILIKE` o usar parámetros con una regla documentada. La interfaz ofrecerá esa búsqueda antes del alta para favorecer la reutilización de fichas, pero autores o editoriales con el mismo nombre son válidos; la deduplicación queda fuera de este bloque.

### Libros

La entrada completa para crear o reemplazar los datos editables de un libro será:

```json
{
  "titulo": "Ficciones",
  "isbn": "9789507314988",
  "anio_publicacion": 1944,
  "id_editorial": 3,
  "autores": [8, 11]
}
```

`titulo` tendrá 1–200 caracteres; `anio_publicacion` será opcional y, si está presente, será un entero de 1 a 9999; la editorial debe existir. `autores` es una lista ordenada con al menos un ID positivo y sin repeticiones. El servicio deriva `orden_autoria` por posición, comenzando en 1, por lo que el cliente no puede enviar órdenes inconsistentes (RB-05).

El campo `isbn` acepta ISBN-10 o ISBN-13, con espacios o guiones como separadores. El servicio elimina separadores, normaliza `x` a `X` en el dígito de control de ISBN-10 y valida el checksum correspondiente. Un ISBN-10 válido se convierte con prefijo `978` y un nuevo dígito de control; un ISBN-13 válido se conserva sin separadores. La base siempre persiste exactamente 13 dígitos. Un valor con forma o checksum inválido recibe `422`. El filtro `isbn` de `GET /admin/libros` aplica exactamente la misma normalización y consulta por el ISBN-13 canónico; un filtro inválido también recibe `422`.

| Método y ruta | Comportamiento | Respuesta de éxito | Errores específicos |
|---|---|---|---|
| `POST /admin/libros` | Crea el libro activo y todas sus autorías en una transacción. No admite `is_active`, `deleted_at` ni órdenes de autoría del cliente. | `201` con el libro administrativo completo y el ISBN-13 canónico. | `404` editorial/autor inexistente; `409` ISBN canónico usado, incluso por un libro inactivo; `422` ISBN, año o lista de autores inválidos. |
| `GET /admin/libros` | Lista activos e inactivos. Filtros propuestos: `is_active`, `isbn`, `q`, `id_editorial`, `limit`, `offset`. | `200` con resumen, autores ordenados, actividad y baja. | `422` por filtros inválidos. |
| `GET /admin/libros/{id_libro}` | Obtiene un libro con editorial y autorías, aunque esté inactivo. | `200` con el recurso completo. | `404` si no existe. |
| `PUT /admin/libros/{id_libro}` | Reemplaza en conjunto los datos editables y las autorías. No cambia actividad. | `200` con el recurso actualizado. | `404` por libro o referencia inexistente; `409` por ISBN canónico usado; `422` por ISBN, año o autores inválidos. |
| `DELETE /admin/libros/{id_libro}` | Realiza baja lógica, nunca `DELETE` SQL. | `204`; repetir la baja es idempotente y no altera el primer `deleted_at`. | `404` si no existe; `409` si algún ejemplar tiene préstamo pendiente. |
| `POST /admin/libros/{id_libro}/restore` | Restaura el libro sin cambiar el estado propio de sus ejemplares (RB-09). | `200` con el recurso; si ya estaba activo devuelve su estado actual sin reescribirlo. | `404` si no existe. |

La respuesta administrativa contiene `id_libro`, `titulo`, el `isbn` canónico de 13 dígitos, `anio_publicacion`, una editorial `{id_editorial, nombre}`, autores ordenados con su `orden_autoria` derivado, `is_active` y `deleted_at`. El ISBN no se puede reutilizar mientras la fila original esté inactiva (RB-08).

### Diagnóstico previo de ISBN existentes

Antes de una migración que normalice datos se ejecutará una consulta o script de diagnóstico, sin modificar filas, sobre **todos** los libros activos e inactivos:

1. clasificar cada valor actual como ISBN-10 válido, ISBN-13 válido o inválido mediante su dígito de control;
2. calcular el ISBN-13 canónico para cada valor válido;
3. informar los inválidos con `id_libro`, valor original, `is_active` y `deleted_at`;
4. agrupar por ISBN-13 canónico e informar toda colisión con los mismos datos de cada fila.

La restricción única actual puede admitir dos representaciones equivalentes —por ejemplo, ISBN-10 frente a su ISBN-13 o ISBN-13 con separadores diferentes—. Por eso la normalización no se ejecutará si existe un inválido o una colisión. Los inválidos se corrigen con información bibliográfica confiable; cada colisión, incluso entre una fila activa y una inactiva o entre dos inactivas, requiere revisión manual para decidir qué registro representa cada obra. La migración no fusionará, dará de baja ni eliminará libros automáticamente. Después del saneamiento, el índice único existente protegerá el ISBN-13 persistido (RB-05 y RB-08).

### Ejemplares

La creación usa `POST /admin/libros/{id_libro}/ejemplares`, con este cuerpo:

```json
{
  "codigo_inventario": "INV-000123",
  "fecha_incorporacion": "2026-11-29",
  "estado": "operativo"
}
```

El código tendrá 1–40 caracteres; la fecha es obligatoria; `estado` es el enum `operativo | en_reparacion` (RB-06). `id_libro`, `is_active` y `deleted_at` no son elegibles por el cliente. Bajo un libro inactivo se permite consultar, editar y dar de baja ejemplares si se cumplen las validaciones propias de cada operación; se rechazan tanto el alta como la restauración con `409`.

| Método y ruta | Comportamiento | Respuesta de éxito | Errores específicos |
|---|---|---|---|
| `POST /admin/libros/{id_libro}/ejemplares` | Crea un ejemplar activo del libro indicado. | `201` con el ejemplar completo. | `404` libro inexistente; `409` código usado aun por un ejemplar inactivo o libro inactivo; `422` estado/fecha inválidos. |
| `GET /admin/ejemplares` | Lista activos e inactivos. Filtros: `id_libro`, `is_active`, `estado`, `codigo_inventario`, `limit`, `offset`. | `200`, ordenado por código e identificador. | `422` por filtros inválidos. |
| `GET /admin/ejemplares/{id_ejemplar}` | Obtiene el ejemplar y un resumen de su libro, aunque alguno esté inactivo. | `200`. | `404` si no existe. |
| `PUT /admin/ejemplares/{id_ejemplar}` | Reemplaza `codigo_inventario`, `fecha_incorporacion` y `estado`, incluso si tiene historial o su libro está inactivo; no permite reasignar el libro ni cambiar actividad. | `200`. | `404` si no existe; `409` por código usado; `422` por estado/fecha inválidos. |
| `DELETE /admin/ejemplares/{id_ejemplar}` | Realiza baja lógica aunque el libro ya esté inactivo. | `204`; repetirla conserva el primer `deleted_at`. | `404` si no existe; `409` si tiene préstamo pendiente. |
| `POST /admin/ejemplares/{id_ejemplar}/restore` | Bloquea y verifica primero el libro, antes de considerar si el ejemplar ya estaba activo. | `200` con el recurso; si libro y ejemplar ya estaban activos devuelve el estado actual. | `404` si no existe; `409` siempre que su libro esté inactivo, incluso si el ejemplar ya figura activo. |

La respuesta contiene `id_ejemplar`, resumen del libro, código, fecha, estado físico, `is_active` y `deleted_at`. Código, fecha y estado físico se pueden corregir aunque exista historial; `id_libro` permanece inmutable para no alterar el significado de préstamos previos (RB-09 y RB-15).

Si un ejemplar se cargó bajo el libro equivocado, el procedimiento es: bloquear y revisar la fila; rechazar la corrección si tiene un préstamo pendiente; dar de baja lógica el ejemplar erróneo; crear otro bajo el libro correcto con un **nuevo** código de inventario; y conservar la fila original y su historial. El código anterior no se reutiliza porque RB-08 mantiene su unicidad durante la baja. Si la institución necesita conservar el mismo código físico, deberá asignar una etiqueta nueva; reutilizarlo, reasignar `id_libro` o fusionar historiales requiere una corrección administrativa extraordinaria fuera de este bloque y una revisión explícita de RB-08/RB-15.

## Integración con `GET /catalogo`

`GET /catalogo` mantiene su contrato de autorización: cualquier cuenta con JWT válido puede consultarlo, sin requerir ficha de socio (RB-01 y RB-03). Las nuevas rutas administrativas no reemplazan esa vista.

- Un libro recién creado aparece activo aunque tenga cero ejemplares, con `disponible = false` (RB-06 y RB-07).
- La disponibilidad pasa a verdadera si existe al menos un ejemplar activo, operativo y sin préstamo pendiente. Un ejemplar en reparación nunca la aporta (RB-06 y RB-07).
- La baja del libro lo quita completamente. La baja de un ejemplar sólo cambia la disponibilidad si era el último disponible. Restaurar vuelve a evaluar las condiciones, sin asumir disponibilidad (RB-07 a RB-09).
- La consulta actual ya cumple esos filtros. Debe evitarse duplicar esa lógica en el servicio de escritura; tras confirmar una transacción, la siguiente lectura calcula el estado vigente.
- En este bloque se conserva exactamente el contrato actual de `CatalogItem` (`id_libro`, `titulo`, `isbn`, `editorial`, `disponible`) y no se modifica `login.html`. La gestión administrativa devuelve autorías, pero el catálogo general no agrega campos.

Las pruebas de integración consultarán `GET /catalogo` después de cada escritura: alta de libro sin ejemplares (`disponible=false`), alta de ejemplar operativo (`true`), cambio a `en_reparacion` (`false` si era el último disponible), vuelta a `operativo` (`true`), baja del ejemplar (`false`), restauración (`true` si no hay préstamo) y baja/restauración del libro (desaparece/reaparece con disponibilidad recalculada). También se probará que editar un ejemplar bajo un libro inactivo no vuelve visible el libro (RB-06 a RB-09).

## Transacciones e integridad

### Alta y edición de un libro con autorías

Se usará una única transacción PostgreSQL con aislamiento `READ COMMITTED`, administrada por el servicio:

1. Resolver y validar la editorial y todos los autores mediante consultas parametrizadas. Validar en memoria que la lista ordenada tenga al menos un ID y que no haya IDs repetidos; enumerarla desde 1 para construir `orden_autoria`.
2. En alta, insertar `libro`, hacer `flush` para obtener `id_libro` e insertar todas las filas de `libro_autor`. Confirmar una sola vez. Si falla una autoría o la unicidad del ISBN, hacer rollback y no dejar un libro sin autores.
3. En edición, bloquear el libro con `SELECT ... FOR UPDATE`, validar referencias, actualizar sus campos, borrar sus asociaciones `libro_autor` e insertar la lista completa nueva dentro de la misma transacción. Nunca confirmar entre el borrado y la reposición.
4. Traducir únicamente las restricciones conocidas (`libro_isbn_key`, `uq_libro_autor`, `uq_libro_autor_orden`) a `409`/`422`; no ocultar otros errores como si fueran duplicados.

La garantía “al menos un autor” no puede expresarse con un `CHECK` de fila. Para este bloque queda decidido garantizarla en el servicio y en una única transacción, sin agregar un trigger. Las pruebas inyectarán un fallo después de escribir parte de las autorías: en alta deben desaparecer tanto el libro como sus asociaciones; en edición deben recuperarse los campos y la lista de autores anteriores, sin un estado intermedio observable.

### Baja y restauración

Las transiciones escriben los dos campos de RB-08 de forma atómica y toman la hora del servidor PostgreSQL:

```sql
UPDATE biblioteca.libro
SET is_active = FALSE, deleted_at = CURRENT_TIMESTAMP
WHERE id_libro = :id_libro AND is_active = TRUE;

UPDATE biblioteca.libro
SET is_active = TRUE, deleted_at = NULL
WHERE id_libro = :id_libro AND is_active = FALSE;
```

El patrón equivalente se aplica a `ejemplar`. El servicio distingue inexistencia de estado ya alcanzado sin reescribir `deleted_at`. Los `CHECK` existentes son la última garantía de que no aparezca `is_active = false` sin fecha, ni activo con fecha. No se concede `DELETE` sobre `libro` ni `ejemplar` al rol de aplicación.

Antes de la baja de un ejemplar se bloquean su libro y luego el ejemplar; se consulta `prestamo WHERE id_ejemplar = :id AND fecha_devolucion IS NULL`. Si existe, se revierte y responde `409` (RB-09). El libro puede estar inactivo. Para un libro se bloquea primero el libro y después todos sus ejemplares en orden ascendente de identificador; una sola consulta verifica préstamos pendientes y sólo entonces se actualiza el libro. La restauración del ejemplar bloquea y valida primero el libro y responde `409` si está inactivo, aun cuando el ejemplar ya estuviera activo; sólo después evalúa el estado propio del ejemplar (RB-09).

### Coordinación con el futuro préstamo

La baja y el alta de préstamos deben compartir este orden global de bloqueos: **libro → ejemplar**, siempre por identificador ascendente cuando haya varios. El futuro servicio de préstamo deberá:

1. abrir una transacción;
2. bloquear el libro y el ejemplar con `FOR UPDATE`;
3. volver a comprobar libro/ejemplar activos, estado `operativo` y ausencia de préstamo pendiente;
4. insertar el préstamo y confirmar.

Así, si el préstamo obtiene primero los bloqueos, la baja espera y luego encuentra el pendiente; si la baja confirma primero, el préstamo espera y luego encuentra el recurso inactivo. Sólo una operación tiene éxito. El índice parcial `uq_prestamo_ejemplar_pendiente` sigue protegiendo préstamo contra préstamo (RB-07, RB-09, RB-11 y RB-12). El alta de ejemplares también debe bloquear el libro para serializarse con su baja.

## Permisos y RLS posteriores a la revisión

La migración 003 concede `SELECT` sobre `editorial`, `libro`, `ejemplar` y `prestamo`, pero no concede escrituras de catálogo. Aunque habilita RLS en `autor` y `libro_autor`, no les concede privilegios ni crea políticas. Por lo tanto, las rutas propuestas fallarían correctamente por falta de privilegios hasta aplicar una migración nueva. No se modificará 003: una futura 004 debe ampliar el estado ya aplicado de forma reproducible e idempotente, sin contraseñas.

| Objeto | Estado/`SELECT` | Columnas de `INSERT` | Columnas de `UPDATE` | `DELETE` | Secuencia | Políticas RLS previstas en 004 |
|---|---|---|---|---|---|---|
| `editorial` | 003 ya concede `SELECT` y política de lectura. | `nombre` | Ninguna. | No. | `USAGE, SELECT` sobre `editorial_id_editorial_seq`. | Agregar `FOR INSERT ... WITH CHECK (TRUE)`. |
| `autor` | Agregar `SELECT`; 003 habilita RLS pero no tiene política. | `nombre`, `apellido` | Ninguna. | No. | `USAGE, SELECT` sobre `autor_id_autor_seq`. | Agregar políticas de `SELECT USING (TRUE)` e `INSERT WITH CHECK (TRUE)`. |
| `libro` | 003 ya concede `SELECT` y política de lectura. | `titulo`, `isbn`, `anio_publicacion`, `id_editorial` | `titulo`, `isbn`, `anio_publicacion`, `id_editorial`, `is_active`, `deleted_at` | No: la baja es `UPDATE`. | `USAGE, SELECT` sobre `libro_id_libro_seq`. | Agregar `INSERT` y `UPDATE USING (TRUE)`; sus `WITH CHECK` exigen la combinación coherente de actividad/baja además del `CHECK` de tabla. |
| `libro_autor` | Agregar `SELECT`; 003 habilita RLS pero no tiene política. | `id_libro`, `id_autor`, `orden_autoria` | Ninguna: la edición reemplaza asociaciones. | Sí, sólo para reemplazar autorías. | `USAGE, SELECT` sobre `libro_autor_id_libro_autor_seq`. | Agregar políticas de `SELECT`, `INSERT` y `DELETE` para `fastapi_app`. |
| `ejemplar` | 003 ya concede `SELECT` y política de lectura. | `id_libro`, `codigo_inventario`, `fecha_incorporacion`, `estado` | `codigo_inventario`, `fecha_incorporacion`, `estado`, `is_active`, `deleted_at` | No: la baja es `UPDATE`. | `USAGE, SELECT` sobre `ejemplar_id_ejemplar_seq`. | Agregar `INSERT` y `UPDATE USING (TRUE)` con `WITH CHECK` coherente con actividad/baja. |
| `prestamo` | 003 ya concede `SELECT` y política de lectura; alcanza para comprobar pendientes. | Ninguna en este bloque. | Ninguna en este bloque. | No. | Ninguna. | Sin cambios; circulación diseñará sus escrituras. |
| `users`, `persona`, `socio`, `bibliotecario`, `telefono_socio` | Sin cambios para catálogo. | Ninguna. | Ninguna. | No. | Ninguna. | Sin cambios. |

Como toda la API comparte `fastapi_app`, RLS no puede saber qué cuenta HTTP es bibliotecaria. RB-03 sigue siendo responsabilidad de `require_bibliotecario` y del servicio; los grants, permisos por columna, ausencia de `DELETE` y RLS forman una defensa adicional. Las políticas no deben presentarse como sustituto de autorización por usuario.

### Verificación con el rol real

La migración futura se probará primero en PostgreSQL desechable y luego, tras aprobación, en Supabase:

1. Aplicar 001, 003 y la futura 004 con un administrador; iniciar FastAPI con `TEST_DATABASE_URL` del rol `fastapi_app`, nunca con el propietario.
2. Consultar `current_user`, `pg_roles`, `information_schema.role_table_grants`, `information_schema.column_privileges`, `information_schema.usage_privileges` y `pg_policies`. Confirmar `NOSUPERUSER`, `NOINHERIT` y `NOBYPASSRLS`.
3. Verificar con `has_table_privilege`/`has_column_privilege`/`has_sequence_privilege` cada celda de la matriz.
4. Ejecutar altas, lecturas, ediciones y bajas permitidas mediante la API. En transacciones directas que terminen con `ROLLBACK`, confirmar que `DELETE FROM libro/ejemplar`, `UPDATE autor/editorial` y escrituras en tablas ajenas fallen.
5. Ejecutar una prueba de integración de `FOR UPDATE` con dos conexiones independientes autenticadas como `fastapi_app`, después de aplicar 004. La primera inicia una transacción y bloquea el libro y luego el ejemplar. La segunda fija un `lock_timeout` corto e intenta los mismos bloqueos: debe esperar y finalizar por timeout mientras la primera retiene el lock. Tras el commit o rollback de la primera, la segunda repite y obtiene ambos locks. Se verifican `current_user = 'fastapi_app'`, las políticas visibles y que los grants de `SELECT` más las columnas permitidas de `UPDATE` alcanzan para bloquear sin usar el propietario.
6. Repetir la migración para comprobar idempotencia. Comparar después los grants y políticas locales con Supabase antes de aplicar cambios remotos.

## Plan de pruebas

Las pruebas de servicios pueden aislar repositorios, pero restricciones, RLS, timestamps, bloqueos y concurrencia se verificarán con PostgreSQL y el rol `fastapi_app`. Los fixtures administrativos usarán otra conexión sólo para preparar/inspeccionar datos.

| Reglas | Escenario e ingreso | Resultado esperado | Ejecutable en este bloque |
|---|---|---|---|
| RB-03 | Sin token o con token alterado se intenta `POST /admin/libros`. | `401`, desafío Bearer y ninguna escritura. | Sí. |
| RB-03 | Cuenta común autenticada intenta crear, editar o dar de baja catálogo. | `403` y estado de base sin cambios. | Sí. |
| RB-03, RB-05 | Bibliotecario crea editorial, autor y libro con lista ordenada `[8, 11]`. | `201`; se guardan órdenes 1 y 2 y se identifica al bibliotecario desde su cuenta. | Sí. |
| RB-05, RB-10 | Se crean autores y editoriales homónimos y luego se buscan por nombre. | Todas las filas se conservan y la búsqueda las devuelve para que el operador elija; no hay deduplicación automática. | Sí. |
| RB-05 | Libro sin autores, con un ID repetido o con una referencia inexistente. | `422` para lista vacía/repetida o `404` para referencia ausente; no queda libro parcial. | Sí. |
| RB-05 | Se envía año nulo, 1, 9999, 0 y 10000. | Se aceptan los tres primeros y 0/10000 reciben `422`. | Sí, parametrizada. |
| RB-05 | Alta y edición reciben ISBN-10/13 válidos con distintos separadores; filtro recibe las mismas variantes. También se prueban checksums inválidos. | Todas las variantes válidas persisten/consultan el mismo ISBN-13; inválidos reciben `422`. | Sí. |
| RB-05, RB-08 | Se intenta repetir un ISBN canónico activo y luego el de un libro dado de baja; incluir ISBN-10 frente a su ISBN-13 y dos altas concurrentes. | Una sola alta; el resto `409`; la baja no libera el ISBN. | Sí, con dos conexiones reales. |
| RB-05, RB-08 | Diagnóstico previo sobre filas activas e inactivas con ISBN inválidos y representaciones que convergen al mismo ISBN-13. | Lista todos los inválidos y grupos en colisión; no modifica filas y la normalización se bloquea hasta revisión manual. | Sí, como prueba de migración/diagnóstico. |
| RB-05 | Se fuerza un error al insertar una autoría después de haber escrito el libro y parte de la lista. | Rollback total: no quedan libro ni asociaciones. | Sí, integración PostgreSQL. |
| RB-05 | Se fuerza el mismo error durante la edición, después de actualizar campos y reemplazar parcialmente autorías. | Rollback total: permanecen campos y autorías anteriores. | Sí, integración PostgreSQL. |
| RB-06, RB-08 | Se repite un código de inventario activo/inactivo y se prueban estados fuera del enum; incluir alta concurrente. | `409` para duplicado, `422` para estado inválido y una sola fila final. | Sí. |
| RB-08 | Baja y restauración de libro/ejemplar, repetidas dos veces. | Se conserva la fila y sus relaciones; baja establece una sola fecha, restauración la limpia y las repeticiones son idempotentes. | Sí. |
| RB-09 | Bajo un libro inactivo se consulta, edita o da de baja un ejemplar sin préstamo pendiente. | Las tres operaciones tienen éxito; el libro sigue fuera del catálogo. | Sí. |
| RB-09 | Bajo un libro inactivo se intenta crear o restaurar un ejemplar. Se incluye restaurar uno que ya figura activo. | `409` en todos los casos; la restauración valida primero el libro y no cambia datos. | Sí. |
| RB-08, RB-15 | Se corrigen código, fecha y estado de un ejemplar con historial y se intenta enviar otro `id_libro`. | Las correcciones permitidas conservan el historial; `id_libro` no forma parte del contrato y no cambia. | Sí. |
| RB-09 | Ejemplar/libro con préstamo pendiente sembrado por fixture administrativo intenta darse de baja; luego se cierra el préstamo. | Primero `409`; después la baja tiene éxito y el préstamo histórico permanece. | Sí, aunque todavía no exista API de préstamos. |
| RB-06, RB-07 | Sin cambiar el contrato de `/catalogo`, encadenar alta de libro, alta de ejemplar, cambios operativo/reparación, baja y restauración. | La forma JSON y `login.html` no cambian; `disponible` sigue la secuencia `false → true → false → true → false → true` si no hay préstamo. | Sí. |
| RB-07 a RB-09 | Dar de baja/restaurar libro o último ejemplar disponible y volver a consultar `/catalogo`. | El libro desaparece por baja propia y reaparece con disponibilidad recalculada; editar ejemplares bajo el libro inactivo no lo hace visible. | Sí. |
| RB-03, RB-08, RB-09 | Dos conexiones con `current_user=fastapi_app` intentan `SELECT ... FOR UPDATE` sobre el mismo libro y ejemplar tras aplicar 004. | La segunda respeta el bloqueo/timeout y obtiene las filas después de liberar la primera; RLS y grants por columna permiten el flujo. | Sí, integración PostgreSQL con 004. |
| RB-09, RB-11, RB-12 | Una transacción inicia baja mientras otra registra un préstamo del mismo ejemplar, sincronizadas con barreras. | Sólo una confirma: baja o préstamo. No queda préstamo pendiente sobre recurso inactivo. | Depende de implementar el servicio de préstamos; en este bloque sólo puede probarse el lado de baja contra SQL controlado, no el contrato completo. |
| RB-03, RB-05 a RB-10 | Ejecutar todas las operaciones con `fastapi_app` y probar operaciones directas denegadas. | Casos permitidos funcionan; hard delete y privilegios no concedidos fallan. | Sí después de crear y aplicar localmente la futura migración; no en este paso documental. |

Al implementar se ejecutará primero el nuevo módulo de catálogo, luego autenticación/permisos y finalmente la suite completa con `pytest-cov`, exigiendo al menos 80 % sobre `src/tp_final`. La prueba concurrente completa baja–préstamo se incorporará obligatoriamente en el bloque de circulación y compartirá el orden de bloqueos documentado aquí.

## Consulta analítica parametrizada

Para cumplir la consigna de consulta con `JOIN` y `GROUP BY`, conviene implementar el informe de actividad en el bloque de préstamos e informes, no en este primer bloque. Corresponde directamente a RB-16 y RB-17 y debe contar también préstamos históricos de libros inactivos:

```sql
SELECT l.id_libro,
       l.titulo,
       COUNT(p.id_prestamo) AS cantidad_prestamos
FROM biblioteca.prestamo AS p
JOIN biblioteca.ejemplar AS e
  ON e.id_ejemplar = p.id_ejemplar
JOIN biblioteca.libro AS l
  ON l.id_libro = e.id_libro
WHERE p.fecha_prestamo BETWEEN :fecha_desde AND :fecha_hasta
GROUP BY l.id_libro, l.titulo
ORDER BY cantidad_prestamos DESC, l.titulo, l.id_libro;
```

`:fecha_desde` y `:fecha_hasta` son parámetros tipados; el servicio valida que la primera no sea posterior a la segunda. No se filtra `is_active`, porque el informe conserva actividad histórica (RB-15 a RB-17). Este primer bloque sólo deja definida la consulta y no agrega su endpoint.

## Decisiones cerradas en la revisión

1. **ISBN canónico.** Se aceptan ISBN-10 e ISBN-13 con checksum válido y se persiste siempre ISBN-13. Alta, edición y filtro comparten normalización. Antes de convertir filas existentes se diagnostican inválidos y colisiones sobre activos e inactivos; las colisiones se resuelven manualmente (RB-05 y RB-08).
2. **Autorías derivadas.** El cliente envía una lista ordenada de IDs únicos; el servicio deriva posiciones contiguas desde 1 y rechaza lista vacía o IDs repetidos (RB-05).
3. **Homónimos.** Autores y editoriales homónimos están permitidos. La búsqueda ayuda a reutilizar fichas, pero este bloque no deduplica (RB-10).
4. **Año.** `anio_publicacion` es opcional; si se informa, debe ser entero entre 1 y 9999.
5. **Libro inactivo.** Sus ejemplares pueden consultarse, editarse y darse de baja. Altas y restauraciones responden `409`; restaurar valida primero el libro incluso si el ejemplar ya estaba activo (RB-09).
6. **Correcciones con historial.** Código, fecha y estado físico son editables; `id_libro` es inmutable. Una carga bajo el libro equivocado se conserva mediante baja lógica y una nueva fila con otro código (RB-08, RB-15).
7. **Catálogo estable.** `GET /catalogo` y `login.html` no cambian de contrato en este bloque. Sólo se verifica que la disponibilidad refleje las nuevas escrituras (RB-07).
8. **Autor obligatorio.** Servicio y transacción garantizan al menos un autor, sin trigger. Alta y edición incluyen pruebas de rollback ante fallos parciales (RB-05).

## Secuencia propuesta después de aprobar el plan

1. Ejecutar el diagnóstico de ISBN sobre una copia representativa y resolver manualmente cualquier inválido o colisión antes de normalizar datos.
2. Preparar la migración 004 de normalización aprobada, grants, secuencias y RLS; validarla localmente con `fastapi_app` sin aplicarla aún a Supabase.
3. Completar modelos, esquemas Pydantic, repositorios y errores de dominio.
4. Implementar servicios transaccionales y luego rutas con `require_bibliotecario`.
5. Conservar el contrato de `GET /catalogo` y `login.html` y verificar los cambios de disponibilidad después de cada operación administrativa.
6. Ejecutar pruebas focalizadas, RLS con rol real, concurrencia disponible y suite completa.
7. Tras revisión de resultados, aplicar la migración aprobada en Supabase. La prueba completa baja–préstamo queda como criterio obligatorio del bloque de circulación.
