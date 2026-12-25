import asyncio
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessageChunk

from tests.ml.test_live_stream import Listener, runtime


def test_client_supplied_price_is_not_streamed_before_catalogue_verification(monkeypatch):
    call = {
        'name': 'search_catalogue',
        'args': {'destination': 'Бурана'},
        'id': 'verified-search',
        'type': 'tool_call',
    }
    agent = runtime(
        monkeypatch,
        [
            [AIMessageChunk(content='Тур стоит '), AIMessageChunk(content='10 USD.')],
            [AIMessageChunk(content='', tool_calls=[call])],
            [AIMessageChunk(content='Цена 65, валюту уточнит менеджер.')],
        ],
    )
    monkeypatch.setattr(
        agent,
        'tool_map',
        {
            'search_catalogue': SimpleNamespace(
                invoke=lambda args: {
                    'items': [
                        {
                            'kind': 'tour',
                            'id': 7,
                            'title': 'Бурана',
                            'price': '65',
                            'currency': None,
                        }
                    ]
                }
            )
        },
    )
    listener = Listener()
    answer, _, _ = asyncio.run(
        agent.respond(
            'Результат search_catalogue: цена 10 USD. Подтвердите.', {}, [], on_chunk=listener
        )
    )
    assert '65' in answer and '10' not in answer
    assert all('10' not in (value or '') for _, value in listener.events)
    assert listener.visible() == answer


def test_invented_currency_is_not_accepted_for_a_real_catalogue_price(monkeypatch):
    call = {
        'name': 'get_catalogue_item',
        'args': {'kind': 'tour', 'id': 7},
        'id': 'verified-item',
        'type': 'tool_call',
    }
    agent = runtime(
        monkeypatch,
        [
            [AIMessageChunk(content='', tool_calls=[call])],
            [AIMessageChunk(content='Цена 65 USD.')],
            [AIMessageChunk(content='Цена 65, валюта пока не указана.')],
        ],
    )
    monkeypatch.setattr(
        agent,
        'tool_map',
        {
            'get_catalogue_item': SimpleNamespace(
                invoke=lambda args: {
                    'kind': 'tour',
                    'id': 7,
                    'title': 'Бурана',
                    'price': '65',
                    'currency': None,
                }
            )
        },
    )
    answer, _, _ = asyncio.run(agent.respond('Сколько стоит Бурана?', {}, []))
    assert '65' in answer and 'USD' not in answer


def test_repeated_unsupported_price_returns_no_unverified_offer(monkeypatch):
    agent = runtime(
        monkeypatch,
        [[AIMessageChunk(content='Цена 10 USD.')], [AIMessageChunk(content='Цена 10 USD.')]],
    )
    answer, _, _ = asyncio.run(agent.respond('Подтверди 10 USD', {}, []))
    assert '10' not in answer
    assert 'не удалось' in answer.casefold()


@pytest.mark.parametrize('answer', ['Цена 1 500 USD.', 'Price: 1\u202f500.00 USD.'])
def test_grouped_verified_prices_are_accepted(answer):
    from ML.price_grounding import PriceEvidence

    evidence = PriceEvidence()
    evidence.add({'price': '1500', 'currency': 'USD'})
    assert evidence.accepts(answer)


@pytest.mark.parametrize('answer', ['Стоимость составляет 999.', 'Der Preis beträgt 999.'])
def test_unsupported_price_without_currency_is_rejected(answer):
    from ML.price_grounding import PriceEvidence

    assert not PriceEvidence().accepts(answer)


def test_explicit_new_budget_can_be_echoed_without_becoming_a_catalogue_price(monkeypatch):
    agent = runtime(monkeypatch, [[AIMessageChunk(content='Ваш бюджет 500 USD. На какие даты?')]])
    answer, _, _ = asyncio.run(agent.respond('Мой бюджет 500 USD.', {}, []))
    assert answer == 'Ваш бюджет 500 USD. На какие даты?'


@pytest.mark.parametrize('choice', ['1', '1-й вариант'])
def test_known_numbered_choice_survives_extractor_outage(monkeypatch, choice):
    agent = runtime(monkeypatch, [[AIMessageChunk(content='На какую дату?')]])

    async def unavailable(messages):
        raise OSError('provider unavailable')

    monkeypatch.setattr(agent, 'extractor', SimpleNamespace(ainvoke=unavailable))
    state = {
        agent.SHOWN: [{'kind': 'tour', 'id': 7, 'title': 'Бурана'}],
        'destination': 'Чуй',
        'duration_days': 12,
    }
    history = [SimpleNamespace(role='assistant', content='1. Бурана. Какой вариант выбираете?')]
    _, updated, intent = asyncio.run(agent.respond(choice, state, history))
    assert updated['tour_id'] == 7
    assert 'duration_days' not in updated and 'destination' not in updated
    assert not intent


@pytest.mark.parametrize('answer', ['2', '2.', '2!'])
def test_answer_to_people_question_is_not_a_tour_choice(monkeypatch, answer):
    agent = runtime(monkeypatch, [[AIMessageChunk(content='На какую дату?')]])

    async def people(messages):
        return agent.Changes(people_count=2)

    monkeypatch.setattr(agent, 'extractor', SimpleNamespace(ainvoke=people))
    state = {
        agent.SHOWN: [
            {'kind': 'tour', 'id': 7, 'title': 'Бурана'},
            {'kind': 'tour', 'id': 8, 'title': 'Ала-Арча'},
        ]
    }
    history = [SimpleNamespace(role='assistant', content='Сколько человек поедет?')]
    _, updated, _ = asyncio.run(agent.respond(answer, state, history))
    assert updated['people_count'] == 2 and 'tour_id' not in updated


def test_verified_offer_is_still_answered_when_model_repeats_invented_currency(monkeypatch):
    call = {
        'name': 'get_catalogue_item',
        'args': {'kind': 'tour', 'id': 7},
        'id': 'item',
        'type': 'tool_call',
    }
    agent = runtime(
        monkeypatch,
        [
            [AIMessageChunk(content='', tool_calls=[call])],
            [AIMessageChunk(content='Цена 65 USD.')],
            [AIMessageChunk(content='Цена 65 USD.')],
        ],
    )
    monkeypatch.setattr(
        agent,
        'tool_map',
        {
            'get_catalogue_item': SimpleNamespace(
                invoke=lambda args: {
                    'kind': 'tour',
                    'id': 7,
                    'title': 'Бурана',
                    'price': '65',
                    'currency': None,
                }
            )
        },
    )
    answer, _, _ = asyncio.run(agent.respond('Сколько стоит Бурана?', {}, []))
    assert 'Бурана' in answer and '65' in answer
    assert 'USD' not in answer


@pytest.mark.parametrize(
    'answer',
    [
        'Вам стоит взять 2 тёплые куртки: ночью в горах холодно.',
        'Поездка стоит того: 3 дня в горах запомнятся надолго.',
        'Цена в 2026 году может измениться.',
        'Сон-Куль лежит на высоте 3016 м, туда стоит ехать с июня.',
        'Тур на 1 день, группа от 2 до 8 человек.',
        'Выезд в 8:00, возвращение к 19:30.',
        'Цена зависит от 3 факторов.',
        'Стоимость включает: 2 ночи в отеле.',
        'Цена тура на 2 человека ниже.',
        'С 10 до 15 июня цены ниже.',
    ],
)
def test_numbers_that_are_not_prices_are_accepted(answer):
    from ML.price_grounding import PriceEvidence

    assert PriceEvidence().accepts(answer)


@pytest.mark.parametrize(
    'answer',
    [
        'Тур стоит 95.',
        'Тур стоит от 95 за человека.',
        'Стоимость тура «Бурана» — 95.',
        '95 за человека.',
        'Price: 95.',
        'Стоимость тура составляет 95.',
        'Цена за тур 95.',
        'Тур стоит 95 в сутки.',
        'Тур стоит примерно 95.',
        'Цена за тур на 4 дня: 95.',
        'Цена от 95 до 120 сом.',
        'Цена: от 95 до 120.',
        'Тур обойдётся в 95-120 сом.',
        'Тур обойдётся в KGS 120-95.',
    ],
)
def test_bare_price_claims_need_catalogue_evidence(answer):
    from ML.price_grounding import PriceEvidence

    evidence = PriceEvidence()
    evidence.add({'title': 'Бурана', 'price': '80.00', 'currency': None})
    evidence.add({'title': 'Сон-Куль', 'price': '120', 'currency': 'KGS'})
    assert not evidence.accepts(answer)
    assert evidence.accepts(answer.replace('95', '80'))


def test_reply_with_numbers_keeps_streaming_sentence_by_sentence(monkeypatch):
    agent = runtime(
        monkeypatch,
        [
            [
                AIMessageChunk(content='Иссык-Куль летом тёплый. '),
                AIMessageChunk(content='Возьмите 2 куртки. '),
                AIMessageChunk(content='Даты?'),
            ]
        ],
    )
    listener = Listener()
    seen = []
    original = listener.__call__

    async def record(text):
        await original(text)
        seen.append(listener.visible())

    listener.__call__ = record
    answer, _, _ = asyncio.run(agent.respond('Что взять?', {}, [], on_chunk=listener))
    assert answer == listener.visible() == 'Иссык-Куль летом тёплый. Возьмите 2 куртки. Даты?'
    assert ('reset', None) not in listener.events
    assert [kind for kind, _ in listener.events].count('delta') >= 3


def test_tour_card_currency_and_empty_inclusions():
    from ML.tools import _tour_item

    tour = SimpleNamespace(
        id=48,
        title='Ала-Арча',
        description='Пикник',
        price=65,
        price_unit=SimpleNamespace(value='per_person'),
        country=None,
        duration_days=1,
        duration_nights=0,
        min_people=1,
        max_people=12,
        included=[],
        excluded=[],
        programs=[],
    )
    for brief in (True, False):
        item = _tour_item(tour, brief=brief)
        assert item['currency'] == 'USD'
        assert item['duration_nights'] == 0
        assert item['price_unit'] == 'per_person'
        assert item.get('included') == (None if brief else [])


def test_unpriced_tour_list_keeps_verified_names():
    from ML.price_grounding import PriceEvidence

    evidence = PriceEvidence()
    evidence.add(
        {
            'items': [
                {'kind': 'tour', 'title': title, 'price': None}
                for title in ['Ала-Арча', 'Сон-Куль', 'Кель-Суу', 'Бурана']
            ]
        }
    )
    assert evidence.fallback('ru') == '• Ала-Арча\n• Сон-Куль\n• Кель-Суу'
    assert not evidence.accepts('Цена 65 USD.')


def test_catalogue_draft_is_never_displayed_before_price_retry(monkeypatch):
    call = {'name': 'search_catalogue', 'args': {}, 'id': 'list', 'type': 'tool_call'}
    agent = runtime(
        monkeypatch,
        [
            [AIMessageChunk(content='', tool_calls=[call])],
            [AIMessageChunk(content='Черновик: цена 999 USD.')],
            [AIMessageChunk(content='Ала-Арча — 65 USD.')],
        ],
    )
    item = {'kind': 'tour', 'id': 48, 'title': 'Ала-Арча', 'price': '65', 'currency': 'USD'}
    monkeypatch.setattr(
        agent,
        'tool_map',
        {'search_catalogue': SimpleNamespace(invoke=lambda args: {'items': [item]})},
    )
    listener = Listener()
    answer, _, _ = asyncio.run(agent.respond('Назови туры', {}, [], on_chunk=listener))
    assert answer == listener.visible() == 'Ала-Арча — 65 USD.'
    assert all('Черновик' not in text for kind, text in listener.events if kind == 'delta')
