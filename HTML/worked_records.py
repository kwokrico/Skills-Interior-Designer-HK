"""Present the fictional worked records and the two safety decisions."""

from html import escape


QUOTE_LABELS = {
    "included": ("Included", "包括"), "excluded": ("Excluded", "不包括"),
    "owner": ("Owner supply", "業主自購"), "allowance": ("Allowance", "暫列金額"),
}


def local(page, value):
    return escape(value[page.locale])


def comparison(page, record):
    quotes = record["quotes"]
    caption = f'{local(page, record["scope"])} · {escape(quotes[0]["revision"])}'
    headings = "".join(f'<th scope="col">{local(page, quote["label"])}</th>' for quote in quotes)
    rows = []
    for line in record["lines"]:
        prices = line["pricing"]
        cells = []
        for quote in quotes:
            price = prices[quote["id"]]
            status = price["status"]
            cells.append(f'<td><strong class="quote-status quote-{status}">{page.choose(*QUOTE_LABELS[status])}</strong><p>{local(page, price["description"])}</p></td>')
        different = prices[quotes[0]["id"]] != prices[quotes[1]["id"]]
        rows.append(f'''<tr id="quote-{line['id']}" data-quote-line="{'different' if different else 'shared'}">
          <th scope="row"><span>{local(page, line['label'])}</span><details><summary>{page.choose('What to clarify', '要問清楚嘅事項')}</summary>
          <p>{local(page, line['clarification'])}</p></details></th>{''.join(cells)}</tr>''')
    return f'''<div class="worked-record" data-quote-comparison>
      <label class="quote-toggle" data-quote-toggle hidden><input type="checkbox" autocomplete="off" data-differences>{page.choose('Show differences only', '只睇差異')}</label>
      <table class="quote-table"><caption>{caption}</caption>
        <thead><tr><th scope="col">{page.choose('Scope item', '工程項目')}</th>{headings}</tr></thead>
        <tbody>{''.join(rows)}</tbody></table></div>'''


def snag_fields(page, record):
    labels = (("location", "Location", "位置"), ("observation", "Observation", "觀察結果"),
              ("action_owner", "Action owner", "跟進人"), ("evidence", "Evidence to keep", "要保留嘅證明"),
              ("recheck", "Recheck", "覆驗"), ("status", "Status", "狀態"))
    facts = "".join(f'<div><dt>{page.choose(en, zh)}</dt><dd>{local(page, record["fields"][key])}</dd></div>'
                    for key, en, zh in labels)
    return f'<dl class="record-fields snag-fields">{facts}</dl>'


def checklist(page, record):
    groups = []
    for room in record["rooms"]:
        name = local(page, page.catalogue.rooms[room["id"]]["label"])
        checks = "".join(f'''<label class="checklist-item"><input type="checkbox" autocomplete="off" value="{room['id']}-{check['id']}">
          <span>{local(page, check['label'])}</span></label>''' for check in room["checks"])
        groups.append(f'<fieldset><legend>{name}</legend>{checks}</fieldset>')
    snag = page.catalogue.records[record["snag_id"]]
    snag_href = page.href("record", snag["id"])
    progress = page.choose("{checked} of {total} checked", "已查看 {checked} ／ {total} 項")
    return f'''<p class="record-limit">{local(page, record['limit'])}</p>
      <form class="handover-checklist" data-handover-checklist data-progress="{progress}" autocomplete="off">
        <div class="checklist-controls"><p>{page.choose('Checks last for this visit.', '勾選只喺今次瀏覽有效。')}</p><output data-check-count aria-live="polite"></output></div>
        <div class="checklist-grid">{''.join(groups)}</div>
      </form>
      <details class="lesson-detail inline-snag"><summary>{page.choose('View sample snag S-01', '睇執漏示例 S-01')}</summary>
        {snag_fields(page, snag)}
        <a href="{snag_href}">{page.choose('Open the full snag record', '睇完整執漏記錄')}</a></details>'''


RECORD_RENDERERS = {"comparison": comparison, "checklist": checklist, "snag": snag_fields}


def render_record(page, record):
    body = RECORD_RENDERERS[record["kind"]](page, record)
    teaching = page.choose("Fictional teaching example", "虛構教學示例")
    lesson = page.catalogue.lessons[record["lesson_id"]]
    return f'''<p class="teaching-label">{teaching}</p>{body}
      <section class="record-references"><h2>{page.choose('Lesson and sources', '課題及來源')}</h2>
        {page.lesson_link(lesson)}{page.citations(record['source_ids'])}</section>'''


def has_case_outcomes(question):
    return "case_outcome" in question


def safety_cases(page, questions):
    cases = []
    for question in questions:
        if not has_case_outcomes(question):
            continue
        content = question["content"][page.locale]
        prompt = escape(content["prompt"])
        options = []
        panels = []
        fallbacks = []
        for choice in question["choices"]:
            identifier = choice["id"]
            response = content["choices"][identifier]
            label = escape(response["label"])
            options.append(f'<label class="checklist-item"><input type="radio" name="case-choice" value="{identifier}" required><span>{label}</span></label>')
            if choice["outcome"] == "halt":
                heading = page.choose("Stop and refer", "暫停及轉介")
            else:
                heading = page.choose("Ask for the missing evidence", "先補查驗證明")
            feedback = f'''<p>{escape(response['feedback'])}</p><p>{escape(response['next_step'])}</p>
                  {page.citations([choice['source_id']])}'''
            panels.append(f'''<article class="case-result outcome-{choice['outcome']}" data-case-result="{identifier}" hidden>
              <h3 tabindex="-1">{heading}</h3>{feedback}
              <div class="case-result-actions"><a href="#main-content">{page.choose('Return to lesson', '返回課題')}</a>
              <button type="button" class="clear-filters" data-case-reset>{page.choose('Try another choice', '試另一個選項')}</button></div></article>''')
            fallbacks.append(f'<details class="lesson-detail"><summary>{label}</summary><h3>{heading}</h3>{feedback}</details>')
        cases.append(f'''<section class="safety-case" id="{question['id']}" data-safety-case>
          <form data-safety-form hidden><fieldset><legend>{prompt}</legend>{''.join(options)}</fieldset>
            <button class="button" type="submit">{page.choose('Check decision', '查看決定')}</button></form>
          {''.join(panels)}<noscript><p>{prompt}</p>{''.join(fallbacks)}</noscript></section>''')
    return "".join(cases)
