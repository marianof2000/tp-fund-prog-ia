# Etapa 3 · Reglas de negocio de la biblioteca

Estas reglas describen la primera versión del TP de Fundamentos de Programación Asistida por IA. Sirven como referencia para el diseño, la implementación y las pruebas. Los identificadores permiten citar cada regla en la bitácora de prompts y en los casos de prueba.

## Cuentas, socios y permisos

| ID | Regla |
|---|---|
| RB-01 | El registro público crea una cuenta con permiso para consultar el catálogo. Cada cuenta tiene un correo de acceso único y una contraseña almacenada como hash. El inicio de sesión exitoso emite un JWT. El sistema exige un token válido para las operaciones privadas, incluida la consulta del catálogo. |
| RB-02 | Solo un bibliotecario autorizado puede vincular una cuenta a una ficha de socio existente. Una cuenta puede asociarse a una sola ficha y cada ficha puede asociarse a una sola cuenta. Al vincularlas, el socio puede consultar sus préstamos, gestionar sus autores favoritos y recibir recomendaciones. |
| RB-03 | Solo el bibliotecario puede gestionar fichas, vínculos, catálogo, inventario, préstamos, devoluciones e informes. Los permisos de bibliotecario se asignan mediante una operación administrativa fuera del registro público. El sistema identifica al bibliotecario responsable a partir de su cuenta autenticada. |
| RB-04 | Para consultar el historial o gestionar los favoritos de un socio, el sistema obtiene la ficha vinculada a la cuenta autenticada. El socio solo puede acceder a sus propios datos. Una ficha sin cuenta vinculada puede recibir préstamos en el mostrador. |

## Catálogo, inventario y baja lógica

| ID | Regla |
|---|---|
| RB-05 | Cada libro tiene un ISBN obligatorio y único, una editorial y al menos un autor. Un libro puede tener varios autores con un orden de autoría. Cada autor figura una sola vez por libro y cada posición de autoría se asigna a un solo autor. |
| RB-06 | Cada ejemplar corresponde a un libro y tiene un código de inventario obligatorio y único. Sus estados físicos son `operativo` y `en_reparacion`. Un libro puede existir con cero ejemplares. |
| RB-07 | Un ejemplar está disponible cuando el libro y el ejemplar están activos, su estado físico es `operativo` y carece de un préstamo pendiente. El catálogo general muestra libros activos y permite distinguir cuáles tienen ejemplares disponibles. |
| RB-08 | La baja lógica de libros y ejemplares conserva el registro, cambia `is_active` a falso y registra la fecha y hora en `deleted_at`. La restauración cambia `is_active` a verdadero y limpia `deleted_at`. El ISBN y el código de inventario conservan su unicidad durante la baja. |
| RB-09 | El bibliotecario solo puede dar de baja un ejemplar sin préstamos pendientes. Para dar de baja un libro, ninguno de sus ejemplares puede tener un préstamo pendiente. Mientras el libro esté inactivo sus ejemplares quedan fuera del catálogo y de la circulación, y conservan su propio estado de alta o baja. Para restaurar un ejemplar, su libro debe estar activo. |
| RB-10 | El bibliotecario puede crear y consultar autores y editoriales para usarlos al cargar o editar un libro. La baja y restauración de autores y editoriales quedan fuera de la primera versión. |

## Préstamos y devoluciones

| ID | Regla |
|---|---|
| RB-11 | Cada préstamo corresponde a un solo ejemplar, un socio existente y el bibliotecario autenticado que registra la operación. El alta del préstamo exige que el ejemplar esté disponible al confirmar la operación. |
| RB-12 | Un ejemplar admite como máximo un préstamo pendiente, incluso si dos bibliotecarios intentan prestarlo al mismo tiempo. Un préstamo se considera pendiente mientras su fecha de devolución sea nula, aunque ya haya vencido. |
| RB-13 | El sistema registra la fecha del préstamo y su fecha de vencimiento. El vencimiento debe ser igual o posterior al préstamo. Si se conservan los campos de vencimiento inicial y actual del esquema anterior, ambos tienen el mismo valor durante esta versión. |
| RB-14 | El bibliotecario puede registrar una devolución una sola vez. La fecha de devolución debe ser igual o posterior a la del préstamo. Al devolver el ejemplar, el préstamo pasa al historial y la disponibilidad se vuelve a evaluar según RB-07. |
| RB-15 | Los préstamos y las devoluciones forman parte del historial. La baja de un libro o un ejemplar conserva los préstamos ya cerrados y sus vínculos con el catálogo. |

## Informe de actividad

| ID | Regla |
|---|---|
| RB-16 | El informe cuenta los préstamos registrados entre dos fechas, con ambos extremos incluidos. La fecha inicial debe ser igual o anterior a la final. Se agrupa por libro a través de sus ejemplares y se cuentan tanto los préstamos pendientes como los devueltos. Los títulos dados de baja después de un préstamo siguen formando parte del informe histórico. |
| RB-17 | El informe ordena por cantidad de préstamos descendente y, si hay empate, por título y por identificador de libro. Si el rango carece de resultados, devuelve una lista vacía. La consulta utiliza fechas parametrizadas, `JOIN` y `GROUP BY`. |

## Recomendaciones personalizadas

| ID | Regla |
|---|---|
| RB-18 | El socio con cuenta vinculada puede agregar y quitar sus propios autores favoritos. Cada selección corresponde a un autor existente y se guarda una sola vez por socio. |
| RB-19 | Si el socio tiene favoritos, se recomiendan libros escritos por al menos uno de esos autores y con algún ejemplar disponible según RB-07. Cada libro aparece una sola vez, aunque coincida con varios autores favoritos. Los resultados se ordenan por título y luego por identificador. Si ninguno cumple las condiciones, se informa que en ese momento no hay títulos disponibles de sus autores favoritos. |
| RB-20 | Si el socio aún no eligió favoritos, recibe sugerencias generales de libros disponibles. Se ordenan por cantidad histórica de préstamos descendente y luego por título e identificador. Los libros sin préstamos previos se cuentan con valor cero. Si el catálogo carece de ejemplares disponibles, se devuelve una lista vacía. |

## Casos de aceptación

| Caso | Resultado esperado | Reglas |
|---|---|---|
| Se registra una cuenta y su titular intenta consultar el historial antes de vincularla. | Puede consultar el catálogo con su token. El sistema rechaza el acceso al historial hasta que un bibliotecario vincule la ficha. | RB-01 a RB-04 |
| Un socio intenta consultar el historial de otro o editar el catálogo. | El sistema rechaza ambas operaciones. | RB-03, RB-04 |
| Se carga un libro con dos autores y dos ejemplares, uno operativo y otro en reparación. | El libro figura activo y solo el ejemplar operativo está disponible, si carece de préstamo pendiente. | RB-05 a RB-07 |
| Dos bibliotecarios intentan prestar simultáneamente el mismo ejemplar disponible. | Solo se registra un préstamo pendiente. El otro intento se rechaza. | RB-11, RB-12 |
| Se solicita la baja de un libro cuyo ejemplar tiene un préstamo pendiente. | Se rechaza la baja. Tras la devolución puede darse de baja y restaurarse. El préstamo cerrado queda en el historial. | RB-08, RB-09, RB-14, RB-15 |
| Se intenta registrar dos veces la misma devolución. | La segunda operación se rechaza y la primera fecha de devolución se conserva. | RB-14 |
| Se consulta un informe para un único día con préstamos de dos ejemplares del mismo título. | Se incluye el día consultado y se agrupan los préstamos bajo un solo libro. | RB-16, RB-17 |
| Un libro disponible coincide con dos autores favoritos del socio. | El libro aparece una sola vez. Si pierde su último ejemplar disponible, deja de aparecer. | RB-07, RB-18, RB-19 |
| Un socio sin favoritos y otro con favoritos sin coincidencias consultan recomendaciones. | El primero recibe sugerencias generales. El segundo recibe el mensaje de falta de títulos disponibles de sus autores favoritos. | RB-19, RB-20 |

## Decisiones de esta etapa

- **Vencimiento.** Como el alcance todavía no establece un plazo fijo, la primera versión permite que el bibliotecario indique la fecha de vencimiento al registrar el préstamo, dentro de la validación de RB-13.
- **Baja de un libro.** Sus ejemplares quedan fuera de circulación por el estado del libro. Al restaurarlo, vuelven a evaluarse con su propio estado físico, de alta y de préstamo.
- **Orden de recomendación.** Las coincidencias con autores favoritos se ordenan alfabéticamente. Para las sugerencias generales se usa la cantidad histórica de préstamos de cada libro.
- **Fuera de alcance.** Reservas, renovaciones, multas, notificaciones y gestión de teléfonos.

## Uso como contexto para la IA

Al pedir un diseño o una implementación, indicar las reglas y los casos de aceptación que aplican. La respuesta de la IA debe explicar cómo satisface cada regla citada e identificar cualquier decisión que falte documentar. Las reglas nuevas o los cambios a estas reglas requieren revisión humana antes de incorporarse al proyecto.

Ejemplo de prompt

> Leé `docs/reglas_negocio.md` y proponé un plan para registrar un préstamo, considerando RB-07 y RB-11 a RB-15. Citá las reglas que respaldan cada validación y describí cómo probarías dos solicitudes simultáneas para el mismo ejemplar. Entregá el plan antes del código.
