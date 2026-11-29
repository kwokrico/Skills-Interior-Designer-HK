"""Supply published practice material and locale-aware links to the study interface."""

import json
from dataclasses import replace
from html import escape
from urllib.parse import urlencode

from catalogue import LOCALES
from visuals import plan_geometry


def practice_href(page, kind, key=None, *, start=None):
    params = {"scope": kind}
    if key:
        params["key"] = key
    if start:
        params["start"] = start
    return f"{page.href('practise')}?{urlencode(params)}"


def study_data(page):
    def links(route, item_id=None, *, section=""):
        return {locale: page.href(route, item_id, section=section, locale=locale) for locale in LOCALES}

    payload = {
        "locale": page.locale, "mode": page.route, "lessonId": page.item_id,
        "links": {route: links(route) for route in ("practise", "revision", "topics", "stages")},
        "lessons": [],
    }
    if page.route != "lesson":
        payload["lessons"] = [
            {"id": lesson["id"], "title": {locale: lesson["content"][locale]["title"] for locale in LOCALES},
             "href": links("lesson", lesson["id"])} for lesson in page.catalogue.lessons.values()
        ]
    if page.route in ("practise", "revision"):
        payload["topics"] = [{"id": topic["id"], "label": topic["label"]} for topic in page.catalogue.topics.values()]
        payload["stages"] = [{"id": stage["id"], "label": stage["label"]} for stage in page.catalogue.stages.values()]
        payload["questions"] = []
        for question in page.catalogue.questions.values():
            lesson = page.catalogue.lessons[question["lesson_id"]]
            item = {**question, "topics": [lesson["topic_id"], *lesson.get("related_topic_ids", [])], "stages": lesson["stage_ids"]}
            payload["questions"].append(item)
        if page.route == "practise":
            source_ids = {key for item in payload["questions"] for key in item["source_ids"]}
            page.cited_sources.update(source_ids)
            payload["sources"] = [
                {"id": key, "title": source["title"], "href": links("reference", section=f"source-{key}")}
                for key, source in page.catalogue.sources.items() if key in source_ids
            ]
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def study_mount(page):
    drawing = ""
    if page.route == "practise":
        drawing = "".join(f'<template id="practice-plan-{locale}">{plan_geometry(replace(page, locale=locale), "p1")}</template>'
                          for locale in LOCALES)
    fallback = ""
    if page.route in {"practise", "revision"}:
        message = page.choose("Turn on JavaScript to work through a practice set and view saved revision.", "開啟 JavaScript 就可以做練習同睇已儲存嘅溫習記錄。")
        links = " ".join(f'<a href="{page.href(route)}">{page.title(route)}</a>' for route in ("topics", "stages"))
        fallback = f"<noscript><p>{escape(message)}</p><p>{links}</p></noscript>"
    return f'<div class="study-app" data-study-app></div>{fallback}<script type="application/json" id="study-data">{study_data(page)}</script>{drawing}'
