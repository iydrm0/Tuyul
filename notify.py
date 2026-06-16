"""
notify.py — Notifikasi Telegram (opsional)
Kosongkan TELEGRAM_TOKEN di config.py untuk menonaktifkan.
"""

import requests
import logging

log = logging.getLogger("bot.notify")


def send_telegram(message: str, cfg) -> None:
    if not cfg.TELEGRAM_TOKEN or not cfg.TELEGRAM_CHAT_ID:
        return
    url  = f"https://api.telegram.org/bot{cfg.TELEGRAM_TOKEN}/sendMessage"
    data = {"chat_id": cfg.TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}
    try:
        requests.post(url, data=data, timeout=10)
    except Exception as e:
        log.warning(f"Telegram gagal: {e}")


def notify_open(symbol: str, side: str, entry: float, sl: float, tp: float, cfg):
    emoji = "🟢" if side == "LONG" else "🔴"
    msg = (
        f"{emoji} <b>OPEN {side}</b>\n"
        f"Pair  : <code>{symbol}</code>\n"
        f"Entry : <code>{entry:.4f}</code>\n"
        f"SL    : <code>{sl:.4f}</code>\n"
        f"TP    : <code>{tp:.4f}</code>"
    )
    send_telegram(msg, cfg)


def notify_signal(symbol: str, signal: str, cfg):
    emoji = "📡"
    msg = f"{emoji} Sinyal <b>{signal}</b> terdeteksi pada <code>{symbol}</code>"
    send_telegram(msg, cfg)


def notify_error(error: str, cfg):
    send_telegram(f"⚠️ <b>ERROR BOT</b>\n<code>{error}</code>", cfg)
