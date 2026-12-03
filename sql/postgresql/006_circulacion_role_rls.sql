-- Permisos y políticas RLS para el bloque de circulación.
-- Ejecutar como administrador después de 001, 003 y 004.
-- La contraseña de fastapi_app se mantiene fuera de este script.

BEGIN;

REVOKE INSERT, UPDATE, DELETE
ON TABLE biblioteca.prestamo FROM fastapi_app;

GRANT INSERT (
    id_socio,
    id_ejemplar,
    id_bibliotecario,
    fecha_prestamo,
    fecha_vencimiento_inicial,
    fecha_vencimiento_actual
) ON TABLE biblioteca.prestamo TO fastapi_app;

GRANT UPDATE (fecha_devolucion)
ON TABLE biblioteca.prestamo TO fastapi_app;

REVOKE ALL
ON SEQUENCE biblioteca.prestamo_id_prestamo_seq FROM fastapi_app;

GRANT USAGE, SELECT
ON SEQUENCE biblioteca.prestamo_id_prestamo_seq TO fastapi_app;

DROP POLICY IF EXISTS fastapi_prestamo_insert
ON biblioteca.prestamo;

CREATE POLICY fastapi_prestamo_insert
ON biblioteca.prestamo
FOR INSERT
TO fastapi_app
WITH CHECK (
    fecha_devolucion IS NULL
    AND fecha_prestamo = (
        CURRENT_TIMESTAMP AT TIME ZONE 'America/Argentina/Buenos_Aires'
    )::date
    AND fecha_vencimiento_inicial >= fecha_prestamo
    AND fecha_vencimiento_actual = fecha_vencimiento_inicial
);

DROP POLICY IF EXISTS fastapi_prestamo_return
ON biblioteca.prestamo;

CREATE POLICY fastapi_prestamo_return
ON biblioteca.prestamo
FOR UPDATE
TO fastapi_app
USING (fecha_devolucion IS NULL)
WITH CHECK (
    fecha_devolucion = (
        CURRENT_TIMESTAMP AT TIME ZONE 'America/Argentina/Buenos_Aires'
    )::date
    AND fecha_devolucion >= fecha_prestamo
);

COMMIT;
