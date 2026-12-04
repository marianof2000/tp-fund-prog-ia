# Informe final · TP de Fundamentos de Programación Asistida por IA

## Identificación

- **Proyecto:** sistema de gestión de biblioteca.
- **Repositorio público:**
  [marianof2000/tp-fund-prog-ia](https://github.com/marianof2000/tp-fund-prog-ia).
- **Tecnologías:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0,
  PostgreSQL 17 en Supabase, Pytest, pytest-cov, Ruff, Bandit y GitHub
  Actions.
- **Fecha de revisión final:** 3 de diciembre de 2026.

## Resumen

El trabajo desarrolló una aplicación web/API de biblioteca con registro y
login, catálogo, gestión administrativa de libros y ejemplares, circulación,
informe de actividad y recomendaciones por autores favoritos. La solución usa
PostgreSQL en Supabase mediante un rol `fastapi_app` de privilegios mínimos y
políticas RLS versionadas. La suite ejecuta integración real con PostgreSQL,
incluidas garantías de concurrencia y aislamiento.

La última ejecución integral local registrada aprobó 60 pruebas sin omisiones
y alcanzó 91,09 % de cobertura sobre `src/tp_final`. GitHub Actions ejecutó con
éxito Pytest y Bandit en `main` para el commit
`d387de1100f1cee61c005c0dbec791aae793653d`.

## Matriz final de cumplimiento

Los estados distinguen **Cumple**, **Cumple con observación**,
**Documentado, no ejecutado** y **Pendiente**.

| Requisito | Estado | Evidencia concreta |
|---|---|---|
| Proyecto nuevo e independiente | Cumple | Raíz propia, `pyproject.toml`, historial Git y antecedente aislado en `docs/referencias/biblioteca_original.sql`. |
| Revisión y adaptación del modelo anterior | Cumple | `sql/postgresql/001_esquema_inicial.sql`, decisiones en `docs/postgresql_supabase.md` y esta matriz final. |
| Alcance y reglas de negocio | Cumple con observación | `docs/reglas_negocio.md` contiene RB-01 a RB-20 y casos de aceptación. RB-02 declara consulta del historial del socio, pero no existe todavía una ruta `/me/prestamos`; requiere implementación o confirmación de exclusión. |
| Arquitectura C4 en Mermaid | Cumple | Contexto y contenedores en `docs/arquitectura.md`; entregable de nivel 2 en `docs/arquitectura.mmd`. |
| Código modular | Cumple con observación | Presentación y composición en `api.py`, servicios en `src/tp_final/services/` y persistencia en `src/tp_final/repositories/`. Los contratos, modelos, seguridad y configuración están separados; las rutas permanecen centralizadas en un `api.py` extenso, una mejora de mantenibilidad no bloqueante. |
| Modelo relacional con `users` y al menos tres tablas | Cumple | 001 crea once tablas relacionadas, incluida `users`; 007 agrega `socio_autor_favorito`. SQLAlchemy las representa en `models.py`. |
| Baja lógica e historial | Cumple | `libro` y `ejemplar` usan `is_active/deleted_at`; préstamos y relaciones se conservan. Migraciones 001/004 y pruebas de `test_inventory_api.py`. |
| Migraciones PostgreSQL reproducibles | Cumple | Cadena ejecutable 001, 003, 004, 006 y 007; verificación 002 y diagnóstico 005. Etapas 9–13 de la bitácora registran repetición y pruebas. |
| Rol de aplicación y RLS | Cumple | 003 crea o valida `fastapi_app`; 004/006/007 limitan columnas y políticas. `test_rls_role.py` y pruebas de favoritos verifican rol, permisos y aislamiento. |
| PostgreSQL en la nube | Cumple | Supabase y esquema `biblioteca` documentados en `docs/postgresql_supabase.md`; bitácora registra migraciones y pruebas manuales de catálogo, circulación e informe. |
| Conexión desde equipo local | Cumple | Procedimiento DBeaver/TLS en `docs/postgresql_supabase.md`; bitácora registra verificaciones directas de `is_active`, `deleted_at`, préstamos e informe en Supabase. |
| Conexión desde Google Colab | Documentado, no ejecutado | `docs/postgresql_supabase.md` incluye secretos, CA, Session pooler y código Psycopg. No se encontró en la bitácora un resultado de ejecución desde Colab; falta correrlo y registrar la salida. |
| Variables de entorno y secretos fuera del código | Cumple | `src/tp_final/config.py`, `.env.example` y `.gitignore`. `.env`, claves y certificados no están versionados. |
| Plan previo de autenticación | Cumple | `docs/plan_autenticacion.md` precede a la implementación y registra contratos, Argon2id, JWT, permisos, RLS y pruebas. |
| Registro, login, JWT y rutas privadas | Cumple | `POST /register`, `POST /login`, `HTTPBearer`, `get_current_user`, Argon2id, HS256 y 30 minutos en `api.py`, `dependencies.py` y `security.py`; pruebas en `test_auth_api.py`. |
| Interfaz `login.html` | Cumple | `templates/login.html` y `static/login.js`; el token se mantiene en memoria y carga `GET /catalogo` en la misma página. |
| Operaciones principales con autorización | Cumple | Rutas administrativas de autores, editoriales, libros y ejemplares con alta, consulta, edición, baja y restauración; `require_bibliotecario` y pruebas de permisos. |
| Circulación y concurrencia | Cumple | Alta/devolución, bloqueos libro → ejemplar e índice único parcial. `test_circulation_api.py` prueba carreras de préstamo, baja y devolución con PostgreSQL real. |
| Consulta analítica parametrizada con `JOIN` y `GROUP BY` | Cumple | `GET /admin/informes/actividad` y `repositories/reports.py`; fechas enlazadas, agrupación por libro y pruebas de extremos, historial, orden y permisos. |
| Plan previo de nueva funcionalidad | Cumple | `docs/plan_recomendaciones.md` define favoritos, RLS, recomendaciones, casos vacíos y pruebas antes de implementar. |
| Nueva funcionalidad implementada | Cumple con observación | 007, rutas `/autores`, `/me/autores-favoritos` y `/me/recomendaciones`, aislamiento por `set_config(..., true)` y ocho pruebas específicas. El recorrido manual de estas rutas contra Supabase quedó pendiente en la bitácora. |
| Pytest, fixtures y mocks | Cumple | `tests/conftest.py` prepara PostgreSQL; ocho módulos cubren autenticación, permisos, catálogo, circulación, informe, recomendaciones y RLS. `monkeypatch` aísla una carrera controlada y PostgreSQL real conserva RLS/concurrencia. |
| Cobertura mínima de 80 % | Cumple | Etapa 13: 60 pasaron, 0 fallaron, 0 omitidas y 91,09 %. El workflow usa `--cov-fail-under=80`. |
| GitHub Actions con Pytest y Bandit en cada push | Cumple | `.github/workflows/ci.yml`; ejecución pública `47160834313` finalizada con `success` sobre `d387de1`. Advertencias de Node.js 20 quedan como mantenimiento. |
| `AGENT.md` e instrucciones operativas | Cumple | `AGENT.md` documenta el agente solicitado y remite a `AGENTS.md`, que define contexto, arquitectura, seguridad y verificación. |
| Al menos dos skills locales | Cumple | `.agents/skills/revisar-modelo-biblioteca/SKILL.md` y `.agents/skills/verificar-pruebas-biblioteca/SKILL.md`; uso explicado en `docs/flujo_ia.md`. |
| Bitácora de IA con tres prompts refinados | Cumple | Los Casos 1–3 de `docs/bitacora_prompts.md` separan prompt original, problema, refinamiento, cambio, evidencia y verificación posterior. |
| README de instalación y ejecución | Cumple | `README.md` incluye configuración, cadena SQL, suite local, CI, despliegue y enlaces de documentación. |
| Plan de despliegue y hotfix | Cumple como plan | `docs/plan_despliegue.md` cubre entorno, secretos, migraciones, smoke tests, hotfix, rollback de aplicación y recuperación de base. No se eligió alojamiento ni se ejecutó un despliegue. |
| Repositorio público | Cumple con publicación pendiente | El 03/12/2026 la página respondió HTTP 200 sin autenticación y la API de GitHub informó `private: false`, `visibility: public`. La rama remota `main` ya incluye `2c22e39`; este informe y los ajustes de Etapa 15 aún deben publicarse. |
| Informe final y conclusión | Cumple localmente | Este documento reúne desarrollo, decisiones, IA, resultados, limitaciones, enlace y conclusión; queda pendiente incluirlo en el remoto. |

## Desarrollo realizado

### Modelo y persistencia

El esquema original se adaptó a PostgreSQL con identidades, claves foráneas,
restricciones, índices y baja lógica. El índice único parcial de préstamos
pendientes garantiza a nivel motor que un ejemplar no tenga dos préstamos
abiertos. ISBN, código de inventario y vínculos cuenta–socio preservan sus
unicidades incluso ante bajas o carreras.

La aplicación se conecta directamente al motor PostgreSQL mediante SQLAlchemy,
sin usar Supabase Auth ni exponer `biblioteca` en la Data API. Las migraciones
separan el rol administrativo de `fastapi_app`: la API no puede elevar
privilegios, borrar libros o ejemplares físicamente ni modificar columnas fuera
de sus contratos.

### Autenticación y permisos

Las cuentas usan correo normalizado, contraseña de 15 a 128 caracteres y hash
Argon2id. El login emite JWT HS256 de 30 minutos. `HTTPBearer` integra el token
con Swagger y `get_current_user` relee la cuenta; las dependencias de socio y
bibliotecario producen `403` cuando el vínculo requerido no existe.

`login.html` ofrece registro e inicio de sesión. JavaScript conserva el token
sólo en una variable, lo envía como Bearer y carga el catálogo sin cambiar de
página. No usa `localStorage`, `sessionStorage` ni cookies persistentes.

### Catálogo y circulación

El catálogo administrativo acepta ISBN-10 e ISBN-13, valida el dígito de
control y persiste ISBN-13. Libro y autorías se guardan en una transacción. Los
ejemplares conservan su libro, código único, estado físico e historial de baja.
Las bajas comprueban préstamos pendientes y coordinan locks en orden
libro → ejemplar.

Préstamo y devolución toman el bibliotecario de la sesión y la fecha operativa
de `America/Argentina/Buenos_Aires`. La devolución actualiza sólo pendientes.
Las pruebas concurrentes validan un ganador en préstamos o devoluciones
simultáneos y estados finales consistentes al competir con una baja.

### Informe y recomendaciones

El informe de actividad recibe un rango inclusivo, enlaza los parámetros y
ejecuta `JOIN` y `GROUP BY` sobre préstamo, ejemplar y libro. Incluye historial
de filas inactivas y aplica el orden definido por RB-16/RB-17.

La funcionalidad nueva permite gestionar autores favoritos y recomendar sólo
libros disponibles. Con favoritos usa coincidencias sin duplicados; sin ellos,
ordena por popularidad histórica e incluye libros con cero préstamos. RLS
resuelve el socio desde el `sub` del JWT mediante un contexto local a la
transacción, evitando que una conexión reutilizada herede identidad.

## Decisiones técnicas principales

- una aplicación FastAPI modular con capas API → servicios → persistencia;
- PostgreSQL 17 en Supabase, esquema privado `biblioteca` y SQLAlchemy 2.0;
- contraseñas Argon2id y JWT HS256 corto, con secreto externo;
- autorización HTTP en FastAPI y RLS como defensa adicional;
- grants por columna y rol `fastapi_app` sin `SUPERUSER` ni `BYPASSRLS`;
- baja lógica para preservar relaciones e historial;
- restricciones e índices del motor más locks explícitos para concurrencia;
- nueva funcionalidad determinística y explicable, basada en favoritos,
  disponibilidad y popularidad;
- CI con PostgreSQL real, cobertura mínima y análisis Bandit.

## Uso de inteligencia artificial

La IA se utilizó como asistente de análisis, planificación, implementación y
verificación, bajo las instrucciones versionadas en `AGENTS.md`. Las reglas
RB y la arquitectura se recuperaron antes de cada cambio. Autenticación y
recomendaciones tuvieron planes previos, y las decisiones abiertas se cerraron
mediante refinamientos humanos antes de programar.

Dos skills locales guiaron la revisión del modelo y las pruebas. La bitácora no
se limita a copiar prompts: los Casos 1–3 muestran qué faltaba en la respuesta
inicial, qué aclaró el usuario, qué cambió y cómo se comprobó después. Los
registros técnicos posteriores conservan comandos, motores, permisos,
concurrencia, cobertura y verificaciones manuales.

La recuperación contextual implementada en el proceso es textual sobre
Markdown y código. No se incorporó un RAG con embeddings dentro de la
aplicación; su obligatoriedad quedó señalada desde el plan como una cuestión a
confirmar con el docente.

## Resultados comprobados

- migraciones ejecutadas y repetidas en PostgreSQL 17 desechable;
- políticas 003, 004, 006 y 007 aplicadas y verificadas en Supabase;
- catálogo y baja/restauración comprobados manualmente con libro 2 y ejemplar
  3;
- circulación comprobada en Supabase con socio 4 y posterior informe por
  fecha;
- 60 pruebas locales aprobadas, ninguna omitida, cobertura 91,09 %;
- concurrencia, RLS y reutilización de conexiones probadas con PostgreSQL real;
- Ruff y `git diff --check` sin errores en sus respectivas etapas;
- GitHub Actions público completado con éxito para Pytest y Bandit en
  `d387de1`.

## Planes documentados frente a acciones ejecutadas

| Tema | Documentado | Ejecutado y comprobado |
|---|---|---|
| Autenticación | Plan de contratos, seguridad, RLS y pruebas | Implementación, suite y flujo de `login.html`. |
| Catálogo y circulación | Planes de rutas, transacciones, permisos y concurrencia | API, migraciones, pruebas locales y recorridos manuales parciales en Supabase. |
| Recomendaciones | Plan, migración RLS y flujo Swagger | Implementación y pruebas HTTP locales; falta el recorrido manual final en Supabase. |
| Conexión local a Supabase | DBeaver, Session pooler y TLS | Verificaciones manuales registradas. |
| Conexión desde Colab | Código y secretos documentados | No hay ejecución registrada. |
| CI | Workflow reproducible | Ejecución exitosa en GitHub Actions para `d387de1`. |
| Despliegue y hotfix | Plan completo, smoke tests y recuperación | No se eligió alojamiento ni se desplegó FastAPI. |

## Limitaciones y pendientes

1. **Publicar el cierre.** `origin/main` ya contiene `2c22e39`, pero todavía no
   incluye los cambios de Etapa 15. Se deben revisar, confirmar y enviar antes
   de entregar; el nuevo push debe volver a dejar Pytest y Bandit verdes.
2. **Colab.** Ejecutar el bloque de `docs/postgresql_supabase.md` y registrar
   la conexión exitosa sin revelar secretos.
3. **Historial del socio.** Confirmar si RB-02 forma parte del alcance exigido.
   Si corresponde, implementar `GET /me/prestamos` obteniendo el socio desde el
   JWT, con RLS/pruebas de aislamiento; si no, ajustar la regla y el alcance con
   aprobación humana.
4. **Recomendaciones remotas.** Completar y registrar el recorrido Swagger con
   el socio 4 contra Supabase.
5. **Despliegue.** Elegir alojamiento y completar salud, logs, límites de
   conexión, RTO/RPO y capacidades de rollback. El apartado solicitado es un
   plan, no evidencia de un despliegue real.
6. **Mantenimiento de CI.** Actualizar las acciones que generaron advertencias
   de Node.js 20 cuando exista una versión recomendada y volver a verificar.
7. **Mantenibilidad.** Separar las rutas de `api.py` en routers por dominio es
   una mejora futura; las capas de negocio y persistencia ya están separadas.

## Conclusión

El proyecto satisface el núcleo técnico de la consigna: arquitectura y reglas
documentadas, aplicación FastAPI funcional, PostgreSQL en Supabase, seguridad
con JWT y RLS, operaciones de negocio, consulta analítica, funcionalidad nueva,
pruebas por encima del 80 %, automatización pública y planes operativos. La
evidencia más fuerte es reproducible: migraciones versionadas, pruebas con el
rol real, casos concurrentes y CI exitoso.

La entrega queda lista para revisión, pero no debe declararse cerrada sin
publicar este informe y resolver o aceptar explícitamente los pendientes de
Colab e historial del socio. El despliegue real no se presenta como ejecutado:
se entrega el plan solicitado, con sus decisiones todavía abiertas claramente
señaladas.

Se verificó la aplicación desde Google Colab en el commit <2c22e399ef7d0d843b740a05016a1bfe1dd1567c>. FastAPI se conectó a Supabase con el rol fastapi_app. El login y la consulta autenticada del catálogo devolvieron HTTP 200, y el catálogo incluyó el libro de prueba.