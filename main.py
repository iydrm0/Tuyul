"""
main.py — Entry point Trading Bot Bybit Futures
Jalankan: python main.py
"""

import time
import logging
import sys
import os

# Tambah direktori bot ke path
sys.path.insert(0, os.path.dirname(__file__))

import config as cfg
from exchange   import create_exchange, get_liquid_pairs, fetch_ohlcv, open_position, get_open_positions
from indicators import add_indicators, get_signal
from notify     import notify_open, notify_signal, notify_error

# ── Logging ────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("bot.log", encoding="utf-8"),
    ],
)
log = logging.getLogger("bot.main")


# ── Banner ─────────────────────────────────────────────────────────────────────
BANNER = """
╔══════════════════════════════════════════════════════╗
║       BYBIT FUTURES BOT  —  RSI · MA · SAR          ║
║  Pair    : Auto-screening USDT Perpetual             ║
║  TF      : {tf:<10} Leverage: {lev}x                  ║
║  SL/TP   : {sl}% / {tp}%            Risk/trade: {risk}%       ║
╚══════════════════════════════════════════════════════╝
""".format(
    tf   = cfg.TIMEFRAME,
    lev  = cfg.LEVERAGE,
    sl   = cfg.STOP_LOSS_PCT,
    tp   = cfg.TAKE_PROFIT_PCT,
    risk = cfg.RISK_PER_TRADE_PCT,
)


def run_bot():
    log.info(BANNER)
    exchange = create_exchange(cfg)

    # Screening awal
    log.info("🔍  Menjalankan screening pasangan...")
    pairs = get_liquid_pairs(exchange, cfg)
    if not pairs:
        log.error("❌  Tidak ada pair yang lolos screening. Cek MIN_VOLUME_USDT di config.")
        return

    log.info(f"📋  Pair aktif: {', '.join(p.split('/')[0] for p in pairs)}")
    log.info("🤖  Bot mulai scanning...\n")

    scan_count = 0

    while True:
        scan_count += 1
        log.info(f"── Scan #{scan_count} ──────────────────────────────────────")

        # Re-screening setiap 100 scan (agar tetap update)
        if scan_count % 100 == 0:
            log.info("🔄  Re-screening pair...")
            pairs = get_liquid_pairs(exchange, cfg)

        try:
            open_pos = get_open_positions(exchange)
        except Exception as e:
            log.error(f"Gagal ambil posisi: {e}")
            time.sleep(cfg.SCAN_INTERVAL_SEC)
            continue

        signals_found = 0

        for symbol in pairs:
            try:
                # Lewati jika sudah ada posisi terbuka di pair ini
                if symbol in open_pos:
                    log.debug(f"⏩  {symbol} — posisi sudah terbuka, skip")
                    continue

                # Ambil data OHLCV
                df = fetch_ohlcv(exchange, symbol, cfg)
                if df is None:
                    continue

                # Tambah indikator
                df = add_indicators(df, cfg)

                # Dapatkan sinyal
                signal = get_signal(df, cfg)

                if signal == "NONE":
                    log.debug(f"   {symbol} — tidak ada sinyal")
                    continue

                # Ada sinyal!
                signals_found += 1
                last_close = float(df["close"].iloc[-1])
                last_sar   = float(df["sar"].iloc[-1])
                last_k     = float(df["stoch_k"].iloc[-1])
                last_d     = float(df["stoch_d"].iloc[-1])
                ma_fast    = float(df["ma_fast"].iloc[-1])
                ma_mid     = float(df["ma_mid"].iloc[-1])

                log.info(
                    f"🎯  SINYAL {signal:5s} — {symbol}\n"
                    f"     Harga: {last_close:.4f}  SAR: {last_sar:.4f}\n"
                    f"     StochRSI K={last_k:.1f} D={last_d:.1f}\n"
                    f"     MA7={ma_fast:.4f}  MA25={ma_mid:.4f}"
                )
                notify_signal(symbol, signal, cfg)

                # Eksekusi order
                side = "buy" if signal == "LONG" else "sell"
                order = open_position(exchange, symbol, side, cfg, last_close)

                # Kalkulasi SL/TP untuk notifikasi
                if signal == "LONG":
                    sl_p = last_close * (1 - cfg.STOP_LOSS_PCT / 100)
                    tp_p = last_close * (1 + cfg.TAKE_PROFIT_PCT / 100)
                else:
                    sl_p = last_close * (1 + cfg.STOP_LOSS_PCT / 100)
                    tp_p = last_close * (1 - cfg.TAKE_PROFIT_PCT / 100)

                notify_open(symbol, signal, last_close, sl_p, tp_p, cfg)

            except Exception as e:
                log.error(f"❌  Error saat proses {symbol}: {e}")
                notify_error(f"{symbol}: {e}", cfg)

        if signals_found == 0:
            log.info(f"💤  Tidak ada sinyal dari {len(pairs)} pair")

        log.info(f"⏳  Tunggu {cfg.SCAN_INTERVAL_SEC} detik...\n")
        time.sleep(cfg.SCAN_INTERVAL_SEC)


if __name__ == "__main__":
    try:
        run_bot()
    except KeyboardInterrupt:
        log.info("\n👋  Bot dihentikan oleh pengguna.")
