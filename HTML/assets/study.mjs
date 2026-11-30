import { PROGRESS_KEY, openProgress, withProgressLock, createSession, recordResult, nextPendingQuestion, sessionSummary, visitLesson, toggleLessonMark } from './progress.mjs'

const ZH = 'zh-Hant-HK'
const labels = {
  practice: ['Practise', '練習'], menu: ['Menu', '選單'], flat: ['The compact flat', '小單位案例'], startFlat: ['Start flat case', '開始案例練習'],
  topic: ['Topic', '主題'], stage: ['Renovation stage', '裝修階段'], topicStart: ['Practise topic', '練習主題'], stageStart: ['Practise stage', '練習呢個階段'],
  chooseTopic: ['Choose a topic', '揀一個主題'], chooseStage: ['Choose a stage', '揀一個階段'],
  chooseSet: ['Choose a practice set', '揀一組練習'], noSet: ['There are no questions in this set.', '呢組暫時冇題目。'],
  unavailableSet: ['This saved set is unavailable on this page.', '本頁搵唔到呢組已儲存嘅練習。'],
  active: ['Active sets', '未完成練習'], completed: ['Completed sets', '已完成練習'],
  bookmarks: ['Bookmarked lessons', '已收藏課題'], studied: ['Studied lessons', '已讀課題'], missed: ['Questions to retry', '重試錯題'],
  resumeReading: ['Resume reading', '繼續閱讀'], resumePractice: ['Resume practice', '繼續練習'],
  startAgain: ['Start again', '重新開始'],
  lastLesson: ['Last lesson', '上次閱讀嘅課題'],
  openSummary: ['View results', '睇結果'], emptyHistory: ['No saved revision yet.', '暫時未有溫習記錄。'],
  noActive: ['No active sets.', '暫時冇未完成練習。'], noCompleted: ['No completed sets.', '暫時冇已完成練習。'],
  noBookmarks: ['No bookmarked lessons.', '暫時未有收藏課題。'], noStudied: ['No lessons marked as studied.', '暫時未有標記為已讀嘅課題。'],
  noMisses: ['No missed questions to retry.', '暫時冇錯題要重試。'], retry: ['Retry missed questions', '重試錯題'],
  addBookmark: ['Bookmark lesson', '收藏課題'], removeBookmark: ['Remove bookmark', '取消收藏'],
  addStudied: ['Mark as studied', '標記為已讀'], removeStudied: ['Remove study mark', '取消已讀標記'],
  byTopic: ['Browse by topic', '按主題瀏覽'], byStage: ['Browse by renovation stage', '按裝修階段瀏覽'],
  myRevision: ['My revision', '我的溫習'], browseSets: ['Choose another set', '揀另一組練習'],
  blocked: ['Browser storage is unavailable. Progress is available on this page for this visit.', '瀏覽器儲存功能未能使用。本頁進度只喺今次瀏覽有效。'],
  savedHere: ['Revision is saved in this browser.', '溫習記錄儲存喺呢個瀏覽器。'],
  reset: ['Reset revision history', '重設溫習記錄'], clear: ['Clear revision history', '清除溫習記錄'],
  resetConfirm: ['Clear bookmarks, study marks and practice results saved in this browser?', '清除呢個瀏覽器嘅收藏、已讀標記同練習結果？'],
  resetFailed: ['Saved revision could not be cleared.', '未能清除已儲存嘅溫習記錄。'],
  scenario: ['Scenario', '情境題'], recall: ['Recall card', '回想卡'], reveal: ['Reveal answer', '顯示答案'], answer: ['Answer', '答案'],
  recalled: ['Recalled', '記得'], reviewAgain: ['Review again', '再溫一次'], recallSaved: ['Self-rating recorded', '已記錄自評'],
  chooseAnswer: ['Choose an answer', '揀一個答案'], checkAnswer: ['Check answer', '核對答案'], skip: ['Skip question', '跳過問題'],
  next: ['Next question', '下一題'], correct: ['Correct', '答啱'], wrong: ['Incorrect', '答錯'],
  whyCorrect: ['Why this answer fits', '點解呢個答案合適'], whyOther: ['Why the other choice falls short', '點解另一選項唔合適'],
  yourAnswer: ['Your answer', '你揀嘅答案'], betterAnswer: ['Better answer', '較合適嘅答案'],
  sources: ['Sources', '來源'], halt: ['Stop and refer', '暫停及轉介'], evidence: ['Ask for the missing evidence', '先補查驗證明'],
  openPlan: ['Open teaching plan P1', '打開 P1 教學平面圖'], textDescription: ['Text description', '文字描述'],
  planCaption: ['Fictional proposed plan, Rev.01', '虛構設計平面圖 Rev.01'],
  unavailable: ['Question unavailable in this edition', '呢個版本未有呢一題'], skipUnavailable: ['Skip unavailable question', '跳過未提供題目'],
  complete: ['Practice set complete', '完成呢組練習'], originalResults: ['Results by question', '逐題結果'],
  skipped: ['Skipped', '已跳過'], pending: ['Pending', '未作答'], unavailableName: ['Unavailable question', '未提供題目'],
}

export function getSet(questionBank, scope, progress) {
  const questions = questionBank.map(question => question.id)
  if (scope?.kind === 'flat') return questions
  if (scope?.kind === 'missed') return (progress.missed ?? []).filter(id => questions.includes(id))
  if (scope?.kind === 'topic') return questionBank.filter(question => question.topics.includes(scope.id)).map(question => question.id)
  if (scope?.kind === 'stage') return questionBank.filter(question => question.stages.includes(scope.id)).map(question => question.id)
  if (scope?.kind === 'lesson') return questionBank.filter(question => question.lesson_id === scope.id).map(question => question.id)
  return []
}

function element(tag, text = '', classes = '') {
  const node = document.createElement(tag)
  node.textContent = text
  if (classes) node.className = classes
  return node
}

function link(label, href, classes = '') {
  const node = element('a', label, classes)
  node.href = href
  return node
}

function button(label, action, classes = 'study-button') {
  const node = element('button', label, classes)
  node.type = 'button'
  if (action) node.addEventListener('click', action)
  return node
}

function linkList(links) {
  const list = element('ul', '', 'lesson-links')
  for (const entry of links) {
    const item = element('li')
    item.append(entry)
    list.append(item)
  }
  return list
}

function storage() {
  try { return window.localStorage } catch { return null }
}

function createApp(root, data) {
  const app = {
    root, data, locale: data.locale, progress: openProgress(storage()),
    lessons: new Map(data.lessons.map(lesson => [lesson.id, lesson])),
    bank: new Map((data.questions ?? []).map(question => [question.id, question])),
    sources: new Map((data.sources ?? []).map(source => [source.id, source])),
    t(key) { return labels[key][this.locale === ZH ? 1 : 0] },
    url(route) { return this.data.links[route][this.locale] },
    write(change) { return withProgressLock(() => this.progress.update(change)) },
    reset() { return withProgressLock(this.progress.reset) },
  }
  return app
}

function status(app, persistentText = false) {
  const message = app.progress.persistent ? (persistentText ? app.t('savedHere') : '') : app.t('blocked')
  return element('p', message, `study-storage${app.progress.persistent ? '' : ' study-storage-blocked'}`)
}

function practiceUrl(app, { scope, sessionId } = {}) {
  const url = new URL(app.url('practise'), location.href)
  if (sessionId) url.searchParams.set('session', sessionId)
  if (scope) {
    url.searchParams.set('scope', scope.kind)
    if (scope.id) url.searchParams.set('key', scope.id)
  }
  return url
}

function sessionOrder(state) {
  const sessions = Object.values(state.sessions).reverse()
  const last = state.sessions[state.activeSession]
  return last ? [last, ...sessions.filter(session => session.id !== last.id)] : sessions
}

function scopeName(app, scope) {
  if (scope.kind === 'flat') return app.t('flat')
  if (scope.kind === 'missed') return app.t('retry')
  if (scope.kind === 'lesson') return app.lessons.get(scope.id)?.title[app.locale] ?? app.t('practice')
  const group = scope.kind === 'topic' ? app.data.topics : app.data.stages
  return group?.find(item => item.id === scope.id)?.label[app.locale] ?? app.t('practice')
}

function refreshOnReturn(render) {
  addEventListener('pageshow', render)
  addEventListener('storage', event => {
    if (event.key === PROGRESS_KEY || event.key === null) render()
  })
}

function setupHome(app) {
  function render() {
    const state = app.progress.read()
    const lesson = app.lessons.get(state.lastLesson)
    const active = sessionOrder(state).find(nextPendingQuestion)
    const strip = element('section', '', 'resume-strip')
    if (active) strip.append(link(app.t('resumePractice'), practiceUrl(app, { sessionId: active.id }), 'button'))
    if (lesson) strip.append(link(`${app.t('resumeReading')} · ${lesson.title[app.locale]}`, lesson.href[app.locale], 'study-button'))
    app.root.replaceChildren(...(strip.childElementCount ? [strip] : []))
  }
  refreshOnReturn(render)
  render()
}

function setupLesson(app) {
  const lessonId = app.data.lessonId
  const start = document.querySelector('[data-lesson-practice]')
  const startLabel = start.textContent
  const resume = element('a', '', 'button')
  resume.hidden = true
  start.before(resume)
  const bar = element('div', '', 'lesson-marks')
  const bookmark = button(app.t('addBookmark'), () => change('bookmarks'))
  const studied = button(app.t('addStudied'), () => change('studied'))
  const storageNote = status(app)
  bar.append(bookmark, studied, storageNote)
  app.root.append(bar)

  function render(state = app.progress.read()) {
    const unfinished = sessionOrder(state).find(session =>
      session.scope.kind === 'lesson' && session.scope.id === lessonId && nextPendingQuestion(session))
    resume.hidden = !unfinished
    start.textContent = unfinished ? app.t('startAgain') : startLabel
    if (unfinished) {
      resume.href = practiceUrl(app, { sessionId: unfinished.id })
      resume.textContent = `${app.t('resumePractice')} · ${questionPosition(app, unfinished, nextPendingQuestion(unfinished))}`
    }
    for (const [node, list, add, remove] of [[bookmark, state.bookmarks, 'addBookmark', 'removeBookmark'], [studied, state.studied, 'addStudied', 'removeStudied']]) {
      const marked = list.includes(lessonId)
      node.setAttribute('aria-pressed', marked)
      node.textContent = app.t(marked ? remove : add)
    }
    const update = status(app)
    storageNote.textContent = update.textContent
    storageNote.className = update.className
  }

  async function change(kind) {
    render(await app.write(state => toggleLessonMark(state, kind, lessonId)))
  }

  async function visit() {
    const state = app.progress.read()
    render(state.lastLesson === lessonId ? state : await app.write(current => visitLesson(current, lessonId)))
  }

  addEventListener('pageshow', visit)
  addEventListener('storage', event => { if (event.key === PROGRESS_KEY || event.key === null) render() })
  visit()
}

function sourceList(app, ids) {
  const section = element('section', '', 'study-sources')
  const links = []
  for (const id of new Set(ids)) {
    const source = app.sources.get(id)
    if (!source) continue
    const entry = link(source.title[app.locale], source.href[app.locale])
    entry.dataset.sourceId = id
    entry.dataset.sourceLocale = app.locale
    links.push(entry)
  }
  if (links.length) section.append(element('h4', app.t('sources')), linkList(links))
  return section
}

function setPicker(app, state, start, message) {
  const panel = element('section', '', 'study-picker')
  panel.append(element('h2', app.t('chooseSet')))
  if (message) {
    const notice = element('p', message, 'study-notice')
    notice.setAttribute('role', 'status')
    panel.append(notice)
  }
  const actions = element('div', '', 'study-actions')
  actions.append(button(app.t('startFlat'), () => start({ kind: 'flat' }), 'button'))
  if (getSet(app.data.questions, { kind: 'missed' }, state).length) {
    actions.append(button(app.t('retry'), () => start({ kind: 'missed' })))
  }
  panel.append(actions)
  const lists = element('div', '', 'study-set-grid')
  for (const [kind, entries, placeholder, action] of [
    ['topic', app.data.topics, 'chooseTopic', 'topicStart'], ['stage', app.data.stages, 'chooseStage', 'stageStart'],
  ]) {
    const form = element('form', '', 'study-set-form')
    const field = element('div')
    const select = element('select')
    select.id = `practice-set-${kind}`
    select.dataset.setSelect = kind
    select.required = true
    const title = element('label', app.t(kind))
    title.htmlFor = select.id
    const empty = element('option', app.t(placeholder))
    empty.value = ''
    select.append(empty)
    for (const entry of entries) {
      if (!getSet(app.data.questions, { kind, id: entry.id }, state).length) continue
      const option = element('option', entry.label[app.locale])
      option.value = entry.id
      select.append(option)
    }
    field.append(title, select)
    const submit = button(app.t(action))
    submit.type = 'submit'
    form.append(field, submit)
    form.addEventListener('submit', event => { event.preventDefault(); start({ kind, id: select.value }) })
    lists.append(form)
  }
  const active = sessionOrder(state).filter(nextPendingQuestion)
  if (active.length) {
    const resume = element('section', '', 'study-picker-resume')
    resume.append(element('h3', app.t('active')), linkList(active.map(session =>
      link(`${app.t('resumePractice')} · ${scopeName(app, session.scope)}`, practiceUrl(app, { sessionId: session.id })))))
    panel.append(resume)
  }
  panel.append(lists)
  return panel
}

function drawingContext(app, question) {
  const wrapper = element('div', '', 'study-drawing-context')
  const plan = document.getElementById(`practice-plan-${app.locale}`)
  if (plan) {
    const drawing = element('details', '', 'lesson-detail')
    const figure = element('figure', '', 'study-drawing')
    const board = element('div', '', 'technical-board drawing-board')
    board.append(plan.content.cloneNode(true))
    figure.append(board, element('figcaption', app.t('planCaption')))
    drawing.append(element('summary', app.t('openPlan')), figure)
    wrapper.append(drawing)
  }
  const description = element('details', '', 'lesson-detail')
  description.append(element('summary', app.t('textDescription')), element('p', question.content[app.locale].text_alternative))
  wrapper.append(description)
  return wrapper
}

function questionPosition(app, session, questionId) {
  const number = session.questionIds.indexOf(questionId) + 1
  return app.locale === ZH ? `第 ${number} ／ ${session.questionIds.length} 題` : `Question ${number} of ${session.questionIds.length}`
}

function questionCard(app, session, question) {
  const content = question.content[app.locale]
  const card = element('article', '', 'practice-card')
  card.dataset.questionId = question.id
  const meta = element('div', '', 'study-card-meta')
  meta.append(element('span', app.t(question.kind)), element('span', questionPosition(app, session, question.id)))
  card.append(meta, element('h2', content.prompt))
  if (content.text_alternative) card.append(drawingContext(app, question))
  return card
}

function scenarioControls(app, question, draft, setDraft, submit, skip) {
  const form = element('form', '', 'study-choices')
  const field = element('fieldset')
  field.append(element('legend', app.t('chooseAnswer')))
  for (const choice of question.choices) {
    const label = element('label', '', 'checklist-item')
    const control = element('input')
    control.type = 'radio'
    control.name = 'choice'
    control.value = choice.id
    control.required = true
    control.checked = draft === choice.id
    control.addEventListener('change', () => setDraft(choice.id))
    label.append(control, element('span', question.content[app.locale].choices[choice.id].label))
    field.append(label)
  }
  const check = button(app.t('checkAnswer'), null, 'button')
  check.type = 'submit'
  const actions = element('div', '', 'study-actions')
  actions.append(check, button(app.t('skip'), skip))
  form.append(field, actions)
  form.addEventListener('submit', event => {
    event.preventDefault()
    const choice = new FormData(form).get('choice')
    if (question.choices.some(item => item.id === choice)) submit(choice)
  })
  return form
}

function recallAnswer(app, question) {
  const answer = element('section', '', 'recall-answer')
  answer.append(element('h3', app.t('answer')), element('p', question.content[app.locale].reveal), sourceList(app, question.source_ids))
  return answer
}

function feedbackPanel(app, question, feedback, next, pending) {
  const section = element('section', '', 'study-feedback')
  section.dataset.studyFeedback = feedback.outcome
  const sourceIds = [...question.source_ids]
  if (question.kind === 'recall') {
    section.append(element('h3', app.t('recallSaved')), recallAnswer(app, question))
  } else {
    const { choices } = question.content[app.locale]
    const chosen = question.choices.find(choice => choice.id === feedback.choice)
    const correct = question.correct_choice_id
    function explain(label, id) {
      section.append(element('h4', app.t(label)), element('p', choices[id].label), element('p', choices[id].feedback))
    }
    if (feedback.outcome === 'correct') {
      section.append(element('h3', app.t('correct')))
      explain('whyCorrect', correct)
      explain('whyOther', question.choices.find(item => item.id !== correct).id)
    } else {
      section.append(element('h3', app.t('wrong')))
      if (chosen && chosen.id !== correct) explain('yourAnswer', chosen.id)
      explain('betterAnswer', correct)
    }
    if (chosen?.outcome) {
      const note = element('div', '', `case-result outcome-${chosen.outcome}`)
      note.append(element('h4', app.t(chosen.outcome === 'halt' ? 'halt' : 'evidence')), element('p', choices[chosen.id].next_step))
      sourceIds.unshift(chosen.source_id)
      note.append(link(app.locale === ZH ? '返回課題' : 'Return to lesson', app.lessons.get(question.lesson_id).href[app.locale]))
      section.append(note)
    }
    section.append(sourceList(app, sourceIds))
  }
  const actions = element('div', '', 'study-actions')
  actions.append(button(app.t(pending ? 'next' : 'openSummary'), next, 'button'))
  section.append(actions)
  return section
}

function summaryStats(app, session, { compact = false } = {}) {
  const counts = sessionSummary(session)
  const zh = app.locale === ZH
  const rows = [
    [counts.attempted, zh ? `答啱 ${counts.correct} ／ 已作答 ${counts.attempted} 題情境題` :
      `${counts.correct} correct out of ${counts.attempted} scored ${counts.attempted === 1 ? 'attempt' : 'attempts'}`],
    [counts.missed, zh ? `答錯 ${counts.missed} 題` : `${counts.missed} missed`],
    [counts.skipped, zh ? `跳過 ${counts.skipped} 題` : `${counts.skipped} skipped`],
    [counts.recalled, zh ? `記得 ${counts.recalled} 題` : `${counts.recalled} recalled`],
    [counts.reviewAgain, zh ? `要再溫 ${counts.reviewAgain} 題` : `${counts.reviewAgain} to review`],
    [counts.pending, zh ? `未作答 ${counts.pending} 題` : `${counts.pending} pending`],
  ]
  const list = element('ul', '', 'study-stats')
  for (const [count, label] of rows) {
    if (!compact || count > 0) list.append(element('li', label))
  }
  return list
}

function showSummary(app, session) {
  const panel = element('section', '', 'practice-card practice-summary')
  panel.dataset.sessionSummary = session.id
  panel.append(element('h2', app.t('complete')), element('p', scopeName(app, session.scope), 'study-scope'), summaryStats(app, session))
  const breakdown = element('details', '', 'lesson-detail')
  const outcomeLabels = { correct: 'correct', missed: 'wrong', skipped: 'skipped', recalled: 'recalled', 'review-again': 'reviewAgain' }
  const list = element('ul', '', 'study-breakdown')
  for (const id of session.questionIds) {
    const prompt = app.bank.get(id)?.content[app.locale].prompt ?? app.t('unavailableName')
    const result = outcomeLabels[session.results[id]] ?? 'pending'
    const item = element('li')
    item.append(element('span', prompt), element('strong', app.t(result)))
    list.append(item)
  }
  breakdown.append(element('summary', app.t('originalResults')), list)
  panel.append(breakdown)
  const actions = element('div', '', 'study-actions')
  actions.append(link(app.t('myRevision'), app.url('revision'), 'button'), link(app.t('browseSets'), app.url('practise'), 'study-button'))
  panel.append(actions)
  return panel
}

function newSessionId() {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`
}

function setupPractice(app) {
  let sessionId = null
  let feedback = null
  let revealed = false
  let draft = null
  let message = null
  let shownPending = null
  let changing = false
  const switcher = document.querySelector('[data-language-switch]')
  if (switcher) switcher.dataset.studyLanguage = ''
  const header = document.querySelector('.site-header')
  const nav = header.querySelector('.primary-nav')
  const search = header.querySelector('form')
  nav.id = 'practice-navigation'
  search.id = 'practice-site-search'
  const menu = button(app.t('menu'), () => setMenu(menu.getAttribute('aria-expanded') !== 'true'), 'study-button practice-menu')
  menu.setAttribute('aria-controls', `${nav.id} ${search.id}`)
  header.querySelector('.brand').after(menu)
  function setMenu(open) {
    menu.setAttribute('aria-expanded', String(open))
    header.classList.toggle('menu-open', open)
  }
  setMenu(false)
  header.addEventListener('keydown', event => {
    if (event.key === 'Escape' && menu.offsetWidth && header.classList.contains('menu-open')) {
      setMenu(false)
      menu.focus()
    }
  })

  function clearCard() {
    feedback = null
    revealed = false
    draft = null
  }

  async function start(scope, preferredQuestion = null, replace = false) {
    if (changing) return
    changing = true
    const id = newSessionId()
    const state = await app.write(current => {
      const available = getSet(app.data.questions, scope, current)
      const ordered = available.includes(preferredQuestion) ? [preferredQuestion, ...available.filter(item => item !== preferredQuestion)] : available
      return createSession(current, id, ordered, scope)
    })
    changing = false
    if (!state.sessions[id]) {
      message = 'noSet'
      render(true)
      return
    }
    sessionId = id
    const url = practiceUrl(app, { sessionId })
    if (replace) history.replaceState(null, '', url)
    else history.pushState(null, '', url)
    message = null
    clearCard()
    render(!replace)
  }

  async function answer(questionId, outcome, choice = null) {
    if (changing) return
    changing = true
    const id = sessionId
    let accepted = false
    const state = await app.write(current => {
      const updated = recordResult(current, id, questionId, outcome)
      accepted = updated !== current
      return updated
    })
    changing = false
    if (sessionId !== id) return
    clearCard()
    if (!state.sessions[id]) message = 'unavailableSet'
    if (accepted && outcome !== 'skipped') {
      feedback = { id: questionId, outcome, choice }
    }
    render(true)
  }

  function activeCard(session) {
    const pending = nextPendingQuestion(session)
    const question = app.bank.get(feedback?.id ?? pending)
    if (!question) {
      const unavailable = element('section', '', 'practice-card')
      unavailable.append(element('h2', app.t('unavailable')), button(app.t('skipUnavailable'), () => answer(pending, 'skipped'), 'button'))
      return unavailable
    }
    const card = questionCard(app, session, question)
    if (feedback) {
      card.append(feedbackPanel(app, question, feedback, () => { clearCard(); render(true) }, pending))
    } else if (question.kind === 'scenario') {
      card.append(scenarioControls(app, question, draft, value => {
        draft = value
        updateSwitcher()
      },
        choice => answer(question.id, choice === question.correct_choice_id ? 'correct' : 'missed', choice),
        () => answer(question.id, 'skipped')))
    } else {
      const actions = element('div', '', 'study-actions')
      if (revealed) {
        card.append(recallAnswer(app, question))
        actions.append(button(app.t('recalled'), () => answer(question.id, 'recalled'), 'button'),
          button(app.t('reviewAgain'), () => answer(question.id, 'review-again')))
      } else {
        actions.append(button(app.t('reveal'), () => { revealed = true; render(true) }, 'button'))
      }
      actions.append(button(app.t('skip'), () => answer(question.id, 'skipped')))
      card.append(actions)
    }
    return card
  }

  function render(moveFocus = false) {
    const state = app.progress.read()
    const session = state.sessions[sessionId]
    shownPending = nextPendingQuestion(session)
    const currentQuestion = feedback?.id ?? shownPending
    document.body.classList.toggle('practice-active', Boolean(currentQuestion))
    if (!currentQuestion) setMenu(false)
    menu.textContent = app.t('menu')
    menu.lang = app.locale
    app.root.lang = app.locale
    let section
    const nodes = [status(app)]
    if (!session) {
      section = setPicker(app, state, scope => start(scope), message ? app.t(message) : '')
    } else if (!feedback && !nextPendingQuestion(session)) {
      section = showSummary(app, session)
    } else {
      const toolbar = element('div', '', 'study-session-header')
      const name = scopeName(app, session.scope)
      const title = element('h1', name, 'practice-mobile-title')
      title.append(element('span', questionPosition(app, session, currentQuestion)))
      toolbar.append(title, element('span', name), link(app.t('browseSets'), app.url('practise')))
      nodes.push(toolbar)
      section = activeCard(session)
    }
    nodes.push(section)
    app.root.replaceChildren(...nodes)
    if (moveFocus) {
      const focus = section.querySelector('[data-study-feedback] h3, .recall-answer h3') ?? section.querySelector('h2')
      if (focus) { focus.tabIndex = -1; focus.focus() }
    }
    updateSwitcher()
  }

  function reconcile() {
    const state = app.progress.read()
    const active = state.sessions[sessionId]
    const pending = nextPendingQuestion(active)
    if (pending !== shownPending || (sessionId && !active)) {
      if (!active) message = 'unavailableSet'
      clearCard()
      render(app.root.contains(document.activeElement))
    } else if (!sessionId && !app.root.contains(document.activeElement)) {
      render()
    }
  }

  function restore() {
    const url = new URL(location.href)
    const params = url.searchParams
    const sessions = app.progress.read().sessions
    const requested = params.get('session')
    const stored = Object.hasOwn(sessions, requested) ? sessions[requested] : null
    sessionId = stored?.id ?? null
    message = params.has('session') && !stored ? 'unavailableSet' : null
    clearCard()
    const wanted = params.get('review')
    const previous = stored?.results[wanted]
    const choice = params.get('choice')
    if (previous && previous !== 'skipped' && app.bank.has(wanted)) {
      feedback = { id: wanted, outcome: previous, choice }
    } else if (params.has('draft') && params.get('draft') === nextPendingQuestion(stored)) {
      const question = app.bank.get(params.get('draft'))
      if (question?.kind === 'scenario' && question.choices.some(item => item.id === choice)) draft = choice
    }
    if (params.has('review') || params.has('draft') || params.has('choice')) {
      params.delete('review')
      params.delete('draft')
      params.delete('choice')
      history.replaceState(history.state, '', url)
    }
    if (!sessionId && !message && params.has('scope')) {
      start({ kind: params.get('scope'), id: params.get('key') }, params.get('start'), true)
    } else {
      render()
    }
  }

  function updateSwitcher() {
    if (!switcher) return
    const destination = app.locale === ZH ? 'en' : ZH
    const target = new URL(app.data.links.practise[destination], location.href)
    target.search = location.search
    target.hash = location.hash
    if (feedback && app.progress.persistent) {
      target.searchParams.set('review', feedback.id)
      if (feedback.choice) target.searchParams.set('choice', feedback.choice)
    } else if (draft && app.progress.persistent) {
      target.searchParams.set('draft', shownPending)
      target.searchParams.set('choice', draft)
    }
    switcher.href = target.href
    switcher.textContent = destination === ZH ? '繁體中文' : 'English'
    switcher.lang = destination
    switcher.hreflang = destination
  }

  switcher?.addEventListener('click', event => {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    if (!app.progress.persistent && sessionId) {
      event.preventDefault()
      app.locale = app.locale === ZH ? 'en' : ZH
      const heading = document.querySelector('main h1')
      heading.textContent = app.t('practice')
      heading.lang = app.locale
      render(true)
    }
  })
  addEventListener('popstate', restore)
  addEventListener('pageshow', event => { if (event.persisted) reconcile() })
  addEventListener('storage', event => { if (event.key === PROGRESS_KEY || event.key === null) reconcile() })
  restore()
}

function setupRevision(app) {
  function lessonList(ids) {
    return ids.map(id => app.lessons.get(id)).filter(Boolean).map(lesson => link(lesson.title[app.locale], lesson.href[app.locale]))
  }

  function section(key, empty, content) {
    const panel = element('section', '', 'revision-panel')
    panel.dataset.revisionSection = key
    panel.append(element('h2', app.t(key)), ...(content.length ? content : [element('p', app.t(empty))]))
    return panel
  }

  function sessionCards(sessions, unfinished) {
    return sessions.map((session, index) => {
      const card = element('article', '', 'revision-session')
      card.dataset.sessionSummary = session.id
      const action = link(app.t(unfinished ? 'resumePractice' : 'openSummary'), practiceUrl(app, { sessionId: session.id }))
      const stats = summaryStats(app, session, { compact: true })
      card.append(element('h3', scopeName(app, session.scope)))
      if (unfinished) {
        if (index === 0) action.className = 'button'
        card.append(action, stats)
      } else {
        card.append(stats, action)
      }
      return card
    })
  }

  function render(moveFocus = false) {
    const state = app.progress.read()
    const unfinished = []
    const finished = []
    for (const session of sessionOrder(state)) (nextPendingQuestion(session) ? unfinished : finished).push(session)
    const bookmarks = lessonList(state.bookmarks)
    const studied = lessonList(state.studied)
    const missed = getSet(app.data.questions, { kind: 'missed' }, state)
    const content = []
    if (unfinished.length) content.push(section('active', 'noActive', sessionCards(unfinished, true)))
    content.push(status(app, true))
    if (app.progress.resetFailed) {
      const warning = element('p', app.t('resetFailed'), 'study-notice')
      warning.setAttribute('role', 'alert')
      content.push(warning)
    }
    const lastLesson = app.lessons.get(state.lastLesson)
    if (lastLesson) {
      const resume = element('section', '', 'revision-panel revision-last-lesson')
      resume.append(element('h2', app.t('lastLesson')),
        link(`${app.t('resumeReading')} · ${lastLesson.title[app.locale]}`, lastLesson.href[app.locale], 'study-button'))
      content.push(resume)
    }
    if (bookmarks.length || studied.length || missed.length || unfinished.length || finished.length) {
      const missedItems = missed.map(id => element('li', app.bank.get(id).content[app.locale].prompt))
      const missList = element('ul', '', 'prompt-list')
      missList.append(...missedItems)
      const retry = link(app.t('retry'), practiceUrl(app, { scope: { kind: 'missed' } }), 'button')
      retry.dataset.reviewRetry = ''
      const panels = element('div', '', 'revision-grid')
      if (!unfinished.length) panels.append(section('active', 'noActive', []))
      panels.append(section('missed', 'noMisses', missed.length ? [missList, retry] : []),
        section('bookmarks', 'noBookmarks', bookmarks.length ? [linkList(bookmarks)] : []), section('studied', 'noStudied', studied.length ? [linkList(studied)] : []),
        section('completed', 'noCompleted', sessionCards(finished, false)))
      content.push(panels)
    } else if (!lastLesson && !app.progress.resetFailed) {
      const empty = element('section', '', 'revision-panel')
      empty.append(element('h2', app.t('emptyHistory')), linkList([
        link(app.t('byTopic'), app.url('topics')), link(app.t('byStage'), app.url('stages')), link(app.t('practice'), app.url('practise')),
      ]))
      content.push(empty)
    }
    if (state.lastLesson || bookmarks.length || studied.length || state.missed.length || Object.keys(state.sessions).length || app.progress.resetFailed) {
      const reset = element('details', '', 'lesson-detail revision-reset')
      reset.append(element('summary', app.t('reset')), element('p', app.t('resetConfirm')),
        button(app.t('clear'), async () => { await app.reset(); render(true) }))
      content.push(reset)
    }
    app.root.replaceChildren(...content)
    if (moveFocus) {
      const heading = app.root.querySelector('h2')
      if (heading) { heading.tabIndex = -1; heading.focus() }
    }
  }

  refreshOnReturn(() => render())
  render()
}

if (typeof document !== 'undefined') {
  const root = document.querySelector('[data-study-app]')
  const data = document.getElementById('study-data')
  if (root && data) {
    const app = createApp(root, JSON.parse(data.textContent))
    const setup = { home: setupHome, lesson: setupLesson, practise: setupPractice, revision: setupRevision }
    setup[app.data.mode]?.(app)
  }
}
