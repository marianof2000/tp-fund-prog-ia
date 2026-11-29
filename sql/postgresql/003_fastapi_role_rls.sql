-- Ejecutar como administrador después de 001_esquema_inicial.sql.
-- No configura contraseñas. En Supabase, asignarla por un canal seguro al aplicar.

BEGIN;

DO $$
DECLARE
    fastapi_role pg_catalog.pg_roles%ROWTYPE;
BEGIN
    SELECT *
    INTO fastapi_role
    FROM pg_catalog.pg_roles
    WHERE rolname = 'fastapi_app';

    IF NOT FOUND THEN
        CREATE ROLE fastapi_app
            LOGIN
            NOINHERIT
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOREPLICATION
            NOBYPASSRLS;
    ELSE
        IF NOT fastapi_role.rolcanlogin THEN
            RAISE EXCEPTION
                'fastapi_app tiene un atributo inesperado: se esperaba LOGIN';
        END IF;
        IF fastapi_role.rolinherit THEN
            RAISE EXCEPTION
                'fastapi_app tiene un atributo inesperado: se esperaba NOINHERIT';
        END IF;
        IF fastapi_role.rolsuper THEN
            RAISE EXCEPTION
                'fastapi_app tiene un atributo inesperado: se esperaba NOSUPERUSER';
        END IF;
        IF fastapi_role.rolcreatedb THEN
            RAISE EXCEPTION
                'fastapi_app tiene un atributo inesperado: se esperaba NOCREATEDB';
        END IF;
        IF fastapi_role.rolcreaterole THEN
            RAISE EXCEPTION
                'fastapi_app tiene un atributo inesperado: se esperaba NOCREATEROLE';
        END IF;
        IF fastapi_role.rolreplication THEN
            RAISE EXCEPTION
                'fastapi_app tiene un atributo inesperado: se esperaba NOREPLICATION';
        END IF;
        IF fastapi_role.rolbypassrls THEN
            RAISE EXCEPTION
                'fastapi_app tiene un atributo inesperado: se esperaba NOBYPASSRLS';
        END IF;
    END IF;
END $$;

DO $$
BEGIN
    EXECUTE format(
        'GRANT CONNECT ON DATABASE %I TO fastapi_app',
        current_database()
    );
END $$;

REVOKE ALL ON SCHEMA biblioteca FROM PUBLIC;
GRANT USAGE ON SCHEMA biblioteca TO fastapi_app;

GRANT SELECT ON TABLE
    biblioteca.persona,
    biblioteca.socio,
    biblioteca.bibliotecario,
    biblioteca.editorial,
    biblioteca.libro,
    biblioteca.ejemplar,
    biblioteca.prestamo
TO fastapi_app;

GRANT SELECT, INSERT ON TABLE biblioteca.users TO fastapi_app;
GRANT UPDATE (password_hash, id_socio) ON TABLE biblioteca.users TO fastapi_app;
GRANT USAGE, SELECT ON SEQUENCE biblioteca.users_id_user_seq TO fastapi_app;

ALTER TABLE biblioteca.persona ENABLE ROW LEVEL SECURITY;
ALTER TABLE biblioteca.socio ENABLE ROW LEVEL SECURITY;
ALTER TABLE biblioteca.bibliotecario ENABLE ROW LEVEL SECURITY;
ALTER TABLE biblioteca.telefono_socio ENABLE ROW LEVEL SECURITY;
ALTER TABLE biblioteca.editorial ENABLE ROW LEVEL SECURITY;
ALTER TABLE biblioteca.autor ENABLE ROW LEVEL SECURITY;
ALTER TABLE biblioteca.libro ENABLE ROW LEVEL SECURITY;
ALTER TABLE biblioteca.ejemplar ENABLE ROW LEVEL SECURITY;
ALTER TABLE biblioteca.prestamo ENABLE ROW LEVEL SECURITY;
ALTER TABLE biblioteca.libro_autor ENABLE ROW LEVEL SECURITY;
ALTER TABLE biblioteca.users ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS fastapi_persona_select ON biblioteca.persona;
CREATE POLICY fastapi_persona_select ON biblioteca.persona
    FOR SELECT TO fastapi_app USING (TRUE);

DROP POLICY IF EXISTS fastapi_socio_select ON biblioteca.socio;
CREATE POLICY fastapi_socio_select ON biblioteca.socio
    FOR SELECT TO fastapi_app USING (TRUE);

DROP POLICY IF EXISTS fastapi_bibliotecario_select ON biblioteca.bibliotecario;
CREATE POLICY fastapi_bibliotecario_select ON biblioteca.bibliotecario
    FOR SELECT TO fastapi_app USING (TRUE);

DROP POLICY IF EXISTS fastapi_editorial_select ON biblioteca.editorial;
CREATE POLICY fastapi_editorial_select ON biblioteca.editorial
    FOR SELECT TO fastapi_app USING (TRUE);

DROP POLICY IF EXISTS fastapi_libro_select ON biblioteca.libro;
CREATE POLICY fastapi_libro_select ON biblioteca.libro
    FOR SELECT TO fastapi_app USING (TRUE);

DROP POLICY IF EXISTS fastapi_ejemplar_select ON biblioteca.ejemplar;
CREATE POLICY fastapi_ejemplar_select ON biblioteca.ejemplar
    FOR SELECT TO fastapi_app USING (TRUE);

DROP POLICY IF EXISTS fastapi_prestamo_select ON biblioteca.prestamo;
CREATE POLICY fastapi_prestamo_select ON biblioteca.prestamo
    FOR SELECT TO fastapi_app USING (TRUE);

DROP POLICY IF EXISTS fastapi_users_select ON biblioteca.users;
CREATE POLICY fastapi_users_select ON biblioteca.users
    FOR SELECT TO fastapi_app USING (TRUE);

DROP POLICY IF EXISTS fastapi_users_register ON biblioteca.users;
CREATE POLICY fastapi_users_register ON biblioteca.users
    FOR INSERT TO fastapi_app
    WITH CHECK (id_socio IS NULL AND id_bibliotecario IS NULL);

DROP POLICY IF EXISTS fastapi_users_update ON biblioteca.users;
CREATE POLICY fastapi_users_update ON biblioteca.users
    FOR UPDATE TO fastapi_app USING (TRUE) WITH CHECK (TRUE);

COMMIT;
