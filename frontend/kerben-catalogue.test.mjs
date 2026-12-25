import test from 'node:test'
import assert from 'node:assert/strict'
import { canonicalQuery, groupPrice, nextDay } from './kerben-catalogue.mjs'

test('hotel checkout crosses leap days and New Year in the local calendar', () => {
    assert.equal(nextDay('2028-02-28'), '2028-02-29')
    assert.equal(nextDay('2028-02-29'), '2028-03-01')
    assert.equal(nextDay('2027-12-31'), '2028-01-01')
})

test('name search accepts spaces, Kyrgyz variants, and typographic hyphens', () => {
    assert.equal(canonicalQuery('Ала Арча'), 'Ала-Арча')
    assert.equal(canonicalQuery('  Иссык  Куль '), 'Иссык-Куль')
    assert.equal(canonicalQuery('Сон-Көл'), 'Сон-Куль')
    assert.equal(canonicalQuery('Кель—Суу'), 'Кель-Суу')
    assert.equal(canonicalQuery('Новый Маршрут', ['Новый-Маршрут']), 'Новый-Маршрут')
    assert.equal(canonicalQuery('Куль'), 'Куль')
    assert.equal(canonicalQuery(''), '')
})

test('sum the dollar tariff in cents without multiplying a group or day rate', () => {
    const tour = { price: '65.00', price_unit: 'per_person' }
    assert.equal(groupPrice(tour, 4), 260)
    assert.equal(groupPrice({ ...tour, price: '0.10' }, 3), 0.3)
    for (const price_unit of ['per_day', 'per_trip', null]) {
        assert.equal(groupPrice({ ...tour, price_unit }, 4), null)
    }
    for (const count of [0, -1, 2.5, NaN]) assert.equal(groupPrice(tour, count), null)
    assert.equal(groupPrice({ ...tour, price: null }, 2), null)
})
