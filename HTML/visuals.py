"""Render the original visual lessons and their equivalent text controls."""

from html import escape
from urllib.parse import urlencode


def view_href(page, view_id, selection=None, *, hotspot=None):
    params = {"view": view_id}
    if selection:
        params["selection"] = selection
    if hotspot:
        params["hotspot"] = hotspot
    return f"{page.href('explore')}?{urlencode(params)}#{view_id}"


def view_link(page, view_id, label, *, selection=None, classes="", attributes="", hotspot=None):
    href = escape(view_href(page, view_id, selection, hotspot=hotspot))
    return f'<a href="{href}" class="{classes}"{attributes}>{escape(label)}</a>'


def text(page, record, key):
    return escape(record[key][page.locale])


def panel_id(view_id, selection):
    prefix = {"flat-plan": "room", "drawings": "sheet"}.get(view_id, view_id)
    return f"{prefix}-{selection}"


def select_link(page, view, item, *, label=None, classes="", attributes=""):
    identifier = item["id"]
    return view_link(page, view["id"], label or page.label(item), selection=identifier, classes=classes,
                     attributes=f' data-select="{identifier}" aria-controls="{panel_id(view["id"], identifier)}"{attributes}')


def options(page, view, *, ordered=False):
    choices = []
    for number, item in enumerate(view["selections"], 1):
        label = f"{number:02d} {page.label(item)}" if ordered else page.label(item)
        if "sheet_id" in item:
            label = f"{item['sheet_id']} · {label}"
        choices.append(f'<li>{select_link(page, view, item, label=label)}</li>')
    listing = "ol" if ordered else "ul"
    return f'<{listing} class="selection-list">{"".join(choices)}</{listing}>'


def lesson_links(page, item):
    ids = (item["lesson_id"], *item.get("related_lesson_ids", []))
    lessons = [page.lesson_link(page.catalogue.lessons[key]) for key in ids]
    return '<ul class="lesson-links">' + "".join(f"<li>{link}</li>" for link in lessons) + "</ul>"


def view_links(page, ids):
    links = []
    for identifier in ids:
        label = page.label(page.catalogue.views[identifier])
        links.append(view_link(page, identifier, page.choose(f"Open {label.lower()} view", f"睇「{label}」圖解"),
                               classes="cross-view-link", attributes=" data-open-view"))
    return "".join(links)


def limits(page, item):
    return f'<p class="evidence-limit">{text(page, item, "evidence_limit")}</p>{page.citations([item["source_id"]])}'


def panel(page, view, item, extra=""):
    identifier = item["id"]
    anchor_id = panel_id(view["id"], identifier)
    return f'''<article class="view-detail" id="{anchor_id}" data-panel="{identifier}">
      <h3 tabindex="-1">{text(page, item, 'label')}</h3><p>{text(page, item, 'description')}</p>{extra}
      {limits(page, item)}{lesson_links(page, item)}{view_links(page, item.get('related_view_ids', []))}</article>'''


PLAN_ROOMS = ("living-dining", "bedroom-study", "entry-corridor", "kitchen", "bathroom")


def plan_decoration(sheet):
    if sheet == "p2":
        return '<i class="plan-tag t01">T-01</i>'
    if sheet == "p3":
        return '<i class="lamp living-lamp"></i><i class="lamp bed-lamp"></i><i class="lamp kitchen-lamp"></i><i class="access-panel"></i><i class="plan-tag height-tag">+H</i>'
    return '''<i class="plan-sill"></i><i class="sofa"></i><i class="table"></i><i class="bed"></i>
      <i class="cabinet-run"></i><i class="shower"></i><i class="washbasin"></i>
      <i class="plan-tag k01">K-01</i><i class="plan-tag dw">D/W</i>'''


def plan_geometry(page, sheet):
    captions = sheet != "p3"
    areas = "".join(f'<span class="plan-area {identifier}">{escape(page.label(page.catalogue.rooms[identifier])) if captions else ""}</span>'
                    for identifier in PLAN_ROOMS)
    doors = '<i class="plan-door enter"></i><i class="plan-door living"></i><i class="plan-door bedroom"></i><i class="plan-door kitchen-door"></i><i class="plan-door bath"></i>'
    return f'<div class="plan-grid {sheet}" aria-hidden="true">{areas}{doors}{plan_decoration(sheet)}</div>'


def floor_board(page, room_links):
    return f'''<div class="technical-board floor-board">
      {plan_geometry(page, 'p1')}<div class="room-overlay">{room_links}</div></div>'''


def home_floor_plan(page):
    links = "".join(view_link(page, "flat-plan", page.label(room), selection=room["id"],
                              classes=f'room-hotspot {room["id"]}') for room in page.catalogue.rooms.values())
    return floor_board(page, links)


def flat_plan(page, view):
    room_links = "".join(select_link(page, view, item, classes=f'room-hotspot {item["id"]}') for item in view["selections"])
    figure = f'''<figure class="drawing-card">{floor_board(page, room_links)}
      <figcaption>{text(page, view, 'caption')}</figcaption></figure>'''
    return f'''<div class="view-grid"><div>{figure}{options(page, view)}</div>
      <div class="view-panels">{''.join(panel(page, view, item) for item in view['selections'])}</div></div>'''


def trade_timeline(page, view):
    labels = (("roles", page.choose("Who checks", "邊個核對")), ("evidence", page.choose("Evidence", "查驗證明")),
              ("gate", page.choose("Hold point", "查驗關口")), ("overlap", page.choose("What can overlap", "可同步安排")))
    panels = []
    for item in view["selections"]:
        facts = "".join(f'<div><dt>{label}</dt><dd>{text(page, item, key)}</dd></div>' for key, label in labels)
        panels.append(panel(page, view, item, f'<dl class="trade-facts">{facts}</dl>'))
    lanes = "".join(f'''<article class="timeline-lane" data-lane="{lane['id']}">
      <h4>{text(page, lane, 'label')}</h4><p class="lane-range">{text(page, lane, 'range')}</p>
      <p>{text(page, lane, 'description')}</p></article>''' for lane in view["lanes"])
    stage_links = "".join(page.stage_link(page.catalogue.stages[key]) for key in view["stage_ids"])
    return f'''<div class="timeline-stages">{stage_links}</div>
      <div class="view-grid timeline-grid"><div>{options(page, view, ordered=True)}</div><div class="view-panels">{''.join(panels)}</div></div>
      <section class="parallel-lanes"><h3>{page.choose('Work that runs alongside the trades', '同施工同步嘅安排')}</h3>
      <div class="lane-grid">{lanes}</div></section>'''


def elevation_geometry():
    return '''<div class="elevation" aria-hidden="true"><i class="elevation-floor"></i>
      <i class="upper-unit"></i><i class="back-panel"></i><i class="counter"></i><i class="base-unit"></i>
      <i class="dishwasher-unit">D/W</i><i class="cabinet-swing"></i><i class="plan-tag elevation-tag">K-01</i></div>'''


def drawings(page, view):
    sheets = []
    for item in view["selections"]:
        identifier = item["id"]
        geometry = elevation_geometry() if identifier == "p7" else plan_geometry(page, identifier)
        pins, hotspot_list, notes = [], [], []
        for number, hotspot in enumerate(item["hotspots"], 1):
            key = hotspot["id"]
            label = f"{number} {page.label(hotspot)}"
            attributes = f' data-hotspot="{key}" data-select="{identifier}" aria-controls="drawing-{identifier}-{key}"'
            pins.append(view_link(page, view["id"], str(number), selection=identifier, hotspot=key, classes="drawing-pin",
                                  attributes=attributes + f' style="--x:{hotspot["x"]}%;--y:{hotspot["y"]}%" aria-label="{escape(label)}"'))
            hotspot_list.append(f'<li>{view_link(page, view["id"], label, selection=identifier, hotspot=key, attributes=attributes)}</li>')
            related = ""
            if "related_sheet_id" in hotspot:
                other = hotspot["related_sheet_id"]
                related += view_link(page, view["id"], f"{page.choose('See sheet', '睇圖紙')} {other.upper()}", selection=other,
                                     classes="cross-view-link", attributes=f' data-select="{other}"')
            if "related_view_id" in hotspot:
                related += view_links(page, (hotspot["related_view_id"],))
            if hotspot.get("record_id") in page.catalogue.records:
                record = page.catalogue.records[hotspot["record_id"]]
                related += f'<a class="cross-view-link" href="{page.href("record", record["id"])}">{text(page, record, "label")}</a>'
            notes.append(f'''<article class="hotspot-note" id="drawing-{identifier}-{key}" data-hotspot-note="{key}">
              <h4 tabindex="-1">{escape(label)}</h4><p>{text(page, hotspot, 'description')}</p>{lesson_links(page, hotspot)}{related}</article>''')
        legend = "".join(f'<li>{escape(item_text[page.locale])}</li>' for item_text in item["legend"])
        revision = escape(page.catalogue.case["drawing_revision"])
        sheets.append(f'''<section class="sheet" id="{panel_id(view['id'], identifier)}" data-panel="{identifier}">
          <div class="sheet-title"><h3 tabindex="-1">{item['sheet_id']} · {text(page, item, 'label')}</h3><span>{revision}</span></div>
          <div class="view-grid"><div class="drawing-card"><figure>
            <div class="technical-board drawing-board" data-sheet="{item['sheet_id']}">{geometry}{''.join(pins)}</div>
            <figcaption>{text(page, item, 'description')}</figcaption></figure>
            <ul class="drawing-legend">{legend}</ul>
            <h4>{page.choose('Drawing points', '圖則標記')}</h4><ul class="point-list">{''.join(hotspot_list)}</ul></div>
          <div class="view-panels">{''.join(notes)}{limits(page, item)}</div></div></section>''')
    return options(page, view) + "".join(sheets)


def bathroom_section(page, view):
    layers = "".join(select_link(page, view, item, classes=f'section-layer {item["id"]}') for item in view["selections"])
    return f'''<div class="view-grid"><div><figure class="drawing-card section-figure">
      <div class="section-head" aria-hidden="true"><span>{page.choose('Corridor', '走廊')}</span><span>T-01</span><span>{page.choose('Bathroom', '浴室')}</span></div>
      <div class="threshold-diagram"><div class="dry-side" aria-hidden="true"><i></i></div>
        <div class="layer-stack">{layers}</div></div>
      <figcaption>{text(page, view, 'caption')}</figcaption></figure>{options(page, view)}</div>
      <div class="view-panels">{''.join(panel(page, view, item) for item in view['selections'])}</div></div>'''


VIEW_RENDERERS = {"flat-plan": flat_plan, "trade-timeline": trade_timeline, "drawings": drawings, "bathroom-section": bathroom_section}


def render_explore(page):
    links, boards = [], []
    for view in page.catalogue.views.values():
        identifier = view["id"]
        links.append(view_link(page, identifier, page.label(view), attributes=f' data-view-link="{identifier}"'))
        boards.append(f'''<section class="visual-view" id="{identifier}" data-board="{identifier}">
          <header><h2 tabindex="-1">{text(page, view, 'label')}</h2><p>{text(page, view, 'intro')}</p></header>
          {VIEW_RENDERERS[identifier](page, view)}{page.citations(view.get('source_ids', []))}</section>''')
    return f'''<div data-atlas-explore><nav class="view-nav" aria-label="{page.choose('Visual views', '圖解選項')}">
      {''.join(links)}</nav>{''.join(boards)}</div>'''
