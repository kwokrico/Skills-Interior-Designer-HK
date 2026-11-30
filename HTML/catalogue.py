"""Load and validate the Interior Design Revision Atlas content catalogue."""

from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass, field
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


LOCALES = ("en", "zh-Hant-HK")
ID_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
PUBLIC_SOURCE_FIELDS = (
    "id", "title", "issuer", "type", "edition", "date", "locator", "url",
    "verified_date", "applicability",
)
LOCALIZED_SOURCE_FIELDS = {"title", "issuer", "locator", "applicability"}
SOURCE_TYPES = {
    "statutory-requirement", "official-guidance", "estate-or-lease", "project-contract",
    "manufacturer-evidence", "industry-guidance", "educational-reference", "field-commentary",
}
APPLICABILITY_TYPES = {
    "statutory-requirement", "official-guidance", "estate-or-lease", "project-contract",
    "manufacturer-evidence",
}
LESSON_FIELDS = ("title", "question", "answer", "example", "ask", "detail", "caveat")
LESSON_CITATION_FIELDS = ("answer", "detail", "caveat")
STAGE_FIELDS = ("decision", "roles", "records", "omissions", "next_step")
PILOT_COUNTS = {"lessons": 13, "questions": 22, "topics": 16, "groups": 6, "stages": 7, "rooms": 5}
PILOT_QUESTION_COUNTS = {"recall": 11, "scenario": 11}


class CatalogueError(ValueError):
    """Content fails a catalogue rule and needs editorial correction."""


@dataclass
class Catalogue:
    groups: dict[str, dict]
    topics: dict[str, dict]
    stages: dict[str, dict]
    rooms: dict[str, dict]
    lessons: dict[str, dict]
    questions: dict[str, dict]
    terms: dict[str, dict]
    sources: dict[str, dict]
    views: dict[str, dict]
    records: dict[str, dict]
    case: dict = field(default_factory=dict)


def public_source(source: dict) -> dict:
    """Expose citation metadata while keeping editorial evidence internal."""
    public = {}
    for key in PUBLIC_SOURCE_FIELDS:
        if key in source:
            value = source[key]
            public[key] = {locale: value[locale] for locale in LOCALES} if key in LOCALIZED_SOURCE_FIELDS else value
    return public


def source_fingerprint(path: Path) -> str:
    """Hash source text independent of Git checkout line endings."""
    return sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _read(directory: Path, stem: str, *, optional: bool = False) -> dict:
    path = directory / f"{stem}.json"
    if optional and not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise CatalogueError(f"{path.name}: {error}") from error
    if not isinstance(data, dict):
        raise CatalogueError(f"{path.name}: expected an object")
    return data


def _index(rows, kind: str) -> dict[str, dict]:
    if not isinstance(rows, list):
        raise CatalogueError(f"{kind}: expected a list")
    records = {}
    for row in rows:
        identifier = row.get("id") if isinstance(row, dict) else None
        if not isinstance(identifier, str) or not ID_PATTERN.fullmatch(identifier):
            raise CatalogueError(f"{kind}: invalid ID {identifier!r}")
        if identifier in records:
            raise CatalogueError(f"{kind}: duplicate ID {identifier}")
        records[identifier] = row
    return records


def _text(value, context: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise CatalogueError(f"{context}: expected non-empty text")


def _translations(value, context: str, fields: tuple[str, ...] = ()) -> None:
    if not isinstance(value, dict):
        raise CatalogueError(f"{context}: expected translations")
    for locale in LOCALES:
        translation = value.get(locale)
        if not fields:
            _text(translation, f"{context}.{locale}")
            continue
        if not isinstance(translation, dict):
            raise CatalogueError(f"{context}.{locale}: expected translations")
        for name in fields:
            _text(translation.get(name), f"{context}.{locale}.{name}")


def _resolve(identifier, targets: Collection[str], context: str) -> None:
    if not isinstance(identifier, str) or identifier not in targets:
        raise CatalogueError(f"{context}: unknown reference {identifier!r}")


def _links(identifiers, targets: Collection[str], context: str, *, required: bool = False) -> None:
    if not isinstance(identifiers, list) or (required and not identifiers):
        raise CatalogueError(f"{context}: expected {'a non-empty' if required else 'a'} list of IDs")
    for identifier in identifiers:
        _resolve(identifier, targets, context)
    if len(set(identifiers)) != len(identifiers):
        raise CatalogueError(f"{context}: duplicate references")


def _validate_source(source: dict, repo_root: Path, dependents: list[str], release: bool) -> None:
    identifier = source["id"]
    source_type = source.get("type")
    if not isinstance(source_type, str) or source_type not in SOURCE_TYPES:
        raise CatalogueError(f"{identifier}.type: unknown source type")
    for key in ("title", "issuer", "locator"):
        _translations(source.get(key), f"{identifier}.{key}")
    date_fields = source.keys() & {"edition", "date"}
    if not date_fields:
        raise CatalogueError(f"{identifier}: expected an edition or date")
    for key in sorted(date_fields):
        _text(source[key], f"{identifier}.{key}")
    if "url" in source:
        _text(source["url"], f"{identifier}.url")
        try:
            url = urlsplit(source["url"])
        except ValueError as error:
            raise CatalogueError(f"{identifier}.url: invalid public URL") from error
        if url.scheme not in {"https", "http"} or not url.hostname or url.username or url.password:
            raise CatalogueError(f"{identifier}.url: expected a public HTTP(S) URL")
    if "verified_date" in source or (release and source_type in APPLICABILITY_TYPES):
        verified_date = source.get("verified_date")
        try:
            if date.fromisoformat(verified_date).isoformat() != verified_date:
                raise ValueError
        except (TypeError, ValueError) as error:
            raise CatalogueError(f"{identifier}.verified_date: expected YYYY-MM-DD") from error
    if "applicability" in source or (release and source_type in APPLICABILITY_TYPES):
        _translations(source.get("applicability"), f"{identifier}.applicability")

    evidence = source.get("internal")
    if not isinstance(evidence, dict):
        raise CatalogueError(f"{identifier}.internal: expected editorial evidence")
    _text(evidence.get("path"), f"{identifier}.internal.path")
    digest = evidence.get("sha256")
    if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise CatalogueError(f"{identifier}.internal.sha256: expected a SHA-256 digest")
    relative = Path(evidence["path"])
    evidence_path = (repo_root / relative).resolve()
    if relative.anchor or not evidence_path.is_relative_to(repo_root):
        raise CatalogueError(f"{identifier}: expected evidence within the repository")
    if release:
        affected = ", ".join(dependents) or "no linked catalogue record"
        try:
            actual = source_fingerprint(evidence_path)
        except OSError as error:
            raise CatalogueError(f"{identifier}: evidence unavailable, affects {affected}") from error
        if actual != digest:
            raise CatalogueError(f"{identifier}: reviewed evidence changed, affects {affected}")


def _validate_question(question: dict, catalogue: Catalogue) -> None:
    identifier = question["id"]
    _resolve(question.get("lesson_id"), catalogue.lessons, f"{identifier}.lesson_id")
    _links(question.get("source_ids"), catalogue.sources, f"{identifier}.source_ids", required=True)
    content = question.get("content")
    case_outcome = question.get("case_outcome")
    if "case_outcome" in question and (question.get("kind") != "scenario" or case_outcome not in ("halt", "missing-evidence")):
        raise CatalogueError(f"{identifier}.case_outcome: expected halt or missing-evidence on a scenario")
    if question.get("kind") == "recall":
        _translations(content, identifier, ("prompt", "reveal"))
        return
    if question.get("kind") != "scenario":
        raise CatalogueError(f"{identifier}.kind: expected recall or scenario")
    fields = ("prompt", "text_alternative") if "view_id" in question else ("prompt",)
    _translations(content, identifier, fields)
    choices = _index(question.get("choices"), f"{identifier}.choices")
    if len(choices) < 2:
        raise CatalogueError(f"{identifier}: expected at least two choices")
    if case_outcome and any(choice.get("outcome") != case_outcome for choice in choices.values()):
        raise CatalogueError(f"{identifier}: every choice needs the cited {case_outcome} outcome")
    _resolve(question.get("correct_choice_id"), choices, f"{identifier}.correct_choice_id")
    for locale in LOCALES:
        localized = content[locale].get("choices")
        if not isinstance(localized, dict) or localized.keys() != choices.keys():
            raise CatalogueError(f"{identifier}.{locale}: choice IDs must match the scenario")
        for choice_id, choice in choices.items():
            context = f"{identifier}.{locale}.{choice_id}"
            translation = localized[choice_id]
            if not isinstance(translation, dict):
                raise CatalogueError(f"{context}: expected choice content")
            for key in ("label", "feedback"):
                _text(translation.get(key), f"{context}.{key}")
            outcome = choice.get("outcome")
            if outcome is not None:
                if outcome not in ("halt", "missing-evidence"):
                    raise CatalogueError(f"{context}: unknown outcome {outcome!r}")
                if choice.get("source_id") not in question["source_ids"]:
                    raise CatalogueError(f"{context}: outcome requires a question source ID")
                _text(translation.get("next_step"), f"{context}.next_step")


def _case_example_ids(case: dict) -> set[str]:
    if case == {}:
        return set()
    if not isinstance(case, dict):
        raise CatalogueError("case: expected an object")
    if case.get("fictional") is not True:
        raise CatalogueError("case.fictional: pilot uses a fictional flat")
    for key in ("id", "project_type", "drawing_revision", "joinery_tag", "bathroom_threshold_tag"):
        _text(case.get(key), f"case.{key}")
    _translations(case.get("label"), "case.label")
    sheets = case.get("sheets")
    if not isinstance(sheets, list) or not sheets:
        raise CatalogueError("case.sheets: expected a list of drawing references")
    for sheet in sheets:
        _text(sheet, "case.sheets")
    documents = _index(case.get("documents"), "case.documents")
    for identifier, document in documents.items():
        _translations(document.get("label"), f"{identifier}.label")
    examples = [*sheets, *documents, case["joinery_tag"], case["bathroom_threshold_tag"]]
    if len(set(examples)) != len(examples):
        raise CatalogueError("case: duplicate drawing, document or tag references")
    return set(examples)


def _check_pilot_totals(catalogue: Catalogue) -> None:
    counts = {key: len(getattr(catalogue, key)) for key in PILOT_COUNTS}
    if counts != PILOT_COUNTS:
        expected = ", ".join(f"{count} {key}" for key, count in PILOT_COUNTS.items())
        actual = ", ".join(f"{count} {key}" for key, count in counts.items())
        raise CatalogueError(f"pilot: expected {expected}, found {actual}")
    if not catalogue.case:
        raise CatalogueError("pilot: expected one fictional case")
    kinds = Counter(question["kind"] for question in catalogue.questions.values())
    if kinds != PILOT_QUESTION_COUNTS:
        raise CatalogueError(f"pilot: expected question counts {PILOT_QUESTION_COUNTS}, found {dict(kinds)}")
    if {question["lesson_id"] for question in catalogue.questions.values()} != set(catalogue.lessons):
        raise CatalogueError("pilot: each lesson requires a practice item")


def _validate_view(view: dict, catalogue: Catalogue, example_ids: set[str]) -> None:
    identifier = view["id"]
    for field_name in ("label", "intro", *(("caption",) if "caption" in view else ())):
        _translations(view.get(field_name), f"{identifier}.{field_name}")
    _links(view.get("source_ids", []), catalogue.sources, f"{identifier}.source_ids")
    selections = _index(view.get("selections"), f"{identifier}.selections")
    if not selections:
        raise CatalogueError(f"{identifier}: select at least one item")
    for item_id, item in selections.items():
        context = f"{identifier}.{item_id}"
        fields = ["label", "description", "evidence_limit"]
        if identifier == "trade-timeline":
            fields.extend(("roles", "evidence", "overlap", "gate"))
        for field_name in fields:
            _translations(item.get(field_name), f"{context}.{field_name}")
        _resolve(item.get("lesson_id"), catalogue.lessons, f"{context}.lesson_id")
        _resolve(item.get("source_id"), catalogue.sources, f"{context}.source_id")
        _links(item.get("related_lesson_ids", []), catalogue.lessons, f"{context}.related_lesson_ids")
        _links(item.get("related_view_ids", []), catalogue.views, f"{context}.related_view_ids")
        if identifier != "drawings":
            continue
        _resolve(item.get("sheet_id"), catalogue.case["sheets"], f"{context}.sheet_id")
        for legend in item["legend"]:
            _translations(legend, f"{context}.legend")
        for hotspot in _index(item.get("hotspots"), f"{context}.hotspots").values():
            pin = f"{context}.{hotspot['id']}"
            for field_name in ("label", "description"):
                _translations(hotspot.get(field_name), f"{pin}.{field_name}")
            for coordinate in ("x", "y"):
                value = hotspot.get(coordinate)
                if type(value) is not int or not 0 <= value <= 100:
                    raise CatalogueError(f"{pin}.{coordinate}: expected a position from 0 to 100")
            _resolve(hotspot.get("lesson_id"), catalogue.lessons, f"{pin}.lesson_id")
            for key, targets in (("related_sheet_id", selections), ("related_view_id", catalogue.views), ("record_id", example_ids)):
                if key in hotspot:
                    _resolve(hotspot[key], targets, f"{pin}.{key}")
    if identifier == "trade-timeline":
        _links(view.get("stage_ids"), catalogue.stages, f"{identifier}.stage_ids", required=True)
        for lane in _index(view.get("lanes"), f"{identifier}.lanes").values():
            for field_name in ("label", "range", "description"):
                _translations(lane.get(field_name), f"{identifier}.{lane['id']}.{field_name}")


def _validate_record(record: dict, catalogue: Catalogue, example_ids: set[str]) -> None:
    identifier = record["id"]
    _resolve(identifier, example_ids, "worked record")
    _resolve(record.get("lesson_id"), catalogue.lessons, f"{identifier}.lesson_id")
    _links(record.get("source_ids"), catalogue.sources, f"{identifier}.source_ids", required=True)
    for field_name in ("label", "description"):
        _translations(record.get(field_name), f"{identifier}.{field_name}")
    if record.get("fictional") is not True:
        raise CatalogueError(f"{identifier}.fictional: expected a teaching record")
    kind = record.get("kind")
    if kind == "comparison":
        _translations(record.get("scope"), f"{identifier}.scope")
        quotes = _index(record.get("quotes"), f"{identifier}.quotes")
        if len(quotes) != 2:
            raise CatalogueError(f"{identifier}: expected two quotes")
        for quote in quotes.values():
            _translations(quote.get("label"), f"{identifier}.{quote['id']}.label")
            _text(quote.get("scope_id"), f"{identifier}.{quote['id']}.scope_id")
            if quote.get("revision") != catalogue.case["drawing_revision"]:
                raise CatalogueError(f"{identifier}: quotes must use the case drawing issue")
        if len({quote["scope_id"] for quote in quotes.values()}) != 1:
            raise CatalogueError(f"{identifier}: quotes must use the same scope")
        for line in _index(record.get("lines"), f"{identifier}.lines").values():
            context = f"{identifier}.{line['id']}"
            for field_name in ("label", "clarification"):
                _translations(line.get(field_name), f"{context}.{field_name}")
            pricing = line.get("pricing")
            if not isinstance(pricing, dict) or pricing.keys() != quotes.keys():
                raise CatalogueError(f"{context}: expected a price note for each quote")
            for price in pricing.values():
                if not isinstance(price, dict) or price.get("status") not in ("included", "excluded", "allowance", "owner"):
                    raise CatalogueError(f"{context}: unknown pricing status")
                _translations(price.get("description"), f"{context}.description")
    elif kind == "checklist":
        _translations(record.get("limit"), f"{identifier}.limit")
        _resolve(record.get("snag_id"), catalogue.records, f"{identifier}.snag_id")
        if catalogue.records[record["snag_id"]].get("kind") != "snag":
            raise CatalogueError(f"{identifier}.snag_id: expected a snag record")
        rooms = _index(record.get("rooms"), f"{identifier}.rooms")
        if rooms.keys() != catalogue.rooms.keys():
            raise CatalogueError(f"{identifier}: expected checks for every room")
        for room in rooms.values():
            checks = _index(room.get("checks"), f"{identifier}.{room['id']}.checks")
            if not checks:
                raise CatalogueError(f"{identifier}.{room['id']}: expected at least one check")
            for check in checks.values():
                _translations(check.get("label"), f"{identifier}.{check['id']}.label")
    elif kind == "snag":
        fields = record.get("fields")
        if not isinstance(fields, dict):
            raise CatalogueError(f"{identifier}: expected the snag details")
        for field_name in ("location", "observation", "action_owner", "evidence", "recheck", "status"):
            _translations(fields.get(field_name), f"{identifier}.{field_name}")
    else:
        raise CatalogueError(f"{identifier}.kind: unknown worked record type")


def load_catalogue(content_dir: Path, repo_root: Path, *, release: bool = False) -> Catalogue:
    """Read atlas content and, in release mode, recheck local source fingerprints."""
    index = _read(content_dir, "index")
    study = _read(content_dir, "study")
    references = _read(content_dir, "references")
    catalogue = Catalogue(
        groups=_index(index.get("groups"), "groups"), topics=_index(index.get("topics"), "topics"),
        stages=_index(index.get("stages"), "stages"), rooms=_index(index.get("rooms"), "rooms"),
        lessons=_index(study.get("lessons"), "lessons"), questions=_index(study.get("questions"), "questions"),
        terms=_index(references.get("terms"), "terms"), sources=_index(references.get("sources"), "sources"),
        views=_index(_read(content_dir, "explore", optional=True).get("views", []), "views"),
        records=_index(_read(content_dir, "records", optional=True).get("records", []), "records"),
        case=index.get("case", {}),
    )
    example_ids = _case_example_ids(catalogue.case)
    for group in catalogue.groups.values():
        _translations(group.get("label"), f"{group['id']}.label")
    for room in catalogue.rooms.values():
        _translations(room.get("label"), f"{room['id']}.label")
    for stage in catalogue.stages.values():
        _translations(stage.get("label"), f"{stage['id']}.label")
        _translations(stage.get("content"), stage["id"], STAGE_FIELDS)
        _links(stage.get("source_ids", []), catalogue.sources, f"{stage['id']}.source_ids")
    taught = set()
    for lesson in catalogue.lessons.values():
        identifier = lesson["id"]
        _resolve(lesson.get("topic_id"), catalogue.topics, f"{identifier}.topic_id")
        _links(lesson.get("related_topic_ids", []), catalogue.topics, f"{identifier}.related_topic_ids")
        _links(lesson.get("stage_ids"), catalogue.stages, f"{identifier}.stage_ids", required=True)
        _links(lesson.get("room_ids"), catalogue.rooms, f"{identifier}.room_ids", required=True)
        _links(lesson.get("source_ids"), catalogue.sources, f"{identifier}.source_ids", required=True)
        _links(lesson.get("term_ids", []), catalogue.terms, f"{identifier}.term_ids")
        if example_ids or "example_refs" in lesson:
            _links(lesson.get("example_refs"), example_ids, f"{identifier}.example_refs", required=True)
        if example_ids or "citations" in lesson:
            citations = lesson.get("citations")
            if not isinstance(citations, dict):
                raise CatalogueError(f"{identifier}.citations: expected section citations")
            for name in LESSON_CITATION_FIELDS:
                _links(citations.get(name), lesson["source_ids"], f"{identifier}.citations.{name}", required=True)
        _translations(lesson.get("content"), identifier, LESSON_FIELDS)
        taught.add(lesson["topic_id"])
        taught.update(lesson.get("related_topic_ids", []))
    for topic in catalogue.topics.values():
        identifier = topic["id"]
        _resolve(topic.get("group_id"), catalogue.groups, f"{identifier}.group_id")
        _translations(topic.get("label"), f"{identifier}.label")
        _translations(topic.get("question"), f"{identifier}.question")
        readings = topic.get("reading_source_ids", [])
        _links(readings, catalogue.sources, f"{identifier}.reading_source_ids")
        if any(not catalogue.sources[ref].get("url") for ref in readings):
            raise CatalogueError(f"{identifier}: reviewed reading requires a public URL")
        expected = "lesson-available" if identifier in taught else "reviewed-reading" if readings else "planned"
        if topic.get("coverage") != expected:
            raise CatalogueError(f"{identifier}.coverage: expected {expected}")
    for term in catalogue.terms.values():
        identifier = term["id"]
        _translations(term.get("content"), identifier, ("label", "definition"))
        _links(term.get("source_ids"), catalogue.sources, f"{identifier}.source_ids", required=True)
        for locale in LOCALES:
            aliases = term["content"][locale].get("aliases")
            if not isinstance(aliases, list):
                raise CatalogueError(f"{identifier}.{locale}.aliases: expected a list")
            for alias in aliases:
                _text(alias, f"{identifier}.{locale}.alias")
    for question in catalogue.questions.values():
        _validate_question(question, catalogue)
    for view in catalogue.views.values():
        _validate_view(view, catalogue, example_ids)
    for record in catalogue.records.values():
        _validate_record(record, catalogue, example_ids)
    repo_root = repo_root.resolve()
    cited_items = (*catalogue.lessons.values(), *catalogue.questions.values(), *catalogue.stages.values(),
                   *catalogue.terms.values(), *catalogue.records.values())
    for source in catalogue.sources.values():
        dependents = [item["id"] for item in cited_items if source["id"] in item.get("source_ids", [])]
        dependents.extend(topic["id"] for topic in catalogue.topics.values() if source["id"] in topic.get("reading_source_ids", []))
        dependents.extend(view["id"] for view in catalogue.views.values()
                          if source["id"] in view.get("source_ids", []) or any(item["source_id"] == source["id"] for item in view["selections"]))
        _validate_source(source, repo_root, dependents, release)
    if release:
        _check_pilot_totals(catalogue)
    return catalogue
