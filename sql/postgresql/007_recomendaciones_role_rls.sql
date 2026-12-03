-- Favoritos de autores y aislamiento por cuenta para recomendaciones.
-- Ejecutar como administrador después de 001, 003, 004 y 006.
-- La contraseña de fastapi_app se mantiene fuera de este script.

BEGIN;

CREATE TABLE IF NOT EXISTS biblioteca.socio_autor_favorito (
    id_socio INTEGER NOT NULL,
    id_autor INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_socio_autor_favorito
        PRIMARY KEY (id_socio, id_autor),
    CONSTRAINT fk_favorito_socio
        FOREIGN KEY (id_socio)
        REFERENCES biblioteca.socio (id_persona)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT,
    CONSTRAINT fk_favorito_autor
        FOREIGN KEY (id_autor)
        REFERENCES biblioteca.autor (id_autor)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS ix_socio_autor_favorito_autor
ON biblioteca.socio_autor_favorito (id_autor);

ALTER TABLE biblioteca.socio_autor_favorito ENABLE ROW LEVEL SECURITY;

REVOKE ALL
ON TABLE biblioteca.socio_autor_favorito FROM PUBLIC;

REVOKE ALL
ON TABLE biblioteca.socio_autor_favorito FROM fastapi_app;

GRANT SELECT
ON TABLE biblioteca.socio_autor_favorito TO fastapi_app;

GRANT INSERT (id_socio, id_autor)
ON TABLE biblioteca.socio_autor_favorito TO fastapi_app;

GRANT DELETE
ON TABLE biblioteca.socio_autor_favorito TO fastapi_app;

DROP POLICY IF EXISTS fastapi_favorito_select
ON biblioteca.socio_autor_favorito;

CREATE POLICY fastapi_favorito_select
ON biblioteca.socio_autor_favorito
FOR SELECT
TO fastapi_app
USING (
    id_socio = (
        SELECT u.id_socio
        FROM biblioteca.users AS u
        WHERE u.id_user = NULLIF(
            current_setting('biblioteca.id_user', TRUE),
            ''
        )::INTEGER
    )
);

DROP POLICY IF EXISTS fastapi_favorito_insert
ON biblioteca.socio_autor_favorito;

CREATE POLICY fastapi_favorito_insert
ON biblioteca.socio_autor_favorito
FOR INSERT
TO fastapi_app
WITH CHECK (
    id_socio = (
        SELECT u.id_socio
        FROM biblioteca.users AS u
        WHERE u.id_user = NULLIF(
            current_setting('biblioteca.id_user', TRUE),
            ''
        )::INTEGER
    )
);

DROP POLICY IF EXISTS fastapi_favorito_delete
ON biblioteca.socio_autor_favorito;

CREATE POLICY fastapi_favorito_delete
ON biblioteca.socio_autor_favorito
FOR DELETE
TO fastapi_app
USING (
    id_socio = (
        SELECT u.id_socio
        FROM biblioteca.users AS u
        WHERE u.id_user = NULLIF(
            current_setting('biblioteca.id_user', TRUE),
            ''
        )::INTEGER
    )
);

COMMIT;
