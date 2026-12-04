# Fundamentos de Programación Asistida por IA

Aplicación de biblioteca en FastAPI y PostgreSQL para el TP final de la
Diplomatura UNAJ. Incluye autenticación JWT, catálogo e inventario, circulación,
informe de actividad y recomendaciones por autores favoritos.

- **Repositorio público:**
  [github.com/marianof2000/tp-fund-prog-ia](https://github.com/marianof2000/tp-fund-prog-ia)
- **Informe y matriz final:**
  [docs/informe_final.md](docs/informe_final.md)
- **Arquitectura:** [documento](docs/arquitectura.md) y
  [diagrama Mermaid](docs/arquitectura.mmd)
- **Reglas de negocio:** [docs/reglas_negocio.md](docs/reglas_negocio.md)
- **Bitácora de IA:** [docs/bitacora_prompts.md](docs/bitacora_prompts.md)
- **Despliegue, hotfix y rollback:**
  [docs/plan_despliegue.md](docs/plan_despliegue.md)

## Instalación y configuración desde un clon nuevo

Requisitos: Git, Python 3.12, `uv`, cliente PostgreSQL (`psql`) y una instancia
PostgreSQL 17 accesible. El rol que aplica las migraciones debe poder crear o
validar `fastapi_app` y administrar los objetos del esquema `biblioteca`.

```bash
git clone https://github.com/marianof2000/tp-fund-prog-ia.git
cd tp-fund-prog-ia
uv sync --locked
```

Definí temporalmente la URL administrativa y aplicá los scripts ejecutables en
orden. `002` verifica el esquema y `005` diagnostica ISBN: son consultas de
sólo lectura, no migraciones.

```bash
export MIGRATION_DATABASE_URL="postgresql://ADMINISTRADOR@HOST:5432/postgres"

psql "$MIGRATION_DATABASE_URL" -v ON_ERROR_STOP=1 \
  -f sql/postgresql/001_esquema_inicial.sql
psql "$MIGRATION_DATABASE_URL" -v ON_ERROR_STOP=1 \
  -f sql/postgresql/003_fastapi_role_rls.sql
psql "$MIGRATION_DATABASE_URL" -v ON_ERROR_STOP=1 \
  -f sql/postgresql/004_catalogo_role_rls.sql
psql "$MIGRATION_DATABASE_URL" -v ON_ERROR_STOP=1 \
  -f sql/postgresql/006_circulacion_role_rls.sql
psql "$MIGRATION_DATABASE_URL" -v ON_ERROR_STOP=1 \
  -f sql/postgresql/007_recomendaciones_role_rls.sql
```

Asigná una contraseña a `fastapi_app` por un canal seguro y fuera de los
scripts. Luego copiá la plantilla y reemplazá ambos marcadores; son las únicas
variables requeridas por `src/tp_final/config.py`.

```bash
cp .env.example .env
# Editar DATABASE_URL para usar fastapi_app y generar JWT_SECRET con 32 bytes
# aleatorios como mínimo.
uv run tp-final
```

La aplicación queda disponible en `http://127.0.0.1:8000/login`; la
documentación interactiva de FastAPI está en `http://127.0.0.1:8000/docs`.

Las migraciones no incluyen contraseñas ni modifican Supabase por sí solas.
Su aplicación remota requiere una conexión administrativa y una verificación
posterior autenticada como `fastapi_app`.

## Pruebas PostgreSQL

La suite requiere dos URLs sobre una base desechable: una administrativa para
los fixtures y otra autenticada como `fastapi_app`. Este recorrido completo no
usa Supabase y presupone que `initdb`, `pg_ctl` y `psql` están en `PATH`:

```bash
TP_TEST_DIR=$(mktemp -d /tmp/tp-final-pg.XXXXXX)
TP_TEST_PORT=55434

initdb -D "$TP_TEST_DIR/data" \
  --auth-local=trust \
  --auth-host=scram-sha-256 \
  --username=pgadmin
pg_ctl -D "$TP_TEST_DIR/data" \
  -l "$TP_TEST_DIR/postgresql.log" \
  -o "-c listen_addresses='' -p $TP_TEST_PORT -k $TP_TEST_DIR" start

psql -h "$TP_TEST_DIR" -p "$TP_TEST_PORT" -U pgadmin -d postgres \
  -v ON_ERROR_STOP=1 -f sql/postgresql/001_esquema_inicial.sql
psql -h "$TP_TEST_DIR" -p "$TP_TEST_PORT" -U pgadmin -d postgres \
  -v ON_ERROR_STOP=1 -f sql/postgresql/003_fastapi_role_rls.sql
psql -h "$TP_TEST_DIR" -p "$TP_TEST_PORT" -U pgadmin -d postgres \
  -v ON_ERROR_STOP=1 -f sql/postgresql/004_catalogo_role_rls.sql
psql -h "$TP_TEST_DIR" -p "$TP_TEST_PORT" -U pgadmin -d postgres \
  -v ON_ERROR_STOP=1 -f sql/postgresql/006_circulacion_role_rls.sql
psql -h "$TP_TEST_DIR" -p "$TP_TEST_PORT" -U pgadmin -d postgres \
  -v ON_ERROR_STOP=1 -f sql/postgresql/007_recomendaciones_role_rls.sql

export TEST_DATABASE_ADMIN_URL="postgresql+psycopg://pgadmin@/postgres?host=$TP_TEST_DIR&port=$TP_TEST_PORT"
export TEST_DATABASE_URL="postgresql+psycopg://fastapi_app@/postgres?host=$TP_TEST_DIR&port=$TP_TEST_PORT"

UV_CACHE_DIR=/tmp/uv-cache uv run pytest \
  --cov=tp_final \
  --cov-report=term-missing \
  --cov-fail-under=80
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests
git diff --check

pg_ctl -D "$TP_TEST_DIR/data" stop
```

La URL administrativa se usa sólo para preparar y limpiar datos aislados. Las
solicitudes de FastAPI se ejecutan con `fastapi_app`; la suite verifica además
que el rol efectivo sea ése y que RLS permanezca activo. El directorio temporal
queda disponible al terminar para inspeccionar el log o descartarlo de forma
manual.

## Integración continua

El workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml) se ejecuta
en cada `push` y no se conecta a Supabase. Sus dos jobs independientes:

- levantan PostgreSQL 17, aplican `001`, `003`, `004`, `006` y `007`, asignan
  una contraseña efímera al rol `fastapi_app` y ejecutan la suite completa con
  el mínimo de cobertura del 80 %;
- ejecutan `bandit -r src/tp_final --confidence-level medium` sobre el código
  de la aplicación. El umbral conserva hallazgos de confianza media y alta;
  las composiciones SQL de disponibilidad, formadas sólo por constantes del
  repositorio, fueron revisadas como falsos positivos de confianza baja.

El runner instala la versión declarada en `.python-version` y resuelve todas
las dependencias desde `uv.lock` mediante `uv sync --locked --all-groups`.
Las credenciales visibles en el workflow sólo existen dentro del servicio
desechable de CI. No se usan secretos ni conexiones del proyecto Supabase.

Antes del push se pueden reproducir los mismos controles estáticos con:

```bash
UV_CACHE_DIR=/tmp/uv-cache uv sync --locked --all-groups
UV_CACHE_DIR=/tmp/uv-cache uv run bandit -r src/tp_final --confidence-level medium
UV_CACHE_DIR=/tmp/uv-cache uv run ruff check src tests
git diff --check
```

## Despliegue y recuperación

El procedimiento para desplegar FastAPI sobre PostgreSQL en Supabase, aplicar
migraciones, verificar la versión, resolver hotfixes y volver a una versión
anterior está en [docs/plan_despliegue.md](docs/plan_despliegue.md). El
alojamiento definitivo de FastAPI permanece como decisión pendiente.
