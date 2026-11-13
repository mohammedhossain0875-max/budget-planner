from decimal import Decimal

from app.money import convert_minor, from_minor, to_minor


def test_floats_are_why_we_use_integers():
    assert 0.1 + 0.2 != 0.3  # the bug we're avoiding
    assert to_minor(Decimal("0.10")) + to_minor(Decimal("0.20")) == to_minor(Decimal("0.30"))


def test_to_and_from_minor_units():
    assert to_minor(Decimal("37.50")) == 3750
    assert from_minor(3750) == Decimal("37.50")
    assert from_minor(-5) == Decimal("-0.05")


def test_rounding_is_half_up():
    assert to_minor(Decimal("0.005")) == 1
    assert convert_minor(1, Decimal("0.5")) == 1
    assert convert_minor(1, Decimal("0.49")) == 0
