"""Validación y normalización canónica de ISBN-10 e ISBN-13."""

import re

_SEPARATORS = re.compile(r"[ -]")


def normalize_isbn(value: str) -> str:
    """Validar el dígito de control y devolver siempre trece dígitos.

    Precondiciones: ``value`` representa un candidato ISBN-10 o ISBN-13.
    Postcondiciones: devuelve ISBN-13 canónico o lanza ``ValueError``.
    """

    compact = _SEPARATORS.sub("", value.strip()).upper()
    if len(compact) == 10 and compact[:9].isdigit() and (
        compact[9].isdigit() or compact[9] == "X"
    ):
        digits = [int(character) for character in compact[:9]]
        check_digit = 10 if compact[9] == "X" else int(compact[9])
        weighted_sum = sum(
            (10 - index) * digit for index, digit in enumerate(digits)
        )
        if (weighted_sum + check_digit) % 11:
            raise ValueError("El ISBN-10 tiene un dígito de control inválido")
        stem = f"978{compact[:9]}"
        return f"{stem}{_isbn13_check_digit(stem)}"

    if len(compact) == 13 and compact.isdigit():
        expected = _isbn13_check_digit(compact[:12])
        if int(compact[12]) != expected:
            raise ValueError("El ISBN-13 tiene un dígito de control inválido")
        return compact

    raise ValueError(
        "El ISBN debe ser ISBN-10 o ISBN-13 y sólo puede contener dígitos, "
        "espacios o guiones"
    )


def _isbn13_check_digit(stem: str) -> int:
    """Calcular el control ISBN-13.

    Precondiciones: ``stem`` contiene exactamente doce dígitos.
    Postcondiciones: devuelve un entero entre cero y nueve.
    """

    weighted_sum = sum(
        int(character) * (1 if index % 2 == 0 else 3)
        for index, character in enumerate(stem)
    )
    return (10 - weighted_sum % 10) % 10
