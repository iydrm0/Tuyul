"""
exchange.py — Semua interaksi dengan Bybit via CCXT
"""

import ccxt
import pandas as pd
import logging
import ssl
import certifi
import requests
import urllib3

# Suppress SSL warnings (fix untuk Python 3.14 Windows)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

log = logging.getLogger("bot.exchange")


def create_exchange(cfg) -> ccxt.bybit:
    exchange = ccxt.bybit({
        "apiKey":  cfg.API_KEY,
        "secret":  cfg.API_SECRET,
        "options": {"defaultType": "linear"},  # USDT Perpetual
        "verify":  False,  # Fix SSL certificate issue di Windows
    })
    if cfg.TESTNET:
        exchange.set_sandbox_mode(True)
        log.info("🧪  Mode TESTNET aktif")
    else:
        log.info("🔴  Mode LIVE aktif")
    exchange.load_markets()
    return exchange


# ── Screening pasangan liquid ───────────────────────────────────────────────────
def get_liquid_pairs(exchange: ccxt.bybit, cfg) -> list[str]:
    """
    Ambil semua USDT Perpetual dengan volume 24 jam >= MIN_VOLUME_USDT.
    """
    tickers = exchange.fetch_tickers()
    pairs = []

    for symbol, ticker in tickers.items():
        market = exchange.markets.get(symbol)
        if not market:
            continue
        if not (market.get("linear") and market.get("active")):
            continue
        if not symbol.endswith(f"/{cfg.QUOTE_CURRENCY}:{cfg.QUOTE_CURRENCY}"):
            continue

        quote_vol = ticker.get("quoteVolume") or 0
        if quote_vol >= cfg.MIN_VOLUME_USDT:
            pairs.append(symbol)

    # Urutkan berdasarkan volume tertinggi, batasi MAX_PAIRS
    pairs_sorted = sorted(
        pairs,
        key=lambda s: tickers[s].get("quoteVolume", 0),
        reverse=True,
    )[: cfg.MAX_PAIRS]

    log.info(f"✅  {len(pairs_sorted)} pair lolos screening")
    return pairs_sorted


# ── Ambil OHLCV ────────────────────────────────────────────────────────────────
def fetch_ohlcv(exchange: ccxt.bybit, symbol: str, cfg) -> pd.DataFrame | None:
    try:
        raw = exchange.fetch_ohlcv(symbol, cfg.TIMEFRAME, limit=cfg.CANDLE_LIMIT)
        if not raw or len(raw) < cfg.MA_SLOW + 20:
            return None
        df = pd.DataFrame(raw, columns=["timestamp", "open", "high", "low", "close", "volume"])
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
        df.set_index("timestamp", inplace=True)
        # Buang candle terakhir yang belum tutup
        return df.iloc[:-1]
    except Exception as e:
        log.warning(f"⚠️  Gagal fetch {symbol}: {e}")
        return None


# ── Ambil saldo USDT ───────────────────────────────────────────────────────────
def get_usdt_balance(exchange: ccxt.bybit) -> float:
    balance = exchange.fetch_balance({"type": "swap"})
    return float(balance.get("USDT", {}).get("free", 0))


# ── Cek posisi terbuka ─────────────────────────────────────────────────────────
def get_open_positions(exchange: ccxt.bybit) -> dict[str, dict]:
    """Returns dict symbol -> position info."""
    positions = exchange.fetch_positions()
    open_pos  = {}
    for p in positions:
        if float(p.get("contracts", 0)) > 0:
            open_pos[p["symbol"]] = p
    return open_pos


# ── Buka posisi ────────────────────────────────────────────────────────────────
def open_position(exchange: ccxt.bybit, symbol: str, side: str, cfg, price: float):
    """
    Buka posisi LONG atau SHORT.
    side: "buy" untuk LONG, "sell" untuk SHORT
    """
    balance    = get_usdt_balance(exchange)
    risk_usdt  = balance * (cfg.RISK_PER_TRADE_PCT / 100)
    notional   = risk_usdt * cfg.LEVERAGE
    amount     = notional / price

    # Precision
    market     = exchange.markets[symbol]
    amount     = exchange.amount_to_precision(symbol, amount)
    price_prec = exchange.price_to_precision(symbol, price)

    # Set leverage
    try:
        exchange.set_leverage(cfg.LEVERAGE, symbol)
    except Exception as e:
        log.warning(f"Set leverage gagal: {e}")

    # Hitung SL / TP
    if side == "buy":
        sl_price = price * (1 - cfg.STOP_LOSS_PCT / 100)
        tp_price = price * (1 + cfg.TAKE_PROFIT_PCT / 100)
    else:
        sl_price = price * (1 + cfg.STOP_LOSS_PCT / 100)
        tp_price = price * (1 - cfg.TAKE_PROFIT_PCT / 100)

    sl_price = float(exchange.price_to_precision(symbol, sl_price))
    tp_price = float(exchange.price_to_precision(symbol, tp_price))

    # Order market dengan SL/TP
    order = exchange.create_order(
        symbol=symbol,
        type="market",
        side=side,
        amount=float(amount),
        params={
            "stopLoss": {"triggerPrice": sl_price, "type": "market"},
            "takeProfit": {"triggerPrice": tp_price, "type": "market"},
        },
    )

    log.info(
        f"📥  ORDER {side.upper()} {symbol} | "
        f"Qty: {amount} | Entry: ~{price_prec} | "
        f"SL: {sl_price} | TP: {tp_price}"
    )
    return order


# ── Tutup posisi ───────────────────────────────────────────────────────────────
def close_position(exchange: ccxt.bybit, symbol: str, position: dict):
    side      = "sell" if position["side"] == "long" else "buy"
    contracts = float(position["contracts"])
    order = exchange.create_order(
        symbol=symbol,
        type="market",
        side=side,
        amount=contracts,
        params={"reduceOnly": True},
    )
    log.info(f"📤  CLOSE {symbol} | {contracts} contracts")
    return order
