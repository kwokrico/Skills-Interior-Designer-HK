from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from catalogue import CatalogueError, load_catalogue, public_source


def bilingual(english, chinese="示例"):
    return {"en": english, "zh-Hant-HK": chinese}


def local_fields(**fields):
    return {locale: fields.copy() for locale in ("en", "zh-Hant-HK")}


class CatalogueTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.content = self.root / "content"
        self.content.mkdir()
        self.evidence = self.root / "evidence.md"
        self.evidence.write_bytes(b"# Brief\n")
        self.index = {
            "groups": [{"id": "planning", "label": bilingual("Planning")}],
            "topics": [{"id": "interior-planning", "group_id": "planning", "label": bilingual("Planning"), "question": bilingual("What fits?"), "coverage": "lesson-available"}],
            "stages": [{"id": "brief", "label": bilingual("Brief"), "content": local_fields(decision="Measure", roles="Designer", records="Survey", omissions="Level", next_step="Design")}],
            "rooms": [{"id": "entry", "label": bilingual("Entry")}],
        }
        self.study = {
            "lessons": [{
                "id": "brief-and-survey", "topic_id": "interior-planning", "stage_ids": ["brief"],
                "room_ids": ["entry"], "source_ids": ["brief-guide"],
                "content": local_fields(title="Brief", question="What stays?", answer="Check the list.", example="Confirm the entry door.", ask="Can we measure it?", detail="Record the drawing issue.", caveat="Fictional example."),
            }],
            "questions": [{"id": "survey-recall", "lesson_id": "brief-and-survey", "kind": "recall", "source_ids": ["brief-guide"], "content": local_fields(prompt="Name a record.", reveal="The survey.")}],
        }
        self.references = {"terms": [], "sources": [{
            "id": "brief-guide", "title": bilingual("Brief guide"), "issuer": bilingual("Guide author"),
            "type": "educational-reference", "edition": "2020", "locator": bilingual("Brief"),
            "internal": {"path": "evidence.md", "sha256": sha256(self.evidence.read_bytes()).hexdigest(), "notes": "Private notes"},
        }]}

    def load(self, *, release=False):
        for stem, data in [("index", self.index), ("study", self.study), ("references", self.references)]:
            (self.content / f"{stem}.json").write_text(json.dumps(data), encoding="utf-8")
        return load_catalogue(self.content, self.root, release=release)

    def test_returns_collections_by_id(self):
        catalogue = self.load()
        self.assertEqual(catalogue.lessons["brief-and-survey"]["topic_id"], "interior-planning")
        self.assertEqual(catalogue.views, {})
        self.assertEqual(catalogue.records, {})

    def test_duplicate_ids(self):
        self.index["topics"].append(self.index["topics"][0].copy())
        with self.assertRaisesRegex(CatalogueError, "duplicate.*interior-planning"):
            self.load()

    def test_missing_locale_text(self):
        self.study["lessons"][0]["content"]["zh-Hant-HK"]["answer"] = " "
        with self.assertRaisesRegex(CatalogueError, "brief-and-survey.*zh-Hant-HK.*answer"):
            self.load()

    def test_invalid_cross_reference(self):
        self.study["questions"][0]["lesson_id"] = "missing-lesson"
        with self.assertRaisesRegex(CatalogueError, "survey-recall.*missing-lesson"):
            self.load()

    def test_missing_required_source_field(self):
        del self.references["sources"][0]["locator"]
        with self.assertRaisesRegex(CatalogueError, "brief-guide.*locator"):
            self.load()

    def test_governed_source_requires_verification_and_applicability(self):
        self.references["sources"][0]["type"] = "official-guidance"
        with self.assertRaisesRegex(CatalogueError, "brief-guide.*verified_date"):
            self.load(release=True)

    def test_changed_source_blocks_release(self):
        self.evidence.write_bytes(b"# A changed brief\n")
        self.load()
        with self.assertRaisesRegex(CatalogueError, "brief-guide.*brief-and-survey"):
            self.load(release=True)

    def test_fingerprint_survives_checkout_line_endings(self):
        from catalogue import source_fingerprint

        self.assertEqual(source_fingerprint(self.evidence), sha256(b"# Brief\n").hexdigest())
        self.evidence.write_bytes(b"# Brief\r\n")
        self.assertEqual(source_fingerprint(self.evidence), sha256(b"# Brief\n").hexdigest())

    def test_changed_source_identifies_reading_topic(self):
        self.study = {"lessons": [], "questions": []}
        self.index["topics"][0].update(coverage="reviewed-reading", reading_source_ids=["brief-guide"])
        self.references["sources"][0]["url"] = "https://example.org/brief"
        self.evidence.write_bytes(b"# A changed reading\n")
        with self.assertRaisesRegex(CatalogueError, "brief-guide.*interior-planning"):
            self.load(release=True)

    def test_release_requires_complete_pilot_counts(self):
        with self.assertRaisesRegex(CatalogueError, "pilot.*14 lessons.*24 questions"):
            self.load(release=True)

    def test_extra_edition_or_date_must_be_public_text(self):
        self.references["sources"][0]["date"] = {"review_note": "Private notes"}
        with self.assertRaisesRegex(CatalogueError, "brief-guide.date.*expected non-empty text"):
            self.load(release=True)

    def test_source_path_cannot_leave_repository(self):
        self.references["sources"][0]["internal"]["path"] = "../outside.md"
        with self.assertRaisesRegex(CatalogueError, "brief-guide.*within the repository"):
            self.load(release=True)

    def test_public_source_uses_explicit_allowlist(self):
        source = self.references["sources"][0]
        source["review_note"] = "Unpublished"
        source["url"] = "https://example.org/brief"
        fields = {"id", "title", "issuer", "type", "edition", "locator", "url"}
        self.assertEqual(set(public_source(source)), fields)

    def test_choice_feedback_ids_match_between_languages(self):
        self.study["questions"][0] = {
            "id": "survey-scenario", "lesson_id": "brief-and-survey", "kind": "scenario", "source_ids": ["brief-guide"],
            "choices": [{"id": "measure"}, {"id": "guess"}], "correct_choice_id": "measure",
            "content": local_fields(prompt="What next?", choices={"measure": {"label": "Measure", "feedback": "Use site evidence."}}),
        }
        with self.assertRaisesRegex(CatalogueError, "survey-scenario.*choice IDs"):
            self.load()

    def test_halt_choice_requires_safe_outcome_in_both_languages(self):
        self.study["questions"][0] = {
            "id": "survey-scenario", "lesson_id": "brief-and-survey", "kind": "scenario", "source_ids": ["brief-guide"],
            "choices": [{"id": "measure", "outcome": "halt", "source_id": "brief-guide"}, {"id": "guess"}], "correct_choice_id": "measure",
            "content": local_fields(prompt="What next?", choices={"measure": {"label": "Stop", "feedback": "The extent is unclear."}, "guess": {"label": "Guess", "feedback": "Check the evidence first."}}),
        }
        with self.assertRaisesRegex(CatalogueError, "survey-scenario.*measure.*next_step"):
            self.load()


class PilotContentTests(unittest.TestCase):
    html = Path(__file__).resolve().parents[1]

    def load_with_change(self, stem, mutate):
        with TemporaryDirectory() as directory:
            content = Path(directory)
            for original in (self.html / "content").glob("*.json"):
                data = json.loads(original.read_text(encoding="utf-8"))
                if original.stem == stem:
                    mutate(data)
                (content / original.name).write_text(json.dumps(data), encoding="utf-8")
            return load_catalogue(content, self.html.parent, release=True)

    def test_unresolved_lesson_example(self):
        with self.assertRaisesRegex(CatalogueError, "brief-and-survey.*missing-drawing"):
            self.load_with_change("study", lambda data: data["lessons"][0].update(example_refs=["missing-drawing"]))

    def test_missing_lesson_example(self):
        with self.assertRaisesRegex(CatalogueError, "brief-and-survey.*example_refs"):
            self.load_with_change("study", lambda data: data["lessons"][0].pop("example_refs", None))

    def test_case_record_requires_bilingual_labels(self):
        with self.assertRaisesRegex(CatalogueError, "survey-and-retention.*zh-Hant-HK"):
            self.load_with_change("index", lambda data: data["case"]["documents"][0]["label"].pop("zh-Hant-HK"))

    def test_case_must_be_fictional(self):
        with self.assertRaisesRegex(CatalogueError, "case.fictional"):
            self.load_with_change("index", lambda data: data["case"].update(fictional=False))

    def test_safety_case_requires_a_complete_set_of_outcomes(self):
        def remove_outcome(data):
            question = next(item for item in data["questions"] if item["id"] == "protected-wall-choice")
            question["case_outcome"] = "halt"
            question["choices"][0].pop("outcome")

        with self.assertRaisesRegex(CatalogueError, "protected-wall-choice.*every choice.*halt"):
            self.load_with_change("study", remove_outcome)

    def test_lesson_citations_resolve_to_its_sources(self):
        with self.assertRaisesRegex(CatalogueError, "brief-and-survey.*citations.answer.*lighting-layout"):
            self.load_with_change("study", lambda data: data["lessons"][0].update(citations={"answer": ["lighting-layout"]}))

    def test_pilot_content(self):
        html = self.html
        catalogue = load_catalogue(html / "content", html.parent, release=True)
        self.assertEqual(set(catalogue.lessons), {
            "brief-and-survey", "furniture-delivery", "pre-start-approvals", "read-the-drawings",
            "ceiling-and-lighting", "bathroom-threshold", "joinery-and-appliances", "compare-quotes",
            "before-concealment", "handover-and-defects", "speech-privacy", "wayfinding-at-a-turn",
            "compare-cabinet-alternatives", "retain-or-replace",
        })
        self.assertEqual(Counter(question["kind"] for question in catalogue.questions.values()), {"recall": 12, "scenario": 12})
        self.assertEqual({question["lesson_id"] for question in catalogue.questions.values()}, set(catalogue.lessons))
        modules = html.parent / "interior-designer-hk" / "subskills"
        expected_topics = {path.name for path in modules.iterdir() if (path / f"{path.name}.md").is_file()}
        self.assertEqual(len(expected_topics), 16)
        self.assertEqual(set(catalogue.topics), expected_topics)
        self.assertEqual(len(catalogue.groups), 6)
        self.assertEqual(tuple(catalogue.stages), (
            "brief-and-measure", "design-and-coordinate", "quote-and-appoint", "prepare-to-start",
            "build-and-inspect", "handover", "defects-and-maintenance",
        ))
        self.assertEqual(set(catalogue.rooms), {"entry-corridor", "living-dining", "bedroom-study", "kitchen", "bathroom"})
        self.assertEqual(catalogue.case["drawing_revision"], "Rev.01")
        self.assertEqual(catalogue.case["sheets"], ["P1", "P2", "P3", "P7"])
        for lesson in catalogue.lessons.values():
            self.assertIn("residential", lesson["project_types"])
            self.assertEqual(set(lesson["content"]), {"en", "zh-Hant-HK"})
            self.assertTrue(lesson["source_ids"])
            self.assertEqual(set(lesson["citations"]), {"answer", "detail", "caveat"})
            for translation in lesson["content"].values():
                self.assertTrue(translation["example"])
        for topic in catalogue.topics.values():
            if topic["coverage"] == "reviewed-reading":
                self.assertTrue(all(catalogue.sources[source_id]["url"] for source_id in topic["reading_source_ids"]))
            elif topic["coverage"] == "planned":
                self.assertFalse(topic.get("reading_source_ids"))
        for question_id, expected in {"protected-wall-choice": "halt", "concealment-choice": "missing-evidence"}.items():
            question = catalogue.questions[question_id]
            correct = next(choice for choice in question["choices"] if choice["id"] == question["correct_choice_id"])
            self.assertEqual(correct["outcome"], expected)
        self.assertEqual(catalogue.questions["kitchen-sheet-choice"]["view_id"], "drawings")


if __name__ == "__main__":
    unittest.main()
