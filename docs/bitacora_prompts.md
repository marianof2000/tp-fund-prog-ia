# Bitácora de prompts

Registrá los intercambios que mejoren las respuestas de la IA mediante un refinamiento del pedido. La entrega final requiere tres casos reales. Al preparar el README, incorporá un resumen de los tres casos y enlazá esta bitácora.

## Caso 1 · Cierre del alcance de la biblioteca

- **Prompt original.** «ok, pasemos a etapa 2».
- **Respuesta inicial.** Definió roles, funciones y recomendaciones personalizadas.
- **Refinamiento real.** «algo más para etapa 2 antes de pasar a etapa 3?»
- **Cambio obtenido.** Precisó qué habilita una ficha de socio vinculada, qué datos necesita un catálogo vacío, qué entrega ofrece la interfaz y cómo se comportan las recomendaciones cuando no hay coincidencias. Además, incorporó un escenario completo desde la carga del ejemplar hasta la devolución.
- **Evidencia.** Estas precisiones quedaron plasmadas en RB-01 a RB-04, RB-10 y RB-18 a RB-20, además de sus casos de aceptación.
- **Validación humana.** El usuario indicó avanzar a la Etapa 3 después de recibir las precisiones.

## Caso 2 · Refinamiento del plan de autenticación

- **Prompt original.** «Leé `AGENTS.md`, `docs/reglas_negocio.md`, `docs/arquitectura.md` y `sql/postgresql/001_esquema_inicial.sql`. Prepará `docs/plan_autenticacion.md` para implementar el registro y el login en FastAPI con PostgreSQL en Supabase.»
- **Respuesta inicial.** Propuso registro y login bajo `/auth`, Argon2id y un JWT de acceso corto, pero dejó pendientes la longitud de las contraseñas, el algoritmo y duración del token, el transporte del JWT y el procedimiento concurrente para vincular socios. Tampoco describía cómo reproducir y probar el RLS remoto.
- **Refinamiento real.** «Alineá las rutas con la consigna (`POST /register`, `POST /login` y `GET /login` para la vista), definí el flujo del token en memoria con carga del catálogo en la misma página, y agregá la actualización condicional y las pruebas de concurrencia para vincular socios. Documentá cómo reproducir el RLS ya aplicado en Supabase y cómo probar con el rol de FastAPI. Incorporá Argon2id, contraseñas de 15 a 128 caracteres y JWT HS256 de 30 minutos como decisiones propuestas para esta versión.»
- **Cambio obtenido.** Se fijaron los contratos de rutas, el token Bearer solo en memoria y la carga de `GET /catalogo` dentro de `login.html`. El plan incorporó una actualización condicional respaldada por la unicidad de `users.id_socio`, dos escenarios concurrentes, el inventario y reproducción del RLS y la verificación con un rol PostgreSQL sin privilegios de evasión. Argon2id, el intervalo de 15 a 128 caracteres y HS256 con vigencia de 30 minutos quedaron como propuestas explícitas.
- **Evidencia.** `docs/plan_autenticacion.md`, secciones «Registro público», «Inicio de sesión y emisión del JWT», «Cuenta de socio», «Flujo de login.html», «Reproducción y prueba de RLS en Supabase» y «Plan de pruebas»; reglas RB-01 a RB-04.
- **Validación humana.** El usuario definió las rutas y solicitó incorporar esas decisiones como propuestas para esta versión; su aprobación definitiva se realizará antes de implementar.

## Casos restantes por registrar

| Caso previsto | Cuándo se completa |
|---|---|
| 3. Plan de recomendaciones | Cuando exista un intercambio real que revise el uso de favoritos, la disponibilidad, el comportamiento alternativo o la actualización de la base. |

Para cada caso registrá el prompt original, un resumen de la primera respuesta, el refinamiento efectivamente usado, el cambio obtenido, la evidencia y la decisión humana. Si otra tarea aporta un ejemplo más claro, usala para sustituir uno de los casos previstos.
