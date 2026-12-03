# Etapa 11 · Plan de favoritos y recomendaciones

## Alcance

Este documento propone el primer bloque de recomendaciones antes de modificar el
esquema o la aplicación. Comprende la gestión de autores favoritos del socio y
la consulta de recomendaciones basadas en disponibilidad y actividad histórica.
La Etapa 11.2 incorporó y validó localmente la migración 007, ya aplicada y
verificada en Supabase. La Etapa 11.3 implementa las rutas y sus pruebas HTTP
locales. Sólo queda pendiente la prueba manual de la API contra Supabase.

La propuesta respeta la arquitectura vigente: la ruta valida el contrato y la
autenticación, el servicio aplica RB-02, RB-04 y RB-18 a RB-20, y persistencia
concentra SQL parametrizado y transacciones. El criterio de disponibilidad se
comparte con `GET /catalogo` y corresponde exactamente a RB-07.

## Reglas y estado del modelo

| Regla | Evidencia vigente | Estado | Ajuste propuesto |
|---|---|---|---|
| RB-02 | `biblioteca.users.id_socio` es único y `require_linked_socio` exige un vínculo vigente. | cumple | Las cuatro rutas `/me` devuelven `403` para una cuenta sin ficha. |
| RB-04 | El JWT identifica la cuenta, `get_current_user` relee sus vínculos y el repositorio configura el contexto RLS en la misma transacción. | cumple | La API no acepta `id_socio`; las pruebas con una conexión reutilizada demuestran aislamiento. |
| RB-07 | `CatalogRepository` exige libro y ejemplar activos, estado `operativo` y ausencia de préstamo pendiente. | cumple | Extraer un único predicado/CTE de disponibilidad y reutilizarlo desde catálogo y recomendaciones para evitar variantes. |
| RB-18 | La migración 007 y las rutas implementan la relación única entre `socio` y `autor`. | cumple | La PK se traduce a `409`; el borrado propio es idempotente. |
| RB-19 | La consulta une favoritos y autorías, reutiliza disponibilidad y selecciona libros distintos. | cumple | Las pruebas cubren dos autores favoritos para un mismo libro y el mensaje sin coincidencias. |
| RB-20 | La consulta usa `LEFT JOIN` al historial y ordena por conteo, título e ID. | cumple | Las pruebas incluyen un libro con cero préstamos y el catálogo completamente no disponible. |

No se propone baja lógica para un favorito: es una preferencia vigente, no un
registro histórico como un préstamo. Agregar crea la asociación con
`created_at = CURRENT_TIMESTAMP` y quitar la elimina. No se conserva historial
de cambios en esta versión. Las filas de catálogo y circulación no se
modifican.

## Contratos HTTP propuestos

Todas las rutas son privadas y usan `HTTPBearer`. `GET /autores` requiere sólo
`get_current_user`; favoritos y recomendaciones dependen de
`require_linked_socio`. Un token ausente o inválido devuelve `401` con desafío
Bearer. En estas últimas rutas, una cuenta válida sin ficha vinculada devuelve
el comportamiento ya establecido por RB-02 y RB-04:

```http
HTTP/1.1 403 Forbidden

{"detail":"La cuenta no tiene una ficha de socio vinculada"}
```

La API nunca admite un `id_socio` enviado por el cliente.

### Buscar autores

`GET /autores`

Es una consulta de sólo lectura disponible para cualquier cuenta autenticada;
usa `get_current_user`, pero no exige ficha de socio ni permiso de
bibliotecario. Permite descubrir el ID que luego se usa al agregar un favorito.
Reutiliza exactamente la convención de `GET /admin/autores`:

- `q`: opcional, hasta 160 caracteres; busca sin distinguir mayúsculas en
  `nombre` o `apellido` y escapa los comodines de `ILIKE`;
- `limit`: entero entre 1 y 100, valor inicial 50;
- `offset`: entero mayor o igual que cero, valor inicial 0.

Devuelve `200 OK` con `list[AuthorResponse]`, ordenada por apellido, nombre e
ID. Sin coincidencias devuelve `[]`; un token ausente o inválido devuelve
`401`. Esta ruta sí es paginada porque reutiliza el contrato administrativo.

### Listar autores favoritos

`GET /me/autores-favoritos`

Éxito: `200 OK` con una lista ordenada por apellido, nombre e ID. Una lista sin
selecciones es `[]`. Los favoritos no se paginan en este bloque.

```json
[
  {
    "id_autor": 8,
    "nombre": "María Elena",
    "apellido": "Walsh"
  }
]
```

### Agregar un autor favorito

`POST /me/autores-favoritos/{id_autor}`

No recibe cuerpo. El servicio obtiene el socio de la cuenta y crea sólo esa
asociación.

- `201 Created`: devuelve el autor con el mismo contrato del listado.
- `404 Not Found`: el autor no existe.
- `409 Conflict`: ese autor ya es favorito del socio. La clave compuesta es la
  garantía final ante dos altas simultáneas.
- `422 Unprocessable Entity`: el ID no es positivo.

### Quitar un autor favorito

`DELETE /me/autores-favoritos/{id_autor}`

Éxito: `204 No Content`. La operación es idempotente: si el autor
existe pero ya no estaba seleccionado por ese socio, también responde `204`.
Un autor inexistente devuelve `404`; un ID no positivo, `422`. La condición de
borrado incluye siempre el socio autenticado, por lo que nunca elimina la
selección de otra persona.

### Consultar recomendaciones

`GET /me/recomendaciones`

Éxito: `200 OK` con un sobre estable. Cada libro usa el contrato actual de
`GET /catalogo`; como la recomendación sólo contiene libros disponibles,
`disponible` es siempre `true`.

Con favoritos y coincidencias:

```json
{
  "criterio": "autores_favoritos",
  "libros": [
    {
      "id_libro": 2,
      "titulo": "Título disponible",
      "isbn": "9780306406157",
      "editorial": "Editorial de prueba",
      "disponible": true
    }
  ],
  "mensaje": null
}
```

Si el socio tiene uno o más favoritos pero ningún libro coincidente está
disponible, no se cambia a sugerencias generales. RB-19 se representa así:

```json
{
  "criterio": "autores_favoritos",
  "libros": [],
  "mensaje": "En este momento no hay títulos disponibles de tus autores favoritos."
}
```

Sin favoritos, `criterio` es `popularidad`, `mensaje` es `null` y se devuelven
las sugerencias generales de RB-20. Si no existe ningún libro disponible, la
respuesta sigue siendo exitosa y contiene `"libros": []`; no usa el mensaje de
RB-19. De este modo los dos resultados vacíos tienen contratos inequívocos.
Favoritos y recomendaciones conservan los órdenes definidos en este plan y no
se paginan durante este bloque.

## Modelo de datos propuesto

La siguiente migración se confirmó como
`007_recomendaciones_role_rls.sql`, porque el repositorio vigente llegaba a
006. Es transaccional, repetible y no contiene contraseñas.

```sql
CREATE TABLE biblioteca.socio_autor_favorito (
    id_socio INTEGER NOT NULL,
    id_autor INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_socio_autor_favorito
        PRIMARY KEY (id_socio, id_autor),
    CONSTRAINT fk_favorito_socio
        FOREIGN KEY (id_socio)
        REFERENCES biblioteca.socio (id_persona)
        ON UPDATE RESTRICT ON DELETE RESTRICT,
    CONSTRAINT fk_favorito_autor
        FOREIGN KEY (id_autor)
        REFERENCES biblioteca.autor (id_autor)
        ON UPDATE RESTRICT ON DELETE RESTRICT
);

CREATE INDEX ix_socio_autor_favorito_autor
    ON biblioteca.socio_autor_favorito (id_autor);
```

La clave primaria implementa la unicidad exigida por RB-18 incluso bajo
concurrencia. Su primer componente también sirve para listar y recomendar por
socio; el índice inverso auxilia la FK y las consultas que parten del autor. No
hay secuencia ni ID sustituto. `created_at` registra cuándo se creó la
preferencia, pero no constituye un historial de altas y bajas.

## Identidad, permisos y RLS

### Límite de confianza

Todas las conexiones HTTP usan el mismo rol PostgreSQL `fastapi_app`; por eso
`current_user` identifica a la aplicación, no al socio. RLS no debe fingir que
el rol compartido contiene por sí solo la identidad del JWT.

La garantía se compone de cuatro controles:

1. `get_current_user` valida el JWT, toma `id_user` del claim `sub` mediante
   `TokenManager.subject` y usa `AccountRepository.by_id` para releer la cuenta
   y sus vínculos vigentes en PostgreSQL. El cliente no puede aportar ni el ID
   de cuenta ni el de socio para esta operación.
2. `require_linked_socio` detiene la solicitud si no hay ficha; el contrato no
   recibe `id_socio`.
3. Al comenzar la operación, persistencia recibe ese `CurrentUser.id_user`
   validado y ejecuta de forma parametrizada
   `set_config('biblioteca.id_user', CAST(:id_user AS text), true)`. El tercer
   argumento hace que el contexto sea local a la transacción y evita que pase a
   otra solicitud cuando SQLAlchemy devuelve la conexión al pool.
4. Las consultas incluyen el socio derivado y RLS vuelve a comprobarlo contra
   `biblioteca.users.id_socio` a partir del `id_user` de la transacción.

La política base usa la siguiente condición tanto para lectura/borrado como
para alta:

```sql
id_socio = (
    SELECT u.id_socio
    FROM biblioteca.users AS u
    WHERE u.id_user = NULLIF(
        current_setting('biblioteca.id_user', true), ''
    )::integer
)
```

Sin contexto, o con una cuenta sin ficha, la expresión no habilita filas. El
contexto debe configurarse después de validar el JWT y antes de la primera
consulta de favoritos, dentro de la misma transacción. El cierre, `commit` o
`rollback` limpia el valor local.

Este mecanismo protege contra errores de consulta y cruces entre solicitudes.
No protege frente a quien posea directamente la contraseña de `fastapi_app`,
porque ese actor pertenece al perímetro confiable y podría establecer otro GUC.
Por eso la credencial sigue siendo un secreto exclusivo del servidor. Una
identidad PostgreSQL distinta por usuario final sería otro diseño y queda fuera
de la arquitectura vigente.

### Matriz de privilegios

| Objeto | SELECT | INSERT | UPDATE | DELETE | Motivo |
|---|---:|---:|---:|---:|---|
| `socio_autor_favorito` | sí | sólo `id_socio, id_autor` | no | sí | Listar, agregar y quitar preferencias propias; `created_at` lo fija la base. |
| `users`, `socio` | vigente por 003 | no nuevo | no nuevo | no | Resolver el vínculo actual de la cuenta. |
| `libro`, `ejemplar`, `prestamo`, `editorial` | vigente por 003 | no | no | no | Disponibilidad, datos de respuesta y popularidad. |
| `autor`, `libro_autor` | vigente por 004 | no nuevo | no nuevo | no nuevo | Mostrar favoritos y relacionarlos con libros. |

La migración 007 habilita RLS en la tabla nueva y recrea tres políticas
específicas para `fastapi_app`: `SELECT ... USING (propio)`,
`INSERT ... WITH CHECK (propio)` y `DELETE ... USING (propio)`. No habrá
política ni grant de `UPDATE`. La migración revoca primero todos los privilegios
de la tabla y vuelve a conceder el mínimo para que una segunda ejecución
conserve el alcance previsto.

La verificación se hizo con una conexión autenticada realmente como
`fastapi_app`, comprobando `current_user`, no con `SET ROLE` desde un
superusuario. También se comprobó que sin contexto no se ven favoritos, que un
contexto sólo ve y modifica su socio, que no se puede insertar otro
`id_socio`, que `UPDATE` falla y que el valor local no sobrevive al fin de la
transacción.

## Consultas de recomendación

### Criterio compartido de disponibilidad

Se extraerá de `CatalogRepository` un componente de persistencia reutilizable.
Un libro disponible debe tener `libro.is_active = TRUE` y al menos un ejemplar
con `ejemplar.is_active = TRUE`, `estado = 'operativo'` y sin fila de préstamo
con `fecha_devolucion IS NULL` (RB-07). `GET /catalogo` conservará su ruta,
respuesta y orden actuales; sólo compartirá el predicado.

### Socio con favoritos

La consulta parte de las preferencias propias, une `libro_autor`, `libro` y
`editorial`, y exige disponibilidad con el componente común. Se selecciona una
sola fila por libro mediante `DISTINCT` (o un CTE equivalente) para que un libro
que coincida con dos autores favoritos no se duplique. El orden final es
`titulo ASC, id_libro ASC` (RB-19).

La existencia de favoritos se determina por separado de la existencia de
coincidencias: un socio con favoritos sin resultados recibe el mensaje de
RB-19 aunque haya libros disponibles de autores no favoritos.

### Socio sin favoritos

La consulta parte de todos los libros actualmente disponibles y usa un
`LEFT JOIN` hacia ejemplares históricos y préstamos. Agrupa por libro y calcula
`COUNT(prestamo.id_prestamo)`, contando pendientes y devueltos, incluidos los
préstamos de ejemplares hoy inactivos. El `LEFT JOIN` mantiene los libros sin
préstamos con valor cero. El orden es:

1. cantidad histórica de préstamos, descendente;
2. título, ascendente;
3. `id_libro`, ascendente.

El `EXISTS` de disponibilidad se mantiene separado de los joins históricos
para no multiplicar ni restringir el conteo (RB-07 y RB-20). Si no hay libros
disponibles, la lista es vacía.

## Estado de implementación

1. Completado en 11.2: crear y verificar la migración 007 sobre PostgreSQL
   desechable, aplicarla dos veces y revisar privilegios/políticas con
   `fastapi_app`.
2. Completado en 11.3: incorporar modelo, contratos Pydantic y la separación
   ruta → servicio → persistencia.
3. Completado en 11.3: centralizar el criterio SQL de disponibilidad sin
   cambiar el contrato de `GET /catalogo` ni `login.html`.
4. Completado en 11.3: implementar `GET /autores` con `get_current_user` y las
   cuatro rutas `/me` con `require_linked_socio`, contexto transaccional,
   consultas parametrizadas y traducción de la unicidad a `409`.
5. Completado en 11.3: ejecutar pruebas específicas y suite completa contra
   PostgreSQL real, cobertura superior a 80 %, `ruff` y `git diff --check`.
6. La migración 007 ya está aplicada en Supabase. Queda realizar el flujo
   manual de las rutas con la cuenta vinculada al socio 4.

## Plan de pruebas

Las pruebas de integración usan una base desechable con 001, 003, 004, 006 y
007. FastAPI y las comprobaciones RLS se conectan como
`fastapi_app`; una conexión administrativa sólo preparará datos y verificará el
estado final.

| Reglas | Escenario | Resultado esperado |
|---|---|---|
| RB-02, RB-04 | Acceder sin token, con token inválido y con cuenta sin ficha. | `401`, `401` y `403`; no se leen ni modifican favoritos. |
| RB-04, RB-18 | Dos socios tienen favoritos distintos y los listan. | Cada uno ve sólo los propios. Las consultas y RLS incluyen el socio de su cuenta. |
| RB-04, RB-18 | Un socio intenta quitar un autor elegido sólo por otro. | Responde `204` por idempotencia y no cambia la fila ajena. |
| RB-18 | Agregar un autor inexistente. | `404`; no queda una asociación parcial. |
| RB-18 | Agregar dos veces el mismo autor, en secuencia y concurrentemente. | La primera alta es `201`; la restante es `409`; queda una sola fila. |
| RB-04, RLS | Dos conexiones `fastapi_app` usan contextos de cuentas distintas. | No hay visibilidad cruzada. Tras `commit`/`rollback`, una conexión reutilizada sin contexto no conserva el socio anterior. |
| RB-04, RLS | SQL directo intenta insertar el socio ajeno o actualizar una preferencia. | RLS rechaza el alta ajena y privilegios rechazan `UPDATE`. |
| RB-07, RB-19 | Un libro disponible coincide con dos autores favoritos. | Aparece una sola vez, ordenado por título e ID. |
| RB-07, RB-19 | El último ejemplar coincidente se presta, devuelve, pone en reparación, reactiva, da de baja y restaura. | La recomendación sigue las mismas transiciones de disponibilidad que `GET /catalogo`; restaurar no basta si otra condición sigue fallando. |
| RB-19 | Hay favoritos, pero ninguna coincidencia disponible; existe además un libro disponible no favorito. | Lista vacía y mensaje específico de autores favoritos; no hay fallback general. |
| RB-20 | No hay favoritos y existen libros con dos, uno y cero préstamos históricos. | Se incluyen todos los disponibles en orden de conteo descendente, título e ID; el de cero también aparece. |
| RB-20 | No hay favoritos y el catálogo no tiene ningún ejemplar disponible. | `criterio = popularidad`, lista vacía y `mensaje = null`. |
| RB-07, RB-20 | Un libro tiene préstamos históricos en un ejemplar inactivo, pero otro ejemplar disponible. | El historial completo cuenta para el orden y el libro se recomienda. |
| Regresión | Consultar `GET /catalogo` y usar `login.html`. | Conservan sus contratos y flujo actuales. |

Las transiciones de disponibilidad reutilizarán las rutas reales de préstamo,
devolución, baja/restauración y edición de estado. No se simulará la condición
con un criterio alternativo en memoria.

## Prueba manual posterior con el socio 4

1. Confirmar en DBeaver que la cuenta de prueba mantiene `users.id_socio = 4`.
2. Iniciar sesión y conservar el Bearer en memoria, como en el flujo vigente.
3. Consultar `GET /autores` con el token, buscar por nombre o apellido y elegir
   un `id_autor` de la respuesta paginada.
4. Verificar lista inicial; agregar el autor; repetir el alta para comprobar
   `409`; listar y comprobar que pertenece al socio 4.
5. Consultar recomendaciones y cotejar cada libro con `GET /catalogo`.
6. Prestar y devolver el último ejemplar disponible de una coincidencia y
   comprobar su salida y reingreso.
7. Quitar el favorito dos veces y confirmar ambos `204`; comprobar en DBeaver
   que no se modificaron favoritos de otros socios.
8. Quitar todos los favoritos y verificar el modo de popularidad, incluido un
   libro disponible sin préstamos si existe en los datos de prueba.

## Decisiones cerradas para este bloque

1. `GET /autores` será una ruta autenticada de sólo lectura, con búsqueda por
   nombre o apellido y `limit`/`offset` iguales a la consulta administrativa.
2. Quitar un favorito será idempotente y responderá `204` si el autor existe,
   aunque la asociación propia ya no exista.
3. Cada asociación vigente guarda `created_at`; quitarla hace borrado físico y
   no se conserva historial de cambios en esta versión.
4. Los listados de favoritos y recomendaciones no tendrán paginación en este
   bloque y mantendrán los órdenes definidos por RB-18 a RB-20. Sólo
   `GET /autores` usa paginación para el descubrimiento.

No quedan decisiones abiertas para implementar este bloque. Un historial de
preferencias o paginación futura de recomendaciones requerirá una nueva regla y
una revisión del contrato.

## Validación local de la migración 007

Se usó PostgreSQL 17.12 desechable. Se aplicaron 001, 003, 004, 006 y 007, y se
repitió 007 sin errores. Las sesiones de prueba se conectaron directamente como
`fastapi_app` y comprobaron `current_user`; la conexión administrativa se usó
sólo para fixtures e inspección final.

| Reglas | Verificación | Resultado |
|---|---|---|
| RB-18 | Inspección de tabla, constraints y grants. | PK `(id_socio, id_autor)`, ambas FKs restrictivas, `created_at` no nulo con default, `SELECT`, `INSERT` sólo en IDs y `DELETE`; sin `UPDATE`. |
| RB-02, RB-04 | Contextos de dos cuentas vinculadas. | Cada cuenta insertó, leyó y pudo borrar su preferencia; sólo vio las filas de su socio. |
| RB-04 | La cuenta 1 intentó leer y borrar una fila del socio 2. | La fila fue invisible y el borrado afectó cero filas; la asociación ajena se conservó. |
| RB-02, RB-04 | Cuenta sin vínculo y sesión sin contexto. | Ambas vieron cero favoritos; sus altas fueron rechazadas por RLS. |
| RB-18 | Alta repetida y dos transacciones simultáneas sobre la misma pareja. | La segunda transacción esperó unos 3 segundos hasta el `COMMIT` de la primera, recibió la violación de `pk_socio_autor_favorito` y la inspección administrativa mostró exactamente una fila. |
| RB-04 | Reutilización de la misma conexión después de `COMMIT` y de `ROLLBACK`. | `NULLIF(current_setting('biblioteca.id_user', true), '') IS NULL` fue verdadero y la transacción siguiente sin contexto vio cero filas en ambos casos. |
| Permisos | Intento directo de cambiar `created_at`. | PostgreSQL respondió `permission denied`; las únicas políticas son `SELECT`, `INSERT` y `DELETE` para `fastapi_app`. |

Estas pruebas validan la migración y la semántica del contexto SQL. En la Etapa
11.3 se agregaron 8 pruebas HTTP específicas; la suite completa finalizó con 60
pruebas y cobertura total de 91,32 % usando `fastapi_app`.
