"""
Input validation for CLI arguments before any API call is made.

Validation here is intentionally strict-but-lightweight — we catch obvious
user errors (negative quantity, missing price on a LIMIT order, malformed
symbol) before burning a network round-trip.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Optional


class ValidationError(ValueError):
    """Raised when CLI input fails validation."""


VALID_SIDES = {"BUY", "SELL"}
VALID_TYPES = {"MARKET", "LIMIT", "STOP_LIMIT"}

# Binance symbols are uppercase alphanumeric, typically 5–12 chars, ending in
# the quote asset (USDT for USDT-M futures). We're permissive on length but
# strict on shape.
_SYMBOL_RE = re.compile(r"^[A-Z0-9]{5,20}$")


def validate_symbol(symbol: str) -> str:
    if not symbol:
        raise ValidationError("symbol is required")
    symbol = symbol.strip().upper()
    if not _SYMBOL_RE.match(symbol):
        raise ValidationError(
            f"invalid symbol '{symbol}': must be uppercase alphanumeric, 5–20 chars (e.g. BTCUSDT)"
        )
    if not symbol.endswith("USDT"):
        raise ValidationError(
            f"invalid symbol '{symbol}': USDT-M futures testnet expects symbols ending in USDT"
        )
    return symbol


def validate_side(side: str) -> str:
    if not side:
        raise ValidationError("side is required")
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValidationError(f"invalid side '{side}': must be one of {sorted(VALID_SIDES)}")
    return side


def validate_order_type(order_type: str) -> str:
    if not order_type:
        raise ValidationError("order type is required")
    order_type = order_type.strip().upper().replace("-", "_")
    if order_type not in VALID_TYPES:
        raise ValidationError(
            f"invalid order type '{order_type}': must be one of {sorted(VALID_TYPES)}"
        )
    return order_type


def _to_positive_decimal(value, field: str) -> Decimal:
    try:
        d = Decimal(str(value))
    except (InvalidOperation, TypeError):
        raise ValidationError(f"{field} must be a number, got '{value}'")
    if d <= 0:
        raise ValidationError(f"{field} must be > 0, got {d}")
    return d


def validate_quantity(quantity) -> Decimal:
    return _to_positive_decimal(quantity, "quantity")


def validate_price(price, *, required: bool) -> Optional[Decimal]:
    if price is None or price == "":
        if required:
            raise ValidationError("price is required for LIMIT and STOP_LIMIT orders")
        return None
    return _to_positive_decimal(price, "price")


def validate_order_inputs(
    symbol: str,
    side: str,
    order_type: str,
    quantity,
    price=None,
    stop_price=None,
) -> dict:
    """Validate all inputs for an order. Returns a normalised dict.

    Raises ValidationError on the first problem found.
    """
    symbol = validate_symbol(symbol)
    side = validate_side(side)
    order_type = validate_order_type(order_type)
    quantity = validate_quantity(quantity)

    needs_price = order_type in {"LIMIT", "STOP_LIMIT"}
    price = validate_price(price, required=needs_price)

    needs_stop = order_type == "STOP_LIMIT"
    if needs_stop:
        stop_price = validate_price(stop_price, required=True)
    else:
        stop_price = validate_price(stop_price, required=False)

    return {
        "symbol": symbol,
        "side": side,
        "type": order_type,
        "quantity": quantity,
        "price": price,
        "stop_price": stop_price,
    }
