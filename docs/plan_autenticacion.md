# Plan de autenticación con FastAPI, JWT y PostgreSQL

## Estado y alcance

Este documento define el paso previo a implementar el registro, el inicio de sesión y la autorización de la aplicación. Se apoya en RB-01 a RB-04, en la separación por capas de `docs/arquitectura.md` y en el esquema de `sql/postgresql/001_esquema_inicial.sql`.

El plan fue implementado localmente en la Etapa 8. La aplicación del script de rol y RLS en el proyecto Supabase, la asignación remota de credenciales y las decisiones que siguen marcadas para revisión humana permanecen pendientes.

## Reglas y criterios de aceptación

| Regla | Consecuencia para autenticación y permisos |
|---|---|
| RB-01 | El registro público crea solamente una cuenta de catálogo, con correo de acceso único y contraseña almacenada como hash. Un login correcto emite un JWT y hasta el catálogo exige autenticación. |
| RB-02 | Una cuenta adquiere funciones de socio solo después de que un bibliotecario la vincula a una ficha existente. Los vínculos cuenta–socio son uno a uno. |
| RB-03 | La administración del dominio requiere una cuenta vinculada a un bibliotecario. Ese permiso nunca se concede durante el registro público y cada operación identifica al bibliotecario autenticado. |
| RB-04 | Las funciones personales resuelven la ficha desde la cuenta autenticada; no confían en un `id_socio` elegido por el cliente. Una ficha sin cuenta sigue disponible para la operatoria presencial. |

El caso de aceptación transversal es: una cuenta nueva puede iniciar sesión y consultar el catálogo, pero no puede consultar historial, gestionar favoritos, recibir recomendaciones personalizadas ni ejecutar operaciones de bibliotecario. Después de la vinculación administrativa correspondiente se habilitan únicamente las funciones asociadas a esa vinculación (RB-01 a RB-04).

## Revisión del modelo actual

`biblioteca.users` ya contiene `email`, `password_hash`, `id_socio` e `id_bibliotecario`. El índice `uq_users_email` sobre `LOWER(email)` protege la unicidad sin distinguir mayúsculas de minúsculas; los `UNIQUE` de ambas claves foráneas protegen los vínculos uno a uno.

| Regla | Evidencia en el esquema | Estado | Ajuste propuesto |
|---|---|---|---|
| RB-01 | `email` y `password_hash` son obligatorios; `uq_users_email` usa `LOWER(email)`. | Cumple | Mantener la restricción y traducir su violación a una respuesta de correo duplicado sin hacer una comprobación previa como única garantía. |
| RB-02 | `users.id_socio` es una clave foránea opcional con `UNIQUE`. | Cumple | Vincular en una transacción desde un servicio exclusivo de bibliotecario. |
| RB-03 | `users.id_bibliotecario` es una clave foránea opcional con `UNIQUE`. | Pendiente de validación | Definir el procedimiento administrativo de alta y vinculación inicial; no agregar esta opción al registro público. |
| RB-04 | La cuenta puede resolver su ficha mediante `users.id_socio`. | Cumple | Diseñar rutas personales bajo `/me` y obtener siempre `id_socio` de la cuenta autenticada. |

No se propone una migración obligatoria para la primera implementación. El rol efectivo se deriva de los vínculos: cuenta autenticada, socio si `id_socio` no es nulo y bibliotecario si `id_bibliotecario` no es nulo. Así se evita duplicar un rol que podría quedar desincronizado. Si se decide incorporar revocación, auditoría de cuentas, refresh tokens o verificación de correo, sus columnas y migraciones deberán planificarse por separado.

## Diseño por capas

Se mantendrá el flujo **ruta → servicio → persistencia** definido en la arquitectura.

- **Presentación/API:** sirve `login.html`, valida los cuerpos con Pydantic v2, extrae el token, convierte errores a respuestas HTTP y aplica dependencias de identidad/permisos antes de delegar.
- **Servicios:** registra cuentas, verifica credenciales, emite tokens y aplica RB-01 a RB-04. Los servicios de socio y bibliotecario reciben una identidad ya autenticada, pero vuelven a exigir la capacidad requerida.
- **Persistencia:** consulta `biblioteca.users` mediante SQLAlchemy 2.0, inserta la cuenta y resuelve sus vínculos. Las escrituras usan transacciones y consultas parametrizadas.
- **Configuración:** recibe la URL PostgreSQL de Supabase, el secreto JWT, el algoritmo admitido y la duración del token desde variables de entorno. Ningún secreto se incorpora al repositorio.

La conexión usará el controlador PostgreSQL sobre TLS y el esquema `biblioteca`, conforme a `docs/postgresql_supabase.md`. La aplicación accederá directamente al motor mediante SQLAlchemy; este plan no reemplaza `biblioteca.users` por Supabase Auth ni expone el esquema en la Data API.

## Registro público

### Contrato propuesto

`POST /register`

- Entrada: `email` y `password`.
- Éxito: `201 Created`, con identificador y correo de la cuenta, pero nunca con el hash.
- Correo ya usado: `409 Conflict` con un mensaje estable.
- Entrada inválida: `422 Unprocessable Entity`.

### Validación y almacenamiento del correo

1. Pydantic valida que el valor tenga sintaxis de correo y rechaza cadenas vacías o mayores que los 254 caracteres de la columna.
2. El servicio elimina espacios exteriores y obtiene una representación canónica. La propuesta inicial es almacenar el correo en minúsculas para que registro y login sigan el mismo criterio que `LOWER(email)`.
3. La inserción se intenta directamente dentro de una transacción. `uq_users_email` es la garantía final frente a dos registros concurrentes. Una `IntegrityError` asociada a ese índice se traduce a `409`; otros errores de integridad no se ocultan como duplicados.

La normalización no debe quitar puntos ni modificar etiquetas con `+`, porque esas transformaciones dependen del proveedor y podrían fusionar cuentas distintas.

### Hash de la contraseña

1. La contraseña solo viaja por HTTPS y se valida antes de abrir la escritura.
2. El servicio genera un hash con sal aleatoria mediante una biblioteca mantenida. Para esta versión se propone **Argon2id** con los parámetros seguros provistos por la biblioteca seleccionada; el algoritmo y sus parámetros quedan codificados dentro de la cadena resultante.
3. En `users.password_hash` se guarda solamente esa cadena autocontenida. No se guarda la contraseña, una versión cifrada, una sal separada ni datos de la contraseña en logs.
4. En el login, la biblioteca verifica la contraseña contra el hash. Si el costo configurado cambia, un login correcto puede rehashear y actualizar el valor dentro de una transacción.

Para esta versión se propone aceptar contraseñas de **15 a 128 caracteres**, contando caracteres Unicode después de recibir la cadena y sin recortarla ni normalizarla. Pydantic rechaza los valores fuera de ese intervalo antes de calcular el hash. No se impondrán reglas de composición no respaldadas por RB-01. El uso de un `pepper` sigue pendiente de revisión humana.

El registro crea la fila con `id_socio = NULL` e `id_bibliotecario = NULL`. Por lo tanto, una cuenta recién registrada puede autenticarse y consultar el catálogo, pero no obtiene automáticamente permisos de socio ni de bibliotecario (RB-01 a RB-03).

## Inicio de sesión y emisión del JWT

### Contrato propuesto

`POST /login`

- Entrada: `email` y `password`.
- Éxito: `200 OK` con `access_token` y `token_type: "bearer"`.
- Credenciales incorrectas: `401 Unauthorized` y `WWW-Authenticate: Bearer`.
- La respuesta de error será la misma si no existe el correo o si la contraseña es incorrecta, para no revelar cuentas registradas.

### Flujo

1. Normalizar el correo con el mismo criterio del registro y consultar `users` sin distinguir mayúsculas de minúsculas.
2. Verificar el hash incluso mediante una estrategia de costo equivalente cuando la cuenta no exista, para reducir diferencias observables de tiempo.
3. Ante credenciales válidas, emitir un JWT de acceso firmado. El payload mínimo contendrá `sub` con `id_user` convertido a texto, `iat` y `exp`. Se propone incluir `iss` y `aud` una vez definidos sus valores.
4. No incluir contraseña, hash ni datos personales en el token. Los vínculos de socio y bibliotecario se consultarán en la base al autorizar cada solicitud; el JWT prueba identidad, no reemplaza el estado vigente de permisos.

Para esta versión se propone firmar el token con **HS256**, usando un secreto aleatorio de al menos 256 bits provisto por el entorno, y fijar su vigencia en **30 minutos**: `exp = iat + 30 minutos`, con tiempos en UTC. Los valores de emisor/audiencia, la rotación de la clave y la necesidad de refresh o revocación quedan pendientes de revisión humana.

## Validación del JWT y protección de rutas

Una dependencia `get_current_user` concentrará la autenticación:

1. Extrae el token del esquema `Bearer` del encabezado `Authorization`.
2. Lo decodifica con una lista cerrada de algoritmos configurados; nunca acepta el algoritmo indicado por el token sin contrastarlo con esa lista.
3. Verifica firma, `exp` y la presencia/formato de `sub`; también verifica `iss` y `aud` si se aprueban esos claims.
4. Convierte `sub` a `id_user` y carga la cuenta desde PostgreSQL. Una cuenta inexistente produce `401` aunque el token tenga firma válida.
5. Devuelve una identidad interna sin campos sensibles. Token ausente, manipulado, mal formado o vencido produce `401` con `WWW-Authenticate: Bearer`.

Dependencias adicionales expresan capacidades:

- `require_linked_socio` exige `id_socio` y, si falta, responde `403 Forbidden` (RB-02 y RB-04).
- `require_bibliotecario` exige `id_bibliotecario` y, si falta, responde `403 Forbidden` (RB-03).

Ejemplo de ruta protegida: `GET /catalogo` depende de `get_current_user`, porque incluso el catálogo es privado (RB-01). `GET /me/prestamos` depende de `require_linked_socio`; el servicio usa exclusivamente el `id_socio` obtenido de esa dependencia. No acepta un identificador de socio del cliente (RB-04).

Las rutas administrativas que sí reciben un `id_socio`, por ejemplo para vincular una ficha, dependen de `require_bibliotecario`. Una cuenta de socio no puede convertir una ruta personal en acceso a terceros cambiando la URL o el cuerpo (RB-03 y RB-04).

## Habilitación de socio y permisos de bibliotecario

### Cuenta de socio

Un bibliotecario autenticado selecciona una cuenta y una ficha de socio ya existentes y solicita su vinculación. El servicio ejecuta una actualización condicional dentro de una transacción, equivalente a:

```sql
UPDATE biblioteca.users
SET id_socio = :id_socio
WHERE id_user = :id_user
  AND id_socio IS NULL
  AND NOT EXISTS (
      SELECT 1
      FROM biblioteca.users AS vinculada
      WHERE vinculada.id_socio = :id_socio
  )
RETURNING id_user, id_socio;
```

Una fila devuelta significa que se creó el vínculo. Cero filas significa que la cuenta no existe, ya estaba vinculada o la ficha ya estaba ocupada; el servicio hace las lecturas necesarias para distinguir `404 Not Found` de `409 Conflict` sin modificar datos. La condición sobre la cuenta impide que dos solicitudes le asignen fichas distintas. El `UNIQUE` de `users.id_socio` sigue siendo la garantía definitiva cuando dos cuentas intentan tomar la misma ficha bajo concurrencia: la transacción perdedora recibe una violación de unicidad, revierte y responde `409`. No se usa una comprobación previa como única protección (RB-02).

Desde la siguiente autorización, la cuenta puede consultar su historial, gestionar sus favoritos y recibir recomendaciones; la ficha puede seguir recibiendo préstamos en mostrador antes de tener cuenta (RB-02 y RB-04).

### Cuenta de bibliotecario

El registro público nunca acepta un rol ni un `id_bibliotecario`. El permiso se asigna mediante una operación administrativa separada que vincula una cuenta existente con una fila existente de `bibliotecario`, respetando la unicidad. A partir de ese vínculo, las operaciones de gestión obtienen el bibliotecario responsable desde la identidad autenticada (RB-03).

El mecanismo que autoriza la primera asignación —script controlado, consola interna o un administrador inicial— no está definido por las reglas y queda pendiente de revisión. Hasta resolverlo no se expondrá un endpoint público ni se inferirá el permiso por dominio de correo.

## Flujo de `login.html`

1. `GET /login` sirve el HTML desde la misma aplicación FastAPI. La página contiene los formularios de ingreso y registro, mensajes accesibles de validación y una sección inicialmente oculta donde se renderiza el catálogo.
2. El navegador valida solo aspectos de experiencia de uso; el backend repite todas las validaciones. El formulario de registro llama a `POST /register`. Si recibe `201`, informa el alta y habilita el formulario de ingreso; el registro no concede permisos ni emite un JWT. El formulario de ingreso deshabilita temporalmente el botón para evitar envíos accidentales repetidos y llama a `POST /login` por HTTPS.
3. Un `401` muestra un mensaje genérico de credenciales incorrectas. Un `422` muestra errores de formato sin revelar datos internos. Errores de red o servidor se informan sin imprimir la respuesta cruda ni credenciales.
4. Con login correcto, el JavaScript asigna `access_token` a una variable privada en memoria. No lo escribe en `localStorage`, `sessionStorage`, cookies, la URL ni el DOM. A continuación, sin navegar a otra página, llama a `GET /catalogo` con `Authorization: Bearer <token>` y renderiza el resultado en la sección de catálogo de `login.html` (RB-01).
5. Mientras la pestaña permanezca abierta, las llamadas privadas reutilizan la variable en memoria. Una recarga o cierre de la página pierde el token y exige iniciar sesión nuevamente. Si una llamada devuelve `401`, la interfaz borra la variable, oculta y limpia el catálogo y vuelve a mostrar el formulario de ingreso.
6. Cerrar sesión realiza la misma limpieza local. Con JWT de acceso sin estado, el token seguiría siendo criptográficamente válido hasta `exp`; una revocación inmediata exigiría diseño y datos adicionales.

El token Bearer en memoria es la decisión propuesta para esta versión. Limita la persistencia ante una recarga, pero un script inyectado en la página podría leerlo mientras la sesión está activa; por eso la implementación deberá evitar scripts de terceros, escapar el contenido renderizado y definir una política de seguridad de contenido apropiada.

## Reproducción y prueba de RLS en Supabase

El RLS ya aplicado en Supabase todavía no está representado en los archivos SQL del repositorio. Antes de implementar, se debe inventariar el estado remoto con una conexión administrativa y guardar una migración reproducible, sin contraseñas, que refleje exactamente ese estado. La evidencia mínima se obtiene de `pg_class`, `pg_roles`, `information_schema.role_table_grants` y `pg_policies`:

```sql
SELECT n.nspname AS esquema, c.relname AS tabla,
       c.relrowsecurity AS rls, c.relforcerowsecurity AS force_rls
FROM pg_class AS c
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE n.nspname = 'biblioteca' AND c.relkind = 'r'
ORDER BY c.relname;

SELECT schemaname, tablename, policyname, roles, cmd, qual, with_check
FROM pg_policies
WHERE schemaname = 'biblioteca'
ORDER BY tablename, policyname;

SELECT rolname, rolsuper, rolinherit, rolcreaterole, rolcreatedb, rolcanlogin,
       rolbypassrls
FROM pg_roles
WHERE rolname = 'fastapi_app';

SELECT grantee, table_name, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'biblioteca' AND grantee = 'fastapi_app'
ORDER BY table_name, privilege_type;

SELECT grantee, object_name, privilege_type
FROM information_schema.usage_privileges
WHERE object_schema = 'biblioteca' AND grantee = 'fastapi_app'
ORDER BY object_name, privilege_type;
```

La migración futura debe poder ejecutarse sobre una base nueva y, de forma idempotente cuando corresponda, realizar estos pasos:

1. Crear o documentar el rol de conexión propuesto `fastapi_app` con `LOGIN`, `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE` y `NOBYPASSRLS`. Su contraseña se configura fuera del repositorio y no se incluye en la migración.
2. Conceder solo `CONNECT` a la base, `USAGE` al esquema `biblioteca`, los permisos de tablas que requiere la aplicación y `USAGE, SELECT` sobre sus secuencias. El rol no debe ser propietario de las tablas ni heredar un rol que evada RLS.
3. Ejecutar `ALTER TABLE biblioteca.<tabla> ENABLE ROW LEVEL SECURITY` para cada tabla alcanzada y recrear, con nombres explícitos, las políticas recuperadas de `pg_policies`. No se usará una política genérica inventada si difiere de lo aplicado en Supabase.
4. Revocar accesos no previstos y mantener `biblioteca` fuera de los esquemas expuestos por la Data API, como establece `docs/postgresql_supabase.md`.

La API usa una conexión compartida: RB-01 a RB-04 se aplican en FastAPI y no se delegan a claims de Supabase. RLS funciona como defensa adicional y límite del rol de base de datos; una política que permita al rol de aplicación operar sobre varias filas no autoriza al cliente HTTP a omitir los controles de servicio.

La verificación se hará primero en una base PostgreSQL desechable restaurada desde el esquema y la migración de RLS. Con una sesión administrativa se ejecutará `SET ROLE fastapi_app` y se comprobará `current_user`, `rolsuper = false` y `rolbypassrls = false`. Dentro de una transacción que finaliza con `ROLLBACK`, se probarán las operaciones permitidas y se confirmará que una operación no autorizada por grants o políticas falle. Luego se iniciará FastAPI con una URL de prueba que use ese rol y se ejecutarán registro, login, catálogo y vinculación; repetir las pruebas con el propietario de las tablas no sirve como evidencia de RLS porque el propietario puede evadirlo si no se fuerza.

## Plan de pruebas

Durante este paso no se ejecutan pruebas porque todavía no existe la implementación. En el paso siguiente se crearán fixtures para cuentas sin vínculo, socios vinculados, dos socios distintos y bibliotecarios; el hash y el JWT se probarán con configuración de test. La integración de restricciones se verificará con PostgreSQL, no solo con mocks.

| Regla | Escenario y entrada | Resultado esperado | Nivel |
|---|---|---|---|
| RB-01 | Registrar `persona@example.com` y luego `PERSONA@example.com`. | El primer registro devuelve `201`; el segundo `409`; queda una sola cuenta. Probar también dos solicitudes concurrentes. | Integración API/PostgreSQL |
| RB-01 | Registrar contraseñas de 14, 15, 128 y 129 caracteres. | Se rechazan 14 y 129 con `422`; se aceptan 15 y 128 y la base contiene hashes Argon2id verificables, nunca el texto original. | Servicio y API parametrizada |
| RB-01 | Login con correo existente y contraseña incorrecta. | `401`, mensaje genérico, sin JWT y sin diferencias de mensaje respecto de un correo inexistente. | Servicio y API |
| RB-01 | Inspeccionar un JWT emitido y usar otro cuya fecha `exp` ya pasó para consultar `/catalogo`. | El primero declara HS256 y vence 30 minutos después de `iat`; el vencido recibe `401` con desafío Bearer y el servicio de catálogo no se ejecuta. | Unidad de dependencia y API |
| RB-01 | Registrar una cuenta y consultar `/catalogo` con su token. | `200`; la cuenta no necesita ficha vinculada. | API |
| RB-01 | Completar el formulario de `login.html`, observar la carga del catálogo y recargar la página. | El navegador envía el Bearer al catálogo sin cambiar de página; el token no aparece en almacenamientos persistentes y la recarga exige un nuevo login. | Prueba de interfaz |
| RB-02, RB-04 | La cuenta recién registrada consulta `/me/prestamos`. | `403`; tras la vinculación por bibliotecario, consulta solo el historial de su ficha. | Servicio y API |
| RB-02 | Dos bibliotecarios intentan vincular simultáneamente la misma cuenta con dos fichas distintas. | Una transacción actualiza y la otra recibe `409`; la cuenta queda vinculada a una sola ficha. | Integración concurrente con PostgreSQL |
| RB-02 | Dos bibliotecarios intentan vincular simultáneamente dos cuentas distintas con la misma ficha. | Una transacción confirma y la otra revierte por la restricción `UNIQUE` de `users.id_socio` y responde `409`; existe un solo vínculo. | Integración concurrente con PostgreSQL |
| RB-04 | El socio A intenta acceder a datos del socio B cambiando URL, query o cuerpo. | La ruta personal ignora/rechaza el identificador ajeno y nunca devuelve datos de B. Si prueba una ruta administrativa, recibe `403`. | API e integración |
| RB-03 | Una cuenta común intenta vincular fichas o gestionar catálogo. | `403`; no se modifica la base. | Servicio y API |
| RB-03 | Un bibliotecario autenticado registra una operación administrativa. | La operación usa su `id_bibliotecario`, no un identificador enviado por el cliente. | Servicio e integración |
| RB-01 | Token con firma alterada, algoritmo no permitido, `sub` inválido o cuenta inexistente. | `401` en todos los casos y ningún acceso a la operación privada. | Unidad y API parametrizada |
| RB-01 a RB-04 | Ejecutar la suite de integración con la URL PostgreSQL del rol `fastapi_app`. | Registro, login y operaciones autorizadas funcionan; una operación fuera de sus grants/políticas falla. El rol no es superusuario, propietario ni `BYPASSRLS`. | Integración FastAPI/PostgreSQL |

Los tests unitarios usarán mocks solo para aislar persistencia o reloj. Las pruebas de integración comprobarán `uq_users_email` y los vínculos uno a uno en una base PostgreSQL desechable. Los casos concurrentes usarán dos conexiones y transacciones independientes, coordinadas con una barrera para que ambas alcancen la actualización antes de confirmar; no se simularán con llamadas secuenciales ni con SQLite. Además de las respuestas HTTP, se consultará el estado final para verificar que exista exactamente un vínculo. Al completar la funcionalidad se ejecutará primero el módulo de autenticación y luego la suite completa con `pytest-cov`, exigiendo al menos 80 % sobre el paquete real de la aplicación, conforme al flujo del proyecto.

## Decisiones pendientes de revisión humana posteriores a la Etapa 8

La implementación conserva estas decisiones fuera del alcance aprobado:

1. Los parámetros concretos de costo de Argon2id y el uso o no de un `pepper`; el algoritmo y el intervalo de 15 a 128 caracteres quedan propuestos para esta versión.
2. Los valores de `iss` y `aud`, la rotación del secreto HS256 y si la primera versión necesita refresh tokens o revocación inmediata; HS256 y 30 minutos quedan propuestos para esta versión.
3. El inventario remoto y la migración exacta del RLS ya aplicado, incluido el nombre definitivo del rol de FastAPI (`fastapi_app` es el nombre propuesto).
4. El procedimiento administrativo y auditable para asignar el primer bibliotecario y para retirar ese permiso.
5. Si una misma cuenta puede estar vinculada simultáneamente a una ficha de socio y a una de bibliotecario. El esquema lo permite, pero RB-01 a RB-04 no definen esa combinación.
6. Si se requiere verificación del correo, recuperación de contraseña, bloqueo por intentos o baja de cuentas. Estas funciones no aparecen en RB-01 a RB-04 y no se incorporarán implícitamente.

## Secuencia aplicada en la Etapa 8

La implementación local siguió esta secuencia; la aplicación remota del punto 6 sigue pendiente:

1. Se definió la configuración y las dependencias criptográficas sin fijar secretos en el código.
2. Se crearon modelos SQLAlchemy, repositorios de cuentas y catálogo, y esquemas Pydantic.
3. Se implementaron y probaron los servicios de hash, registro, verificación y emisión de JWT.
4. Se implementaron las dependencias de identidad, socio y bibliotecario, y las rutas de registro/login.
5. Se creó `login.html` con token en memoria y catálogo en la misma página.
6. Se versionó y verificó la migración RLS en PostgreSQL local con el rol `fastapi_app`; resta aplicarla en Supabase.
7. Se ejecutaron pruebas de API, permisos, concurrencia e integración PostgreSQL y se midió la cobertura.
8. Se actualizó la documentación operativa con las decisiones implementadas y los pasos pendientes.
