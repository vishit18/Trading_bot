"""Unit tests for input validation. Run with: python -m pytest tests/"""

from decimal import Decimal

import pytest

from bot.validators import (
    ValidationError,
    validate_order_inputs,
    validate_price,
    validate_quantity,
    validate_side,
    validate_symbol,
)


class TestSymbol:
    def test_uppercases(self):
        assert validate_symbol("btcusdt") == "BTCUSDT"

    def test_strips_whitespace(self):
        assert validate_symbol("  ETHUSDT  ") == "ETHUSDT"

    def test_rejects_non_usdt(self):
        with pytest.raises(ValidationError, match="ending in USDT"):
            validate_symbol("BTCBUSD")

    def test_rejects_short(self):
        with pytest.raises(ValidationError):
            validate_symbol("BTC")

    def test_rejects_empty(self):
        with pytest.raises(ValidationError):
            validate_symbol("")


class TestSide:
    @pytest.mark.parametrize("raw,expected", [("buy", "BUY"), ("SELL", "SELL"), (" Buy ", "BUY")])
    def test_normalises(self, raw, expected):
        assert validate_side(raw) == expected

    def test_rejects_invalid(self):
        with pytest.raises(ValidationError):
            validate_side("HODL")


class TestQuantity:
    def test_accepts_decimal_string(self):
        assert validate_quantity("0.001") == Decimal("0.001")

    def test_rejects_zero(self):
        with pytest.raises(ValidationError):
            validate_quantity(0)

    def test_rejects_negative(self):
        with pytest.raises(ValidationError):
            validate_quantity(-0.5)

    def test_rejects_garbage(self):
        with pytest.raises(ValidationError):
            validate_quantity("abc")


class TestPrice:
    def test_required_missing_raises(self):
        with pytest.raises(ValidationError):
            validate_price(None, required=True)

    def test_optional_missing_returns_none(self):
        assert validate_price(None, required=False) is None

    def test_positive_ok(self):
        assert validate_price("100.5", required=True) == Decimal("100.5")


class TestFullValidate:
    def test_market_happy_path(self):
        out = validate_order_inputs("btcusdt", "buy", "market", "0.001")
        assert out["symbol"] == "BTCUSDT"
        assert out["side"] == "BUY"
        assert out["type"] == "MARKET"
        assert out["quantity"] == Decimal("0.001")
        assert out["price"] is None

    def test_limit_requires_price(self):
        with pytest.raises(ValidationError, match="price is required"):
            validate_order_inputs("BTCUSDT", "BUY", "LIMIT", "0.001")

    def test_limit_happy_path(self):
        out = validate_order_inputs("BTCUSDT", "SELL", "LIMIT", "0.001", price="120000")
        assert out["price"] == Decimal("120000")

    def test_stop_limit_requires_both(self):
        with pytest.raises(ValidationError):
            validate_order_inputs("BTCUSDT", "BUY", "STOP_LIMIT", "0.001", price="100")

    def test_stop_limit_happy_path(self):
        out = validate_order_inputs(
            "BTCUSDT", "BUY", "STOP_LIMIT", "0.001",
            price="110000", stop_price="109500",
        )
        assert out["type"] == "STOP_LIMIT"
        assert out["price"] == Decimal("110000")
        assert out["stop_price"] == Decimal("109500")
