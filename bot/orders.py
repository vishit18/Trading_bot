"""
Order placement logic.

Translates validated input into the exact parameter shape Binance expects,
calls the client, and returns a normalised result dict for the CLI to print.
"""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any, Optional

from .client import BinanceClientError, BinanceFuturesTestnetClient

logger = logging.getLogger("bot.orders")


def _format_decimal(value: Decimal) -> str:
    """Render a Decimal without scientific notation or trailing zeros."""
    # normalize() then format, but guard against e.g. 1E+1
    s = format(value.normalize(), "f")
    return s


def place_order(
    client: BinanceFuturesTestnetClient,
    *,
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Optional[Decimal] = None,
    stop_price: Optional[Decimal] = None,
    time_in_force: str = "GTC",
) -> dict[str, Any]:
    """Place an order on Binance Futures Testnet.

    Returns the API response dict on success. Raises BinanceClientError on
    failure (caller logs/displays).
    """
    params: dict[str, Any] = {
        "symbol": symbol,
        "side": side,
        "type": order_type,
        "quantity": _format_decimal(quantity),
    }

    if order_type == "MARKET":
        # MARKET on USDT-M futures takes only symbol/side/type/quantity.
        pass
    elif order_type == "LIMIT":
        if price is None:
            raise BinanceClientError("LIMIT order requires a price (validator should have caught this)")
        params["price"] = _format_decimal(price)
        params["timeInForce"] = time_in_force
    elif order_type == "STOP_LIMIT":
        # On Binance USDT-M futures the API type for stop-limit is "STOP".
        if price is None or stop_price is None:
            raise BinanceClientError("STOP_LIMIT order requires both price and stop_price")
        params["type"] = "STOP"
        params["price"] = _format_decimal(price)
        params["stopPrice"] = _format_decimal(stop_price)
        params["timeInForce"] = time_in_force
    else:
        raise BinanceClientError(f"unsupported order type: {order_type}")

    logger.info(
        "Placing %s %s order on %s qty=%s price=%s stopPrice=%s",
        side, order_type, symbol, params["quantity"],
        params.get("price"), params.get("stopPrice"),
    )

    return client.new_order(**params)


def summarize_response(response: dict) -> dict:
    """Pull out the fields the CLI cares about for its output block."""
    return {
        "orderId": response.get("orderId"),
        "clientOrderId": response.get("clientOrderId"),
        "symbol": response.get("symbol"),
        "side": response.get("side"),
        "type": response.get("type"),
        "status": response.get("status"),
        "origQty": response.get("origQty"),
        "executedQty": response.get("executedQty"),
        "avgPrice": response.get("avgPrice"),
        "price": response.get("price"),
        "stopPrice": response.get("stopPrice"),
        "timeInForce": response.get("timeInForce"),
        "updateTime": response.get("updateTime"),
    }
