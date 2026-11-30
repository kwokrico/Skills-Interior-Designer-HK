"""Validate required teaching material and the rendered bilingual site before promotion."""

from html.parser import HTMLParser
import json
from pathlib import PurePosixPath
from posixpath import normpath
from urllib.parse import parse_qs, unquote, urlsplit

from catalogue import LOCALES
from pages import localized_path


PILOT_TOPICS = {
    f"interior-{name}" for name in (
        "acoustic-engineering", "anthropometrics-ergonomics", "brand-environmental-graphics",
        "fire-life-safety", "handover-dlp", "interface-detailing", "lighting-science",
        "material-procurement", "mep-clash-detection", "millwork-technical", "site-supervision",
        "statutory-compliance", "sustainability-wellness", "tendering-qa", "thickness-build-up", "value-engineering",
    )
}
PILOT_LESSONS = {
    "brief-and-survey", "furniture-delivery", "pre-start-approvals", "read-the-drawings",
    "ceiling-and-lighting", "bathroom-threshold", "joinery-and-appliances", "compare-quotes",
    "before-concealment", "handover-and-defects", "speech-privacy", "wayfinding-at-a-turn",
    "compare-cabinet-alternatives", "retain-or-replace",
}
PILOT_VIEWS = {"flat-plan", "trade-timeline", "drawings", "bathroom-section"}
PILOT_RECORDS = {"quote-comparison": "comparison", "handover-checklist": "checklist", "sample-snag": "snag"}
PILOT_ROUTES = ("home", "topics", "stages", "explore", "practise", "reference", "revision", "search")
PILOT_SHEETS = ["P1", "P2", "P3", "P7"]


def require_ids(label, actual, expected):
    missing = set(expected) - set(actual)
    extra = set(actual) - set(expected)
    if missing or extra:
        details = []
        if missing:
            details.append(f"missing {', '.join(map(str, sorted(missing)))}")
        if extra:
            details.append(f"unexpected {', '.join(map(str, sorted(extra)))}")
        raise ValueError(f"{label}: {'; '.join(details)}")


def validate_pilot(catalogue):
    require_ids("Pilot subskills", catalogue.topics, PILOT_TOPICS)
    require_ids("Pilot lessons", catalogue.lessons, PILOT_LESSONS)
    require_ids("Pilot visual views", catalogue.views, PILOT_VIEWS)
    require_ids("Pilot records", catalogue.records, PILOT_RECORDS)
    for identifier, kind in PILOT_RECORDS.items():
        if catalogue.records[identifier]["kind"] != kind:
            raise ValueError(f"Pilot record {identifier}: expected {kind}")
    rooms = catalogue.views["flat-plan"]["selections"]
    require_ids("Room visual", [room["id"] for room in rooms], catalogue.rooms)
    drawings = catalogue.views["drawings"]["selections"]
    if catalogue.case["sheets"] != PILOT_SHEETS or [sheet["sheet_id"] for sheet in drawings] != PILOT_SHEETS:
        raise ValueError("Pilot drawing set: expected P1, P2, P3 and P7 in order")
    timeline = catalogue.views["trade-timeline"]
    if [item["id"] for item in timeline["selections"]] != [
        "demolition", "services", "masonry", "early-carpentry", "painting", "late-carpentry", "fixtures", "handover",
    ]:
        raise ValueError("Pilot timeline: expected the eight HKEDCA trades in order")
    require_ids("Pilot timeline lanes", [lane["id"] for lane in timeline["lanes"]], ["estate-permissions", "procurement", "inspections"])
    layers = catalogue.views["bathroom-section"]["selections"]
    if [layer["id"] for layer in layers] != ["finish", "bedding", "waterproofing", "screed", "substrate"]:
        raise ValueError("Pilot section: expected the five threshold layers in order")
    for identifier, outcome in (("protected-wall-choice", "halt"), ("concealment-choice", "missing-evidence")):
        if catalogue.questions.get(identifier, {}).get("case_outcome") != outcome:
            raise ValueError(f"Pilot safety case {identifier}: expected {outcome}")


class RenderedPage(HTMLParser):
    def __init__(self, path, html):
        super().__init__(convert_charrefs=True)
        self.path = path
        self.language = None
        self.ids = set()
        self.links = []
        self.anchors = []
        self.language_links = []
        self.data = {}
        self.payload = None
        self.payload_text = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "html":
            self.language = attrs.get("lang")
        if identifier := attrs.get("id"):
            if identifier in self.ids:
                raise ValueError(f"{self.path}: duplicate ID {identifier}")
            self.ids.add(identifier)
        if tag == "script" and attrs.get("type") == "application/json":
            self.payload = attrs.get("id", "JSON data")
            self.payload_text = []
        key = {"a": "href", "link": "href", "script": "src", "form": "action", "img": "src"}.get(tag)
        if key and key in attrs:
            href = attrs[key]
            self.links.append(href)
            if tag == "a":
                self.anchors.append(href)
        if tag == "a" and "data-language-switch" in attrs:
            self.language_links.append((attrs.get("href"), attrs.get("hreflang")))

    def handle_data(self, data):
        if self.payload is not None:
            self.payload_text.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.payload is not None:
            try:
                data = json.loads("".join(self.payload_text))
            except ValueError as error:
                raise ValueError(f"{self.path}: invalid {self.payload}") from error
            self.data[self.payload] = data
            self.links.extend(payload_links(data))
            self.payload = None


def payload_links(data):
    if isinstance(data, list):
        for entry in data:
            yield from payload_links(entry)
    if isinstance(data, dict):
        for key, value in data.items():
            if key == "href":
                yield from value.values() if isinstance(value, dict) else [value]
            elif key == "links" and isinstance(value, dict):
                for routes in value.values():
                    yield from routes.values()
            else:
                yield from payload_links(value)


def local_target(path, href):
    if not isinstance(href, str) or not href:
        raise ValueError(f"{path}: invalid link target")
    parts = urlsplit(href)
    if parts.scheme:
        if parts.scheme not in {"http", "https"} or not parts.netloc:
            raise ValueError(f"{path}: unsupported link {href}")
        return None, ""
    relative = unquote(parts.path)
    if parts.netloc or relative.startswith("/") or "\\" in relative:
        raise ValueError(f"{path}: expected a relative site link, found {href}")
    if relative.endswith("/"):
        relative += "index.html"
    target = PurePosixPath(normpath((path.parent / relative).as_posix())) if relative else path
    return target, unquote(parts.fragment)


def validate_study_data(page, catalogue, route, identifier):
    if "study-data" not in page.data:
        raise ValueError(f"{page.path}: missing study-data")
    data = page.data["study-data"]
    if (data["locale"], data["mode"], data["lessonId"]) != (page.language, route, identifier):
        raise ValueError(f"{page.path}: incorrect study-data page context")

    def check_targets(links, route, item_id=None, anchor=""):
        require_ids(f"{page.path}: study-data {route} locales", links, LOCALES)
        for locale, href in links.items():
            if local_target(page.path, href) != (localized_path(locale, route, item_id), anchor):
                raise ValueError(f"{page.path}: incorrect study-data {route} target for {locale}")

    routes = ("practise", "revision", "topics", "stages")
    require_ids(f"{page.path}: study-data routes", data["links"], routes)
    for name in routes:
        check_targets(data["links"][name], name)
    for lesson in data["lessons"]:
        check_targets(lesson["href"], "lesson", lesson["id"])
    for source in data.get("sources", []):
        check_targets(source["href"], "reference", anchor=f"source-{source['id']}")
    if route in {"practise", "revision"}:
        ids = [question["id"] for question in data.get("questions", [])]
        require_ids(f"{page.path}: published questions", ids, catalogue.questions)
        if len(ids) != len(set(ids)):
            raise ValueError(f"{page.path}: duplicate published questions")


def validate_deep_link(path, href, kind, catalogue):
    params = parse_qs(urlsplit(href).query, keep_blank_values=True)
    if not params:
        return
    if any(len(values) != 1 for values in params.values()):
        raise ValueError(f"{path}: repeated values in {kind} link {href}")
    query = {key: values[0] for key, values in params.items()}
    if kind == "visual":
        view = catalogue.views.get(query.get("view"), {})
        choices = {item["id"]: item for item in view.get("selections", [])}
        selected = choices.get(query.get("selection"), {})
        hotspots = {hotspot["id"] for hotspot in selected.get("hotspots", [])}
        valid = (view and query.keys() <= {"view", "selection", "hotspot"}
                 and ("selection" not in query or selected)
                 and ("hotspot" not in query or query["hotspot"] in hotspots))
    else:
        scope, key, start = (query.get(name) for name in ("scope", "key", "start"))
        questions = catalogue.questions.values()
        if scope in {"lesson", "stage", "topic"} and key:
            def matches(question):
                lesson = catalogue.lessons[question["lesson_id"]]
                if scope == "lesson":
                    return key == question["lesson_id"]
                if scope == "stage":
                    return key in lesson["stage_ids"]
                return key in (lesson["topic_id"], *lesson.get("related_topic_ids", []))

            ids = {question["id"] for question in questions if matches(question)}
            valid = ids and query.keys() <= {"scope", "key", "start"} and (start is None or start in ids)
        else:
            valid = scope in {"flat", "missed"} and query.keys() == {"scope"}
    if not valid:
        raise ValueError(f"{path}: invalid {kind} link {href}")


def validate_pages(catalogue, pages, asset_paths):
    routes = [(route, None) for route in PILOT_ROUTES]
    routes += [(route, identifier) for route, records in (("lesson", catalogue.lessons), ("stage", catalogue.stages),
                                                          ("record", catalogue.records)) for identifier in records]
    require_ids("Generated pages", pages, [localized_path(locale, route, identifier) for locale in LOCALES for route, identifier in routes])
    parsed = {}
    for path, markup in pages.items():
        if any(marker in markup for marker in ("Reference/SS", '"sha256"', '"internal"', "interior-designer-hk/references/")):
            raise ValueError(f"{path}: private evidence in public markup")
        parsed[path] = RenderedPage(path, markup)

    deep_links = {localized_path(locale, route): kind for locale in LOCALES
                  for route, kind in (("practise", "practice"), ("explore", "visual"))}
    for path, page in parsed.items():
        for href in page.links:
            target, fragment = local_target(path, href)
            if target is None:
                continue
            if target not in parsed and target not in asset_paths:
                raise ValueError(f"{path}: missing link target {href}")
            if fragment and (target not in parsed or fragment not in parsed[target].ids):
                raise ValueError(f"{path}: missing anchor {href}")
            if target in deep_links:
                validate_deep_link(path, href, deep_links[target], catalogue)

    anchor_targets = {path: {local_target(path, href)[0] for href in page.anchors} for path, page in parsed.items()}
    for primary, other in (LOCALES, LOCALES[::-1]):
        for route, identifier in routes:
            path = localized_path(primary, route, identifier)
            expected = localized_path(other, route, identifier)
            page = parsed[path]
            if page.language != primary or len(page.language_links) != 1:
                raise ValueError(f"{path}: invalid page language or language switch")
            href, linked_language = page.language_links[0]
            target, _ = local_target(path, href)
            if target != expected or linked_language != other:
                raise ValueError(f"{path}: language switch must point to {expected}")
            if route in {"home", "lesson", "practise", "revision"}:
                validate_study_data(page, catalogue, route, identifier)

        home = localized_path(primary, "home")
        topic = localized_path(primary, "topics")
        stages = localized_path(primary, "stages")
        if not {topic, stages} <= anchor_targets[home]:
            raise ValueError(f"{home}: expected both study routes")
        if catalogue.topics.keys() - parsed[topic].ids:
            raise ValueError(f"{topic}: expected every subskill in the index")
        for identifier, lesson in catalogue.lessons.items():
            target = localized_path(primary, "lesson", identifier)
            if target not in anchor_targets[topic]:
                raise ValueError(f"{topic}: missing lesson {identifier}")
            for stage in lesson["stage_ids"]:
                stage_path = localized_path(primary, "stage", stage)
                if stage_path not in anchor_targets[stages] or target not in anchor_targets[stage_path]:
                    raise ValueError(f"{stage_path}: missing stage route to lesson {identifier}")
