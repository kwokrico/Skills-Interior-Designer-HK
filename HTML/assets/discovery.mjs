function normalize(text) {
  return text.normalize('NFKC').toLowerCase().trim()
}

function matchesFacets(contexts, filters) {
  const selected = Object.entries(filters).filter(([, value]) => value)
  return selected.length === 0 || contexts.some(context =>
    selected.every(([key, value]) => context[key]?.includes(value)),
  )
}

export function matchIndex(entries, query, filters = {}) {
  const words = normalize(query).split(/\s+/u).filter(Boolean)
  return entries.filter(entry => {
    if (!matchesFacets(entry.facets, filters)) return false
    const searchable = normalize([entry.label, entry.summary, ...entry.aliases].join(' '))
    return words.every(word => searchable.includes(word))
  })
}

function updateLanguageLink() {
  const switcher = document.querySelector('[data-language-switch]')
  if (!switcher || switcher.hasAttribute('data-study-language')) return
  const target = new URL(switcher.href)
  target.search = location.search
  target.hash = location.hash
  switcher.href = target.href
}

function syncForm(form, render) {
  const query = form.elements.namedItem('q')
  const selectors = [...form.querySelectorAll('select')]
  let lastState

  function restore() {
    const params = new URLSearchParams(location.search)
    if (query) query.value = params.get('q') ?? ''
    for (const select of selectors) select.value = params.get(select.name) ?? ''
    const text = query?.value ?? ''
    const filters = Object.fromEntries(selectors.map(select => [select.name, select.value]))
    const state = JSON.stringify([text, filters])
    if (state !== lastState) {
      render(text, filters)
      lastState = state
    }
    updateLanguageLink()
  }

  function apply() {
    const url = new URL(location.href)
    if (query) {
      const text = query.value.trim()
      if (text) url.searchParams.set('q', text)
      else url.searchParams.delete('q')
    }
    for (const select of selectors) {
      if (select.value) url.searchParams.set(select.name, select.value)
      else url.searchParams.delete(select.name)
    }
    if (url.href !== location.href) history.pushState(null, '', url)
    restore()
  }

  form.addEventListener('submit', event => {
    event.preventDefault()
    apply()
  })
  for (const select of selectors) select.addEventListener('change', apply)
  form.querySelector('[data-clear-filters]').addEventListener('click', () => {
    for (const select of selectors) select.value = ''
    apply()
  })
  addEventListener('popstate', restore)
  addEventListener('pageshow', restore)
  restore()
}

function resultItem(entry) {
  const row = document.createElement('li')
  const link = document.createElement('a')
  const summary = document.createElement('p')
  link.href = entry.href
  link.dataset.resultKey = `${entry.kind}:${entry.id}`
  link.textContent = entry.label
  summary.textContent = entry.summary
  row.append(link, summary)
  return row
}

function setupSearch(form) {
  const entries = JSON.parse(document.getElementById('search-index').textContent)
  const resultsRegion = document.getElementById('search-results')
  const groups = [...resultsRegion.querySelectorAll('[data-result-group]')]
  const status = document.querySelector('[data-search-status]')
  const chinese = document.documentElement.lang === 'zh-Hant-HK'
  syncForm(form, (query, filters) => {
    const results = matchIndex(entries, query, filters)
    for (const group of groups) {
      const matches = results.filter(item => item.kind === group.dataset.resultGroup)
      group.hidden = matches.length === 0
      group.querySelector('ul').replaceChildren(...matches.map(resultItem))
    }
    if (results.length === 0) status.textContent = status.dataset.emptyMessage
    else if (chinese) status.textContent = `${results.length} 個結果`
    else status.textContent = `${results.length} ${results.length === 1 ? 'result' : 'results'}`
  })
  resultsRegion.addEventListener('click', event => {
    if (!isPlainClick(event)) return
    const link = event.target.closest('[data-result-key]')
    if (link) history.replaceState({ ...history.state, atlasResult: link.dataset.resultKey }, '')
  })
  addEventListener('pageshow', event => {
    const navigation = performance.getEntriesByType('navigation')[0]
    const resultKey = history.state?.atlasResult
    if (resultKey && (event.persisted || navigation?.type === 'back_forward')) {
      const link = [...resultsRegion.querySelectorAll('[data-result-key]')].find(row => row.dataset.resultKey === resultKey)
      link?.focus({ preventScroll: true })
    }
  })
}

function setupTopicFilters(form) {
  const groups = [...document.querySelectorAll('[data-topic-group]')].map(group => ({
    group,
    rows: [...group.querySelectorAll('[data-topic-facets]')].map(row => ({
      row,
      facets: JSON.parse(row.dataset.topicFacets),
      lessons: [...row.querySelectorAll('[data-topic-lesson]')].map(link => ({ item: link.closest('li'), facets: JSON.parse(link.dataset.topicLesson) })),
    })),
  }))
  const status = document.querySelector('[data-topic-status]')
  const toggle = form.querySelector('.topic-filter-toggle')
  const count = toggle.querySelector('[data-filter-count]')
  const clear = form.querySelector('[data-clear-filters]')
  toggle.addEventListener('click', () => {
    toggle.setAttribute('aria-expanded', String(toggle.getAttribute('aria-expanded') !== 'true'))
  })
  form.hidden = false
  syncForm(form, (_, filters) => {
    const active = Object.values(filters).filter(Boolean).length
    if (!active && document.activeElement === clear) {
      const nextControl = toggle.offsetWidth ? toggle : form.querySelector('select')
      nextControl.focus()
    }
    clear.hidden = !active
    count.textContent = active ? ` (${active})` : ''
    let matches = false
    for (const { group, rows } of groups) {
      for (const { row, facets, lessons } of rows) {
        row.hidden = !matchesFacets(facets, filters)
        for (const lesson of lessons) lesson.item.hidden = !matchesFacets([lesson.facets], filters)
      }
      group.hidden = rows.every(({ row }) => row.hidden)
      matches ||= !group.hidden
    }
    status.textContent = matches ? '' : status.dataset.emptyMessage
  })
}

function isPlainClick(event) {
  return event.target instanceof Element && !event.defaultPrevented && event.button === 0 &&
    !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey
}

function setupSources(dialog) {
  const title = dialog.querySelector('h2')
  const body = dialog.querySelector('[data-source-body]')
  let opener
  document.addEventListener('click', event => {
    if (!isPlainClick(event)) return
    const trigger = event.target.closest('[data-source-id]')
    if (!trigger) return
    const templateId = `disclosure-${trigger.dataset.sourceId}`
    const source = document.getElementById(`${templateId}-${trigger.dataset.sourceLocale}`) ?? document.getElementById(templateId)
    if (!source) return
    event.preventDefault()
    opener = trigger
    dialog.lang = source.dataset.locale
    dialog.querySelector('form button').textContent = source.dataset.close
    title.textContent = source.dataset.title
    body.replaceChildren(source.content.cloneNode(true))
    dialog.showModal()
    title.focus()
  })
  dialog.addEventListener('close', () => opener?.focus())
}

if (typeof document !== 'undefined') {
  const searchForm = document.querySelector('[data-atlas-search]')
  const topicForm = document.querySelector('[data-topic-filters]')
  const dialog = document.getElementById('source-dialog')
  if (searchForm) setupSearch(searchForm)
  if (topicForm) setupTopicFilters(topicForm)
  if (typeof dialog?.showModal === 'function') setupSources(dialog)
  updateLanguageLink()
  addEventListener('hashchange', updateLanguageLink)
  addEventListener('atlas:location-change', updateLanguageLink)
}
