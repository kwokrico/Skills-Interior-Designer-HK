import assert from 'node:assert/strict'
import test from 'node:test'

import { PROGRESS_KEY, openProgress, createSession, recordResult, nextPendingQuestion, sessionSummary, visitLesson, toggleLessonMark } from '../assets/progress.mjs'

function memoryStorage() {
  const data = new Map()
  return {
    getItem: key => data.get(key) ?? null,
    setItem: (key, value) => data.set(key, value),
    removeItem: key => data.delete(key),
  }
}

test('shared storage reopens lesson marks and the next unanswered question', () => {
  const storage = memoryStorage()
  const progress = openProgress(storage)
  const ids = ['quote-choice', 'survey-recall']
  progress.update(state => createSession(state, 'quote-set', ids, { kind: 'lesson', id: 'compare-quotes' }))
  ids.push('other-question')
  progress.update(state => recordResult(state, 'quote-set', 'quote-choice', 'missed'))
  progress.update(state => visitLesson(state, 'compare-quotes'))
  progress.update(state => toggleLessonMark(state, 'bookmarks', 'compare-quotes'))
  progress.update(state => toggleLessonMark(state, 'studied', 'compare-quotes'))

  const reopened = openProgress(storage).read()
  assert.equal(nextPendingQuestion(reopened.sessions['quote-set']), 'survey-recall')
  assert.deepEqual(reopened.sessions['quote-set'].questionIds, ['quote-choice', 'survey-recall'])
  assert.deepEqual(reopened.sessions['quote-set'].scope, { kind: 'lesson', id: 'compare-quotes' })
  assert.equal(reopened.lastLesson, 'compare-quotes')
  assert.deepEqual(reopened.bookmarks, ['compare-quotes'])
  assert.deepEqual(reopened.studied, ['compare-quotes'])
  assert.deepEqual(reopened.missed, ['quote-choice'])
  assert.ok(storage.getItem('hk-interior-atlas:progress:v1'))
})

test('summary distinguishes scored attempts, skips and recall self-ratings', () => {
  const progress = openProgress(null)
  progress.update(state => createSession(state, 'mixed', ['a', 'b', 'c', 'd', 'e', 'f']))
  for (const [id, outcome] of [['a', 'correct'], ['b', 'missed'], ['c', 'skipped'], ['d', 'recalled'], ['e', 'review-again']]) {
    progress.update(state => recordResult(state, 'mixed', id, outcome))
  }
  const session = progress.read().sessions.mixed
  assert.equal(nextPendingQuestion(session), 'f')
  assert.deepEqual(sessionSummary(session), {
    correct: 1, missed: 1, attempted: 2, skipped: 1, recalled: 1, reviewAgain: 1, pending: 1,
  })
})

test('retry success clears a miss and the first answer stays immutable', () => {
  const progress = openProgress(memoryStorage())
  progress.update(state => createSession(state, 'original', ['quote-choice']))
  progress.update(state => recordResult(state, 'original', 'quote-choice', 'missed'))
  progress.update(state => recordResult(state, 'original', 'quote-choice', 'correct'))
  assert.deepEqual(progress.read().missed, ['quote-choice'])
  progress.update(state => createSession(state, 'retry', ['quote-choice'], { kind: 'missed' }))
  progress.update(state => recordResult(state, 'retry', 'quote-choice', 'correct'))
  const result = progress.read()
  assert.deepEqual(result.missed, [])
  assert.equal(result.sessions.original.results['quote-choice'], 'missed')
  assert.equal(result.sessions.retry.results['quote-choice'], 'correct')
  assert.equal(nextPendingQuestion(result.sessions.retry), null)
})

test('reset clears this site progress without touching unrelated keys', () => {
  const storage = memoryStorage()
  storage.setItem('other-site:progress', 'unrelated')
  const progress = openProgress(storage)
  progress.update(state => createSession(state, 'first', ['test-question']))
  assert.ok(openProgress(storage).read().sessions.first)
  progress.reset()
  assert.deepEqual(openProgress(storage).read().sessions, {})
  assert.equal(storage.getItem('other-site:progress'), 'unrelated')
})

test('reset removes an earlier saved copy after a storage write failure', () => {
  const storage = memoryStorage()
  openProgress(storage).update(state => visitLesson(state, 'previous-lesson'))
  const progress = openProgress({ ...storage, setItem() { throw new Error('quota') } })
  progress.update(state => visitLesson(state, 'new-lesson'))
  assert.equal(progress.persistent, false)
  progress.reset()
  assert.equal(storage.getItem(PROGRESS_KEY), null)
  assert.equal(openProgress(storage).read().lastLesson, null)
})

test('reset exposes failure to remove saved data', () => {
  const storage = memoryStorage()
  openProgress(storage).update(state => visitLesson(state, 'previous-lesson'))
  const progress = openProgress({ ...storage, removeItem() { throw new Error('denied') } })
  progress.reset()
  assert.equal(progress.resetFailed, true)
})

test('test_unavailable_storage', () => {
  const unavailable = { getItem() { throw new Error('denied') }, setItem() { throw new Error('denied') } }
  const progress = openProgress(unavailable)
  assert.equal(progress.persistent, false)
  progress.update(state => createSession(state, 'live', ['test-question']))
  progress.update(state => recordResult(state, 'live', 'test-question', 'recalled'))
  assert.equal(progress.read().sessions.live.results['test-question'], 'recalled')
  progress.reset()
  assert.deepEqual(progress.read().sessions, {})
})

test('a write error keeps previous work available in memory', () => {
  const storage = memoryStorage()
  openProgress(storage).update(state => visitLesson(state, 'before-concealment'))
  const progress = openProgress({ ...storage, setItem() { throw new Error('denied') } })
  progress.update(state => createSession(state, 'live', ['test-question']))
  assert.equal(progress.persistent, false)
  assert.equal(progress.read().lastLesson, 'before-concealment')
  assert.ok(progress.read().sessions.live)
})

test('test_invalid_state', () => {
  const storage = memoryStorage()
  for (const invalid of ['{invalid', '{"version":88}', '{"version":1,"sessions":[]}']) {
    storage.setItem(PROGRESS_KEY, invalid)
    const progress = openProgress(storage)
    assert.deepEqual(progress.read().sessions, {})
    assert.deepEqual(progress.read().bookmarks, [])
    assert.equal(progress.read().lastLesson, null)
  }
})

test('an update starts from the last state written by another page', () => {
  const storage = memoryStorage()
  const first = openProgress(storage)
  const second = openProgress(storage)
  first.update(state => toggleLessonMark(state, 'bookmarks', 'first-lesson'))
  second.update(state => toggleLessonMark(state, 'bookmarks', 'second-lesson'))
  assert.deepEqual(first.read().bookmarks, ['first-lesson', 'second-lesson'])
})
