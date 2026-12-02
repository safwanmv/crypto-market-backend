# Crypto Market Backend

A lightweight, plain-Django caching proxy for the [Crypto Market Flutter app](../crytpo_research). It fetches market data from Binance's public Spot API, enriches it with approximate market-cap/supply data, and caches responses in memory to protect against rate limits.

## Architecture

```text
Flutter App  ──GET──▶  Django + Gunicorn  ──GET (timeout 8s)──▶  Binance Public API
                            │                                      (data-api.binance.vision)
                            ▼
                    In-Memory Cache (threading.Lock)
                    • /coins & /stats: 10 s TTL
                    • /coins/<symbol>/chart: 60 s TTL per (symbol, range)
                    • Upstream failure: serves stale cache if present, else HTTP 502
```

## Project Structure

```text
crypto_market_backend/
├── cryptoapi/
│   ├── settings.py      # Env-driven config (DEBUG, ALLOWED_HOSTS, BINANCE_BASE)
│   ├── urls.py          # Route definitions
│   └── wsgi.py          # Gunicorn entrypoint
├── market/
│   ├── services.py      # Binance client, supply map, thread-safe TTL cache
│   └── views.py         # Plain Django JsonResponse views
├── manage.py
├── Procfile             # web: gunicorn cryptoapi.wsgi
└── requirements.txt
```

## Endpoints

| Method | Path | Query Params | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | — | Health check (`{"status": "ok"}`) |
| `GET` | `/coins` | `?search=btc` (optional) | Top 100 USDT pairs by 24h volume (`>= $1M` volume) |
| `GET` | `/coins/<symbol>/chart` | `?range=1h\|24h\|7d\|30d` (default `24h`) | OHLC points `[{t, o, h, l, c}]` |
| `GET` | `/stats` | — | `totalMarketCap`, `totalVolume`, `btcDominance`, `ethDominance`, `topGainers[3]`, `topLosers[3]` |

### Quick `curl` Examples

```bash
curl http://127.0.0.1:8000/health
curl "http://127.0.0.1:8000/coins?search=btc"
curl "http://127.0.0.1:8000/coins/BTC/chart?range=7d"
curl http://127.0.0.1:8000/stats
```

## Market Cap & Supply Note

Binance's public Spot API provides price and volume only—no circulating supply or market cap. This service keeps a static map of approximate 2025 circulating supplies for 12 major coins (`BTC`, `ETH`, `BNB`, `SOL`, `XRP`, `ADA`, `DOGE`, `TRX`, `AVAX`, `LINK`, `DOT`, `LTC`) and computes `marketCap = price * circulatingSupply`. Other coins return `null` for both fields.

## Run Locally

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Development server
DEBUG=True python manage.py runserver 0.0.0.0:8000

# Or production-like with Gunicorn
gunicorn cryptoapi.wsgi -b 0.0.0.0:8000
```

> **Android Emulator tip:** Use `http://10.0.2.2:8000` to reach `localhost:8000` from the Android emulator.

## Deploy to Render

1. Create a new **Web Service** connected to this repository.
2. **Region:** Select **Singapore** or **Frankfurt** *(Binance can return HTTP 451 from US servers)*.
3. **Build Command:** `pip install -r requirements.txt`
4. **Start Command:** `gunicorn cryptoapi.wsgi`
5. **Environment Variables:**
   - `DEBUG=False`
   - `ALLOWED_HOSTS=*` *(or your `<app>.onrender.com` domain)*
   - `SECRET_KEY=<generate-a-secure-random-string>`
   - `BINANCE_BASE=https://data-api.binance.vision`

> **Free-tier note:** Render free-tier services spin down after inactivity and take ~50 seconds on cold start. The Flutter app uses a 15-second timeout and silently falls back to the direct Binance API if the backend is waking up.

