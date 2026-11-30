import assert from 'node:assert/strict'
import { stat, readFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import { createRequire } from 'node:module'
import { extname, isAbsolute, relative, resolve, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

const require = createRequire(import.meta.url)
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright')
const publicDir = fileURLToPath(new URL('../public/', import.meta.url))

async function servePreview() {
  const contentTypes = { '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8' }
  const server = createServer(async (request, response) => {
    try {
      const { pathname } = new URL(request.url, 'http://localhost')
      const path = decodeURIComponent(pathname.replace(/^\/atlas(?=\/)/, ''))
      let file = resolve(publicDir, '.' + path)
      const fragment = relative(publicDir, file)
      if (fragment === '..' || fragment.startsWith('..' + sep) || isAbsolute(fragment)) {
        response.writeHead(404).end()
        return
      }
      if ((await stat(file)).isDirectory()) file = resolve(file, 'index.html')
      const content = await readFile(file)
      response.writeHead(200, { 'Content-Type': contentTypes[extname(file)] || 'application/octet-stream' }).end(content)
    } catch {
      response.writeHead(404).end()
    }
  })
  await new Promise((ready, reject) => {
    server.once('error', reject)
    server.listen(0, '127.0.0.1', ready)
  })
  return server
}

async function waitForPath(page, expected) {
  await page.waitForURL(url => url.pathname === expected)
}

async function mobileLessonResume(page, base, zh) {
  const home = new URL(zh ? 'zh/index.html' : 'index.html', base)
  const lesson = new URL('lessons/compare-quotes/index.html', home)
  const startLabel = zh ? '練習呢個課題' : 'Practise this lesson'
  const resumeLabel = zh ? '繼續練習' : 'Resume practice'
  const continueLabel = zh ? '繼續練習 · 第 2 ／ 2 題' : 'Resume practice · Question 2 of 2'
  const homeNav = page.locator('.primary-nav').getByRole('link', { name: zh ? '首頁' : 'Home', exact: true })
  const action = name => page.getByRole('link', { name, exact: true })
  const sessionId = () => new URL(page.url()).searchParams.get('session')
  const recall = page.locator('[data-question-id="same-scope-recall"]')
  const scenario = page.locator('[data-question-id="quote-scope-choice"]')

  await page.goto(lesson.href)
  await action(startLabel).tap()
  await recall.getByRole('button', { name: zh ? '顯示答案' : 'Reveal answer' }).tap()
  await recall.getByRole('button', { name: zh ? '記得' : 'Recalled', exact: true }).tap()
  await recall.locator('[data-study-feedback]').waitFor()
  const original = sessionId()
  assert.ok(original)
  const menu = page.getByRole('button', { name: zh ? '選單' : 'Menu', exact: true })
  await menu.tap()
  await homeNav.tap()
  const resume = action(resumeLabel)
  await resume.waitFor()
  const bounds = await resume.boundingBox()
  const topic = await page.locator('.route-card').first().boundingBox()
  assert.ok(bounds && topic && bounds.y >= 0 && bounds.y + bounds.height <= 812)
  assert.ok(bounds.x >= 0 && bounds.x + bounds.width <= 375 && bounds.y + bounds.height <= topic.y)
  await resume.tap()
  await scenario.waitFor()
  assert.equal(sessionId(), original)

  await menu.tap()
  await homeNav.tap()
  await page.getByRole('link', { name: zh ? /繼續閱讀.*點比較裝修報價/ : /Resume reading.*Comparing quotes/ }).tap()
  await action(continueLabel).tap()
  await scenario.waitFor()
  assert.equal(sessionId(), original)
  await page.goto(new URL('lessons/brief-and-survey/index.html', home).href)
  await action(startLabel).waitFor()
  assert.equal(await action(continueLabel).count(), 0)

  await page.goto(lesson.href)
  await action(zh ? '重新開始' : 'Start again').tap()
  await recall.waitFor()
  assert.notEqual(sessionId(), original)
  const skip = page.getByRole('button', { name: zh ? '跳過問題' : 'Skip question', exact: true })
  await skip.tap()
  await scenario.waitFor()
  await skip.tap()
  await page.locator('[data-session-summary]').waitFor()
  await page.goto(lesson.href)
  await action(continueLabel).tap()
  await scenario.waitFor()
  assert.equal(sessionId(), original)
  await skip.tap()
  await page.locator('[data-session-summary]').waitFor()
  await page.goto(lesson.href)
  await action(startLabel).waitFor()
  await homeNav.tap()
  await page.locator('.resume-strip').waitFor()
  assert.equal(await resume.count(), 0)
}

async function mobileHomeKitchen(page, base, zh) {
  const home = new URL(zh ? 'zh/index.html' : 'index.html', base)
  const kitchen = zh ? '廚房' : 'Kitchen'
  const lesson = zh ? '訂造廚櫃與電器配合' : 'Joinery and appliance fit'
  const list = page.locator('.room-links')
  const plan = page.locator('.case-panel .floor-board')
  for (const returning of [false, true]) {
    await page.goto(home.href)
    const roomLink = list.getByRole('link', { name: kitchen, exact: true })
    const planLink = plan.getByRole('link', { name: kitchen, exact: true })
    if (returning) {
      const resume = page.getByRole('link', { name: zh ? '繼續練習' : 'Resume practice', exact: true })
      await resume.waitFor()
      const resumeBox = await resume.boundingBox()
      const intro = await page.locator('#home-title').boundingBox()
      assert.ok(resumeBox.y >= 0 && resumeBox.y + resumeBox.height <= Math.min(intro.y, 812))
    } else {
      const [first, second] = await Promise.all([0, 1].map(i => list.getByRole('link').nth(i).boundingBox()))
      assert.ok(first.y === second.y && first.x + first.width <= second.x)
      const box = await roomLink.boundingBox()
      assert.ok(box.height >= 44 && box.y >= 0 && box.y + box.height <= 812)
      const listBox = await list.boundingBox()
      assert.ok(listBox.y + listBox.height <= (await plan.boundingBox()).y)
    }
    await (returning ? planLink : roomLink).tap()
    await page.waitForURL(url => url.searchParams.get('selection') === 'kitchen')
    const panel = page.locator('[data-panel="kitchen"]')
    await panel.getByRole('heading', { name: kitchen, exact: true }).waitFor()
    await panel.getByRole('link', { name: lesson, exact: true }).tap()
    await waitForPath(page, new URL('lessons/joinery-and-appliances/index.html', home).pathname)
    await page.getByRole('heading', { name: lesson, exact: true }).waitFor()
    if (!returning) {
      await page.getByRole('link', { name: zh ? '練習呢個課題' : 'Practise this lesson', exact: true }).tap()
      await page.locator('[data-question-id]:visible').first().waitFor()
    }
  }
}

const tests = {
  async test_search_filter_history(page, base) {
    const searchPath = 'search/index.html'
    await page.goto(new URL(searchPath, base).href)
    const search = page.locator('#search-query')
    const results = page.locator('#search-results')
    const ceilingLesson = results.getByRole('link', { name: 'Ceiling and lighting coordination', exact: true })
    for (const query of ['假天花', 'false ceiling', 'RCP']) {
      await search.fill(query)
      await search.press('Enter')
      await page.waitForURL(url => url.searchParams.get('q') === query)
      await ceilingLesson.waitFor({ state: 'visible' })
    }

    await page.locator('#filter-topic').selectOption('interior-lighting-science')
    await page.locator('#filter-room').selectOption('kitchen')
    await ceilingLesson.waitFor({ state: 'visible' })
    await ceilingLesson.click()
    await waitForPath(page, new URL('lessons/ceiling-and-lighting/index.html', base).pathname)
    await page.getByText('Technical detail and limits', { exact: true }).click()
    await page.getByText('A false ceiling is the built surface', { exact: false }).waitFor({ state: 'visible' })
    await page.getByText('a reflected ceiling plan (RCP) is the drawing', { exact: false }).waitFor({ state: 'visible' })

    await page.goBack()
    await ceilingLesson.waitFor({ state: 'visible' })
    assert.ok(await ceilingLesson.evaluate(link => document.activeElement === link))
    assert.equal(await search.inputValue(), 'RCP')
    assert.equal(await page.locator('#filter-topic').inputValue(), 'interior-lighting-science')
    assert.equal(await page.locator('#filter-room').inputValue(), 'kitchen')

    await page.locator('#filter-room').selectOption('bedroom-study')
    await page.getByText('No results match your search.', { exact: true }).waitFor({ state: 'visible' })
    await page.getByRole('button', { name: 'Clear filters', exact: true }).click()
    await ceilingLesson.waitFor({ state: 'visible' })
    assert.equal(await search.inputValue(), 'RCP')
    assert.equal(new URL(page.url()).searchParams.get('room'), null)
    await page.goBack()
    await page.getByText('No results match your search.', { exact: true }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('#filter-room').inputValue(), 'bedroom-study')

    await page.locator('[data-language-switch]').click()
    await waitForPath(page, new URL('zh/search/index.html', base).pathname)
    await page.getByText('搵唔到符合條件嘅結果。', { exact: true }).waitFor({ state: 'visible' })
    assert.equal(await page.locator('#filter-room').inputValue(), 'bedroom-study')
    await page.getByRole('button', { name: '清除篩選', exact: true }).click()
    await page.locator('#search-results').getByRole('link', { name: '天花與照明協調', exact: true }).waitFor({ state: 'visible' })
  },

  async test_subdirectory_deep_link(page, base, nestedBase) {
    const deep = new URL('zh/lessons/compare-quotes/index.html', nestedBase)
    assert.equal((await page.goto(deep.href)).status(), 200)
    await page.getByRole('heading', { name: '點比較裝修報價', exact: true }).waitFor()
    assert.equal(await page.locator('html').getAttribute('lang'), 'zh-Hant-HK')
    await page.locator('[data-language-switch]').click()
    await waitForPath(page, new URL('lessons/compare-quotes/index.html', nestedBase).pathname)
    await page.getByRole('heading', { name: 'Comparing quotes', exact: true }).waitFor()
    await page.getByRole('link', { name: 'Quote and appoint', exact: true }).click()
    await waitForPath(page, new URL('stages/quote-and-appoint/index.html', nestedBase).pathname)
    await page.getByRole('link', { name: 'Comparing quotes', exact: true }).click()
    await waitForPath(page, new URL('lessons/compare-quotes/index.html', nestedBase).pathname)
    await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'By topic', exact: true }).click()
    await waitForPath(page, new URL('topics/index.html', nestedBase).pathname)
    await page.locator('#interior-tendering-qa').getByRole('link', { name: 'Comparing quotes', exact: true }).click()
    await waitForPath(page, new URL('lessons/compare-quotes/index.html', nestedBase).pathname)
  },

  async test_source_focus(page, base) {
    await page.goto(new URL('lessons/pre-start-approvals/index.html', base).href)
    const trigger = page.locator('[data-source-id="bd-domestic-alterations"]').first()
    await trigger.focus()
    await page.keyboard.press('Enter')
    const dialog = page.getByRole('dialog', { name: 'Alteration and Addition Works in Domestic Premises', exact: true })
    await dialog.waitFor({ state: 'visible' })
    await dialog.getByText('Buildings Department', { exact: true }).waitFor()
    await dialog.getByText('Official guidance', { exact: true }).waitFor()
    await dialog.getByText('2026-11-30', { exact: true }).waitFor()
    await page.keyboard.press('Escape')
    await dialog.waitFor({ state: 'hidden' })
    assert.ok(await trigger.evaluate(node => document.activeElement === node))
    await page.keyboard.press('Enter')
    const close = dialog.getByRole('button', { name: 'Close source', exact: true })
    await close.focus()
    await page.keyboard.press('Enter')
    await dialog.waitFor({ state: 'hidden' })
    assert.ok(await trigger.evaluate(node => document.activeElement === node))
  },

  async test_topic_filters_and_reference(page, base) {
    await page.goto(new URL('topics/index.html', base).href)
    await page.locator('#filter-project_type').selectOption('residential')
    await page.locator('#filter-coverage').selectOption('reviewed-reading')
    await page.getByText('No topics match these filters.', { exact: true }).waitFor()
    await page.locator('#filter-coverage').selectOption('lesson-available')
    await page.locator('#filter-topic').selectOption('interior-sustainability-wellness')
    await page.locator('#interior-acoustic-engineering').waitFor({ state: 'hidden' })
    assert.equal(await page.locator('.topic-row:visible').count(), 1)
    await page.locator('#interior-sustainability-wellness [data-source-id="beam-plus-interiors"]').click()
    const dialog = page.getByRole('dialog', { name: 'BEAM Plus Interiors scheme overview', exact: true })
    await dialog.getByRole('link', { name: 'Open published source' }).waitFor()
    await page.keyboard.press('Escape')
    await page.getByRole('button', { name: 'Clear filters', exact: true }).click()
    assert.equal(await page.locator('.topic-row:visible').count(), 16)
    await page.locator('#filter-topic').selectOption('maintenance')
    assert.equal(await page.locator('.topic-row:visible').count(), 1)
    await page.locator('#interior-handover-dlp').waitFor({ state: 'visible' })

    await page.goto(new URL('reference/index.html#term-reflected-ceiling-plan', base).href)
    const term = page.locator('#term-reflected-ceiling-plan')
    await term.getByRole('heading', { name: 'Reflected ceiling plan (RCP)', exact: true }).waitFor()
    await term.getByRole('link', { name: 'Ceiling and lighting coordination', exact: true }).waitFor()
  },

  async test_glossary_source_in_filtered_search(page, base) {
    const search = new URL('search/index.html', base)
    search.searchParams.set('q', 'FF&E')
    search.searchParams.set('topic', 'interior-anthropometrics-ergonomics')
    search.searchParams.set('stage', 'design-and-coordinate')
    await page.goto(search.href)
    const glossary = page.locator('[data-result-group="source"]').getByRole('link', { name: 'Interior Designer HK domain glossary', exact: true })
    await glossary.waitFor({ state: 'visible' })
    await glossary.click()
    await page.waitForURL(url => url.hash === '#source-domain-glossary')
    await page.locator('#source-domain-glossary').getByRole('link', { name: 'Furniture, fixtures and equipment (FF&E)', exact: true }).waitFor()
  },

  async test_mobile_layout(page, base) {
    await page.setViewportSize({ width: 375, height: 812 })
    for (const route of ['index.html', 'zh/index.html', 'zh/topics/index.html', 'search/index.html?q=RCP', 'zh/lessons/ceiling-and-lighting/index.html']) {
      await page.goto(new URL(route, base).href)
      await page.locator('main h1').waitFor()
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), route)
      for (const link of await page.locator('.primary-nav a').all()) {
        const bounds = await link.boundingBox()
        assert.ok(bounds && bounds.x >= 0 && bounds.x + bounds.width <= 375, `Navigation clipped on ${route}`)
      }
      if (route.endsWith('index.html') && !route.includes('topics') && !route.includes('lessons')) {
        for (const card of await page.locator('.route-card').all()) {
          const bounds = await card.boundingBox()
          assert.ok(bounds && bounds.y + bounds.height < 812, route)
        }
      }
    }
  },

  async test_stale_selection_falls_back(page, base) {
    await page.goto(new URL('explore/index.html?view=drawings&selection=retired', base).href)
    await page.locator('[data-board="drawings"] [data-panel="p1"]').waitFor({ state: 'visible' })
    assert.equal(await page.locator('[data-board]:visible').count(), 1)
    assert.equal(await page.locator('[data-board="drawings"] [data-panel]:visible').count(), 1)
    await page.locator('[data-board="drawings"] .selection-list [data-select="p7"]').focus()
    await page.keyboard.press('Enter')
    await page.waitForURL(url => url.searchParams.get('selection') === 'p7')
    await page.locator('[data-sheet="P7"]').waitFor({ state: 'visible' })
    await page.locator('[data-language-switch]').click()
    await page.waitForURL(url => url.pathname.includes('/zh/explore/') && url.searchParams.get('selection') === 'p7')
    await page.locator('[data-board="drawings"] [data-panel="p7"]').getByRole('heading', { name: /廚房立面/ }).waitFor()
  },

  async test_explore_room_hotspots_and_keyboard(page, base) {
    await page.setViewportSize({ width: 375, height: 812 })
    await page.goto(new URL('explore/index.html?view=flat-plan&selection=kitchen', base).href)
    const board = page.locator('[data-board="flat-plan"]')
    assert.equal(await board.locator('.room-hotspot:visible').count(), 5)
    const list = board.locator('.selection-list')
    assert.equal(await list.getByRole('link').count(), 5)
    const bathroom = list.locator('[data-select="bathroom"]')
    await bathroom.focus()
    await page.keyboard.press('Enter')
    await page.waitForURL(url => url.searchParams.get('selection') === 'bathroom')
    const panel = board.locator('[data-panel="bathroom"]')
    const lesson = panel.getByRole('link', { name: 'Bathroom threshold', exact: true })
    const detailsHeading = panel.getByRole('heading', { name: 'Bathroom', exact: true })
    assert.ok(await detailsHeading.evaluate(node => document.activeElement === node))
    await page.keyboard.press('Tab')
    await page.keyboard.press('Tab')
    assert.ok(await lesson.evaluate(node => document.activeElement === node))
    await page.keyboard.press('Enter')
    await waitForPath(page, new URL('lessons/bathroom-threshold/index.html', base).pathname)
    await page.goBack()
    await panel.waitFor({ state: 'visible' })
    assert.equal(new URL(page.url()).searchParams.get('selection'), 'bathroom')
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  },

  async test_trade_lanes_and_threshold_layers(page, base) {
    await page.setViewportSize({ width: 375, height: 812 })
    await page.goto(new URL('explore/index.html?view=trade-timeline&selection=services', base).href)
    const timeline = page.locator('[data-board="trade-timeline"]')
    assert.equal(await timeline.locator('.selection-list a').count(), 8)
    assert.equal(await timeline.locator('[data-lane]').count(), 3)
    await timeline.locator('[data-panel="services"]').getByText('Hold point', { exact: true }).waitFor()
    await page.locator('[data-view-link="bathroom-section"]').click()
    const threshold = page.locator('[data-board="bathroom-section"]')
    const layer = threshold.locator('.selection-list [data-select="waterproofing"]')
    await layer.focus()
    await page.keyboard.press('Enter')
    await page.waitForURL(url => url.searchParams.get('selection') === 'waterproofing')
    await threshold.locator('[data-panel="waterproofing"]').getByRole('heading', { name: 'Waterproofing', exact: true }).waitFor()
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  },

  async test_drawing_hotspot_matches_symbol_and_restores_selection(page, base) {
    await page.setViewportSize({ width: 1440, height: 980 })
    await page.goto(new URL('explore/index.html?view=drawings&selection=p3&hotspot=kitchen-light', base).href)
    const sheet = page.locator('[data-sheet="P3"]')
    const pin = sheet.locator('[data-hotspot="kitchen-light"]')
    await pin.waitFor({ state: 'visible' })
    const symbol = await sheet.locator('.kitchen-lamp').boundingBox()
    const mark = await pin.boundingBox()
    assert.ok(symbol && mark)
    const x = mark.x + mark.width / 2
    const y = mark.y + mark.height / 2
    assert.ok(x >= symbol.x && x <= symbol.x + symbol.width && y >= symbol.y && y <= symbol.y + symbol.height)
    const note = page.locator('#drawing-p3-kitchen-light.selected-note')
    await note.getByRole('link', { name: 'See sheet P7', exact: true }).click()
    await page.locator('[data-sheet="P7"]').waitFor({ state: 'visible' })
    await page.goBack()
    await note.waitFor({ state: 'visible' })
    await page.locator('[data-language-switch]').click()
    await page.waitForURL(url => url.pathname.includes('/zh/explore/') && url.searchParams.get('hotspot') === 'kitchen-light')
    await note.getByRole('heading', { name: '1 廚房嵌入式燈', exact: true }).waitFor()
  },

  async test_quote_comparison(page, base) {
    await page.setViewportSize({ width: 375, height: 812 })
    await page.goto(new URL('records/quote-comparison/index.html', base).href)
    const table = page.getByRole('table')
    await table.getByText('Owner supply', { exact: true }).first().waitFor()
    const connections = table.locator('#quote-connections')
    await connections.getByText('Excluded', { exact: true }).waitFor()
    await connections.getByText('Allowance', { exact: true }).waitFor()
    await page.getByRole('checkbox', { name: 'Show differences only' }).check()
    assert.equal(await table.locator('tbody tr:visible').count(), 1)
    await connections.getByText('What to clarify', { exact: true }).click()
    await connections.getByText('Confirm the connection scope with both bidders', { exact: false }).waitFor()
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    await page.locator('[data-language-switch]').click()
    await page.waitForURL(url => url.pathname.includes('/zh/records/quote-comparison/'))
    await page.getByRole('heading', { name: '報價比較', exact: true }).waitFor()
  },

  async test_mobile_quote_example_from_lesson(page, base) {
    for (const zh of [false, true]) {
      const lesson = new URL(zh ? 'zh/lessons/compare-quotes/index.html' : 'lessons/compare-quotes/index.html', base)
      await page.goto(lesson.href)
      await page.getByRole('link', { name: zh ? '報價比較' : 'Compare the quotes', exact: true }).tap()
      const toggle = page.getByRole('checkbox', { name: zh ? '只睇差異' : 'Show differences only', exact: true })
      await toggle.waitFor()
      assert.ok(await toggle.isChecked())
      const table = page.getByRole('table')
      const rows = table.locator('tbody tr:visible')
      assert.equal(await rows.count(), 1)
      await rows.getByRole('rowheader').getByText(zh ? '洗碗碟機接駁' : 'Dishwasher connections', { exact: true }).waitFor()
      const cells = rows.getByRole('cell')
      await cells.nth(0).getByText(zh ? '不包括' : 'Excluded', { exact: true }).waitFor()
      await cells.nth(1).getByText(zh ? '暫列金額' : 'Allowance', { exact: true }).waitFor()
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
      await toggle.tap()
      assert.equal(await rows.count(), 4)
      await table.getByText(zh ? '洗碗碟機供應' : 'Dishwasher supply', { exact: true }).waitFor()
      await page.reload()
      await toggle.waitFor()
      assert.equal(await toggle.isChecked(), false)
      assert.equal(await rows.count(), 4)
      await page.goBack()
      await waitForPath(page, lesson.pathname)
    }
  },

  async test_checklist_is_visit_only_and_shows_snag(page, base) {
    const path = new URL('records/handover-checklist/index.html', base).href
    await page.goto(path)
    const form = page.locator('[data-handover-checklist]')
    assert.equal(await form.locator('fieldset').count(), 5)
    const first = form.getByRole('checkbox').first()
    await first.focus()
    await page.keyboard.press('Space')
    assert.ok(await first.isChecked())
    await form.getByText('1 of 10 checked', { exact: true }).waitFor()
    await page.getByText('View sample snag S-01', { exact: true }).click()
    await page.getByText('Cabinet door rubs the adjacent panel.', { exact: true }).waitFor()
    await page.getByRole('link', { name: 'Open the full snag record', exact: true }).click()
    await page.waitForURL(url => url.pathname.includes('/records/sample-snag/'))
    await page.goBack()
    assert.equal(await first.isChecked(), false)
    await first.check()
    await page.reload()
    assert.equal(await first.isChecked(), false)
  },

  async test_safety_referral_and_before_cover_evidence(page, base) {
    await page.goto(new URL('lessons/pre-start-approvals/index.html#protected-wall-choice', base).href)
    const caseForm = page.locator('[data-safety-form]')
    await caseForm.locator('[value="start-demolition"]').check()
    await caseForm.getByRole('button', { name: 'Check decision', exact: true }).click()
    const result = page.locator('[data-case-result]:visible')
    await result.getByRole('heading', { name: 'Stop and refer', exact: true }).waitFor()
    await result.getByText('Stop work at the opening', { exact: false }).waitFor()
    await result.locator('[data-source-id="compliance-stops"]').waitFor()
    assert.equal(await caseForm.isVisible(), false)
    assert.equal(await result.getByRole('link', { name: /continue/i }).count(), 0)
    await result.getByRole('button', { name: 'Try another choice', exact: true }).click()
    await caseForm.waitFor({ state: 'visible' })
    assert.equal(await caseForm.locator(':checked').count(), 0)

    await page.goto(new URL('zh/lessons/before-concealment/index.html#concealment-choice', base).href)
    await caseForm.locator('[value="request-evidence"]').check()
    await caseForm.getByRole('button', { name: '查看決定', exact: true }).click()
    await result.getByRole('heading', { name: '先補查驗證明', exact: true }).waitFor()
    await result.getByText('工程團隊確認可以封板前', { exact: false }).waitFor()
    await result.locator('[data-source-id="stage-inspections"]').waitFor()
    await result.getByRole('link', { name: '返回課題', exact: true }).click()
    assert.equal(new URL(page.url()).hash, '#main-content')
  },

  async test_bilingual_practice_resume_and_original_attempt(page, base) {
    await page.goto(new URL('topics/index.html', base).href)
    await page.locator('#interior-tendering-qa').getByRole('link', { name: 'Comparing quotes', exact: true }).click()
    await page.getByRole('button', { name: 'Bookmark lesson', exact: true }).click()
    await page.getByRole('button', { name: 'Mark as studied', exact: true }).click()
    await page.locator('[data-practice-question="quote-scope-choice"]').click()
    const card = page.locator('[data-question-id="quote-scope-choice"]')
    await card.waitFor({ state: 'visible' })
    const original = new URL(page.url()).searchParams.get('session')
    assert.ok(original)
    await page.locator('[data-language-switch]').click()
    await page.waitForURL(url => url.pathname.includes('/zh/practise/') && url.searchParams.get('session') === original)
    await card.getByText(/報價 A 唔包洗碗碟機接駁/).waitFor()
    await card.locator('[value="cheaper-wins"]').check()
    await card.getByRole('button', { name: '核對答案', exact: true }).click()
    const feedback = card.locator('[data-study-feedback]')
    await feedback.getByRole('heading', { name: '答錯', exact: true }).waitFor()
    await feedback.getByText(/差價可能係範圍唔一樣/).waitFor()
    const translation = new URL(await page.locator('[data-language-switch]').getAttribute('href'), page.url())
    assert.equal(translation.searchParams.get('review'), 'quote-scope-choice')
    assert.equal(translation.searchParams.get('choice'), 'cheaper-wins')
    await feedback.locator('[data-source-id="hkrg-quotation"]').click()
    const source = page.getByRole('dialog')
    await source.getByText('章節', { exact: true }).waitFor()
    await page.keyboard.press('Escape')
    await page.locator('[data-language-switch]').click()
    await page.waitForURL(url => !url.pathname.includes('/zh/') && url.searchParams.get('session') === original)
    await feedback.getByRole('heading', { name: 'Incorrect', exact: true }).waitFor()
    await feedback.getByText(/The difference may come from scope/).waitFor()
    await page.locator('[data-language-switch]').click()
    await feedback.getByRole('heading', { name: '答錯', exact: true }).waitFor()
    await page.reload()
    const recall = page.locator('[data-question-id="same-scope-recall"]')
    await recall.waitFor({ state: 'visible' })
    await recall.getByRole('button', { name: '顯示答案', exact: true }).click()
    await recall.getByRole('button', { name: '記得', exact: true }).click()
    await page.getByRole('button', { name: '睇結果', exact: true }).click()
    await page.getByText('答啱 0 ／ 已作答 1 題情境題', { exact: true }).waitFor()
    await page.getByText('記得 1 題', { exact: true }).waitFor()

    await page.goto(new URL('stages/quote-and-appoint/index.html', base).href)
    await page.getByRole('link', { name: 'Comparing quotes', exact: true }).click()
    await page.locator('[data-practice-question="quote-scope-choice"]').click()
    await card.waitFor({ state: 'visible' })
    assert.notEqual(new URL(page.url()).searchParams.get('session'), original)
    await card.getByRole('button', { name: 'Skip question', exact: true }).click()
    await recall.waitFor({ state: 'visible' })

    await page.goto(new URL('revision/index.html', base).href)
    await page.locator('[data-revision-section="bookmarks"]').getByRole('link', { name: 'Comparing quotes', exact: true }).waitFor()
    await page.locator('[data-revision-section="studied"]').getByRole('link', { name: 'Comparing quotes', exact: true }).waitFor()
    await page.locator('[data-revision-section="active"]').getByText('1 skipped', { exact: true }).waitFor()
    await page.locator('[data-review-retry]').click()
    await card.locator('[value="ask-written-scope"]').check()
    await card.getByRole('button', { name: 'Check answer', exact: true }).click()
    await card.getByRole('heading', { name: 'Correct', exact: true }).waitFor()
    await page.goto(new URL('revision/index.html', base).href)
    await page.locator('[data-revision-section="missed"]').getByText('No missed questions to retry.', { exact: true }).waitFor()
    const first = page.locator(`[data-session-summary="${original}"]`)
    await first.getByText('0 correct out of 1 scored attempt', { exact: true }).waitFor()
    await first.getByText('1 missed', { exact: true }).waitFor()

    await page.goto(new URL('index.html', base).href)
    await page.getByRole('link', { name: /Resume reading.*Comparing quotes/ }).waitFor()
    await page.getByRole('link', { name: 'Resume practice', exact: true }).waitFor()
    await page.goto(new URL('revision/index.html', base).href)
    await page.getByText('Reset revision history', { exact: true }).click()
    await page.getByRole('button', { name: 'Clear revision history', exact: true }).click()
    await page.getByText('No saved revision yet.', { exact: true }).waitFor()
    await page.reload()
    assert.equal(await page.locator('[data-session-summary]').count(), 0)
  },

  async test_drawing_practice_and_scoped_sets(page, base) {
    await page.goto(new URL('practise/index.html', base).href)
    await page.locator('[data-set-select="topic"]').selectOption('interior-tendering-qa')
    await page.getByRole('button', { name: 'Practise topic', exact: true }).click()
    await page.locator('[data-question-id]').first().waitFor()
    await page.goto(new URL('practise/index.html?scope=stage&key=handover', base).href)
    await page.locator('[data-question-id="handover-records-recall"]').waitFor()
    await page.goto(new URL('practise/index.html?scope=lesson&key=read-the-drawings&start=kitchen-sheet-choice', base).href)
    const card = page.locator('[data-question-id="kitchen-sheet-choice"]')
    await card.getByText('Open teaching plan P1', { exact: true }).click()
    await card.locator('.plan-grid').waitFor({ state: 'visible' })
    await card.getByText('Text description', { exact: true }).click()
    await card.getByText(/P1 shows the proposed layout and K-01 tag/).waitFor()
    await card.locator('[value="kitchen-elevation"]').check()
    await card.getByRole('button', { name: 'Check answer', exact: true }).click()
    await card.getByRole('heading', { name: 'Correct', exact: true }).waitFor()
    await card.getByText(/P2 locates floor and sill finishes/).waitFor()
  },

  async test_study_with_blocked_storage_and_live_language_switch(page, base) {
    await page.addInitScript(() => {
      Object.defineProperty(window, 'localStorage', { get() { throw new Error('Storage blocked') } })
    })
    await page.goto(new URL('practise/index.html?scope=flat', base).href)
    const card = page.locator('[data-question-id="survey-three-buckets"]')
    await card.getByRole('button', { name: 'Reveal answer', exact: true }).click()
    await page.getByText('Browser storage is unavailable. Progress is available on this page for this visit.', { exact: true }).waitFor()
    const activeUrl = page.url()
    await page.locator('[data-language-switch]').click()
    assert.equal(page.url(), activeUrl)
    await card.getByText(/分開住戶需要、已實測現況/).waitFor()
    await card.getByRole('button', { name: '再溫一次', exact: true }).click()
    await page.getByRole('button', { name: '下一題', exact: true }).click()
    await page.locator('[data-question-id="delivery-route-recall"]').waitFor()
    await page.getByText('瀏覽器儲存功能未能使用。本頁進度只喺今次瀏覽有效。', { exact: true }).waitFor()
  },

  async test_unavailable_question_can_be_passed(page, base) {
    await page.goto(new URL('index.html', base).href)
    await page.evaluate(() => localStorage.setItem('hk-interior-atlas:progress:v1', JSON.stringify({
      version: 1, sessions: { 'old-set': { id: 'old-set', scope: { kind: 'flat' }, questionIds: ['retired-item', 'same-scope-recall'], results: {} } },
    })))
    await page.goto(new URL('practise/index.html?session=old-set', base).href)
    await page.getByRole('heading', { name: 'Question unavailable in this edition', exact: true }).waitFor()
    await page.getByRole('button', { name: 'Skip unavailable question', exact: true }).click()
    await page.locator('[data-question-id="same-scope-recall"]').waitFor()
  },

  async test_my_revision_resumes_last_opened_lesson(page, base) {
    await page.goto(new URL('lessons/compare-quotes/index.html', base).href)
    await page.getByRole('button', { name: 'Bookmark lesson' }).waitFor()
    await page.goto(new URL('revision/index.html', base).href)
    const resume = page.getByRole('link', { name: /Resume reading.*Comparing quotes/ })
    await resume.waitFor()
    await resume.click()
    await waitForPath(page, new URL('lessons/compare-quotes/index.html', base).pathname)
  },

  async test_mobile_revision_resumes_unfinished_set(page, base) {
    for (const zh of [false, true]) {
      const home = new URL(zh ? 'zh/' : './', base)
      const revision = new URL('revision/index.html', home)
      await page.goto(revision.href)
      const dashboard = page.locator('[data-study-app]')
      const resume = dashboard.getByRole('link', { name: zh ? '繼續練習' : 'Resume practice', exact: true })
      await dashboard.getByRole('heading', { name: zh ? '暫時未有溫習記錄。' : 'No saved revision yet.' }).waitFor()
      assert.equal(await resume.count(), 0)

      await page.goto(new URL('lessons/compare-quotes/index.html', home).href)
      await page.getByRole('link', { name: zh ? '練習呢個課題' : 'Practise this lesson', exact: true }).tap()
      const skip = page.getByRole('button', { name: zh ? '跳過問題' : 'Skip question', exact: true })
      await skip.tap()
      const pending = page.locator('[data-question-id="quote-scope-choice"]')
      await pending.waitFor()
      const session = new URL(page.url()).searchParams.get('session')
      assert.ok(session)
      await page.goto(revision.href)
      await resume.waitFor()
      assert.equal(await dashboard.getByRole('link').first().textContent(), await resume.textContent())
      const box = await resume.boundingBox()
      assert.ok(box.x >= 0 && box.y >= 0 && box.x + box.width <= 375 && box.y + box.height <= 812)
      const stats = dashboard.locator('[data-revision-section="active"] .study-stats')
      assert.ok(box.y + box.height <= (await stats.boundingBox()).y)
      assert.deepEqual(await stats.getByRole('listitem').allTextContents(),
        zh ? ['跳過 1 題', '未作答 1 題'] : ['1 skipped', '1 pending'])
      await resume.tap()
      await pending.waitFor()
      assert.equal(new URL(page.url()).searchParams.get('session'), session)
      await skip.tap()
      await page.locator('[data-session-summary]').waitFor()
      await page.goto(revision.href)
      const completed = dashboard.locator('[data-revision-section="completed"]')
      await completed.getByText(zh ? '跳過 2 題' : '2 skipped', { exact: true }).waitFor()
      assert.equal(await resume.count(), 0)

      // Both editions share progress. Start the next journey with an empty dashboard.
      await dashboard.getByText(zh ? '重設溫習記錄' : 'Reset revision history', { exact: true }).tap()
      await dashboard.getByRole('button', { name: zh ? '清除溫習記錄' : 'Clear revision history', exact: true }).tap()
      await dashboard.getByRole('heading', { name: zh ? '暫時未有溫習記錄。' : 'No saved revision yet.' }).waitFor()
    }
  },

  async test_active_practice_reconciles_with_another_tab(page, base) {
    await page.goto(new URL('practise/index.html?scope=flat', base).href)
    const first = page.locator('[data-question-id="survey-three-buckets"]')
    await first.getByRole('button', { name: 'Reveal answer', exact: true }).click()
    const other = await page.context().newPage()
    await other.goto(page.url())
    await other.getByRole('button', { name: 'Reveal answer', exact: true }).click()
    await other.getByRole('button', { name: 'Recalled', exact: true }).click()
    const next = page.locator('[data-question-id="delivery-route-recall"]')
    await next.getByRole('button', { name: 'Reveal answer', exact: true }).waitFor()
    assert.equal(await next.getByRole('heading', { name: 'Answer', exact: true }).count(), 0)
    await other.goto(new URL('revision/index.html', base).href)
    await other.getByText('Reset revision history', { exact: true }).click()
    await other.getByRole('button', { name: 'Clear revision history', exact: true }).click()
    await page.getByText('This saved set is unavailable on this page.', { exact: true }).waitFor()
    assert.equal(await page.locator('[data-question-id]').count(), 0)
  },

  async test_browser_progress_writes_wait_for_the_origin_lock(page, base) {
    await page.goto(new URL('lessons/compare-quotes/index.html', base).href)
    const other = await page.context().newPage()
    await other.goto(new URL('index.html', base).href)
    await other.evaluate(() => new Promise(ready => {
      window.releaseProgressLock = null
      navigator.locks.request('hk-interior-atlas:progress:v1', () => new Promise(release => {
        window.releaseProgressLock = release
        ready()
      }))
    }))
    try {
      await page.getByRole('button', { name: 'Bookmark lesson', exact: true }).click()
      const whileLocked = await page.evaluate(() => JSON.parse(localStorage.getItem('hk-interior-atlas:progress:v1')))
      assert.deepEqual(whileLocked.bookmarks, [])
    } finally {
      await other.evaluate(() => window.releaseProgressLock())
    }
    await page.getByRole('button', { name: 'Remove bookmark', exact: true }).waitFor()
  },

  async test_mobile_questions_and_topic_filters(page, base) {
    for (const zh of [false, true]) {
      await page.setViewportSize({ width: 375, height: 812 })
      const url = new URL(zh ? 'zh/topics/index.html' : 'topics/index.html', base)
      await page.goto(url.href)
      const toggle = page.getByRole('button', { name: zh ? /^篩選/ : /^Filters/ })
      const clear = page.getByRole('button', { name: zh ? '清除篩選' : 'Clear filters', exact: true })
      const room = page.getByLabel(zh ? '空間' : 'Room', { exact: true })
      const firstRow = page.locator('#interior-anthropometrics-ergonomics')
      const question = firstRow.getByRole('link', {
        name: zh ? '畫新間隔圖之前，要先確認啲乜？' : 'What should we confirm before drawing the new layout?',
      })
      await toggle.waitFor()
      assert.equal(await toggle.getAttribute('aria-expanded'), 'false')
      assert.equal(await room.isVisible(), false)
      assert.equal(await clear.isVisible(), false)
      const box = await question.boundingBox()
      const heading = await firstRow.getByRole('heading').boundingBox()
      assert.ok(box && box.y >= 0 && box.y + box.height <= Math.min(heading.y, 812))
      await question.tap()
      await page.waitForURL(/\/lessons\/brief-and-survey\/index\.html$/)
      await page.goBack()
      await toggle.tap()
      assert.equal(await clear.isVisible(), false)
      await room.selectOption('kitchen')
      await clear.waitFor()
      assert.equal(await question.isVisible(), false)
      await toggle.tap()
      assert.equal(await room.isVisible(), false)
      assert.match(await toggle.innerText(), /\(1\)/)
      await clear.tap()
      await question.waitFor()
      assert.equal(await clear.isVisible(), false)
      assert.equal(new URL(page.url()).searchParams.has('room'), false)
      await page.goBack()
      await clear.waitFor()
      assert.equal(await question.isVisible(), false)
      await page.locator('[data-language-switch]').tap()
      await page.waitForURL(u => u.pathname.includes('/zh/') !== zh && u.searchParams.get('room') === 'kitchen')
      const otherToggle = page.getByRole('button', { name: zh ? /^Filters/ : /^篩選/ })
      await otherToggle.waitFor()
      assert.equal(await otherToggle.getAttribute('aria-expanded'), 'false')
      await otherToggle.tap()
      assert.equal(await page.locator('#filter-room').inputValue(), 'kitchen')
      await page.setViewportSize({ width: 1280, height: 900 })
      assert.equal(await otherToggle.isVisible(), false)
      assert.equal(await page.locator('#filter-room').isVisible(), true)
      await page.getByRole('button', { name: zh ? 'Clear filters' : '清除篩選', exact: true }).click()
      await firstRow.getByRole('link', { name: zh ? 'Brief and measured survey' : '確認需求與現場度尺', exact: true }).waitFor()
    }
  },

  async test_mobile_lesson_resume_en(page, base) {
    await mobileLessonResume(page, base, false)
  },

  async test_mobile_home_kitchen_en(page, base) {
    await mobileHomeKitchen(page, base, false)
  },

  async test_mobile_home_kitchen_zh(page, base) {
    await mobileHomeKitchen(page, base, true)
  },

  async test_mobile_lesson_resume_zh(page, base) {
    await mobileLessonResume(page, base, true)
  },

  async test_mobile_switch_language_before_submitting(page, base) {
    const question = 'quote-scope-choice'
    await page.goto(new URL('lessons/compare-quotes/index.html', base).href)
    await page.locator(`[data-practice-question="${question}"]`).tap()
    const card = page.locator(`[data-question-id="${question}"]`)
    await card.waitFor()
    const session = new URL(page.url()).searchParams.get('session')
    assert.ok(session)
    const results = () => page.evaluate(id =>
      JSON.parse(localStorage.getItem('hk-interior-atlas:progress:v1')).sessions[id].results, session)

    const switcher = page.locator('[data-language-switch]')
    for (const [choice, language] of [['cheaper-wins', 'zh-Hant-HK'], ['ask-written-scope', 'en']]) {
      const radio = card.locator(`input[value="${choice}"]`)
      await radio.tap()
      await switcher.tap()
      await page.locator(`html[lang="${language}"] [data-question-id="${question}"]`).waitFor()
      assert.equal(new URL(page.url()).searchParams.get('session'), session)
      assert.ok(await radio.isChecked(), `Selection lost when switching to ${language}`)
      assert.deepEqual(await results(), {})
      assert.equal(await card.locator('[data-study-feedback]').count(), 0)
    }

    const oldLanguageLink = await switcher.getAttribute('href')
    await card.getByRole('button', { name: 'Check answer', exact: true }).tap()
    await card.locator('[data-study-feedback="correct"]').waitFor()
    assert.deepEqual(await results(), { [question]: 'correct' })
    await page.goto(oldLanguageLink)
    await page.locator('[data-question-id="same-scope-recall"]').waitFor()
    assert.deepEqual(await results(), { [question]: 'correct' })
  },

  async test_mobile_practice_header_and_wrong_answer_feedback(page, base) {
    await page.goto(new URL('practise/index.html?scope=lesson&key=compare-quotes&start=quote-scope-choice', base).href)
    const switcher = page.locator('[data-language-switch]')
    const card = page.locator('[data-question-id="quote-scope-choice"]')
    await card.waitFor()
    const choice = card.locator('[value="assume-b-fixed"]')
    await choice.tap()

    async function checkHeader(zh) {
      const title = page.getByRole('heading', { level: 1, name: zh ? /點比較裝修報價/ : /Comparing quotes/ })
      await title.waitFor()
      assert.match(await title.innerText(), zh ? /第 1 ／ 2 題/ : /Question 1 of 2/)
      const menu = page.getByRole('button', { name: zh ? '選單' : 'Menu', exact: true })
      assert.equal(await menu.getAttribute('aria-expanded'), 'false')
      assert.equal(await page.getByRole('search').count(), 0)
      const header = await page.locator('.site-header').boundingBox()
      assert.ok(header.height <= 100)
      const button = await switcher.boundingBox()
      assert.ok(button.y >= 0 && button.y + button.height <= 812 && button.x + button.width <= 375)
      await menu.tap()
      await page.getByRole('search').waitFor()
      await page.getByRole('navigation').getByRole('link', { name: zh ? '首頁' : 'Home', exact: true }).waitFor()
      await page.keyboard.press('Escape')
      assert.equal(await menu.getAttribute('aria-expanded'), 'false')
    }

    await checkHeader(false)
    await switcher.tap()
    await checkHeader(true)
    assert.ok(await choice.isChecked())
    await card.getByRole('button', { name: '核對答案' }).tap()
    const feedback = card.locator('[data-study-feedback="missed"]')
    for (const zh of [true, false]) {
      if (!zh) await switcher.tap()
      await feedback.getByRole('heading', { name: zh ? '答錯' : 'Incorrect', exact: true }).waitFor()
      const headings = feedback.locator('h4')
      assert.deepEqual((await headings.allTextContents()).slice(0, 2),
        zh ? ['你揀嘅答案', '較合適嘅答案'] : ['Your answer', 'Better answer'])
      const explanations = await feedback.locator(':scope > p').allTextContents()
      assert.match(explanations[0], zh ? /包晒嘅實價/ : /fixed, all-inclusive price/)
      assert.match(explanations[1], zh ? /最終收費/ : /final charge/)
      assert.match(explanations[2], zh ? /以書面列清/ : /written connection scope/)
      assert.match(explanations[3], zh ? /共同基礎/ : /common basis/)
      await feedback.getByRole('button', { name: zh ? '下一題' : 'Next question' }).scrollIntoViewIfNeeded()
      const box = await switcher.boundingBox()
      assert.ok(box.y >= 0 && box.y + box.height <= 812)
    }
    await page.setViewportSize({ width: 1280, height: 900 })
    await page.getByRole('heading', { level: 1, name: 'Practise', exact: true }).waitFor()
    await page.getByRole('navigation').waitFor()
    await page.getByRole('search').waitFor()
  },

  async test_mobile_new_lessons_and_practice(page, base) {
    const lessons = [
      ['interior-acoustic-engineering', 'speech-privacy', 'trace-path'],
      ['interior-brand-environmental-graphics', 'wayfinding-at-a-turn', 'mock-up-arrow'],
      ['interior-value-engineering', 'compare-cabinet-alternatives', 'match-scope'],
      ['interior-sustainability-wellness', 'retain-or-replace', 'record-outcome'],
    ]
    for (const zh of [false, true]) {
      const home = new URL(zh ? 'zh/' : './', base)
      const action = name => page.getByRole('button', { name, exact: true })
      for (const [topic, lesson, choice] of lessons) {
        await page.goto(new URL('topics/index.html', home).href)
        await page.locator(`#${topic} [data-topic-lesson]`).tap()
        await waitForPath(page, new URL(`lessons/${lesson}/index.html`, home).pathname)
        await page.getByRole('link', { name: zh ? '練習呢個課題' : 'Practise this lesson', exact: true }).tap()
        await action(zh ? '顯示答案' : 'Reveal answer').tap()
        await action(zh ? '記得' : 'Recalled').tap()
        await action(zh ? '下一題' : 'Next question').tap()
        await page.locator(`input[value="${choice}"]`).tap()
        await action(zh ? '核對答案' : 'Check answer').tap()
        await page.getByRole('heading', { name: zh ? '答啱' : 'Correct', exact: true }).waitFor()
        await action(zh ? '睇結果' : 'View results').tap()
        await page.locator('[data-session-summary]').waitFor()
      }
    }
  },
}

const discoveryNames = Object.keys(tests).slice(0, 6)
const groups = { discovery: discoveryNames, explore: Object.keys(tests).slice(6, 10), records: Object.keys(tests).slice(10, 14), study: Object.keys(tests).slice(14), all: Object.keys(tests) }
const requested = process.argv[2] || 'all'
const names = groups[requested] ?? [requested]
const server = process.env.ATLAS_BASE ? null : await servePreview()
let browser
try {
  const base = new URL(process.env.ATLAS_BASE || `http://127.0.0.1:${server.address().port}/`)
  const nestedBase = server ? new URL('atlas/', base) : base
  browser = await chromium.launch({ executablePath: process.env.CHROME_BINARY || undefined, headless: true })
  for (const name of names) {
    const test = tests[name]
    assert.ok(test, `Unknown journey ${name}`)
    const context = await browser.newContext(name.startsWith('test_mobile_')
      ? { viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 }
      : {})
    const page = await context.newPage()
    page.setDefaultTimeout(4500)
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    try {
      await test(page, base, nestedBase)
      assert.deepEqual(errors, [], 'Unexpected browser error')
      console.log(`PASS ${name}`)
    } catch (error) {
      console.error(`FAIL ${name}: ${error.message}`)
      process.exitCode = 1
    } finally {
      await context.close()
    }
  }
} finally {
  await browser?.close()
  if (server) await new Promise(resolveClose => server.close(resolveClose))
}
