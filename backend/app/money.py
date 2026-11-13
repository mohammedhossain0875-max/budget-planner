"""Money helpers.

Rule: money is NEVER stored as a float (0.1 + 0.2 != 0.3 in floating point).
We store whole "minor units" as integers: cents for CAD/USD, halalas for SAR.
All three currencies use 100 minor units per major unit.
"""

from decimal import ROUND_HALF_UP, Decimal

MINOR_PER_MAJOR = 100
_CENT = Decimal("0.01")
_ONE = Decimal("1")


def to_minor(amount: Decimal) -> int:
    """Decimal("37.50") -> 3750"""
    return int((amount * MINOR_PER_MAJOR).quantize(_ONE, rounding=ROUND_HALF_UP))


def from_minor(minor: int) -> Decimal:
    """3750 -> Decimal("37.50")"""
    return (Decimal(minor) / MINOR_PER_MAJOR).quantize(_CENT)


def convert_minor(minor: int, rate: Decimal) -> int:
    """Convert an amount in minor units with an exchange rate, rounding to the nearest unit."""
    return int((Decimal(minor) * rate).quantize(_ONE, rounding=ROUND_HALF_UP))
