-- Etapa 9.4: diagnóstico de ISBN previo a la normalización.
-- Consulta de solo lectura para DBeaver. No modifica datos ni esquema.
-- Incluye todos los libros activos e inactivos (RB-05 y RB-08).
-- Un resultado vacío significa que biblioteca.libro no contiene filas.
-- Un catálogo sin problemas devuelve filas, todas con estado CANONICO,
-- cantidad_en_colision = 0 y requiere_revision_manual = FALSE.

WITH origen AS (
    SELECT
        l.id_libro,
        l.titulo,
        l.isbn AS isbn_actual,
        l.is_active,
        l.deleted_at,
        REGEXP_REPLACE(
            UPPER(BTRIM(l.isbn)),
            '[[:space:]-]',
            '',
            'g'
        ) AS isbn_compacto
    FROM biblioteca.libro AS l
),
formato AS (
    SELECT
        o.*,
        CASE
            WHEN o.isbn_compacto ~ '^[0-9]{9}[0-9X]$' THEN 'ISBN-10'
            WHEN o.isbn_compacto ~ '^[0-9]{13}$' THEN 'ISBN-13'
            ELSE NULL
        END AS formato_detectado,
        CASE
            WHEN o.isbn_compacto ~ '^[0-9]{9}[0-9X]$' THEN
                (
                    SELECT MOD(
                        SUM(
                            CASE
                                WHEN posicion = 10
                                     AND SUBSTRING(
                                         o.isbn_compacto
                                         FROM posicion FOR 1
                                     ) = 'X'
                                THEN 10
                                ELSE SUBSTRING(
                                    o.isbn_compacto
                                    FROM posicion FOR 1
                                )::INTEGER
                            END * (11 - posicion)
                        ),
                        11
                    ) = 0
                    FROM GENERATE_SERIES(1, 10) AS posicion
                )
            WHEN o.isbn_compacto ~ '^[0-9]{13}$' THEN
                (
                    SELECT MOD(
                        SUM(
                            SUBSTRING(
                                o.isbn_compacto
                                FROM posicion FOR 1
                            )::INTEGER
                            * CASE WHEN MOD(posicion, 2) = 1 THEN 1 ELSE 3 END
                        ),
                        10
                    ) = 0
                    FROM GENERATE_SERIES(1, 13) AS posicion
                )
            ELSE FALSE
        END AS digito_control_valido
    FROM origen AS o
),
base_canonica AS (
    SELECT
        f.*,
        CASE
            WHEN f.formato_detectado = 'ISBN-10'
                 AND f.digito_control_valido
            THEN '978' || LEFT(f.isbn_compacto, 9)
            ELSE NULL
        END AS base_isbn13
    FROM formato AS f
),
validacion AS (
    SELECT
        b.*,
        CASE
            WHEN b.formato_detectado = 'ISBN-13'
                 AND b.digito_control_valido
            THEN b.isbn_compacto
            WHEN b.formato_detectado = 'ISBN-10'
                 AND b.digito_control_valido
            THEN b.base_isbn13 || (
                SELECT MOD(
                    10 - MOD(
                        SUM(
                            SUBSTRING(
                                b.base_isbn13
                                FROM posicion FOR 1
                            )::INTEGER
                            * CASE WHEN MOD(posicion, 2) = 1 THEN 1 ELSE 3 END
                        ),
                        10
                    ),
                    10
                )::TEXT
                FROM GENERATE_SERIES(1, 12) AS posicion
            )
            ELSE NULL
        END AS isbn13_resultante,
        CASE
            WHEN b.isbn_compacto = ''
            THEN 'ISBN vacío'
            WHEN b.formato_detectado IS NULL
                 AND LENGTH(b.isbn_compacto) = 10
            THEN 'Formato ISBN-10 inválido: se esperan 9 dígitos y un dígito o X final'
            WHEN b.formato_detectado IS NULL
                 AND LENGTH(b.isbn_compacto) = 13
            THEN 'Formato ISBN-13 inválido: se esperan 13 dígitos'
            WHEN b.formato_detectado IS NULL
            THEN 'Longitud inválida: se esperaban 10 o 13 caracteres sin separadores'
            WHEN NOT b.digito_control_valido
                 AND b.formato_detectado = 'ISBN-10'
            THEN 'Dígito de control ISBN-10 inválido'
            WHEN NOT b.digito_control_valido
                 AND b.formato_detectado = 'ISBN-13'
            THEN 'Dígito de control ISBN-13 inválido'
            ELSE NULL
        END AS motivo_invalido
    FROM base_canonica AS b
),
clasificacion AS (
    SELECT
        v.*,
        CASE
            WHEN v.isbn13_resultante IS NULL THEN 'INVALIDO'
            WHEN v.isbn_actual = v.isbn13_resultante
                 AND v.isbn_actual ~ '^[0-9]{13}$'
            THEN 'CANONICO'
            ELSE 'REQUIERE_NORMALIZACION'
        END AS estado_diagnostico,
        CASE
            WHEN v.isbn13_resultante IS NULL THEN v.motivo_invalido
            WHEN v.formato_detectado = 'ISBN-10'
            THEN 'ISBN-10 válido; convertir a ISBN-13'
            WHEN v.isbn_actual <> v.isbn13_resultante
                 OR v.isbn_actual !~ '^[0-9]{13}$'
            THEN 'ISBN-13 válido; quitar separadores o espacios'
            ELSE 'ISBN-13 válido y canónico'
        END AS detalle
    FROM validacion AS v
),
colisiones AS (
    SELECT
        c.isbn13_resultante,
        COUNT(*) AS cantidad_libros,
        ARRAY_AGG(c.id_libro ORDER BY c.id_libro) AS ids_libros
    FROM clasificacion AS c
    WHERE c.isbn13_resultante IS NOT NULL
    GROUP BY c.isbn13_resultante
    HAVING COUNT(*) >= 2
)
SELECT
    c.id_libro,
    c.titulo,
    c.is_active,
    c.deleted_at,
    c.isbn_actual,
    c.isbn_compacto,
    c.formato_detectado,
    c.digito_control_valido,
    c.isbn13_resultante,
    c.estado_diagnostico,
    c.detalle,
    COALESCE(co.cantidad_libros, 0) AS cantidad_en_colision,
    co.ids_libros AS ids_libros_en_colision,
    co.isbn13_resultante IS NOT NULL AS requiere_revision_manual
FROM clasificacion AS c
LEFT JOIN colisiones AS co
    ON co.isbn13_resultante = c.isbn13_resultante
ORDER BY
    (co.isbn13_resultante IS NOT NULL) DESC,
    c.isbn13_resultante NULLS LAST,
    c.id_libro;
