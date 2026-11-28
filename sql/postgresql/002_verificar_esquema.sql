-- Verificación funcional con datos sintéticos. Ejecutar como script completo.
BEGIN;
SET LOCAL search_path TO biblioteca;

DO $$
DECLARE
    marca TEXT := REPLACE(gen_random_uuid()::TEXT, '-', '');
    socio_prueba INTEGER;
    bibliotecario_prueba INTEGER;
    editorial_prueba INTEGER;
    autor_prueba INTEGER;
    libro_prueba INTEGER;
    ejemplar_prueba INTEGER;
    prestamo_prueba INTEGER;
    restriccion TEXT;
BEGIN
    INSERT INTO persona (nombre, apellido, documento)
    VALUES ('Socio', 'Prueba', 'S-' || LEFT(marca, 16))
    RETURNING id_persona INTO socio_prueba;

    INSERT INTO socio (id_persona, fecha_alta)
    VALUES (socio_prueba, CURRENT_DATE);

    INSERT INTO persona (nombre, apellido, documento)
    VALUES ('Bibliotecario', 'Prueba', 'B-' || LEFT(marca, 16))
    RETURNING id_persona INTO bibliotecario_prueba;

    INSERT INTO bibliotecario (id_persona, legajo)
    VALUES (bibliotecario_prueba, 'TEST-' || LEFT(marca, 16));

    INSERT INTO editorial (nombre) VALUES ('Editorial de prueba')
    RETURNING id_editorial INTO editorial_prueba;

    INSERT INTO autor (nombre, apellido) VALUES ('Autor', 'Prueba')
    RETURNING id_autor INTO autor_prueba;

    INSERT INTO libro (titulo, isbn, id_editorial)
    VALUES ('Libro de prueba', LEFT(marca, 17), editorial_prueba)
    RETURNING id_libro INTO libro_prueba;

    INSERT INTO libro_autor (id_libro, id_autor, orden_autoria)
    VALUES (libro_prueba, autor_prueba, 1);

    INSERT INTO ejemplar (id_libro, codigo_inventario, fecha_incorporacion, estado)
    VALUES (libro_prueba, 'TEST-' || marca, CURRENT_DATE, 'operativo')
    RETURNING id_ejemplar INTO ejemplar_prueba;

    INSERT INTO users (email, password_hash, id_socio)
    VALUES (marca || '@example.invalid', 'valor-sintetico', socio_prueba);

    BEGIN
        INSERT INTO users (email, password_hash)
        VALUES (UPPER(marca) || '@EXAMPLE.INVALID', 'valor-sintetico');
        RAISE EXCEPTION 'RB-01: se admitió un correo duplicado.';
    EXCEPTION WHEN unique_violation THEN
        GET STACKED DIAGNOSTICS restriccion = CONSTRAINT_NAME;
        IF restriccion <> 'uq_users_email' THEN
            RAISE;
        END IF;
    END;

    BEGIN
        UPDATE ejemplar SET is_active = FALSE WHERE id_ejemplar = ejemplar_prueba;
        RAISE EXCEPTION 'RB-08: se admitió una baja sin fecha.';
    EXCEPTION WHEN check_violation THEN
        GET STACKED DIAGNOSTICS restriccion = CONSTRAINT_NAME;
        IF restriccion <> 'chk_ejemplar_baja' THEN
            RAISE;
        END IF;
    END;

    UPDATE ejemplar
    SET is_active = FALSE, deleted_at = CURRENT_TIMESTAMP
    WHERE id_ejemplar = ejemplar_prueba;

    UPDATE ejemplar
    SET is_active = TRUE, deleted_at = NULL
    WHERE id_ejemplar = ejemplar_prueba;

    INSERT INTO prestamo (
        id_socio, id_ejemplar, id_bibliotecario, fecha_prestamo,
        fecha_vencimiento_inicial, fecha_vencimiento_actual
    )
    VALUES (
        socio_prueba, ejemplar_prueba, bibliotecario_prueba, CURRENT_DATE,
        CURRENT_DATE + 7, CURRENT_DATE + 7
    )
    RETURNING id_prestamo INTO prestamo_prueba;

    BEGIN
        INSERT INTO prestamo (
            id_socio, id_ejemplar, id_bibliotecario, fecha_prestamo,
            fecha_vencimiento_inicial, fecha_vencimiento_actual
        )
        VALUES (
            socio_prueba, ejemplar_prueba, bibliotecario_prueba, CURRENT_DATE,
            CURRENT_DATE + 7, CURRENT_DATE + 7
        );
        RAISE EXCEPTION 'RB-12: se admitió un segundo préstamo pendiente.';
    EXCEPTION WHEN unique_violation THEN
        GET STACKED DIAGNOSTICS restriccion = CONSTRAINT_NAME;
        IF restriccion <> 'uq_prestamo_ejemplar_pendiente' THEN
            RAISE;
        END IF;
    END;

    UPDATE prestamo SET fecha_devolucion = CURRENT_DATE
    WHERE id_prestamo = prestamo_prueba;

    INSERT INTO prestamo (
        id_socio, id_ejemplar, id_bibliotecario, fecha_prestamo,
        fecha_vencimiento_inicial, fecha_vencimiento_actual
    )
    VALUES (
        socio_prueba, ejemplar_prueba, bibliotecario_prueba, CURRENT_DATE,
        CURRENT_DATE + 7, CURRENT_DATE + 7
    );

    IF (SELECT COUNT(*) FROM prestamo WHERE id_ejemplar = ejemplar_prueba) <> 2
        OR (SELECT COUNT(*) FROM prestamo
            WHERE id_ejemplar = ejemplar_prueba AND fecha_devolucion IS NULL) <> 1
    THEN
        RAISE EXCEPTION 'RB-12 y RB-15: el historial no coincide con lo esperado.';
    END IF;
END $$;

SELECT 'OK: correo único, baja lógica y préstamos verificados' AS resultado;
ROLLBACK;
