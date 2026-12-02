import threading
import time
from typing import Any

import requests
from django.conf import settings

COINS_TTL_SECONDS = 10
CHART_TTL_SECONDS = 60
REQUEST_TIMEOUT_SECONDS = 8
MIN_VOLUME_USDT = 1_000_000.0
MAX_COINS = 100

# Approximate circulating supplies (2025) matching the Flutter app's static map.
CIRCULATING_SUPPLY: dict[str, float] = {
    'BTC': 19_900_000,
    'ETH': 120_700_000,
    'BNB': 145_000_000,
    'SOL': 480_000_000,
    'XRP': 59_000_000_000,
    'ADA': 36_000_000_000,
    'DOGE': 150_000_000_000,
    'TRX': 95_000_000_000,
    'AVAX': 410_000_000,
    'LINK': 630_000_000,
    'DOT': 1_500_000_000,
    'LTC': 76_000_000,
}

RANGE_MAP: dict[str, tuple[str, int]] = {
    '1h': ('1m', 60),
    '24h': ('15m', 96),
    '7d': ('1h', 168),
    '30d': ('4h', 180),
}

_cache_lock = threading.Lock()
_coins_cache: dict[str, Any] = {'data': None, 'ts': 0.0}
_chart_cache: dict[tuple[str, str, int], tuple[list[dict[str, Any]], float]] = {}


class BinanceUpstreamError(Exception):
    """Raised when Binance fails and no stale cache is available."""


def get_coins() -> list[dict[str, Any]]:
    now = time.monotonic()
    with _cache_lock:
        cached = _coins_cache['data']
        if cached is not None and (now - _coins_cache['ts']) < COINS_TTL_SECONDS:
            return cached

    try:
        resp = requests.get(
            f'{settings.BINANCE_BASE}/api/v3/ticker/24hr',
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        raw_tickers = resp.json()
    except (requests.RequestException, ValueError) as exc:
        with _cache_lock:
            if _coins_cache['data'] is not None:
                return _coins_cache['data']
        raise BinanceUpstreamError('Failed to fetch tickers from Binance.') from exc

    coins: list[dict[str, Any]] = []
    for item in raw_tickers:
        raw_symbol = item.get('symbol', '')
        if not raw_symbol.endswith('USDT'):
            continue

        volume = float(item['quoteVolume'])
        if volume < MIN_VOLUME_USDT:
            continue

        symbol = raw_symbol[:-4]
        price = float(item['lastPrice'])
        supply = CIRCULATING_SUPPLY.get(symbol)
        coins.append({
            'symbol': symbol,
            'price': price,
            'changePercent': float(item['priceChangePercent']),
            'volume': volume,
            'high': float(item['highPrice']),
            'low': float(item['lowPrice']),
            'circulatingSupply': supply,
            'marketCap': price * supply if supply is not None else None,
        })

    coins.sort(key=lambda c: c['volume'], reverse=True)
    top_coins = coins[:MAX_COINS]

    with _cache_lock:
        _coins_cache['data'] = top_coins
        _coins_cache['ts'] = time.monotonic()

    return top_coins


def get_chart(symbol: str, range_key: str) -> list[dict[str, Any]]:
    interval, limit = RANGE_MAP[range_key]
    upper_symbol = symbol.upper()
    cache_key = (upper_symbol, interval, limit)
    now = time.monotonic()

    with _cache_lock:
        entry = _chart_cache.get(cache_key)
        if entry is not None and (now - entry[1]) < CHART_TTL_SECONDS:
            return entry[0]

    try:
        resp = requests.get(
            f'{settings.BINANCE_BASE}/api/v3/klines',
            params={
                'symbol': f'{upper_symbol}USDT',
                'interval': interval,
                'limit': limit,
            },
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        raw_klines = resp.json()
    except (requests.RequestException, ValueError) as exc:
        with _cache_lock:
            entry = _chart_cache.get(cache_key)
            if entry is not None:
                return entry[0]
        raise BinanceUpstreamError('Failed to fetch chart from Binance.') from exc

    points = [
        {
            't': int(row[0]),
            'o': float(row[1]),
            'h': float(row[2]),
            'l': float(row[3]),
            'c': float(row[4]),
        }
        for row in raw_klines
    ]

    with _cache_lock:
        _chart_cache[cache_key] = (points, time.monotonic())

    return points

