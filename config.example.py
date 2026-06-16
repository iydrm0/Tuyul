# ============================================================
#  BYBIT FUTURES TRADING BOT — KONFIGURASI UTAMA (TEMPLATE)
#  Copy file ini jadi "config.py" lalu isi value-nya sendiri.
#  JANGAN isi credential asli di file INI (config.example.py),
#  karena file ini yang akan ikut di-push ke GitHub.
# ============================================================

# --- API CREDENTIALS (isi dari Bybit API Management) ---
API_KEY    = "ISI_API_KEY_BYBIT_KAMU"
API_SECRET = "ISI_API_SECRET_BYBIT_KAMU"
TESTNET    = True   # Ganti ke False kalau sudah siap live trading

# --- TIMEFRAME ---
TIMEFRAME        = "5m"
CANDLE_LIMIT     = 200

# --- SCREENING ---
QUOTE_CURRENCY   = "USDT"
MIN_VOLUME_USDT  = 100_000
MAX_PAIRS        = 2000

# --- INDIKATOR ---
RSI_PERIOD       = 14
STOCH_PERIOD     = 14
STOCH_K          = 3
STOCH_D          = 3

MA_FAST          = 7
MA_MID           = 25
MA_SLOW          = 99

SAR_INITIAL_AF   = 0.02
SAR_MAX_AF       = 0.02

# --- KONDISI SINYAL ---
STOCHRSI_OVERSOLD    = 20
STOCHRSI_OVERBOUGHT  = 80

# --- RISK MANAGEMENT ---
RISK_PER_TRADE_PCT   = 1.0
TAKE_PROFIT_PCT      = 2.0
STOP_LOSS_PCT        = 1.0
LEVERAGE             = 15

# --- LOOP ---
SCAN_INTERVAL_SEC    = 300

# --- NOTIFIKASI TELEGRAM (opsional, kosongkan jika tidak pakai) ---
TELEGRAM_TOKEN   = "ISI_TOKEN_BOT_TELEGRAM_KAMU"
TELEGRAM_CHAT_ID = "ISI_CHAT_ID_TELEGRAM_KAMU"

# --- SCREENING TAMBAHAN (CoinGecko / CoinMarketCap) ---
USE_EXTERNAL_SCREENING       = False
EXTERNAL_SCREENING_PROVIDER  = "coingecko"   # "coingecko" atau "cmc"

EXT_MAX_RANK        = 300
EXT_MIN_VOLUME_USD  = 1_000_000

COINGECKO_API_KEY = ""
CMC_API_KEY       = "ISI_API_KEY_COINMARKETCAP_KAMU"
