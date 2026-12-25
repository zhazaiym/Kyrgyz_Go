// Load as a module after hydration in the public Kerben Travel layout.
const api = 'https://api.kerben-travel.com'
const copy = {
    ru: {
        hotel: 'Выезд должен быть позже заезда. Выберите другую дату.',
        car: 'Возврат машины не может быть раньше начала аренды.',
        details: 'Подробнее и выбор даты',
        days: 'Программа по дням',
        day: 'День',
        included: 'Входит в стоимость',
        excluded: 'Оплачивается отдельно',
        unknown: 'Список не указан. Уточните перед бронированием.',
        driver: ['Без водителя', 'С водителем'],
        yes: ['Нет', 'Да'],
        rental: 'Аренда без водителя. Услуги водителя в цену не входят.',
        total: 'Итого от',
        range: 'Число участников',
        rate: 'Курс на',
        request: 'По запросу',
        empty: 'Готовых программ пока нет. Можно подобрать маршрут по запросу.',
        transport: 'Аренда транспорта в Кыргызстане',
        offers: 'Условия аренды указаны в карточке каждой машины.',
    },
    en: {
        hotel: 'Check-out must be later than check-in. Choose another date.',
        car: 'Return cannot be earlier than pick-up.',
        details: 'Details and date selection',
        days: 'Itinerary',
        day: 'Day',
        included: 'Included',
        excluded: 'Paid separately',
        unknown: 'Not specified. Please check before booking.',
        driver: ['Without driver', 'With driver'],
        yes: ['No', 'Yes'],
        rental: 'Self-drive rental. A driver is not included.',
        total: 'Total from',
        range: 'Group size',
        rate: 'Rates on',
        request: 'On request',
        empty: 'No scheduled tours yet. You can request a custom itinerary.',
        transport: 'Vehicle rental in Kyrgyzstan',
        offers: 'See each vehicle for rental terms.',
    },
    de: {
        hotel: 'Die Abreise muss nach der Anreise liegen. Bitte Datum ändern.',
        car: 'Die Rückgabe darf nicht vor der Abholung liegen.',
        details: 'Details und Datum wählen',
        days: 'Reiseprogramm',
        day: 'Tag',
        included: 'Im Preis enthalten',
        excluded: 'Separat zu bezahlen',
        unknown: 'Keine Angabe. Bitte vor der Buchung nachfragen.',
        driver: ['Ohne Fahrer', 'Mit Fahrer'],
        yes: ['Nein', 'Ja'],
        rental: 'Selbstfahrer. Ein Fahrer ist nicht im Preis enthalten.',
        total: 'Gesamt ab',
        range: 'Gruppengröße',
        rate: 'Kurs vom',
        request: 'Auf Anfrage',
        empty: 'Noch keine festen Angebote. Eine individuelle Route ist auf Anfrage möglich.',
        transport: 'Fahrzeugvermietung in Kirgisistan',
        offers: 'Die Mietbedingungen finden Sie beim jeweiligen Fahrzeug.',
    },
    zh: {
        hotel: '退房日期必须晚于入住日期，请重新选择。',
        car: '还车日期不能早于取车日期。',
        details: '查看详情并选择日期',
        days: '每日行程',
        day: '天',
        included: '费用包含',
        excluded: '另行付费',
        unknown: '暂未注明，请在预订前确认。',
        driver: ['不含司机', '含司机'],
        yes: ['否', '是'],
        rental: '自驾租车，价格不含司机服务。',
        total: '总价起',
        range: '人数',
        rate: '汇率日期',
        request: '按需定制',
        empty: '暂无固定行程，可申请定制路线。',
        transport: '吉尔吉斯斯坦租车',
        offers: '请查看每辆车的租赁条件。',
    },
}

function element(tag, text, className) {
    const el = document.createElement(tag)
    el.textContent = text
    if (className) el.className = className
    return el
}

function setText(el, text) {
    if (el && el.textContent !== text) el.textContent = text
}

export function nextDay(date) {
    const value = new Date(date + 'T00:00:00Z')
    value.setUTCDate(value.getUTCDate() + 1)
    return value.toISOString().slice(0, 10)
}

// Update a controlled input through its normal input handler, including React's state.
function inputValue(input, value) {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(input, value)
    input.dispatchEvent(new Event('input', { bubbles: true }))
}

function dates(card, hotel, labels, signal) {
    const [start, end] = card.querySelectorAll('input[type="date"]')
    if (!start || !end) return
    const earliest = end.min
    const warning = element('p', '', 'booking-card-note')
    warning.setAttribute('role', 'alert')
    warning.hidden = true
    end.closest('.booking-card-field').after(warning)
    function validate(event) {
        const minimum = start.value && hotel ? nextDay(start.value) : start.value
        end.min = minimum > earliest ? minimum : earliest
        const invalid = Boolean(end.value && end.value < end.min)
        if (invalid) {
            warning.hidden = false
            warning.textContent = hotel ? labels.hotel : labels.car
            end.setAttribute('aria-invalid', 'true')
            if (event?.type !== 'input' || event.target === start) inputValue(end, '')
        } else if (end.value) {
            warning.hidden = true
            end.removeAttribute('aria-invalid')
        }
        return !invalid && warning.hidden
    }
    for (const type of ['input', 'change', 'focusout']) {
        card.addEventListener(
            type,
            (event) => {
                if (event.target === start || event.target === end) validate(event)
            },
            { signal },
        )
    }
    card.addEventListener(
        'click',
        (event) => {
            if (event.target.closest('.booking-card-button') && !validate()) {
                event.preventDefault()
                event.stopPropagation()
                end.focus()
            }
        },
        { capture: true, signal },
    )
    validate()
}

const destinations = [
    'Ала-Арча',
    'Иссык-Куль',
    'Сон-Куль',
    'Кель-Суу',
    'Джети-Огуз',
    'Сары-Челек',
    'Таш-Рабат',
    'Чон-Кемин',
]
function searchKey(value) {
    return value
        .toLowerCase()
        .replace(/[\s\p{Dash_Punctuation}ьъ]/gu, '')
        .replaceAll('ө', 'о')
        .replaceAll('ү', 'у')
        .replaceAll('сонкол', 'сонкул')
}

export function canonicalQuery(value, names = destinations) {
    const key = searchKey(value)
    return names.find((name) => searchKey(name) === key) || value
}

function search(input, signal) {
    const names = [...destinations]
    for (const link of document.querySelectorAll('.catalog-card-link')) {
        const title = link.textContent.split(':')[0].trim()
        if (/[-‐‑–—]/.test(title)) names.unshift(title)
    }
    input.addEventListener(
        'input',
        (event) => {
            if (event.isComposing) return
            const normalized = canonicalQuery(input.value, names)
            if (input.value !== normalized) inputValue(input, normalized)
        },
        { signal },
    )
}

function programme(tour, labels) {
    const content = element('div', '')
    content.dataset.kerben = 'programme'
    const days = [...(tour.programs || [])].sort((a, b) => a.day_number - b.day_number)
    if (days.length) {
        const section = element('section', '', 'detail-section')
        section.append(element('h2', labels.days, 'detail-section-title'))
        for (const day of days) {
            const title = [labels.day + ' ' + day.day_number, day.title].filter(Boolean).join(' · ')
            section.append(element('h3', title))
            if (day.description) section.append(element('p', day.description, 'detail-about-text'))
        }
        content.append(section)
    }
    for (const key of ['included', 'excluded']) {
        const section = element('section', '', 'detail-section')
        section.append(element('h2', labels[key], 'detail-section-title'))
        const items =
            tour[key]
                ?.split(/\r?\n/)
                .map((x) => x.trim())
                .filter(Boolean) || []
        if (items.length) {
            const list = element('ul', '', 'detail-about-text')
            for (const row of items) list.append(element('li', '• ' + row))
            section.append(list)
        } else {
            section.append(element('p', labels.unknown, 'detail-about-text'))
        }
        content.append(section)
    }
    return content
}

export function groupPrice(tour, count) {
    if (tour.price_unit !== 'per_person' || !Number.isSafeInteger(count) || count <= 0) return null
    const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(String(tour.price))
    if (!match) return null
    const cents = Number(match[1] + (match[2] || '').padEnd(2, '0')) * count
    return Number.isSafeInteger(cents) ? cents / 100 : null
}

function groupTotal(card, tour, lang, labels, signal) {
    const people = card.querySelector('select.booking-card-native')
    if (!people || tour.price_unit !== 'per_person') return
    const total = element('p', '', 'booking-card-note')
    total.setAttribute('role', 'status')
    total.dataset.kerben = 'total'
    const amount = new Intl.NumberFormat(lang, {
        style: 'currency',
        currency: 'USD',
        minimumFractionDigits: 0,
        maximumFractionDigits: 2,
    })
    const min = tour.min_people || 1
    const max = tour.max_people
    function update() {
        for (const option of people.options) {
            if (+option.value < min || (max && +option.value > max)) option.disabled = true
        }
        const count = Number(people.value)
        const value = groupPrice(tour, count)
        const invalid = count < min || (max && count > max)
        total.textContent = invalid
            ? labels.range + ': ' + min + (max ? '–' + max : '+')
            : value === null
              ? ''
              : labels.total + ': ' + amount.format(value)
        people.setCustomValidity(invalid ? total.textContent : '')
    }
    people.closest('.booking-card-field').after(total)
    people.addEventListener('change', update, { signal })
    card.addEventListener(
        'click',
        (event) => {
            if (event.target.closest('.booking-card-button') && !people.checkValidity()) {
                event.preventDefault()
                event.stopPropagation()
                people.reportValidity()
            }
        },
        { signal, capture: true },
    )
    signal.addEventListener(
        'abort',
        () => {
            people.setCustomValidity('')
            total.remove()
        },
        { once: true },
    )
    update()
}

function rates(card, quote, lang, labels) {
    const old = card.querySelector('.booking-card-other')
    if (!quote?.approximate?.length || !quote.updated_utc) {
        if (old) {
            old.replaceChildren()
            old.hidden = true
        }
        return
    }
    const lines = quote.approximate.map(
        (row) =>
            '≈ ' +
            new Intl.NumberFormat(lang, { maximumFractionDigits: 3 }).format(Number(row.price)) +
            ' ' +
            row.currency,
    )
    const line = element('p', lines.join(' · ') + ' · ', 'booking-card-other')
    const link = element('a', labels.rate + ' ' + quote.updated_utc)
    link.href = 'https://www.exchangerate-api.com'
    link.target = '_blank'
    link.rel = 'noopener noreferrer'
    line.append(link)
    if (old) {
        old.hidden = false
        old.replaceChildren(...line.childNodes)
    } else card.querySelector('.booking-card-price')?.after(line)
}

function vehicle(main, record, labels) {
    if (typeof record.has_driver !== 'boolean') return
    const driver = labels.driver[Number(record.has_driver)]
    for (const item of main.querySelectorAll('.tour-header-meta-item')) {
        if (Object.values(copy).some((x) => x.driver.includes(item.textContent.trim())))
            setText(item, driver)
    }
    const facts = main.querySelectorAll('.detail-about-fact .detail-about-value')
    const fields = [record.has_driver, record.has_air_conditioner]
    for (const [i, flag] of fields.entries()) {
        if (typeof flag === 'boolean') setText(facts[i + 1], labels.yes[Number(flag)])
    }
    if (record.description?.trim())
        setText(main.querySelector('.transport-page-text'), record.description)
    else if (!record.has_driver) setText(main.querySelector('.transport-page-text'), labels.rental)
}

function nearby(main, options) {
    const hotels = main
        .querySelector('.tour-page-cards a[href*="/hotels/"]')
        ?.closest('.detail-section')
    if (!hotels) return
    const near = new Set(
        options?.basis === 'distance'
            ? options.items
                  .filter(
                      (item) => item.distance_km != null && item.distance_km <= options.radius_km,
                  )
                  .map((item) => String(item.id))
            : [],
    )
    let matches = 0
    for (const link of hotels.querySelectorAll('a[href*="/hotels/"]')) {
        const id = new URL(link.href).pathname.match(/\/hotels\/(\d+)\/?$/)?.[1]
        const card = link.closest('li') || link.closest('article')
        if (card) card.hidden = !near.has(id)
        if (near.has(id)) matches++
    }
    hotels.hidden = matches === 0
}

function mountPage(main, lang, path, signal) {
    const labels = copy[lang]
    const cache = new Map()
    const applied = new WeakMap()
    function once(target, action, key = path) {
        if (!target || applied.get(target) === key) return
        applied.set(target, key)
        action(target)
    }
    function read(endpoint) {
        if (!cache.has(endpoint)) {
            const response = fetch(api + endpoint, {
                signal: AbortSignal.any([signal, AbortSignal.timeout(8000)]),
                credentials: 'omit',
            })
                .then((r) => (r.ok ? r.json() : null))
                .catch(() => null)
            cache.set(endpoint, response)
        }
        return cache.get(endpoint)
    }
    function use(endpoint, target, callback) {
        read(endpoint).then((data) => {
            if (!signal.aborted && target.isConnected) callback(data)
        })
    }
    function tourPage(id) {
        const overview = main.querySelector('#overview')
        const details = '/tours/' + id + '/?lang=' + lang
        once(overview, (section) => {
            use(details, section, (tour) => {
                if (
                    tour?.id === id &&
                    !section.parentElement.querySelector('[data-kerben="programme"]')
                ) {
                    section.after(programme(tour, labels))
                }
            })
        })
        const hotels = main
            .querySelector('.tour-page-cards a[href*="/hotels/"]')
            ?.closest('.detail-section')
        once(hotels, (section) => {
            section.hidden = true
            use('/tours/' + id + '/hotel-options/?nearby_only=true&lang=' + lang, section, (data) =>
                nearby(main, data),
            )
        })
        once(main.querySelector('.booking-card:has(select)'), (card) => {
            use(details, card, (tour) => {
                if (tour?.id !== id) return
                groupTotal(card, tour, lang, labels, signal)
                use('/tours/' + id + '/quote/', card, (quote) => {
                    const verified =
                        quote?.currency === 'USD' && Number(quote.price) === Number(tour.price)
                    rates(card, verified ? quote : null, lang, labels)
                })
            })
        })
    }
    function cars() {
        for (const link of main.querySelectorAll('a.listing-card-link[href*="/transport/"]')) {
            const id = link.pathname.match(/\/transport\/(\d+)\/?$/)?.[1]
            const tag = link.closest('article')?.querySelector('.listing-card-tag')
            if (!id || !tag) continue
            once(
                tag,
                (badge) => {
                    badge.hidden = true
                    function show(car) {
                        if (String(car?.id) !== id || typeof car.has_driver !== 'boolean') return
                        setText(badge, labels.driver[Number(car.has_driver)])
                        badge.hidden = false
                    }
                    use('/transports/?limit=100&lang=' + lang, badge, (list) => {
                        const item = Array.isArray(list) && list.find((x) => String(x.id) === id)
                        if (typeof item?.has_driver === 'boolean') show(item)
                        else use('/transports/' + id + '/?lang=' + lang, badge, show)
                    })
                },
                id,
            )
        }
    }
    function refresh() {
        for (const button of main.querySelectorAll('.catalog-card-button')) {
            if (button.closest('article')?.querySelector('a[href*="/tours/"]'))
                setText(button, labels.details)
        }
        if (path === 'tours')
            once(main.querySelector('.tours-catalog-search-input'), (input) =>
                search(input, signal),
            )
        const [kind, id] = path.split('/')
        if (kind === 'tours' && /^\d+$/.test(id)) tourPage(Number(id))
        if ((kind === 'hotels' || kind === 'transport') && id) {
            once(main.querySelector('.booking-card:has(input[type="date"])'), (card) =>
                dates(card, kind === 'hotels', labels, signal),
            )
        }
        if (kind === 'transport' || main.querySelector('.listing-card-link[href*="/transport/"]'))
            cars()
        if (path === 'trekking' || path === 'experiences/winter' || !path) {
            for (const link of document.querySelectorAll(
                'a[href$="/trekking"],a[href$="/experiences/winter"]',
            )) {
                once(link, (anchor) => {
                    const winter = anchor.pathname.endsWith('/winter')
                    use(
                        winter ? '/tours/?tour_type=winter&limit=1' : '/trekkings/?limit=1',
                        anchor,
                        (rows) => {
                            if (
                                Array.isArray(rows) &&
                                rows.length === 0 &&
                                !anchor.querySelector('[data-kerben]')
                            ) {
                                const note = element('small', ' · ' + labels.request)
                                note.dataset.kerben = 'status'
                                const title =
                                    anchor.querySelector('h2,h3,.experience-grid-title') || anchor
                                title.append(note)
                            }
                        },
                    )
                })
            }
        }
        if (path === 'transport') {
            setText(main.querySelector('.page-hero-text'), labels.offers)
            document.title = labels.transport + ' — Kerben Travel'
            const meta = document.querySelector('meta[name="description"]')
            if (meta) meta.content = labels.offers
        }
        if (kind === 'transport' && /^\d+$/.test(id)) {
            once(
                main.querySelector('.transport-page-text') ||
                    main.querySelector('.detail-about-facts'),
                (node) => {
                    use('/transports/' + id + '/?lang=' + lang, node, (car) => {
                        if (String(car?.id) === id) vehicle(main, car, labels)
                    })
                },
            )
        }
        const empty = main.querySelector('.empty-offers, .experience-page-empty')
        if (path === 'trekking' && empty) {
            setText(empty.querySelector('.empty-offers-title'), labels.request)
            setText(empty.querySelector('.empty-offers-text'), labels.empty)
        }
        if (path === 'experiences/winter' && empty) {
            setText(main.querySelector('.experience-page-title'), labels.request)
            const message = empty.querySelector('p')
            if (message && !message.childElementCount) setText(message, labels.empty)
        }
    }
    refresh()
    return refresh
}

export function startCatalogue() {
    let page, current, scope, refresh
    function check() {
        const main = document.querySelector('main')
        const [, lang, ...parts] = location.pathname.split('/')
        const path = parts.join('/').replace(/\/$/, '')
        if (!main || !copy[lang]) {
            scope?.abort()
            page = null
            return
        }
        if (main !== page || current !== location.pathname) {
            scope?.abort()
            scope = new AbortController()
            page = main
            current = location.pathname
            refresh = mountPage(main, lang, path, scope.signal)
        } else refresh()
    }
    // The Next.js router replaces sections without reloading the document.
    const observer = new MutationObserver(check)
    observer.observe(document.body, { childList: true, subtree: true })
    check()
    return () => {
        observer.disconnect()
        scope?.abort()
    }
}

// Next.js: load this file once via next/script (type="module", strategy="afterInteractive").
if (typeof document !== 'undefined' && document.body) startCatalogue()
