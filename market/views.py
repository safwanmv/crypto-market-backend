from django.http import HttpRequest, JsonResponse
from django.views.decorators.http import require_GET

from market.services import RANGE_MAP, BinanceUpstreamError, get_chart, get_coins


@require_GET
def health(request: HttpRequest) -> JsonResponse:
    return JsonResponse({'status': 'ok'})


@require_GET
def coins(request: HttpRequest) -> JsonResponse:
    try:
        data = get_coins()
    except BinanceUpstreamError as exc:
        return JsonResponse({'error': str(exc)}, status=502)

    query = request.GET.get('search', '').strip().lower()
    if query:
        data = [c for c in data if query in c['symbol'].lower()]

    return JsonResponse(data, safe=False)


@require_GET
def coin_chart(request: HttpRequest, symbol: str) -> JsonResponse:
    if not symbol.isalnum() or len(symbol) > 15:
        return JsonResponse({'error': 'Invalid symbol.'}, status=400)

    range_key = request.GET.get('range', '24h').lower()
    if range_key not in RANGE_MAP:
        return JsonResponse(
            {'error': 'Invalid range. Use 1h, 24h, 7d, or 30d.'},
            status=400,
        )

    try:
        points = get_chart(symbol, range_key)
    except BinanceUpstreamError as exc:
        return JsonResponse({'error': str(exc)}, status=502)

    return JsonResponse(points, safe=False)


@require_GET
def stats(request: HttpRequest) -> JsonResponse:
    try:
        data = get_coins()
    except BinanceUpstreamError as exc:
        return JsonResponse({'error': str(exc)}, status=502)

    total_market_cap = 0.0
    total_volume = 0.0
    btc_cap = 0.0
    eth_cap = 0.0

    for coin in data:
        total_volume += coin['volume']
        cap = coin.get('marketCap')
        if cap is not None:
            total_market_cap += cap
            if coin['symbol'] == 'BTC':
                btc_cap = cap
            elif coin['symbol'] == 'ETH':
                eth_cap = cap

    btc_dominance = (
        round((btc_cap / total_market_cap) * 100, 2) if total_market_cap > 0 else 0.0
    )
    eth_dominance = (
        round((eth_cap / total_market_cap) * 100, 2) if total_market_cap > 0 else 0.0
    )

    by_change_desc = sorted(data, key=lambda c: c['changePercent'], reverse=True)
    return JsonResponse({
        'totalMarketCap': total_market_cap,
        'totalVolume': total_volume,
        'btcDominance': btc_dominance,
        'ethDominance': eth_dominance,
        'topGainers': by_change_desc[:3],
        'topLosers': list(reversed(by_change_desc[-3:])),
    })
