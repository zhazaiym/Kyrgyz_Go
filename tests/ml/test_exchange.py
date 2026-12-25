import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest
from langchain_core.messages import AIMessageChunk

from ML import exchange
from tests.ml.test_live_stream import Listener, runtime


@pytest.fixture
def rates(monkeypatch):
    monkeypatch.setattr(exchange, '_cached', None)
    monkeypatch.setattr(exchange, '_refresh_at', 0)
    monkeypatch.setattr(exchange.time, 'time', lambda: 1000)
    data = {
        'result': 'success',
        'base_code': 'USD',
        'time_last_update_unix': 900,
        'time_next_update_unix': 1800,
        'rates': {
            'USD': 1,
            'KGS': 87.452065,
            'KZT': 458.741673,
            'RUB': 82.397655,
            'JPY': 150,
            'KWD': 0.305,
            'UZS': 12000,
        },
    }

    def fetch(url, timeout):
        assert url == exchange.SOURCE
        return httpx.Response(200, content=json.dumps(data), request=httpx.Request('GET', url))

    monkeypatch.setattr(exchange.httpx, 'get', fetch)
    return data


TOUR = {
    'kind': 'tour',
    'id': 7,
    'title': 'Ала-Арча',
    'price': '65',
    'price_unit': 'per_person',
    'currency': 'USD',
}


def test_group_total_and_distinct_currencies(rates):
    result = exchange.quote(TOUR, ['kgs', 'RUB', 'KZT', 'UZS', 'KGS', 'ZZZ'], 2)
    assert result['price'] == '130'
    assert result['unavailable'] == ['ZZZ']
    assert result['approximate'] == [
        {'price': '11368.77', 'currency': 'KGS'},
        {'price': '10711.70', 'currency': 'RUB'},
        {'price': '59636.42', 'currency': 'KZT'},
        {'price': '1560000.00', 'currency': 'UZS'},
    ]


def test_local_precision_and_single_rounding(rates):
    result = exchange.quote(dict(TOUR, price='0.01'), ['JPY', 'KWD', 'KGS'], 3)
    assert [x['price'] for x in result['approximate']] == ['5', '0.009', '2.62']
    assert 'error' in exchange.quote(dict(TOUR, price_unit='per_trip'), ['RUB'], 2)
    assert 'error' in exchange.quote(dict(TOUR, currency=None), ['RUB'], 1)


def test_cache_expires_and_rejects_stale_or_wrong_base(rates, monkeypatch):
    assert exchange.daily_rates()
    rates['base_code'] = 'EUR'
    assert exchange.daily_rates()
    monkeypatch.setattr(exchange.time, 'time', lambda: 1800)
    assert exchange.daily_rates() is None
    rates['base_code'] = 'USD'
    monkeypatch.setattr(exchange.time, 'time', lambda: 1900)
    assert exchange.daily_rates() is None


def test_network_failure_does_not_invent_a_rate(rates, monkeypatch):
    def fail(*args, **kwargs):
        raise httpx.ConnectTimeout('offline')

    monkeypatch.setattr(exchange.httpx, 'get', fail)
    assert exchange.quote(TOUR, ['KGS'], 1)['error'] == 'rates_unavailable'


def test_followup_conversion_replaces_invented_model_amount(monkeypatch, rates):
    from ML import tools

    search = {'name': 'search_catalogue', 'args': {}, 'id': 's', 'type': 'tool_call'}
    convert = {
        'name': 'convert_tour_price',
        'args': {'tour_id': 7, 'currencies': ['KGS']},
        'id': 'q',
        'type': 'tool_call',
    }
    agent = runtime(
        monkeypatch,
        [
            [AIMessageChunk(content='', tool_calls=[search])],
            [AIMessageChunk(content='', tool_calls=[convert])],
            [AIMessageChunk(content='999 сомов')],
        ],
    )
    monkeypatch.setattr(tools, 'get_catalogue_item', SimpleNamespace(invoke=lambda args: TOUR))
    monkeypatch.setattr(
        agent,
        'tool_map',
        {
            'search_catalogue': SimpleNamespace(invoke=lambda args: {'items': [TOUR]}),
            'convert_tour_price': tools.convert_tour_price,
        },
    )
    listener = Listener()
    history = [SimpleNamespace(role='assistant', content='Ала-Арча — 65 USD.')]
    answer, _, _ = asyncio.run(agent.respond('А в сомах?', {}, history, on_chunk=listener))
    assert answer == listener.visible()
    assert '5684.38 KGS' in answer and '65 USD' in answer
    assert '999' not in answer
    assert 'exchangerate-api.com' in answer


@pytest.mark.parametrize(
    'question,expected',
    [
        ('А в сомах сколько будет?', 'KGS'),
        ('в сумах?', 'UZS'),
        ('А в тенге?', 'KZT'),
        ('в рублях', 'RUB'),
        ('в JPY?', 'JPY'),
        ('в долларах?', None),
        ('в сомах на троих?', None),
    ],
)
def test_short_followup_needs_one_named_tour(question, expected):
    history = [SimpleNamespace(role='assistant', content='Ала-Арча — 65 USD.')]
    match = exchange.followup_currency(question, [TOUR], history)
    assert match == ((TOUR, expected) if expected else None)
    history[-1].content += ' Сон-Куль — 320 USD.'
    assert exchange.followup_currency(question, [TOUR], history) is None


def test_short_followup_uses_fresh_catalogue_without_generation(monkeypatch, rates):
    from ML import tools

    agent = runtime(monkeypatch, [])
    monkeypatch.setattr(tools, 'get_catalogue_item', SimpleNamespace(invoke=lambda args: TOUR))
    listener = Listener()
    history = [SimpleNamespace(role='assistant', content='Ала-Арча — 65 USD.')]
    state = {agent.SHOWN: [{'kind': 'tour', 'id': 7, 'title': 'Ала-Арча'}]}
    answer, _, _ = asyncio.run(agent.respond('А в сомах?', state, history, on_chunk=listener))
    assert '5684.38 KGS' in answer == listener.visible()


def test_unavailable_rate_does_not_display_an_estimate(rates, monkeypatch):
    monkeypatch.setattr(exchange, 'daily_rates', lambda: None)
    result = exchange.quote(TOUR, ['KGS'], 1)
    assert (
        exchange.render_quote(result, 'ru')
        == 'Ала-Арча — Сейчас не удалось получить свежий курс: KGS.'
    )


@pytest.mark.parametrize('amount', ['999 тенге', '999 KZT', '999 сумов', '999 UZS', '999 ₽'])
def test_unsupported_conversion_is_rejected(amount):
    from ML.price_grounding import PriceEvidence

    prices = PriceEvidence()
    prices.add(TOUR)
    assert not prices.accepts(amount)
