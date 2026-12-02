from django.http import HttpRequest, JsonResponse
from django.views.decorators.http import require_GET

from market.services import BinanceUpstreamError, get_coins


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
