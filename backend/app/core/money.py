from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

SUPPORTED_CURRENCIES = {"INR", "USD", "EUR", "GBP", "SGD"}

CURRENCY_SYMBOLS = {
    "INR": "₹",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "SGD": "S$",
}

# ReportLab built-in Helvetica lacks the Rupee glyph (₹); use ASCII-safe "Rs." or "INR " in PDFs.
CURRENCY_PDF_PREFIX = {
    "INR": "INR ",
    "USD": "USD ",
    "EUR": "EUR ",
    "GBP": "GBP ",
    "SGD": "SGD ",
}


def validate_currency(currency: str) -> str:
    code = (currency or "").strip().upper()
    if code not in SUPPORTED_CURRENCIES:
        raise ValueError(
            f"Unsupported currency '{currency}'. Supported: {', '.join(sorted(SUPPORTED_CURRENCIES))}"
        )
    return code


def decimal_to_minor_units(amount: Decimal | str | int, field_name: str = "amount") -> int:
    """Convert a Decimal/string/int major-unit amount to exact integer minor units (e.g. paise/cents).

    Rejects floats, NaN/Inf, negative numbers, and precision beyond 2 decimal places.
    """
    if isinstance(amount, float):
        raise ValueError(f"{field_name} must not be passed as a float; use Decimal, string, or int")
    try:
        dec = amount if isinstance(amount, Decimal) else Decimal(str(amount).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid decimal value for {field_name}") from exc

    if not dec.is_finite():
        raise ValueError(f"{field_name} must be finite")
    if dec < 0:
        raise ValueError(f"{field_name} cannot be negative")

    exponent = dec.normalize().as_tuple().exponent
    if isinstance(exponent, int) and exponent < -2:
        raise ValueError(f"{field_name} supports at most 2 decimal places")

    minor = (dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(minor)


def minor_units_to_decimal(minor_units: int) -> Decimal:
    return (Decimal(minor_units) / Decimal("100")).quantize(Decimal("0.01"))


def compute_line_total_minor(quantity: Decimal | str | int, unit_price_minor: int) -> int:
    """Compute line item total in integer minor units using Decimal arithmetic."""
    if isinstance(quantity, float):
        raise ValueError("quantity must not be passed as a float")
    try:
        qty = quantity if isinstance(quantity, Decimal) else Decimal(str(quantity).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("Invalid decimal value for quantity") from exc

    if not qty.is_finite() or qty <= 0:
        raise ValueError("quantity must be greater than zero")
    if unit_price_minor < 0:
        raise ValueError("unit_price cannot be negative")

    total_minor = (qty * Decimal(unit_price_minor)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(total_minor)


def format_indian_grouping(integer_part: str) -> str:
    """Format an integer string using Indian lakh/crore grouping (e.g., 6,00,000)."""
    if len(integer_part) <= 3:
        return integer_part
    last3 = integer_part[-3:]
    rest = integer_part[:-3]
    groups = []
    while len(rest) > 2:
        groups.insert(0, rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.insert(0, rest)
    return ",".join(groups + [last3])


def format_money_pdf(minor_units: int, currency: str = "INR") -> str:
    """ASCII-safe formatted currency string for ReportLab PDF documents."""
    code = currency.upper()
    dec = minor_units_to_decimal(minor_units)
    sign = "-" if dec < 0 else ""
    abs_str = f"{abs(dec):.2f}"
    int_part, frac_part = abs_str.split(".")
    if code == "INR":
        grouped = format_indian_grouping(int_part)
    else:
        grouped = f"{int(int_part):,}"
    prefix = CURRENCY_PDF_PREFIX.get(code, f"{code} ")
    return f"{sign}{prefix}{grouped}.{frac_part}"
