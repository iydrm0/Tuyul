# 🤖 Bybit Futures Trading Bot

Bot otomatis untuk Bybit Futures menggunakan kombinasi:
- **Stochastic RSI** (14, 14, 3, 3)
- **MA Cross** (EMA 7, EMA 25, SMA 99)
- **Parabolic SAR** (AF 0.02, Max 0.02)

---

## 📁 Struktur File

```
bybit_bot/
├── config.py        ← ⚙️  SEMUA PENGATURAN ADA DI SINI
├── main.py          ← 🚀  File utama (jalankan ini)
├── exchange.py      ← Koneksi Bybit & order execution
├── indicators.py    ← Kalkulasi RSI, MA, SAR
├── notify.py        ← Notifikasi Telegram (opsional)
├── requirements.txt
└── README.md
```

---

## 🚀 Cara Pakai

### 1. Install dependensi
```bash
pip install -r requirements.txt
```

### 2. Isi API Key di config.py
```python
API_KEY    = "xxxxxxxxxxxxxxxx"
API_SECRET = "xxxxxxxxxxxxxxxx"
TESTNET    = True   # ← Mulai dari testnet dulu!
```

> **Cara dapat API Key Bybit:**
> Login Bybit → Account & Security → API Management → Create New Key
> Centang: Read, Spot Trading, Contract Trading

### 3. Jalankan bot
```bash
python main.py
```

---

## ⚙️ Konfigurasi Penting (config.py)

| Parameter | Default | Keterangan |
|---|---|---|
| `TIMEFRAME` | `15m` | Timeframe candle |
| `MIN_VOLUME_USDT` | `5,000,000` | Filter volume minimum 24 jam |
| `MAX_PAIRS` | `20` | Max pair dipantau |
| `RISK_PER_TRADE_PCT` | `1.0` | % saldo dirisikokan per trade |
| `TAKE_PROFIT_PCT` | `2.0` | % TP dari entry |
| `STOP_LOSS_PCT` | `1.0` | % SL dari entry |
| `LEVERAGE` | `5` | Leverage futures |
| `SCAN_INTERVAL_SEC` | `60` | Jeda antar scan (detik) |

---

## 📡 Logika Sinyal

### LONG (Buy) — semua kondisi harus terpenuhi:
1. Stoch RSI K cross ke atas D dari zona oversold (< 20)
2. MA7 > MA25 > MA99 (bullish alignment)
3. SAR berada di **bawah** harga

### SHORT (Sell) — semua kondisi harus terpenuhi:
1. Stoch RSI K cross ke bawah D dari zona overbought (> 80)
2. MA7 < MA25 < MA99 (bearish alignment)
3. SAR berada di **atas** harga

---

## 📲 Notifikasi Telegram (Opsional)

1. Buat bot via [@BotFather](https://t.me/BotFather) → dapat `TOKEN`
2. Dapatkan Chat ID kamu via [@userinfobot](https://t.me/userinfobot)
3. Isi di config.py:
```python
TELEGRAM_TOKEN   = "1234567890:XXXXXXXXXXXXXXXXX"
TELEGRAM_CHAT_ID = "123456789"
```

---

## ⚠️ Disclaimer

> Bot ini untuk tujuan edukasi. Trading kripto mengandung risiko tinggi.
> **Selalu test di TESTNET lebih dulu** sebelum menggunakan uang nyata.
> Penulis tidak bertanggung jawab atas kerugian finansial apapun.
