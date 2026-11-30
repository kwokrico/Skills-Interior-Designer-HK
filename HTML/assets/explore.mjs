export function selectView(views, viewId, selectionId) {
  const view = views.find(item => item.id === viewId) ?? views[0]
  if (!view) return { view: null, selection: null }
  const selection = view.selections.find(item => item.id === selectionId) ?? view.selections[0] ?? null
  return { view, selection }
}

function setCurrent(element, active, current = 'true') {
  if (active) element.setAttribute('aria-current', current)
  else element.removeAttribute('aria-current')
}

function setupExplore(atlas) {
  const boards = [...atlas.querySelectorAll('[data-board]')]
  const views = boards.map(board => ({
    id: board.dataset.board,
    board,
    selections: [...board.querySelectorAll('[data-panel]')].map(panel => ({ id: panel.dataset.panel, panel })),
  }))
  const navigation = [...atlas.querySelectorAll('[data-view-link]')]

  function render() {
    const url = new URL(location.href)
    const roomAnchor = url.hash.startsWith('#room-') ? url.hash.slice(6) : ''
    const { view, selection } = selectView(views, url.searchParams.get('view') || url.hash.slice(1), url.searchParams.get('selection') || roomAnchor)
    if (!view || !selection) return
    const notes = [...selection.panel.querySelectorAll('[data-hotspot-note]')]
    const hotspot = notes.find(note => note.dataset.hotspotNote === url.searchParams.get('hotspot'))
    if (url.searchParams.has('view')) url.searchParams.set('view', view.id)
    if (url.searchParams.has('selection')) url.searchParams.set('selection', selection.id)
    if (!hotspot) url.searchParams.delete('hotspot')
    if (url.href !== location.href) history.replaceState(history.state, '', url)

    for (const link of navigation) setCurrent(link, link.dataset.viewLink === view.id, 'page')
    for (const item of views) item.board.hidden = item !== view
    for (const item of view.selections) item.panel.hidden = item !== selection
    for (const link of view.board.querySelectorAll('[data-select]')) {
      const key = link.dataset.hotspot
      setCurrent(link, link.dataset.select === selection.id && (!key || key === hotspot?.dataset.hotspotNote))
    }
    for (const note of notes) note.classList.toggle('selected-note', note === hotspot)
    dispatchEvent(new Event('atlas:location-change'))
    return { view, selection, hotspot }
  }

  atlas.addEventListener('click', event => {
    if (!(event.target instanceof Element) || event.defaultPrevented || event.button !== 0 ||
        event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    const link = event.target.closest('[data-view-link], [data-select], [data-open-view]')
    if (!link) return
    event.preventDefault()
    if (link.href !== location.href) history.pushState(null, '', link.href)
    const state = render()
    if (!state) return
    if (link.dataset.hotspot && state?.hotspot) {
      state.hotspot.querySelector('h4').focus()
    } else if (link.hasAttribute('data-select')) {
      state.selection.panel.querySelector('h3').focus()
    } else {
      state.view.board.querySelector('h2').focus()
    }
  })
  addEventListener('popstate', render)
  addEventListener('hashchange', render)
  render()
}

function setupComparison(comparison) {
  const toggle = comparison.querySelector('[data-quote-toggle]')
  const control = toggle.querySelector('[data-differences]')
  const matches = comparison.querySelectorAll('[data-quote-line="shared"]')
  function update() {
    control.checked = new URLSearchParams(location.search).get('differences') === '1'
    for (const row of matches) row.hidden = control.checked
  }
  control.addEventListener('change', () => {
    const url = new URL(location.href)
    if (control.checked) url.searchParams.set('differences', '1')
    else url.searchParams.delete('differences')
    history.replaceState(history.state, '', url)
    update()
    dispatchEvent(new Event('atlas:location-change'))
  })
  toggle.hidden = false
  addEventListener('popstate', update)
  addEventListener('pageshow', update)
  update()
}

function setupChecklist(form) {
  const checks = [...form.querySelectorAll('input[type="checkbox"]')]
  const output = form.querySelector('[data-check-count]')
  function update() {
    const checked = checks.filter(item => item.checked).length
    output.textContent = form.dataset.progress.replace('{checked}', checked).replace('{total}', checks.length)
  }
  function beginVisit() {
    form.reset()
    update()
  }
  form.addEventListener('change', update)
  addEventListener('pageshow', beginVisit)
  beginVisit()
}

function setupSafetyCase(caseSection) {
  const form = caseSection.querySelector('[data-safety-form]')
  const panels = [...caseSection.querySelectorAll('[data-case-result]')]
  form.hidden = false
  form.addEventListener('submit', event => {
    event.preventDefault()
    const choice = new FormData(form).get('case-choice')
    const result = panels.find(panel => panel.dataset.caseResult === choice)
    if (!result) return
    for (const panel of panels) panel.hidden = panel !== result
    form.hidden = true
    result.querySelector('h3').focus()
  })
  for (const panel of panels) {
    panel.querySelector('[data-case-reset]').addEventListener('click', () => {
      panel.hidden = true
      form.reset()
      form.hidden = false
      form.querySelector('input').focus()
    })
  }
}

if (typeof document !== 'undefined') {
  const atlas = document.querySelector('[data-atlas-explore]')
  const comparison = document.querySelector('[data-quote-comparison]')
  const checklist = document.querySelector('[data-handover-checklist]')
  if (atlas) setupExplore(atlas)
  if (comparison) setupComparison(comparison)
  if (checklist) setupChecklist(checklist)
  for (const caseSection of document.querySelectorAll('[data-safety-case]')) setupSafetyCase(caseSection)
}
