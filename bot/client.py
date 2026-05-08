"""
Binance USDT-M Futures Testnet client wrapper.

Uses the official `binance-futures-connector` library, configured against the
testnet base URL: https://testnet.binancefuture.com

We wrap it so the rest of the codebase doesn't depend on the SDK's surface
directly — keeps the CLI/orders layers easy to test and swap out.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Optional

from binance.um_futures import UMFutures
from binance.error import ClientError, ServerError

logger = logging.getLogger("bot.client")

TESTNET_BASE_URL = "https://testnet.binancefuture.com"


class BinanceClientError(Exception):
    """Wraps any error raised by the underlying SDK or network layer."""


class BinanceFuturesTestnetClient:
    """Thin wrapper around UMFutures pointed at the testnet."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        base_url: str = TESTNET_BASE_URL,
    ):
        api_key = api_key or os.getenv("BINANCE_API_KEY")
        api_secret = api_secret or os.getenv("BINANCE_API_SECRET")

        if not api_key or not api_secret:
            raise BinanceClientError(
                "API credentials missing. Set BINANCE_API_KEY and BINANCE_API_SECRET "
                "in your .env file (see .env.example)."
            )

        self._client = UMFutures(key=api_key, secret=api_secret, base_url=base_url)
        self._base_url = base_url
        logger.info("Initialised UMFutures client against %s", base_url)

    # ---- Public methods ----------------------------------------------------

    def ping(self) -> dict:
        """Health check — useful for verifying credentials/network up front."""
        logger.info("Sending ping to %s", self._base_url)
        try:
            resp = self._client.ping()
            logger.info("Ping response: %s", resp)
            return resp
        except (ClientError, ServerError) as e:
            self._raise(e, "ping failed")

    def account_info(self) -> dict:
        """Fetch account info — confirms API key has correct permissions."""
        logger.info("Requesting account info")
        try:
            resp = self._client.account()
            # Don't dump the full account in logs — too noisy and potentially sensitive.
            logger.info(
                "Account info OK (totalWalletBalance=%s, canTrade=%s)",
                resp.get("totalWalletBalance"),
                resp.get("canTrade"),
            )
            return resp
        except (ClientError, ServerError) as e:
            self._raise(e, "account info failed")

    def new_order(self, **params: Any) -> dict:
        """Place a new order. Caller is responsible for assembling valid params."""
        # Log the request — credentials are stripped by the SDK before signing,
        # so `params` here contains only order fields.
        logger.info("REQUEST new_order params=%s", params)
        try:
            resp = self._client.new_order(**params)
            logger.info("RESPONSE new_order body=%s", resp)
            return resp
        except (ClientError, ServerError) as e:
            self._raise(e, f"new_order failed for params={params}")

    # ---- Internal ----------------------------------------------------------

    @staticmethod
    def _raise(exc: Exception, context: str) -> None:
        if isinstance(exc, ClientError):
            # ClientError carries status_code, error_code, error_message
            msg = (
                f"{context}: HTTP {exc.status_code} "
                f"code={exc.error_code} message={exc.error_message}"
            )
        elif isinstance(exc, ServerError):
            msg = f"{context}: server error — {exc}"
        else:
            msg = f"{context}: {exc}"
        logger.error(msg)
        raise BinanceClientError(msg) from exc
