"""Daily indicative USD rates for tour quotes. No customer data leaves the service."""

import json
import re
import time
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from threading import Lock

import httpx

SOURCE = 'https://open.er-api.com/v6/latest/USD'
_lock = Lock()
_cached = None
_refresh_at = 0


# Only unambiguous, short follow-ups bypass model interpretation.
_FOLLOWUP = re.compile(
    r'(?:(?:а|и|сколько|это|будет|стоит|получится|в|во|переведи|на)\s+)*'
    r'(сомах|сомы|сом|рублях|рубли|тенге|сумах|сумы|евро|[a-z]{3})'
    r'(?:\s+(?:сколько|будет|получится|стоит))*[?!. ]*',
    re.IGNORECASE,
)
_ALIASES = {
    'сомах': 'KGS',
    'сомы': 'KGS',
    'сом': 'KGS',
    'рублях': 'RUB',
    'рубли': 'RUB',
    'тенге': 'KZT',
    'сумах': 'UZS',
    'сумы': 'UZS',
    'евро': 'EUR',
}


def followup_currency(message, shown, history):
    if not history or history[-1].role != 'assistant':
        return None
    match = _FOLLOWUP.fullmatch(message.strip())
    if not match:
        return None
    previous = history[-1].content
    if (
        not isinstance(previous, str)
        or previous.count('USD') != 1
        or re.search(
            r'\b(?:[2-9]|[1-9]\d+)\s*(?:чел|взросл|people|persons)|на (?:двоих|троих|всех)',
            previous,
            re.I,
        )
    ):
        return None
    items = [
        item
        for item in shown
        if isinstance(item, dict)
        and type(item.get('id')) is int
        and isinstance(item.get('title'), str)
        and item['title']
        and item['title'] in previous
    ]
    if len(items) != 1 or items[0].get('kind') != 'tour':
        return None
    word = match[1].casefold()
    if word not in _ALIASES and not match[1].isupper():
        return None
    return items[0], _ALIASES.get(word, word.upper())


def daily_rates():
    global _cached, _refresh_at
    with _lock:
        now = int(time.time())
        if now < _refresh_at:
            return _cached
        _cached = None
        _refresh_at = now + 60
        try:
            response = httpx.get(SOURCE, timeout=4)
            response.raise_for_status()
            data = json.loads(response.content, parse_float=Decimal)
            if not isinstance(data, dict) or data.get('result') != 'success':
                return None
            updated = data.get('time_last_update_unix')
            expires = data.get('time_next_update_unix')
            if (
                data.get('base_code') != 'USD'
                or type(updated) is not int
                or type(expires) is not int
                or not updated <= now < expires <= updated + 2 * 86400
                or not isinstance(data.get('rates'), dict)
                or data['rates'].get('USD') != 1
            ):
                return None
        except (httpx.HTTPError, ValueError):
            return None
        _cached = data
        _refresh_at = expires
        return data


def quote(tour, currencies, people):
    """Use the public tariff, with a single rounding step after multiplication."""
    if tour.get('currency') != 'USD' or tour.get('price') is None:
        return {'error': 'missing_usd_price'}
    if people > 1 and tour.get('price_unit') != 'per_person':
        return {'error': 'group_price_unknown', 'price_unit': tour.get('price_unit')}
    if people > 1 and not (tour.get('min_people') or 1) <= people <= (
        tour.get('max_people') or people
    ):
        return {'error': 'group_outside_limits'}
    codes = list(dict.fromkeys(code.strip().upper() for code in currencies))
    if not codes or any(
        len(code) != 3 or not code.isascii() or not code.isalpha() for code in codes
    ):
        return {'error': 'use_iso_currency_codes'}
    data = daily_rates()
    if not data:
        return {'error': 'rates_unavailable', 'title': tour['title'], 'unavailable': codes}
    total = Decimal(str(tour['price'])) * people
    results = []
    missing = []
    for code in codes:
        try:
            rate = Decimal(str(data['rates'].get(code)))
            if not rate.is_finite() or rate <= 0:
                raise InvalidOperation
            digits = 0 if code in ZERO_DIGITS else 3 if code in THREE_DIGITS else 2
            amount = (total * rate).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
        except InvalidOperation:
            missing.append(code)
            continue
        results.append({'price': str(amount), 'currency': code})
    return {
        'title': tour['title'],
        'price_unit': tour['price_unit'],
        'people': people,
        'price': str(total),
        'currency': 'USD',
        'approximate': results,
        'unavailable': missing,
        'updated_utc': time.strftime('%Y-%m-%d', time.gmtime(data['time_last_update_unix'])),
        'source': 'https://www.exchangerate-api.com',
    }


ZERO_DIGITS = set('BIF CLP DJF GNF ISK JPY KMF KRW PYG RWF UGX VND VUV XAF XOF XPF'.split())
THREE_DIGITS = set('BHD IQD JOD KWD LYD OMR TND'.split())


def render_quote(result, language):
    if result.get('error') == 'rates_unavailable':
        notice = {
            'ru': 'Сейчас не удалось получить свежий курс',
            'en': 'Current exchange rate unavailable',
            'de': 'Aktueller Wechselkurs nicht verfügbar',
            'ky': 'Азыркы курс жеткиликсиз',
            'zh': '当前汇率不可用',
        }
        return f'{result["title"]} — {notice.get(language, notice["ru"])}: {", ".join(result["unavailable"])}.'
    labels = {
        'ru': ('чел.', 'Курс на', 'Нет курса'),
        'ky': ('киши', 'Курс', 'Курс жок'),
        'en': ('people', 'Rates on', 'Rate unavailable'),
        'de': ('Personen', 'Kurs vom', 'Kurs fehlt'),
        'zh': ('人', '汇率日期', '暂无汇率'),
    }
    persons, date_label, unavailable = labels.get(language, labels['ru'])
    unit = (
        f'{result["people"]} {persons}'
        if result['price_unit'] == 'per_person'
        else result['price_unit']
    )
    if result['price_unit'] != 'per_person':
        unit = (
            {
                'per_day': '1 день',
                'per_night': '1 ночь',
                'per_hour': '1 час',
                'per_trip': '1 поездка',
            }.get(unit, 'тариф')
            if language in ('ru', None)
            else unit
        )
    lines = [f'{result["title"]} ({unit}) — {result["price"]} USD']
    for row in result['approximate']:
        lines.append(f'≈ {row["price"]} {row["currency"]}')
    if result['unavailable']:
        lines.append(f'{unavailable}: {", ".join(result["unavailable"])}')
    if result['approximate']:
        lines.append(f'{date_label} {result["updated_utc"]} · {result["source"]}')
    return '\n'.join(lines)
