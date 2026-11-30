"""Bilingual HTML pages and relative navigation for the review site."""

from dataclasses import dataclass, field, replace
from html import escape
import json
from pathlib import PurePosixPath
from posixpath import relpath

from catalogue import Catalogue, LOCALES, public_source
from study_pages import practice_href, study_mount
from visuals import home_floor_plan, render_explore, view_href
from worked_records import has_case_outcomes, render_record, safety_cases


ROUTES = {
    "home": ("", "Home", "首頁"),
    "topics": ("topics", "By topic", "按主題"),
    "stages": ("stages", "By renovation stage", "按裝修階段"),
    "explore": ("explore", "Explore", "圖解"),
    "practise": ("practise", "Practise", "練習"),
    "reference": ("reference", "Reference", "參考資料"),
    "revision": ("revision", "My revision", "我的溫習"),
    "search": ("search", "Search", "搜尋"),
    "lesson": ("lessons", "Lesson", "課題"),
    "stage": ("stages", "Stage", "階段"),
    "record": ("records", "Worked record", "工程記錄示例"),
}
COVERAGE = {
    "lesson-available": ("Lesson available", "已有課題"),
    "reviewed-reading": ("Reviewed reading", "已核對參考資料"),
    "planned": ("Planned", "規劃中"),
}
SOURCE_TYPES = {
    "statutory-requirement": ("Statutory requirement", "法定要求"),
    "official-guidance": ("Official guidance", "官方指引"),
    "estate-or-lease": ("Estate or lease condition", "屋苑或租契條件"),
    "project-contract": ("Project contract", "工程合約"),
    "manufacturer-evidence": ("Manufacturer evidence", "廠方資料"),
    "industry-guidance": ("Industry guidance", "業界指引"),
    "educational-reference": ("Educational reference", "教學參考"),
    "field-commentary": ("Field commentary", "工地經驗分享"),
}
PROJECT_TYPES = {
    "residential": ("Residential", "住宅"), "workplace": ("Workplace", "辦公空間"),
    "retail": ("Retail", "零售"), "hospitality": ("Hospitality", "酒店及餐飲"),
    "mixed-use": ("Mixed-use", "綜合用途"),
}
SOURCE_EDITIONS_ZH = {
    "Repository reference": "技能庫參考版本",
    "Departmental FAQ": "部門常見問題",
    "Departmental guidance page": "部門指引頁面",
    "Repository edition of 裝修業界攻略": "技能庫收錄版《裝修業界攻略》",
    "Scheme overview": "計劃概覽",
}


def localized_path(locale: str, route: str, item_id: str | None = None) -> PurePosixPath:
    path = PurePosixPath("zh" if locale == "zh-Hant-HK" else "", ROUTES[route][0])
    return path / item_id / "index.html" if item_id else path / "index.html"


def anchor(href: str, label: str, *, classes: str = "", attributes: str = "") -> str:
    attrs = f' class="{escape(classes)}"' if classes else ""
    return f'<a href="{escape(href)}"{attrs}{attributes}>{escape(label)}</a>'


def items(values, *, classes: str = "") -> str:
    content = "".join(f"<li>{value}</li>" for value in values)
    return f'<ul class="{classes}">{content}</ul>' if content else ""


@dataclass(frozen=True)
class Page:
    catalogue: Catalogue
    locale: str
    route: str
    item_id: str | None = None
    cited_sources: set[str] = field(default_factory=set, compare=False)

    @property
    def path(self) -> PurePosixPath:
        return localized_path(self.locale, self.route, self.item_id)

    def choose(self, english: str, chinese: str) -> str:
        return english if self.locale == "en" else chinese

    def label(self, record: dict) -> str:
        return record["label"][self.locale]

    def title(self, route: str) -> str:
        return self.choose(*ROUTES[route][1:])

    def href(self, route: str, item_id: str | None = None, *, section: str = "", locale: str | None = None) -> str:
        path = relpath(localized_path(locale or self.locale, route, item_id).as_posix(), self.path.parent.as_posix())
        return f"{path}#{section}" if section else path

    def asset(self, name: str) -> str:
        return relpath(f"assets/{name}", self.path.parent.as_posix())

    def lesson_link(self, lesson: dict) -> str:
        return anchor(self.href("lesson", lesson["id"]), lesson["content"][self.locale]["title"])

    def stage_link(self, stage: dict) -> str:
        return anchor(self.href("stage", stage["id"]), self.label(stage))

    def source_link(self, identifier: str) -> str:
        source = self.catalogue.sources[identifier]
        self.cited_sources.add(identifier)
        return anchor(self.href("reference", section=f"source-{identifier}"), source["title"][self.locale],
                      attributes=f' data-source-id="{identifier}"')

    def citations(self, ids: list[str]) -> str:
        return items((self.source_link(identifier) for identifier in ids), classes="source-links")

    def lessons_for_topic(self, identifier: str):
        return [lesson for lesson in self.catalogue.lessons.values() if lesson["topic_id"] == identifier or identifier in lesson.get("related_topic_ids", [])]

    def lessons_with(self, key: str, identifier: str):
        return [lesson for lesson in self.catalogue.lessons.values() if identifier in lesson.get(key, [])]


def heading(title: str, intro: str = "") -> str:
    summary = f'<p class="standfirst">{escape(intro)}</p>' if intro else ""
    return f'<header class="page-heading"><h1>{escape(title)}</h1>{summary}</header>'


def search_fields(page: Page, field: str) -> str:
    label = page.choose("Search lessons, terms and sources", "搜尋課題、術語及來源")
    prompt = page.choose("Try false ceiling or RCP", "例如：假天花、RCP")
    return f'''<label for="{field}">{label}</label>
      <div class="search-input"><input id="{field}" name="q" type="search" placeholder="{prompt}">
      <button type="submit">{page.title('search')}</button></div>'''


def filters(page: Page, *, include_stage: bool) -> str:
    catalogue = page.catalogue
    topic_options = [(key, page.label(topic)) for key, topic in catalogue.topics.items()]
    topic_options.append(("maintenance", page.choose("Maintenance", "保養")))
    controls = [
        ("topic", page.choose("Topic", "主題"), topic_options),
        ("room", page.choose("Room", "空間"), [(key, page.label(room)) for key, room in catalogue.rooms.items()]),
        ("project_type", page.choose("Project type", "工程類別"), [(key, page.choose(*labels)) for key, labels in PROJECT_TYPES.items()]),
        ("coverage", page.choose("Coverage", "收錄狀況"), [(key, page.choose(*labels)) for key, labels in COVERAGE.items()]),
    ]
    if include_stage:
        controls.insert(1, ("stage", page.choose("Renovation stage", "裝修階段"), [(key, page.label(stage)) for key, stage in catalogue.stages.items()]))
    markup = []
    for key, label, options in controls:
        option_html = "".join(f'<option value="{escape(value)}">{escape(text)}</option>' for value, text in options)
        markup.append(f'''<div class="filter"><label for="filter-{key}">{label}</label>
          <select id="filter-{key}" name="{key}"><option value="">{page.choose('All', '全部')}</option>{option_html}</select></div>''')
    fields = "".join(markup)
    clear = page.choose("Clear filters", "清除篩選")
    if page.route == "topics":
        toggle = page.choose("Filters", "篩選")
        return f'''<div class="filters">
          <button type="button" class="topic-filter-toggle" aria-expanded="false" aria-controls="topic-filter-fields">{toggle}<span data-filter-count></span></button>
          <div class="topic-filter-fields" id="topic-filter-fields">{fields}</div>
          <button type="button" class="clear-filters" data-clear-filters hidden>{clear}</button></div>'''
    return f'<div class="filters">{fields}<button type="button" class="clear-filters" data-clear-filters>{clear}</button></div>'


def layout(page: Page, title: str, content: str) -> str:
    brand = page.choose("Hong Kong Interior Design", "香港室內設計")
    atlas = page.choose("Revision Atlas", "溫習圖集")
    other = page.choose("zh-Hant-HK", "en")
    other_label = page.choose("繁體中文", "English")
    other_url = relpath(localized_path(other, page.route, page.item_id).as_posix(), page.path.parent.as_posix())
    nav = []
    for route in ("home", "topics", "stages", "explore", "practise", "reference", "revision"):
        current = ' aria-current="page"' if page.route == route or {"stage": "stages", "record": "reference"}.get(page.route) == route else ""
        nav.append(anchor(page.href(route), page.title(route), attributes=current))
    browser_title = f"{brand} {atlas}" if page.route == "home" else f"{title} | {brand} {atlas}"
    visual_styles = f'<link rel="stylesheet" href="{page.asset("diagrams/atlas-diagrams.css")}">' if page.route in {"home", "explore", "practise"} else ""
    visual_script = f'<script type="module" src="{page.asset("explore.mjs")}"></script>' if page.route in {"explore", "lesson", "record"} else ""
    study_script = f'<script type="module" src="{page.asset("study.mjs")}"></script>' if page.route in {"home", "lesson", "practise", "revision"} else ""
    return f'''<!doctype html>
<html lang="{page.locale}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(browser_title)}</title>
  <link rel="stylesheet" href="{page.asset('atlas.css')}">
  {visual_styles}
  <script type="module" src="{page.asset('discovery.mjs')}"></script>
  {visual_script}
  {study_script}
</head>
<body class="page-{page.route}">
  <a class="skip-link" href="#main-content">{page.choose('Skip to content', '跳至內容')}</a>
  <header class="site-header">
    <div class="frame masthead">
      <a class="brand" href="{page.href('home')}"><strong>{brand}</strong><span>{atlas}</span></a>
      <form class="search-form search-form-compact" action="{page.href('search')}" role="search" aria-label="{page.choose('Site search', '全站搜尋')}">
        {search_fields(page, 'site-query')}
      </form>
      {anchor(other_url, other_label, classes='language-switch', attributes=f' lang="{other}" hreflang="{other}" data-language-switch')}
    </div>
    <nav class="frame primary-nav" aria-label="{page.choose('Main navigation', '主要導覽')}">{items(nav)}</nav>
  </header>
  <main id="main-content" class="frame main-content" tabindex="-1">{content}</main>
  {source_dialog(page)}
  <footer class="site-footer"><div class="frame">{page.choose('Hong Kong renovation learning material', '香港裝修學習資料')}
    {anchor(page.href('reference'), page.title('reference'))}</div></footer>
</body>
</html>
'''


def home(page: Page) -> str:
    catalogue = page.catalogue
    brand = page.choose("Hong Kong Interior Design Revision Atlas", "香港室內設計溫習圖集")
    intro = page.choose("Learn what to look for, what to ask and which records matter in a Hong Kong renovation.", "由設計到交收，了解香港裝修要睇啲乜、問邊個，同埋要留低咩記錄。")
    routes = []
    for route, text, colour in (
        ("topics", page.choose("Find a question about layouts, lighting, quotes or the work itself.", "按平面、燈光、報價或施工問題搵課題。"), "violet"),
        ("stages", page.choose("Follow the job from the first site measure to handover and defects.", "由第一次度尺，跟住工序讀到交收同執漏。"), "sage"),
    ):
        routes.append(f'''<a class="route-card route-{colour}" href="{page.href(route)}">
          <strong>{page.title(route)}</strong><span>{text}</span><span class="route-arrow" aria-hidden="true">↗</span></a>''')
    rooms = items((anchor(view_href(page, "flat-plan", room["id"]), page.label(room)) for room in catalogue.rooms.values()), classes="room-links")
    first = next(iter(catalogue.lessons.values()))
    return f'''{study_mount(page)}<div class="home-grid">
      <section class="home-intro" aria-labelledby="home-title">
        <h1 id="home-title">{brand}</h1><p class="standfirst">{intro}</p>
        <div class="route-grid">{''.join(routes)}</div>
      </section>
      <section class="case-panel" aria-labelledby="case-heading">
        <h2 id="case-heading">{page.label(catalogue.case)}</h2>
        <p class="case-intro">{page.choose('Follow one fictional Hong Kong renovation from the first measure through handover.', '跟住一個虛構香港住宅案例，由第一次度尺一路讀到交收。')}</p>
        <p class="room-prompt">{page.choose('Choose a room to find a lesson.', '揀一個空間，睇相關課題。')}</p>
        {rooms}
        {home_floor_plan(page)}
        {anchor(page.href('lesson', first['id']), page.choose('Start the flat case', '由案例第一課開始'), classes='button button-case')}
      </section>
    </div>
    <section class="home-library" aria-labelledby="home-library-heading">
      <div><h2 id="home-library-heading">{page.choose('The renovation library', '裝修資料庫')}</h2>
      <p>{page.choose('Look up Hong Kong trade terms, the sources behind the lessons and the records used in the case.', '查閱香港裝修術語、課題來源同案例用到嘅記錄。')}</p></div>
      {anchor(page.href('reference'), page.choose('Browse the reference library', '瀏覽參考資料'), classes='text-link')}
    </section>'''


def topics(page: Page) -> str:
    groups = []
    for group in page.catalogue.groups.values():
        rows = []
        for topic in page.catalogue.topics.values():
            if topic["group_id"] != group["id"]:
                continue
            identifier = topic["id"]
            coverage = topic["coverage"]
            lessons = page.lessons_for_topic(identifier)
            topic_context = topic_facets(topic)
            lesson_contexts = [lesson_facets(page, lesson) | {"topic": topic_context["topic"]} for lesson in lessons]
            lesson_links = []
            for lesson, context in zip(lessons, lesson_contexts):
                copy = lesson["content"][page.locale]
                href = escape(page.href("lesson", lesson["id"]))
                lesson_links.append(f'''<a href="{href}" data-topic-lesson="{escape(json.dumps(context))}">
                  <span class="topic-lesson-title">{escape(copy['title'])}</span><span class="topic-lesson-question">{escape(copy['question'])}</span></a>''')
            links = items(lesson_links, classes="lesson-links")
            facets = [*lesson_contexts, topic_context]
            practice = anchor(practice_href(page, "topic", identifier), page.choose("Practise this topic", "練習呢個主題"), classes="topic-practice") if lessons else ""
            rows.append(f'''<article class="topic-row" id="{identifier}" data-topic-facets="{escape(json.dumps(facets))}">
              <div class="topic-heading"><h3>{escape(page.label(topic))}</h3><span class="coverage status-{coverage}">{page.choose(*COVERAGE[coverage])}</span></div>
              <p>{escape(topic['question'][page.locale])}</p>{links}{practice}{page.citations(topic.get('reading_source_ids', []))}
            </article>''')
        groups.append(f'''<section class="topic-group" id="group-{group['id']}" data-topic-group>
          <h2>{escape(page.label(group))}</h2><div class="topic-rows">{''.join(rows)}</div></section>''')
    intro = heading(page.title("topics"), page.choose("Start with the question you have. Coverage labels show what you can study now.", "由你想問嘅問題開始。標記會話你知而家有咩課題同參考資料。"))
    none = page.choose("No topics match these filters.", "搵唔到符合篩選條件嘅主題。")
    return f'''{intro}<form class="topic-filters" data-topic-filters hidden>{filters(page, include_stage=False)}</form>
      <p class="filter-status" data-topic-status role="status" data-empty-message="{none}"></p>{''.join(groups)}'''


def stages(page: Page) -> str:
    cards = []
    for number, stage in enumerate(page.catalogue.stages.values(), 1):
        title = page.label(stage)
        decision = stage["content"][page.locale]["decision"]
        count = len(page.lessons_with("stage_ids", stage["id"]))
        count_label = page.choose(f"{count} {'lesson' if count == 1 else 'lessons'}", f"{count} 個課題")
        cards.append(f'''<li class="stage-card"><span class="stage-number">{number:02d}</span>
          <div><h2>{anchor(page.href('stage', stage['id']), title)}</h2><p>{escape(decision)}</p></div>
          <span class="stage-count">{count_label}</span></li>''')
    return heading(page.title("stages"), page.choose("See what to decide, who to speak to and what to keep at each step of a renovation.", "按裝修階段了解要決定嘅事項、要搵邊個，同埋要保留咩記錄。")) + f'<ol class="stage-list">{"".join(cards)}</ol>'


def stage(page: Page) -> str:
    record = page.catalogue.stages[page.item_id]
    content = record["content"][page.locale]
    fields = (
        ("decision", page.choose("What to decide", "要決定嘅事")),
        ("roles", page.choose("Who is involved", "參與人士")),
        ("records", page.choose("Useful records", "要留低嘅記錄")),
        ("omissions", page.choose("What often gets missed", "容易漏嘅事項")),
        ("next_step", page.choose("Next step", "下一步")),
    )
    facts = "".join(f"<div><dt>{label}</dt><dd>{escape(content[key])}</dd></div>" for key, label in fields)
    timeline = ""
    if page.item_id == "build-and-inspect":
        timeline = anchor(view_href(page, "trade-timeline", "services"), page.choose("Trade timeline", "裝修工序"), classes="button")
    related = page.lessons_with("stage_ids", page.item_id)
    practice = anchor(practice_href(page, "stage", page.item_id), page.choose("Practise this stage", "練習呢個階段"), classes="topic-practice") if related else ""
    return f'''<div class="breadcrumbs">{anchor(page.href('stages'), page.title('stages'))}</div>
      {heading(page.label(record))}<div class="reading-grid"><section>
      <dl class="record-fields">{facts}</dl>{timeline}</section><aside class="reading-aside">
      <h2>{page.choose('Lessons at this stage', '呢個階段嘅課題')}</h2>{items(map(page.lesson_link, related), classes='lesson-links')}{practice}
      <h2>{page.choose('Sources', '來源')}</h2>{page.citations(record.get('source_ids', []))}</aside></div>'''


def lesson(page: Page) -> str:
    catalogue = page.catalogue
    record = catalogue.lessons[page.item_id]
    content = record["content"][page.locale]
    citations = record.get("citations", {})
    topic_ids = (record["topic_id"], *record.get("related_topic_ids", []))
    topic_links = items((anchor(page.href("topics", section=identifier), page.label(catalogue.topics[identifier])) for identifier in topic_ids), classes="lesson-links")
    stage_links = items((page.stage_link(catalogue.stages[identifier]) for identifier in record["stage_ids"]), classes="lesson-links")
    room_links = items((anchor(view_href(page, "flat-plan", identifier), page.label(catalogue.rooms[identifier])) for identifier in record["room_ids"]), classes="lesson-links")
    glossary_links = items((anchor(page.href("reference", section=f"term-{identifier}"), catalogue.terms[identifier]["content"][page.locale]["label"]) for identifier in record.get("term_ids", [])), classes="lesson-links")
    questions = [question for question in catalogue.questions.values() if question["lesson_id"] == page.item_id]
    prompts = [anchor(practice_href(page, "lesson", page.item_id, start=question["id"]), question["content"][page.locale]["prompt"],
                      attributes=f' data-practice-question="{question["id"]}"') for question in questions if not has_case_outcomes(question)]
    practice = anchor(practice_href(page, "lesson", page.item_id), page.choose("Practise this lesson", "練習呢個課題"), attributes=" data-lesson-practice")
    example_links = []
    for entry in catalogue.records.values():
        if entry["lesson_id"] == page.item_id or entry["id"] in record.get("example_refs", []):
            href = page.href("record", entry["id"])
            if page.item_id == "compare-quotes" and entry["id"] == "quote-comparison":
                href += "?differences=1"
            example_links.append(anchor(href, page.label(entry)))
    examples = items(example_links, classes="lesson-links")
    return f'''<div class="breadcrumbs">{anchor(page.href('topics', section=record['topic_id']), page.label(catalogue.topics[record['topic_id']]))}</div>
      {heading(content['title'], content['question'])}{study_mount(page)}
      <div class="reading-grid"><article class="lesson-copy">
        <p class="lesson-answer">{escape(content['answer'])}</p>{page.citations(citations.get('answer', []))}
        <section class="example"><h2>{page.choose('In the compact flat', '小單位案例')}</h2><p>{escape(content['example'])}</p>{examples}</section>
        <section class="ask"><h2>{page.choose('What to ask', '可以點問')}</h2><p>{escape(content['ask'])}</p></section>
        <details class="lesson-detail"><summary>{page.choose('Technical detail and limits', '技術細節及適用範圍')}</summary>
          <p>{escape(content['detail'])}</p>{page.citations(citations.get('detail', []))}
          <p>{escape(content['caveat'])}</p>{page.citations(citations.get('caveat', []))}</details>
        <section id="practice" class="lesson-check"><h2>{page.choose('Check your understanding', '試答溫習題')}</h2>
          <div class="study-actions">{practice}</div>{items(prompts, classes='prompt-list')}{safety_cases(page, questions)}</section>
      </article><aside class="reading-aside">
        <h2>{page.title('topics')}</h2>{topic_links}
        <h2>{page.title('stages')}</h2>{stage_links}
        <h2>{page.choose('Rooms', '空間')}</h2>{room_links}
        <h2>{page.choose('Glossary', '術語')}</h2>{glossary_links}
      </aside></div>'''


def source_metadata(page: Page, source: dict) -> str:
    source = public_source(source)
    fields = [(page.choose("Issuer", "發布機構"), source["issuer"][page.locale]),
              (page.choose("Type", "類別"), page.choose(*SOURCE_TYPES[source["type"]]))]
    if source.get("edition"):
        edition = source["edition"]
        fields.append((page.choose("Edition", "版本"), page.choose(edition, SOURCE_EDITIONS_ZH.get(edition, edition))))
    if source.get("date"):
        fields.append((page.choose("Date", "日期"), source["date"]))
    fields.append((page.choose("Section", "章節"), source["locator"][page.locale]))
    if "verified_date" in source:
        fields.append((page.choose("Checked on", "核對日期"), source["verified_date"]))
    if "applicability" in source:
        fields.append((page.choose("Applicability", "適用範圍"), source["applicability"][page.locale]))
    metadata = "".join(f"<div><dt>{label}</dt><dd>{escape(value)}</dd></div>" for label, value in fields)
    external = anchor(source["url"], page.choose("Open published source", "開啟公開來源"), classes="text-link") if source.get("url") else ""
    return f'<dl class="source-metadata">{metadata}</dl>{external}'


def source_dialog(page: Page) -> str:
    if not page.cited_sources:
        return ""
    templates = []
    for identifier in sorted(page.cited_sources):
        source = page.catalogue.sources[identifier]
        for locale in (LOCALES if page.route == "practise" else (page.locale,)):
            localized_page = replace(page, locale=locale)
            title = escape(source["title"][locale])
            template_id = f"disclosure-{identifier}-{locale}" if page.route == "practise" else f"disclosure-{identifier}"
            close_label = localized_page.choose("Close source", "關閉來源")
            templates.append(f'<template id="{template_id}" data-title="{title}" data-locale="{locale}" data-close="{close_label}">{source_metadata(localized_page, source)}</template>')
    close = page.choose("Close source", "關閉來源")
    return f'''<dialog id="source-dialog" class="source-dialog" aria-labelledby="source-title">
      <div class="dialog-heading"><h2 id="source-title" tabindex="-1"></h2>
        <form method="dialog"><button type="submit">{close}</button></form></div>
      <div data-source-body></div>
    </dialog>{''.join(templates)}'''


def reference(page: Page) -> str:
    terms = []
    for term in page.catalogue.terms.values():
        identifier = term["id"]
        content = term["content"][page.locale]
        uses = items(map(page.lesson_link, page.lessons_with("term_ids", identifier)), classes="lesson-links")
        terms.append(f'''<article class="reference-item" id="term-{identifier}"><h3>{escape(content['label'])}</h3>
          <p>{escape(content['definition'])}</p>{uses}{page.citations(term['source_ids'])}</article>''')

    sources = []
    for source in page.catalogue.sources.values():
        identifier = source["id"]
        links = [page.lesson_link(lesson) for lesson in page.lessons_with("source_ids", identifier)]
        links.extend(page.stage_link(stage) for stage in page.catalogue.stages.values() if identifier in stage.get("source_ids", []))
        links.extend(anchor(f"#term-{term['id']}", term["content"][page.locale]["label"])
                     for term in page.catalogue.terms.values() if identifier in term["source_ids"])
        links.extend(anchor(page.href("topics", section=topic["id"]), page.label(topic))
                     for topic in page.catalogue.topics.values() if identifier in topic.get("reading_source_ids", []))
        uses = items(links, classes="lesson-links")
        sources.append(f'''<article class="reference-item" id="source-{identifier}"><h3>{escape(source['title'][page.locale])}</h3>
          {source_metadata(page, source)}{uses}</article>''')

    records = []
    for document in page.catalogue.case["documents"]:
        identifier = document["id"]
        worked = page.catalogue.records.get(identifier)
        if worked:
            record_label = anchor(page.href("record", identifier), page.label(worked))
            description = f'<p>{escape(worked["description"][page.locale])}</p>'
            related = [page.catalogue.lessons[worked["lesson_id"]]]
        else:
            record_label = escape(page.label(document))
            description = ""
            related = page.lessons_with("example_refs", identifier)
        uses = items(map(page.lesson_link, related), classes="lesson-links")
        records.append(f'<article class="reference-item" id="record-{identifier}"><h3>{record_label}</h3>{description}{uses}</article>')

    sections = (("glossary", page.choose("Glossary", "術語"), terms),
                ("sources", page.choose("Source library", "來源資料庫"), sources),
                ("case-records", page.choose("Fictional case records", "虛構案例記錄"), records))
    navigation = items((anchor(f"#{key}", title) for key, title, _ in sections), classes="section-links")
    blocks = "".join(f'<section class="reference-section" id="{key}"><h2>{title}</h2><div class="reference-grid">{"".join(entries)}</div></section>' for key, title, entries in sections)
    return heading(page.title("reference"), page.choose("Look up terms, check the evidence behind a lesson and locate the flat’s project records.", "查術語、睇課題依據，同埋搵返小單位案例提到嘅工程記錄。")) + navigation + blocks


def explore(page: Page) -> str:
    intro = page.choose("Explore one fictional Hong Kong flat through its rooms, drawings and renovation sequence.", "由空間、圖則同工序，認識一個虛構香港小單位。")
    return heading(page.title("explore"), intro) + render_explore(page)


def worked_record(page: Page) -> str:
    record = page.catalogue.records[page.item_id]
    reference_link = anchor(page.href("reference", section="case-records"), page.choose("Case records", "案例記錄"))
    return (f'<div class="breadcrumbs">{reference_link}</div>'
            + heading(page.label(record), record["description"][page.locale]) + render_record(page, record))


def practise(page: Page) -> str:
    return heading(page.title("practise")) + study_mount(page)


def revision(page: Page) -> str:
    return heading(page.title("revision")) + study_mount(page)


def topic_facets(topic: dict) -> dict:
    return {"topic": [topic["id"], *topic.get("tags", [])], "project_type": topic.get("project_types", []),
            "coverage": [topic["coverage"]]}


def lesson_facets(page: Page, lesson: dict) -> dict:
    topics = [lesson["topic_id"], *lesson.get("related_topic_ids", [])]
    tags = [tag for identifier in topics for tag in page.catalogue.topics[identifier].get("tags", [])]
    return {"topic": [*topics, *tags], "stage": lesson["stage_ids"], "room": lesson["room_ids"],
            "project_type": lesson.get("project_types", []), "coverage": ["lesson-available"]}


def search_index(page: Page) -> list[dict]:
    catalogue = page.catalogue
    entries = []
    for lesson in catalogue.lessons.values():
        info = lesson["content"][page.locale]
        aliases = [translation[key] for translation in lesson["content"].values() for key in ("title", "question")]
        for identifier in lesson.get("term_ids", []):
            for translation in catalogue.terms[identifier]["content"].values():
                aliases.extend((translation["label"], *translation["aliases"]))
        entries.append({"kind": "lesson", "id": lesson["id"], "label": info["title"], "summary": info["question"],
                        "href": page.href("lesson", lesson["id"]), "aliases": aliases, "facets": [lesson_facets(page, lesson)]})
    for term in catalogue.terms.values():
        info = term["content"][page.locale]
        aliases = [text for translation in term["content"].values() for text in (translation["label"], *translation["aliases"])]
        facets = [lesson_facets(page, lesson) for lesson in page.lessons_with("term_ids", term["id"])]
        entries.append({"kind": "term", "id": term["id"], "label": info["label"], "summary": info["definition"],
                        "href": page.href("reference", section=f"term-{term['id']}"), "aliases": aliases, "facets": facets})
    for source in catalogue.sources.values():
        identifier = source["id"]
        terms = [term for term in catalogue.terms.values() if identifier in term["source_ids"]]
        term_ids = {term["id"] for term in terms}
        lessons = [lesson for lesson in catalogue.lessons.values()
                   if identifier in lesson["source_ids"] or term_ids.intersection(lesson.get("term_ids", []))]
        facets = [lesson_facets(page, lesson) for lesson in lessons]
        facets.extend({"stage": [stage["id"]]} for stage in catalogue.stages.values() if identifier in stage.get("source_ids", []))
        facets.extend(topic_facets(topic) for topic in catalogue.topics.values() if identifier in topic.get("reading_source_ids", []))
        aliases = [*source["title"].values(), *source["issuer"].values(), *source["locator"].values()]
        for term in terms:
            for translation in term["content"].values():
                aliases.extend((translation["label"], *translation["aliases"]))
        entries.append({"kind": "source", "id": identifier, "label": source["title"][page.locale], "summary": source["issuer"][page.locale],
                        "href": page.href("reference", section=f"source-{identifier}"), "aliases": list(dict.fromkeys(aliases)), "facets": facets})
    return entries


def search(page: Page) -> str:
    encoded = json.dumps(search_index(page), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    group_labels = (("lesson", page.choose("Lessons", "課題")), ("term", page.choose("Glossary terms", "術語")),
                    ("source", page.choose("Sources", "來源")))
    groups = "".join(f'<section data-result-group="{kind}" hidden><h2>{label}</h2><ul class="result-list"></ul></section>'
                     for kind, label in group_labels)
    none = page.choose("No results match your search.", "搵唔到符合條件嘅結果。")
    fallback = page.choose("Browse the indexes while search is unavailable.", "搜尋未能使用時，可以瀏覽索引。")
    return f'''{heading(page.title('search'))}
    <form class="search-form full-search" action="{page.href('search')}" role="search" aria-label="{page.choose('Atlas search', '圖集搜尋')}" data-atlas-search>
      {search_fields(page, 'search-query')}{filters(page, include_stage=True)}
    </form>
    <p class="filter-status" role="status" data-search-status data-empty-message="{none}"></p>
    <noscript><p>{fallback} {anchor(page.href('topics'), page.title('topics'))} · {anchor(page.href('reference'), page.title('reference'))}</p></noscript>
    <div id="search-results" class="search-results">{groups}</div>
    <script type="application/json" id="search-index">{encoded}</script>'''


PAGE_RENDERERS = {"home": home, "topics": topics, "stages": stages, "stage": stage, "lesson": lesson,
                  "reference": reference, "explore": explore, "practise": practise, "revision": revision, "search": search, "record": worked_record}


def generate_pages(catalogue: Catalogue) -> dict[PurePosixPath, str]:
    result = {}
    for locale in LOCALES:
        for route, renderer in PAGE_RENDERERS.items():
            records = {"lesson": catalogue.lessons, "stage": catalogue.stages, "record": catalogue.records}.get(route, {None: {}})
            for identifier, record in records.items():
                page = Page(catalogue, locale, route, identifier)
                title = page.title(route)
                if route == "lesson":
                    title = record["content"][locale]["title"]
                elif route in {"stage", "record"}:
                    title = page.label(record)
                result[page.path] = layout(page, title, renderer(page))
    return result
