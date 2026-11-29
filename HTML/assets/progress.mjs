export const PROGRESS_KEY = 'hk-interior-atlas:progress:v1'

const VERSION = 1
const outcomes = new Set(['correct', 'missed', 'skipped', 'recalled', 'review-again'])
const scopedSets = new Set(['lesson', 'topic', 'stage'])

function emptyState() {
  return { version: VERSION, lastLesson: null, bookmarks: [], studied: [], missed: [], activeSession: null, sessions: {} }
}

function isRecord(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

function isId(value) {
  return typeof value === 'string' && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(value)
}

function ids(value) {
  return Array.isArray(value) ? [...new Set(value.filter(isId))] : []
}

function normalScope(scope) {
  if (scope?.kind === 'missed') return { kind: 'missed' }
  if (scopedSets.has(scope?.kind) && isId(scope.id)) return { kind: scope.kind, id: scope.id }
  return { kind: 'flat' }
}

function normalState(value) {
  if (!isRecord(value) || value.version !== VERSION || !isRecord(value.sessions)) return emptyState()
  const validSessions = []
  for (const [id, session] of Object.entries(value.sessions)) {
    if (!isId(id) || !isRecord(session) || !isRecord(session.results)) continue
    const questionIds = ids(session.questionIds)
    if (!questionIds.length) continue
    const results = Object.fromEntries(questionIds.filter(key => outcomes.has(session.results[key]))
      .map(key => [key, session.results[key]]))
    validSessions.push([id, { id, scope: normalScope(session.scope), questionIds, results }])
  }
  const sessions = Object.fromEntries(validSessions)
  return {
    version: VERSION,
    lastLesson: isId(value.lastLesson) ? value.lastLesson : null,
    bookmarks: ids(value.bookmarks),
    studied: ids(value.studied),
    missed: ids(value.missed),
    activeSession: Object.hasOwn(sessions, value.activeSession) ? value.activeSession : null,
    sessions,
  }
}

export function openProgress(storage) {
  let persistent = Boolean(storage)
  let resetFailed = false
  let memory = emptyState()

  function read() {
    if (persistent) {
      let raw
      try {
        raw = storage.getItem(PROGRESS_KEY)
      } catch {
        persistent = false
      }
      if (persistent) {
        try {
          memory = normalState(JSON.parse(raw))
        } catch {
          memory = emptyState()
        }
      }
    }
    return structuredClone(memory)
  }

  function update(change) {
    memory = normalState(change(read()))
    if (persistent) {
      try {
        storage.setItem(PROGRESS_KEY, JSON.stringify(memory))
      } catch {
        persistent = false
      }
    }
    return structuredClone(memory)
  }

  function reset() {
    memory = emptyState()
    resetFailed = false
    if (storage) {
      try {
        storage.removeItem(PROGRESS_KEY)
      } catch {
        persistent = false
        resetFailed = true
      }
    }
    return structuredClone(memory)
  }

  read()
  return { read, update, reset, get persistent() { return persistent }, get resetFailed() { return resetFailed } }
}

export async function withProgressLock(operation) {
  const locks = globalThis.navigator?.locks
  if (!locks) return operation()
  let entered = false
  try {
    return await locks.request(PROGRESS_KEY, () => { entered = true; return operation() })
  } catch (error) {
    if (entered) throw error
    return operation()
  }
}

export function createSession(state, sessionId, questionIds, scope) {
  const questions = ids(questionIds)
  if (!isId(sessionId) || Object.hasOwn(state.sessions, sessionId) || !questions.length) return state
  const session = { id: sessionId, scope: normalScope(scope), questionIds: questions, results: {} }
  return { ...state, sessions: { ...state.sessions, [sessionId]: session }, activeSession: sessionId }
}

export function nextPendingQuestion(session) {
  return session?.questionIds.find(id => !Object.hasOwn(session.results, id)) ?? null
}

export function recordResult(state, sessionId, questionId, outcome) {
  if (!Object.hasOwn(state.sessions, sessionId)) return state
  const session = state.sessions[sessionId]
  if (!outcomes.has(outcome) || nextPendingQuestion(session) !== questionId || !questionId) return state
  const results = { ...session.results, [questionId]: outcome }
  let missed = state.missed
  if (outcome === 'missed' && !missed.includes(questionId)) missed = [...missed, questionId]
  if (outcome === 'correct') missed = missed.filter(id => id !== questionId)
  return { ...state, missed, activeSession: sessionId, sessions: { ...state.sessions, [sessionId]: { ...session, results } } }
}

export function sessionSummary(session) {
  const counts = { correct: 0, missed: 0, skipped: 0, recalled: 0, 'review-again': 0 }
  for (const outcome of Object.values(session.results)) counts[outcome] += 1
  return {
    correct: counts.correct, missed: counts.missed, attempted: counts.correct + counts.missed,
    skipped: counts.skipped, recalled: counts.recalled, reviewAgain: counts['review-again'],
    pending: session.questionIds.length - Object.keys(session.results).length,
  }
}

export function visitLesson(state, lessonId) {
  return isId(lessonId) ? { ...state, lastLesson: lessonId } : state
}

export function toggleLessonMark(state, kind, lessonId) {
  if (!['bookmarks', 'studied'].includes(kind) || !isId(lessonId)) return state
  const list = state[kind]
  return { ...state, [kind]: list.includes(lessonId) ? list.filter(id => id !== lessonId) : [...list, lessonId] }
}
