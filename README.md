# Binance Futures Testnet Trading Bot

A small, production-shaped Python CLI for placing **MARKET**, **LIMIT**, and (bonus) **STOP_LIMIT** orders on the [Binance USDT-M Futures Testnet](https://testnet.binancefuture.com).

Built around a clean separation between the API client, order logic, input validators, and the CLI surface, with structured file logging and secret redaction.

---

## Features

-  **MARKET** and **LIMIT** orders (BUY/SELL) on Binance Futures Testnet (USDT-M)
-  Strict input validation with helpful error messages
-  Structured logging to `logs/bot.log` (rotating, 1 MB × 5 files)
-  API key / signature redaction in logs
-  Click-based CLI with confirmation prompts and coloured output
-  Bonus: **STOP_LIMIT** order type
-  21 unit tests covering the validators

---

## Project structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py             # UMFutures wrapper, points at testnet base URL
│   ├── orders.py             # Order placement + response shaping
│   ├── validators.py         # CLI input validation
│   └── logging_config.py     # File + console logging with secret redaction
├── tests/
│   └── test_validators.py    # 21 unit tests for the validators
├── logs/
│   ├── sample_market.log     # Example MARKET order log
│   └── sample_limit.log      # Example LIMIT order log
├── cli.py                    # Click CLI entry point
├── requirements.txt          # Runtime dependencies
├── requirements-dev.txt      # Dev/test dependencies (includes pytest)
├── .env.example
└── README.md
```

---

## Setup

### 1. Get testnet credentials

1. Go to <https://testnet.binancefuture.com> and log in (you can sign in with GitHub).
2. Open the **API Key** tab at the bottom of the page.
3. Generate a key pair and copy both the API key and secret.

### 2. Install

```bash
git clone <this-repo-url>
cd trading_bot

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

### 3. Configure credentials

```bash
cp .env.example .env
```

Edit `.env` and paste your testnet API key and secret. The `.env` file is gitignored so credentials never end up in version control.

### 4. Verify connectivity

```bash
python cli.py ping
```

Expected output:

```
✓ Connected to Binance Futures Testnet
  totalWalletBalance: 15000.00000000
  canTrade:           True
```

---

## Usage

### General help

```bash
python cli.py --help
python cli.py order --help
```

### Place a MARKET order

```bash
python cli.py order \
  --symbol BTCUSDT \
  --side BUY \
  --type MARKET \
  --quantity 0.002
```

### Place a LIMIT order

```bash
python cli.py order \
  --symbol BTCUSDT \
  --side SELL \
  --type LIMIT \
  --quantity 0.002 \
  --price 110000
```

### Place a STOP_LIMIT order (bonus)

```bash
python cli.py order \
  --symbol BTCUSDT \
  --side BUY \
  --type STOP_LIMIT \
  --quantity 0.002 \
  --price 110000 \
  --stop-price 109500
```

### Skip the confirmation prompt

Add `-y` (or `--yes`) to send immediately without confirming:

```bash
python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.002 -y
```

### Example output

```
━━━ Order request ━━━
  symbol           BTCUSDT
  side             BUY
  type             MARKET
  quantity         0.002

Send this order to the testnet? [Y/n]: y

━━━ Order response ━━━
  orderId          13121515589
  clientOrderId    6jtHNYfuThat6QDHLRVlUo
  symbol           BTCUSDT
  side             BUY
  type             MARKET
  status           NEW
  origQty          0.0020
  executedQty      0.0000
  avgPrice         0.00
  price            0.00
  stopPrice        0.00
  timeInForce      GTC
  updateTime       1778267531637

✓ Order submitted successfully
  Full response logged to logs/bot.log
```

---

## Logging

All requests, responses, and errors are written to `logs/bot.log` with the format:

```
2026-05-08 20:12:11 | INFO     | bot.client | REQUEST new_order params={'symbol': 'BTCUSDT', 'side': 'BUY', 'type': 'MARKET', 'quantity': '0.002'}
2026-05-08 20:12:11 | INFO     | bot.client | RESPONSE new_order body={'orderId': 13121515589, 'symbol': 'BTCUSDT', 'status': 'NEW', ...}
```

The log file rotates at 1 MB and keeps 5 backups. API keys and signatures are scrubbed by a logging filter before any record is written, so it's safe to share log files for debugging.

Sample logs from real testnet runs are checked into `logs/sample_market.log` and `logs/sample_limit.log`.

---

## Running the tests

Test dependencies are kept separate from runtime dependencies in `requirements-dev.txt` so the bot itself stays lean.

```bash
pip install pytest
python -m pytest tests/ -v
```

All 21 validator tests should pass.

---

## Assumptions

1. **Quantity precision**: The bot does not auto-round quantity to the symbol's `LOT_SIZE` step. Pass quantities that are valid for the symbol (e.g. `0.001` BTC, not `0.0001234`). Binance will reject malformed quantities with a clear error message which is surfaced through the bot.
2. **Price precision**: Same applies for `price` and `stopPrice` — they must respect the symbol's `PRICE_FILTER` tick size.
3. **One-way position mode**: The bot does not pass `positionSide`, so it assumes the testnet account is in **One-way** position mode (Binance's default). If you've switched to Hedge mode, add `--position-side LONG/SHORT` support — left out here to keep the surface area focused on the brief.
4. **Time in force**: LIMIT orders default to `GTC` (Good Till Cancelled). This is the most common choice and not exposed as a CLI flag for simplicity.
5. **Reduce-only / close-position flags** are not supported. This bot opens positions; manage closes through the testnet UI or extend the CLI.
6. **No retry/backoff**: Network failures bubble up as a single error. For a production bot you'd add exponential backoff on `ServerError` (5xx) responses.
7. **Testnet credentials**: The sample logs in this repo were generated using a Binance Futures Testnet account. Anyone running the bot needs to generate their own testnet API keys (see Setup → step 1). Testnet credentials are not real-money and exist only for development.

---

## Error handling

| Failure mode                                | Behaviour                                                           |
|---------------------------------------------|---------------------------------------------------------------------|
| Bad input (negative qty, missing price, …)  | Printed in red, logged at WARNING, exit code 2                      |
| Missing/invalid credentials                 | Clear message pointing at `.env.example`, exit code 1               |
| Binance API error (4xx) — bad symbol etc.   | Status code + Binance error code + message surfaced, exit code 1    |
| Binance server error (5xx)                  | Logged as error, surfaced to user, exit code 1                      |
| Unexpected exception                        | Full traceback logged via `logger.exception`, friendly message shown |

---

## Bonus features included

- **STOP_LIMIT** order type (`--type STOP_LIMIT --price ... --stop-price ...`)
- **Enhanced CLI UX**: Click-based interface with `--help` for every command, coloured output, confirmation prompts, choice-restricted enums, version flag, and a `ping` health-check command.
