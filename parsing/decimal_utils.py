from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def normaliza_string_decimal(valor: str) -> str:
    return valor.replace(".", "").replace(",", ".")


def converte_decimal(valor: str | None) -> Decimal:
    if valor is None:
        return Decimal("0.00")
    try:
        return Decimal(str(valor)).quantize(
            Decimal("0.00"),
            rounding=ROUND_HALF_UP,
        )
    except (InvalidOperation, TypeError):
        return Decimal("0.00")
