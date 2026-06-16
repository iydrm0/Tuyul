"""
market_screener.py — Screening tambahan via data market eksternal
                      (CoinGecko gratis tanpa API key, atau CoinMarketCap dengan API key gratis)

MODUL INI TIDAK MENGUBAH FILE LAIN. Sifatnya opsional & berdiri sendiri.

Kenapa modul ini dibuat:
  Screening asli di exchange.get_liquid_pairs() hanya melihat volume 24 jam
  DI BYBIT SAJA. Modul ini menambah lapisan filter "fundamental/market" —
  market cap rank & volume GLOBAL (gabungan semua exchange) — dari CoinGecko
  atau CoinMarketCap, supaya bot tidak trading di pair yang likuid di Bybit
  tapi sebenarnya koin kecil/tidak jelas secara market cap.

Cara pakai (lihat juga PATCH_MAIN_PY.md untuk contoh integrasi ke main.py):

    from market_screener import get_coingecko_screened_symbols, filter_bybit_pairs_by_external

    pairs      = get_liquid_pairs(exchange, cfg)        # screening asli (volume Bybit)
    ext_syms   = get_coingecko_screened_symbols(cfg)    # screening tambahan (CoinGecko)
    pairs      = filter_bybit_pairs_by_external(pairs, ext_syms)

Tidak butuh API key untuk CoinGecko (endpoint publik). Untuk CoinMarketCap,
isi CMC_API_KEY di config.py lalu set EXTERNAL_SCREENING_PROVIDER = "cmc".

Jika request ke API eksternal gagal (timeout, rate limit, dll), modul ini
FAIL-SAFE: mengembalikan daftar pairs Bybit ASLI tanpa filter, supaya bot
tidak berhenti total hanya karena API eksternal sedang down.
"""

import time
import logging
import requests

log = logging.getLogger("bot.market_screener")

COINGECKO_BASE = "https://api.coingecko.com/api/v3"
CMC_BASE       = "https://pro-api.coinmarketcap.com/v1"

# Cache sederhana di memori, supaya tidak spam API tiap kali re-screening
_cache = {"coingecko": {"data": None, "ts": 0}, "cmc": {"data": None, "ts": 0}}
CACHE_TTL_SEC = 300  # 5 menit


def _get_with_retry(url: str, params: dict | None = None, headers: dict | None = None,
                     retries: int = 3, backoff: int = 2):
    """GET dengan retry sederhana, terutama untuk handle rate limit (HTTP 429)."""
    for attempt in range(retries):
        try:
            r = requests.get(url, params=params, headers=headers, timeout=15)
            if r.status_code == 429:
                wait = backoff * (attempt + 1)
                log.warning(f"⏳  Rate limited oleh API eksternal, tunggu {wait}s...")
                time.sleep(wait)
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            log.warning(f"⚠️  Gagal request ke API eksternal ({attempt + 1}/{retries}): {e}")
            time.sleep(backoff)
    return None


# ── CoinGecko (gratis, tanpa API key wajib) ─────────────────────────────────
def fetch_coingecko_markets(cfg, vs_currency: str = "usd", per_page: int = 250, pages: int = 2):
    """
    Ambil data market cap & volume top koin dari CoinGecko.
    Hasil di-cache CACHE_TTL_SEC detik supaya tidak kena rate limit publik.
    """
    now = time.time()
    cached = _cache["coingecko"]
    if cached["data"] and (now - cached["ts"] < CACHE_TTL_SEC):
        return cached["data"]

    headers = {}
    api_key = getattr(cfg, "COINGECKO_API_KEY", "")
    if api_key:
        headers["x-cg-demo-api-key"] = api_key

    all_coins = []
    for page in range(1, pages + 1):
        data = _get_with_retry(
            f"{COINGECKO_BASE}/coins/markets",
            params={
                "vs_currency": vs_currency,
                "order": "market_cap_desc",
                "per_page": per_page,
                "page": page,
                "price_change_percentage": "24h",
            },
            headers=headers,
        )
        if not data:
            break
        all_coins.extend(data)
        if len(data) < per_page:
            break  # sudah halaman terakhir
        time.sleep(1.2)  # jaga jarak antar request biar gak 429

    if all_coins:
        _cache["coingecko"] = {"data": all_coins, "ts": now}
    return all_coins


def get_coingecko_screened_symbols(cfg) -> set[str]:
    """
    Screening tambahan berbasis data CoinGecko.
    Kriteria (atur di config.py):
      - EXT_MAX_RANK        → market cap rank harus <= ini
      - EXT_MIN_VOLUME_USD  → volume 24 jam GLOBAL (USD) harus >= ini
    Returns: set simbol base, contoh {"BTC", "ETH", "SOL", ...}
    """
    max_rank = getattr(cfg, "EXT_MAX_RANK", 300)
    min_vol  = getattr(cfg, "EXT_MIN_VOLUME_USD", 1_000_000)
    pages    = max(1, (max_rank // 250) + 1)

    coins = fetch_coingecko_markets(cfg, pages=pages)
    if not coins:
        log.warning("⚠️  CoinGecko tidak mengembalikan data, screening eksternal dilewati (fail-safe)")
        return set()

    symbols = set()
    for c in coins:
        rank = c.get("market_cap_rank")
        vol  = c.get("total_volume") or 0
        if rank is None or rank > max_rank:
            continue
        if vol < min_vol:
            continue
        sym = (c.get("symbol") or "").upper()
        if sym:
            symbols.add(sym)

    log.info(
        f"🌐  {len(symbols)} simbol lolos screening CoinGecko "
        f"(rank<={max_rank}, volume_global>=${min_vol:,.0f})"
    )
    return symbols


# ── CoinMarketCap (alternatif, butuh API key gratis) ────────────────────────
def fetch_cmc_listings(cfg, limit: int = 500):
    """
    Alternatif sumber data: CoinMarketCap.
    Daftar API key gratis di: https://coinmarketcap.com/api/
    Isi hasilnya ke cfg.CMC_API_KEY.
    """
    api_key = getattr(cfg, "CMC_API_KEY", "")
    if not api_key:
        log.warning("⚠️  CMC_API_KEY belum diisi di config.py, screening CoinMarketCap dilewati")
        return []

    now = time.time()
    cached = _cache["cmc"]
    if cached["data"] and (now - cached["ts"] < CACHE_TTL_SEC):
        return cached["data"]

    data = _get_with_retry(
        f"{CMC_BASE}/cryptocurrency/listings/latest",
        params={"start": 1, "limit": limit, "convert": "USD"},
        headers={"X-CMC_PRO_API_KEY": api_key},
    )
    if not data:
        return []

    listings = data.get("data", [])
    if listings:
        _cache["cmc"] = {"data": listings, "ts": now}
    return listings


def get_cmc_screened_symbols(cfg) -> set[str]:
    """Sama seperti get_coingecko_screened_symbols(), tapi sumber datanya CoinMarketCap."""
    max_rank = getattr(cfg, "EXT_MAX_RANK", 300)
    min_vol  = getattr(cfg, "EXT_MIN_VOLUME_USD", 1_000_000)

    listings = fetch_cmc_listings(cfg, limit=max(500, max_rank))
    if not listings:
        log.warning("⚠️  CoinMarketCap tidak mengembalikan data, screening eksternal dilewati (fail-safe)")
        return set()

    symbols = set()
    for c in listings:
        rank  = c.get("cmc_rank")
        quote = c.get("quote", {}).get("USD", {})
        vol   = quote.get("volume_24h") or 0
        if rank is None or rank > max_rank:
            continue
        if vol < min_vol:
            continue
        sym = (c.get("symbol") or "").upper()
        if sym:
            symbols.add(sym)

    log.info(
        f"🌐  {len(symbols)} simbol lolos screening CoinMarketCap "
        f"(rank<={max_rank}, volume_global>=${min_vol:,.0f})"
    )
    return symbols


# ── Helper: gabungkan dengan pairs Bybit yang sudah ada ─────────────────────
def filter_bybit_pairs_by_external(bybit_pairs: list[str], external_symbols: set[str]) -> list[str]:
    """
    bybit_pairs pakai format CCXT, contoh: "BTC/USDT:USDT"
    Saring supaya hanya pair yang base-symbol-nya juga lolos screening eksternal.

    Fail-safe: kalau external_symbols kosong (API gagal/limit), kembalikan
    bybit_pairs ASLI tanpa filter — supaya bot tetap jalan walau API eksternal down.
    """
    if not external_symbols:
        return bybit_pairs

    filtered = [p for p in bybit_pairs if p.split("/")[0].upper() in external_symbols]
    return filtered


# ── Helper opsional: koin yang sedang trending di CoinGecko ────────────────
def get_coingecko_trending_symbols() -> set[str]:
    """
    Bonus: ambil daftar koin yang sedang trending (paling banyak dicari) di CoinGecko.
    Bisa dipakai sebagai filter tambahan terpisah, mis. hanya scan pair yang
    sedang ramai dibahas. Tidak butuh API key.
    """
    data = _get_with_retry(f"{COINGECKO_BASE}/search/trending")
    if not data:
        return set()
    symbols = set()
    for item in data.get("coins", []):
        sym = (item.get("item", {}).get("symbol") or "").upper()
        if sym:
            symbols.add(sym)
    return symbols
