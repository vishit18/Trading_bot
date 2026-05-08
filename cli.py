"""
CLI entry point for the Binance Futures Testnet trading bot.

Uses Click for ergonomic flags, prompts, and validation messages. Two
sub-commands: `order` (place an order) and `ping` (sanity-check creds).

Examples
--------
    # MARKET buy
    python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

    # LIMIT sell
    python cli.py order --symbol BTCUSDT --side SELL --type LIMIT \\
        --quantity 0.001 --price 120000

    # STOP_LIMIT buy (bonus)
    python cli.py order --symbol BTCUSDT --side BUY --type STOP_LIMIT \\
        --quantity 0.001 --price 110000 --stop-price 109500

    # Health check
    python cli.py ping
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import click
from dotenv import load_dotenv

from bot.client import BinanceClientError, BinanceFuturesTestnetClient
from bot.logging_config import setup_logging
from bot.orders import place_order, summarize_response
from bot.validators import ValidationError, validate_order_inputs

# Load .env from the project root so credentials are available before we
# instantiate the client.
load_dotenv(Path(__file__).resolve().parent / ".env")

logger = setup_logging(level=logging.INFO)


def _print_header(title: str) -> None:
    click.echo()
    click.echo(click.style(f"━━━ {title} ━━━", fg="cyan", bold=True))


def _print_kv(data: dict) -> None:
    for k, v in data.items():
        if v is None:
            continue
        click.echo(f"  {k:<16} {v}")


@click.group()
@click.version_option("1.0.0", prog_name="trading-bot")
def cli() -> None:
    """Simplified trading bot for Binance USDT-M Futures Testnet."""


@cli.command("ping")
def ping_cmd() -> None:
    """Verify connectivity and credentials."""
    try:
        client = BinanceFuturesTestnetClient()
        client.ping()
        info = client.account_info()
        click.echo(click.style("✓ Connected to Binance Futures Testnet", fg="green", bold=True))
        click.echo(f"  totalWalletBalance: {info.get('totalWalletBalance')}")
        click.echo(f"  canTrade:           {info.get('canTrade')}")
    except BinanceClientError as e:
        click.echo(click.style(f"✗ {e}", fg="red"), err=True)
        sys.exit(1)


@cli.command("order")
@click.option("--symbol", required=True, help="Trading pair, e.g. BTCUSDT")
@click.option(
    "--side",
    required=True,
    type=click.Choice(["BUY", "SELL"], case_sensitive=False),
    help="Order side",
)
@click.option(
    "--type", "order_type",
    required=True,
    type=click.Choice(["MARKET", "LIMIT", "STOP_LIMIT"], case_sensitive=False),
    help="Order type (STOP_LIMIT is the bonus type)",
)
@click.option("--quantity", required=True, help="Order quantity (base asset)")
@click.option("--price", default=None, help="Limit price (required for LIMIT / STOP_LIMIT)")
@click.option("--stop-price", default=None, help="Trigger price (required for STOP_LIMIT)")
@click.option(
    "--yes", "-y", is_flag=True,
    help="Skip the confirmation prompt before sending the order",
)
def order_cmd(symbol, side, order_type, quantity, price, stop_price, yes) -> None:
    """Place a MARKET, LIMIT, or STOP_LIMIT order on the testnet."""

    # ---- Validate ------------------------------------------------------
    try:
        validated = validate_order_inputs(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
    except ValidationError as e:
        logger.warning("Validation failed: %s", e)
        click.echo(click.style(f"✗ Invalid input: {e}", fg="red"), err=True)
        sys.exit(2)

    # ---- Print request summary ----------------------------------------
    _print_header("Order request")
    summary = {
        "symbol":     validated["symbol"],
        "side":       validated["side"],
        "type":       validated["type"],
        "quantity":   validated["quantity"],
        "price":      validated["price"],
        "stopPrice":  validated["stop_price"],
    }
    _print_kv(summary)
    logger.info("Validated order request: %s", summary)

    # ---- Confirm -------------------------------------------------------
    if not yes:
        click.echo()
        if not click.confirm("Send this order to the testnet?", default=True):
            click.echo("Aborted.")
            logger.info("User aborted order before submission")
            sys.exit(0)

    # ---- Send ----------------------------------------------------------
    try:
        client = BinanceFuturesTestnetClient()
        response = place_order(
            client,
            symbol=validated["symbol"],
            side=validated["side"],
            order_type=validated["type"],
            quantity=validated["quantity"],
            price=validated["price"],
            stop_price=validated["stop_price"],
        )
    except BinanceClientError as e:
        click.echo(click.style(f"✗ Order failed: {e}", fg="red"), err=True)
        sys.exit(1)
    except Exception as e:  # network blow-ups, unexpected SDK errors
        logger.exception("Unexpected error placing order")
        click.echo(click.style(f"✗ Unexpected error: {e}", fg="red"), err=True)
        sys.exit(1)

    # ---- Print response -----------------------------------------------
    _print_header("Order response")
    _print_kv(summarize_response(response))

    click.echo()
    click.echo(click.style("✓ Order submitted successfully", fg="green", bold=True))
    click.echo(f"  Full response logged to logs/bot.log")
    logger.info("Full response payload: %s", json.dumps(response, default=str))


if __name__ == "__main__":
    cli()
