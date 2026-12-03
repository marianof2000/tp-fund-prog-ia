-- Ejecutar como administrador después de 001_esquema_inicial.sql y
-- 003_fastapi_role_rls.sql. No configura contraseñas ni normaliza ISBN.

BEGIN;

-- Lecturas auxiliares necesarias para cargar y editar libros (RB-05 y RB-10).
GRANT SELECT ON TABLE
    biblioteca.autor,
    biblioteca.libro_autor
TO fastapi_app;

-- Altas con privilegios limitados a las columnas del contrato.
GRANT INSERT (nombre)
ON TABLE biblioteca.editorial TO fastapi_app;

GRANT INSERT (nombre, apellido)
ON TABLE biblioteca.autor TO fastapi_app;

GRANT INSERT (titulo, isbn, anio_publicacion, id_editorial)
ON TABLE biblioteca.libro TO fastapi_app;

GRANT INSERT (id_libro, id_autor, orden_autoria)
ON TABLE biblioteca.libro_autor TO fastapi_app;

GRANT INSERT (id_libro, codigo_inventario, fecha_incorporacion, estado)
ON TABLE biblioteca.ejemplar TO fastapi_app;

-- Edición y baja lógica. id_libro de ejemplar queda deliberadamente excluido.
GRANT UPDATE (
    titulo,
    isbn,
    anio_publicacion,
    id_editorial,
    is_active,
    deleted_at
)
ON TABLE biblioteca.libro TO fastapi_app;

GRANT UPDATE (
    codigo_inventario,
    fecha_incorporacion,
    estado,
    is_active,
    deleted_at
)
ON TABLE biblioteca.ejemplar TO fastapi_app;

-- Sólo las asociaciones de autoría se reemplazan mediante borrado físico.
GRANT DELETE ON TABLE biblioteca.libro_autor TO fastapi_app;

GRANT USAGE, SELECT ON SEQUENCE
    biblioteca.editorial_id_editorial_seq,
    biblioteca.autor_id_autor_seq,
    biblioteca.libro_id_libro_seq,
    biblioteca.libro_autor_id_libro_autor_seq,
    biblioteca.ejemplar_id_ejemplar_seq
TO fastapi_app;

DROP POLICY IF EXISTS fastapi_editorial_insert ON biblioteca.editorial;
CREATE POLICY fastapi_editorial_insert ON biblioteca.editorial
    FOR INSERT TO fastapi_app
    WITH CHECK (TRUE);

DROP POLICY IF EXISTS fastapi_autor_select ON biblioteca.autor;
CREATE POLICY fastapi_autor_select ON biblioteca.autor
    FOR SELECT TO fastapi_app
    USING (TRUE);

DROP POLICY IF EXISTS fastapi_autor_insert ON biblioteca.autor;
CREATE POLICY fastapi_autor_insert ON biblioteca.autor
    FOR INSERT TO fastapi_app
    WITH CHECK (TRUE);

DROP POLICY IF EXISTS fastapi_libro_insert ON biblioteca.libro;
CREATE POLICY fastapi_libro_insert ON biblioteca.libro
    FOR INSERT TO fastapi_app
    WITH CHECK (is_active = TRUE AND deleted_at IS NULL);

DROP POLICY IF EXISTS fastapi_libro_update ON biblioteca.libro;
CREATE POLICY fastapi_libro_update ON biblioteca.libro
    FOR UPDATE TO fastapi_app
    USING (TRUE)
    WITH CHECK (is_active = (deleted_at IS NULL));

DROP POLICY IF EXISTS fastapi_libro_autor_select ON biblioteca.libro_autor;
CREATE POLICY fastapi_libro_autor_select ON biblioteca.libro_autor
    FOR SELECT TO fastapi_app
    USING (TRUE);

DROP POLICY IF EXISTS fastapi_libro_autor_insert ON biblioteca.libro_autor;
CREATE POLICY fastapi_libro_autor_insert ON biblioteca.libro_autor
    FOR INSERT TO fastapi_app
    WITH CHECK (TRUE);

DROP POLICY IF EXISTS fastapi_libro_autor_delete ON biblioteca.libro_autor;
CREATE POLICY fastapi_libro_autor_delete ON biblioteca.libro_autor
    FOR DELETE TO fastapi_app
    USING (TRUE);

DROP POLICY IF EXISTS fastapi_ejemplar_insert ON biblioteca.ejemplar;
CREATE POLICY fastapi_ejemplar_insert ON biblioteca.ejemplar
    FOR INSERT TO fastapi_app
    WITH CHECK (is_active = TRUE AND deleted_at IS NULL);

DROP POLICY IF EXISTS fastapi_ejemplar_update ON biblioteca.ejemplar;
CREATE POLICY fastapi_ejemplar_update ON biblioteca.ejemplar
    FOR UPDATE TO fastapi_app
    USING (TRUE)
    WITH CHECK (is_active = (deleted_at IS NULL));

COMMIT;
