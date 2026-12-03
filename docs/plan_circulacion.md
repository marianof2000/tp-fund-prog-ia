# Plan de circulación: préstamos y devoluciones

## Alcance

Este documento planifica el bloque de préstamos y devoluciones antes de modificar la API o los modelos, e incluye la migración de permisos que debe revisarse antes de aplicarla en Supabase. Reutiliza la arquitectura **ruta → servicio → persistencia**, `require_bibliotecario`, el criterio de disponibilidad de `GET /catalogo` y el orden de bloqueos ya implementado para la baja lógica. Se apoya en RB-03 y RB-07 a RB-15.

Quedan fuera de este bloque el historial consultable por el socio, renovaciones, reservas, multas, informes y recomendaciones. La API y la aplicación en Supabase requieren una revisión posterior de este plan. La migración local propuesta es `006_circulacion_role_rls.sql`: se confirmó la numeración después de `004_catalogo_role_rls.sql` y de la consulta diagnóstica `005_diagnostico_isbn.sql`.

La zona operativa de la primera versión es `America/Argentina/Buenos_Aires`. Cada conexión del pool de la aplicación debe ejecutar `SET TIME ZONE 'America/Argentina/Buenos_Aires'`, para que `CURRENT_DATE` tenga el significado esperado en el repositorio. RLS calcula además la fecha como `(CURRENT_TIMESTAMP AT TIME ZONE 'America/Argentina/Buenos_Aires')::date`, de modo que su garantía no dependa de la zona de la sesión ni de la configuración global de Supabase.

## Revisión del modelo y las reglas

| Regla | Evidencia vigente | Estado | Ajuste propuesto |
|---|---|---|---|
| RB-03 | `require_bibliotecario` valida el JWT y relee `users.id_bibliotecario`; PostgreSQL conserva la FK de `prestamo.id_bibliotecario`. | cumple | Todas las rutas de circulación usarán esa dependencia y pasarán el ID obtenido de la sesión al servicio. El cliente no podrá enviarlo. |
| RB-07 | `CatalogRepository` exige libro y ejemplar activos, estado `operativo` y ausencia de `prestamo` pendiente. | cumple | El alta aplicará exactamente esas cuatro condiciones bajo bloqueo; no se duplicará una variante de disponibilidad. |
| RB-08 y RB-09 | La baja ya bloquea libro → ejemplar y consulta préstamos con `fecha_devolucion IS NULL`. | cumple | El préstamo usará el mismo orden para que baja y alta se serialicen. La devolución también bloqueará libro → ejemplar antes de la fila de préstamo. |
| RB-11 | `prestamo` tiene FKs a socio, ejemplar y bibliotecario. | brecha de API | Validar socio y ejemplar, obtener el bibliotecario autenticado y guardar todo en una sola transacción. |
| RB-12 | El índice parcial `uq_prestamo_ejemplar_pendiente` es único sobre `id_ejemplar` cuando `fecha_devolucion IS NULL`. | cumple | Mantener la comprobación de servicio y traducir una colisión del índice a `409`; el índice es la garantía final ante concurrencia. |
| RB-13 | Hay controles de vencimiento y columnas inicial/actual, pero la base permite que ambos vencimientos difieran. | brecha de servicio | La API recibe un vencimiento y persiste el mismo valor en ambas columnas. Exige que no sea anterior a la fecha del préstamo. |
| RB-14 | `chk_fecha_devolucion` impide una devolución anterior al préstamo, pero una fila cerrada todavía podría actualizarse con privilegios suficientes. | brecha | Bloquear la fila y usar una actualización condicional sólo si `fecha_devolucion IS NULL`. Reforzar RLS para que `fastapi_app` sólo pueda pasar de pendiente a devuelto. |
| RB-15 | Las FKs son restrictivas y las bajas de catálogo son lógicas; 004 no concede borrado físico de libro o ejemplar. | cumple | No borrar ni reemplazar préstamos. La devolución actualiza únicamente `fecha_devolucion`. |

Una ficha de socio existente puede recibir un préstamo aunque no tenga cuenta vinculada, de acuerdo con RB-04. El esquema no tiene baja lógica ni estado de habilitación para `socio`; en esta versión la validación posible es su existencia.

## Contratos HTTP propuestos

Todas las rutas son privadas y dependen de `require_bibliotecario`. Un JWT ausente o inválido produce `401` con desafío Bearer; una cuenta autenticada sin vínculo de bibliotecario produce `403` (RB-03).

### Registrar un préstamo

`POST /admin/prestamos`

Entrada propuesta:

```json
{
  "id_socio": 12,
  "id_ejemplar": 3,
  "fecha_vencimiento": "2026-12-15"
}
```

- `id_socio` e `id_ejemplar` son enteros positivos.
- `fecha_prestamo` es `CURRENT_DATE` en la zona operativa y la fija el servidor; no se toma del cliente.
- `fecha_vencimiento` es obligatoria y debe ser igual o posterior a `fecha_prestamo` (RB-13).
- El servicio usa `CurrentUser.id_bibliotecario`; el cuerpo no admite `id_bibliotecario`, `fecha_prestamo`, `fecha_devolucion` ni los dos vencimientos físicos de la tabla (RB-03 y RB-11).
- `fecha_vencimiento_inicial` y `fecha_vencimiento_actual` reciben el mismo valor (RB-13).

Éxito: `201 Created` con el préstamo completo:

```json
{
  "id_prestamo": 21,
  "id_socio": 12,
  "id_ejemplar": 3,
  "id_bibliotecario": 7,
  "fecha_prestamo": "2026-11-29",
  "fecha_vencimiento_inicial": "2026-12-15",
  "fecha_vencimiento_actual": "2026-12-15",
  "fecha_devolucion": null
}
```

Errores:

| Estado | Situación |
|---|---|
| `404` | No existe el socio o el ejemplar. |
| `409` | El libro o ejemplar está inactivo, el ejemplar está `en_reparacion` o ya tiene un préstamo pendiente. Se usa un único conflicto de “ejemplar no disponible”, sin revelar una disponibilidad obsoleta antes de bloquear. |
| `422` | IDs no positivos, fecha inválida, vencimiento anterior al préstamo o campos ajenos al contrato. |

### Registrar una devolución

`POST /admin/prestamos/{id_prestamo}/devolucion`

No recibe cuerpo. El ID se recibe únicamente en la ruta y el servidor fija `fecha_devolucion = CURRENT_DATE` en la zona operativa (RB-14). El bibliotecario responsable del préstamo original se conserva; el registro separado de quien recibe la devolución queda fuera de esta versión. El bibliotecario autenticado autoriza y ejecuta la acción, pero no reemplaza `id_bibliotecario`.

Éxito: `200 OK` con el mismo contrato de préstamo y `fecha_devolucion` completa. Se propone una acción `POST`, no un `PUT` idempotente, porque RB-14 exige rechazar un segundo registro.

Errores:

| Estado | Situación |
|---|---|
| `404` | No existe el préstamo. |
| `409` | El préstamo ya fue devuelto. Una segunda solicitud no modifica la primera fecha. |
| `422` | ID no positivo o cuerpo/campos ajenos al contrato. |

La devolución se permite aunque el libro o el ejemplar hayan quedado inactivos o el estado físico sea `en_reparacion`: cerrar el pendiente es necesario para conservar el historial y eventualmente habilitar las operaciones de baja (RB-09, RB-14 y RB-15). Esas condiciones se bloquean para coordinar transacciones, pero no son precondiciones de la devolución.

## Transacciones y orden de bloqueos

Se mantendrá `READ COMMITTED`, con una sola confirmación por operación y rollback ante cualquier error esperado o inesperado.

### Alta de préstamo

1. La ruta obtiene `id_bibliotecario` de `require_bibliotecario` y valida la forma del cuerpo.
2. El servicio comprueba que el socio existe. Esta lectura no sustituye la FK.
3. Persistencia resuelve el libro asociado al ejemplar. Si el ejemplar no existe, se responde `404`.
4. Se bloquea el libro con `SELECT ... FOR UPDATE`.
5. Se bloquea el ejemplar con `SELECT ... FOR UPDATE`. El orden global es siempre **libro → ejemplar**; si alguna operación abarca varios ejemplares, se ordenan por `id_ejemplar` ascendente.
6. Bajo esos bloqueos se releen `libro.is_active`, `ejemplar.is_active` y `ejemplar.estado`, y se consulta la ausencia de `prestamo WHERE id_ejemplar = :id AND fecha_devolucion IS NULL` (RB-07 y RB-11).
7. Se inserta el préstamo pendiente con el socio solicitado, el ejemplar bloqueado, el bibliotecario autenticado, `fecha_prestamo = CURRENT_DATE`, ambos vencimientos iguales y `fecha_devolucion = NULL`. El vencimiento recibido debe ser igual o posterior a `CURRENT_DATE`.
8. Se confirma una sola vez. Si otro escritor llegara a competir, la violación de `uq_prestamo_ejemplar_pendiente` se traduce exclusivamente a `409`; no se ocultan otras restricciones como conflictos de disponibilidad.

El bloqueo es la coordinación principal con la baja lógica y el índice parcial es la garantía final préstamo contra préstamo (RB-09, RB-11 y RB-12).

### Devolución

1. Se lee el préstamo sin bloquear sólo para resolver `id_ejemplar`; las filas no se borran y las relaciones son inmutables para `fastapi_app`.
2. Se resuelve el libro y se bloquea **libro → ejemplar → préstamo**, en ese orden. La devolución no exige que libro o ejemplar estén activos.
3. Tras bloquear el préstamo se verifica que `fecha_devolucion IS NULL`.
4. Se ejecuta `UPDATE biblioteca.prestamo SET fecha_devolucion = CURRENT_DATE WHERE id_prestamo = :id AND fecha_devolucion IS NULL RETURNING ...`. La restricción de tabla y RLS exigen que la fecha resultante sea igual o posterior a `fecha_prestamo`.
5. Si no retorna una fila, se responde `409`; si retorna, se confirma una sola vez.

El bloqueo de fila y la condición del `UPDATE` impiden dos devoluciones concurrentes. La política RLS de actualización sólo sobre pendientes agrega defensa en profundidad. La segunda solicitud espera y, después del commit de la primera, observa el préstamo cerrado sin reescribir su fecha (RB-14).

### Coordinación con la baja lógica

Ambas operaciones comparten libro → ejemplar:

- Si el préstamo obtiene primero los bloqueos, inserta y confirma. La baja espera, luego detecta el pendiente y responde `409`.
- Si la baja obtiene primero los bloqueos, actualiza `is_active/deleted_at` y confirma. El préstamo espera, relee el estado inactivo y responde `409`.
- Si una devolución obtiene primero los bloqueos, cierra el pendiente; una baja posterior puede continuar. Si la baja consulta primero, encuentra el pendiente, revierte y la devolución continúa después.

Nunca debe quedar un préstamo nuevo pendiente sobre un libro o ejemplar inactivo. La prueba concurrente debe cubrir tanto baja de ejemplar como baja de libro en ambos órdenes.

## Permisos y RLS

### Estado de 003 y 004

- La migración 003 concede `SELECT` sobre `biblioteca.prestamo` y crea `fastapi_prestamo_select USING (TRUE)`. Esto alcanza para consultar pendientes e historial.
- La migración 004 no modifica `prestamo`; deliberadamente no concede `INSERT`, `UPDATE`, `DELETE` ni acceso a `prestamo_id_prestamo_seq`.
- Por lo tanto, el rol previo a 006 rechaza correctamente el alta y la devolución.

### Permisos de la migración 006

La migración es transaccional, repetible, no incluye contraseñas y conserva 003/004. Antes de otorgar los privilegios mínimos revoca `INSERT`, `UPDATE` y `DELETE` sobre `prestamo`, y todos los privilegios previos sobre su secuencia, para corregir también una instalación que hubiera quedado más abierta:

| Objeto | Permiso propuesto | Motivo |
|---|---|---|
| `biblioteca.prestamo` | `INSERT (id_socio, id_ejemplar, id_bibliotecario, fecha_prestamo, fecha_vencimiento_inicial, fecha_vencimiento_actual)` | Crear exclusivamente préstamos pendientes; `fecha_devolucion` queda fuera del alta. |
| `biblioteca.prestamo` | `UPDATE (fecha_devolucion)` | Registrar una devolución sin poder alterar socio, ejemplar, bibliotecario o fechas originales. |
| `biblioteca.prestamo` | Conservar `SELECT`; no conceder `DELETE` | Consultar, bloquear y preservar historial (RB-15). |
| `biblioteca.prestamo_id_prestamo_seq` | `USAGE, SELECT` | Obtener el ID generado en el alta. |

Políticas:

```sql
CREATE POLICY fastapi_prestamo_insert ON biblioteca.prestamo
    FOR INSERT TO fastapi_app
    WITH CHECK (
        fecha_devolucion IS NULL
        AND fecha_prestamo = (
            CURRENT_TIMESTAMP AT TIME ZONE 'America/Argentina/Buenos_Aires'
        )::date
        AND fecha_vencimiento_inicial >= fecha_prestamo
        AND fecha_vencimiento_actual = fecha_vencimiento_inicial
    );

CREATE POLICY fastapi_prestamo_return ON biblioteca.prestamo
    FOR UPDATE TO fastapi_app
    USING (fecha_devolucion IS NULL)
    WITH CHECK (
        fecha_devolucion = (
            CURRENT_TIMESTAMP AT TIME ZONE 'America/Argentina/Buenos_Aires'
        )::date
        AND fecha_devolucion >= fecha_prestamo
    );
```

La política de lectura de 003 sigue permitiendo encontrar préstamos cerrados para responder `409`. RLS no conoce la cuenta HTTP porque todas las conexiones usan `fastapi_app`; por eso no puede comprobar que `id_bibliotecario` coincida con el JWT. Esa garantía corresponde a `require_bibliotecario`, al servicio y a que el contrato no acepte ese campo (RB-03).

Las comparaciones con la fecha explícita de Buenos Aires impiden cargas retroactivas y fechas de devolución elegidas por SQL directo con `fastapi_app`, incluso si esa sesión cambia su zona. La aplicación también debe configurar la zona operativa al abrir cada conexión; no se cambia globalmente la zona de Supabase ni se modifica el rol desde la migración.

La verificación de la migración 006 debe conectarse realmente como `fastapi_app`, comprobar `current_user`, privilegios de tabla/columna/secuencia y políticas, y demostrar:

- alta pendiente y actualización única de `fecha_devolucion` permitidas;
- inserción explícita de `fecha_devolucion`, modificación de las demás columnas, segunda actualización de una devolución y `DELETE` rechazados;
- `SELECT ... FOR UPDATE` permitido sobre libro, ejemplar y préstamo;
- regresión completa de permisos de autenticación y catálogo.

## Plan de pruebas con PostgreSQL real

Las pruebas usarán una base desechable con 001, 003, 004 y 006. Las solicitudes de FastAPI se conectarán como `fastapi_app`; una conexión administrativa se limitará a preparar datos y verificar el estado final. Primero se ejecutará el módulo de circulación, luego autenticación/permisos/catálogo y finalmente la suite completa con cobertura mínima de 80 %.

| Reglas | Escenario | Resultado esperado |
|---|---|---|
| RB-03 | Solicitar alta/devolución sin token y con cuenta común. | `401` y `403`, respectivamente; ninguna escritura. |
| RB-11 | Bibliotecario registra un préstamo para socio y ejemplar existentes y disponibles. | `201`; `id_bibliotecario` coincide con la sesión, ambas fechas de vencimiento son iguales y `fecha_devolucion` es nula. |
| RB-11 | Socio o ejemplar inexistente. | `404`; no hay préstamo parcial. Una ficha de socio existente sin cuenta vinculada sí se acepta. |
| RB-07, RB-11 | Intentar prestar con libro inactivo, ejemplar inactivo o en reparación. | `409` en cada caso; no se inserta préstamo. |
| RB-13 | Vencimiento igual, posterior y anterior a la fecha del préstamo. | Los dos primeros se aceptan; el anterior recibe `422`. |
| RB-12 | Dos solicitudes sincronizadas intentan prestar el mismo ejemplar. | Una responde `201`, la otra `409`; queda exactamente un pendiente. Se verifica el bloqueo y también el índice parcial. |
| RB-09, RB-11 | Préstamo obtiene primero libro/ejemplar y una baja de ejemplar intenta competir. | El préstamo confirma; la baja espera y luego responde `409`. |
| RB-09, RB-11 | Baja de ejemplar obtiene primero los bloqueos y compite un préstamo. | La baja confirma; el préstamo espera y luego responde `409`; no queda pendiente sobre el ejemplar inactivo. |
| RB-09, RB-11 | Repetir los dos órdenes anteriores con baja de libro. | Sólo una operación confirma; no queda pendiente nuevo sobre el libro inactivo. |
| RB-14 | Devolver un préstamo pendiente. | `200`; sólo cambia `fecha_devolucion` a la fecha del servidor y el préstamo permanece como historial. |
| RB-14 | Dos devoluciones simultáneas. | Una responde `200`, la otra `409`; el segundo `UPDATE` afecta cero filas y no reescribe la devolución. |
| RB-14 | Segunda devolución secuencial. | `409`; la primera fecha no cambia. |
| RB-09, RB-14, RB-15 | Devolver con libro/ejemplar inactivo o en reparación. | La devolución se acepta y conserva el historial; luego la baja antes bloqueada puede completarse. |
| RB-07, RB-12, RB-14 | Consultar `GET /catalogo` antes del préstamo, después del alta, después de un alta duplicada rechazada, tras devolución y tras devolución duplicada. | Con un único ejemplar disponible, `disponible` sigue `true → false → false → true → true`; el contrato JSON no cambia. |
| RB-15 | Cerrar un préstamo y dar de baja libro/ejemplar. | La fila de préstamo y sus FKs permanecen consultables. |
| RLS | Ejecutar operaciones directas con `current_user = fastapi_app`. | Sólo funcionan las columnas y transiciones previstas; no hay `DELETE` ni reescritura de devoluciones. |

Las carreras se sincronizarán con barreras y hooks de prueba alrededor de los bloqueos reales, no con `sleep` como única coordinación. Se usarán dos sesiones independientes de `fastapi_app`; la conexión administrativa sólo inspeccionará el resultado. Además de los códigos HTTP, se verificará cantidad de pendientes, actividad y timestamps del catálogo, fecha de devolución, responsable y ausencia de estados imposibles.

## Decisiones cerradas para la primera versión

1. La zona operativa es `America/Argentina/Buenos_Aires`.
2. El servidor fija `fecha_prestamo` y `fecha_devolucion`; el cliente sólo aporta `fecha_vencimiento`, que puede ser igual o posterior a la fecha del préstamo.
3. La carga retroactiva queda fuera de esta versión.
4. No se registra por separado el bibliotecario que recibe la devolución; `id_bibliotecario` conserva al responsable del alta.

No quedan decisiones de negocio abiertas para implementar este primer bloque. Una eventual carga histórica o auditoría separada de devoluciones requerirá un contrato y una migración propios en una versión posterior.
