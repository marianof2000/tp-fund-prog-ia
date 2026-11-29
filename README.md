# Fundamentos de Programación Asistida por IA

Aplicación de biblioteca en FastAPI y PostgreSQL. La Etapa 8 implementa
registro, login con JWT, catálogo privado y vinculación cuenta–socio.

## Configuración local

1. Instalá las dependencias con `uv sync`.
2. Aplicá `sql/postgresql/001_esquema_inicial.sql` y luego
   `sql/postgresql/003_fastapi_role_rls.sql` con una conexión administrativa.
3. Asigná una contraseña al rol `fastapi_app` por un canal seguro.
4. Copiá `.env.example` a `.env` y configurá `DATABASE_URL` y un
   `JWT_SECRET` aleatorio de al menos 32 bytes.
5. Iniciá la aplicación con `uv run tp-final` y abrí
   `http://127.0.0.1:8000/login`.

La migración crea el rol sin contraseña y no modifica Supabase por sí sola.
Su aplicación en el proyecto remoto queda como una operación posterior.

## Pruebas PostgreSQL

La suite requiere dos URLs sobre una base desechable con los scripts ya
aplicados:

```bash
TEST_DATABASE_ADMIN_URL='postgresql+psycopg://administrador:...@host/base' \
TEST_DATABASE_URL='postgresql+psycopg://fastapi_app:...@host/base' \
uv run pytest --cov=tp_final --cov-report=term-missing --cov-fail-under=80
```

La URL administrativa se usa solo para preparar datos aislados; todas las
solicitudes de FastAPI se ejecutan con `fastapi_app` y RLS activo.
