from html.parser import HTMLParser
import json
from pathlib import Path
import re
from shutil import copy2, copytree
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import unquote, urlsplit

from build_site import build_site, write_site
from catalogue import load_catalogue
from pages import generate_pages, localized_path


HTML = Path(__file__).resolve().parents[1]


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.elements = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))

    def attributes(self, tag):
        return [attrs for name, attrs in self.elements if tag == name]

    def anchors(self):
        return {attrs["id"] for _, attrs in self.elements if "id" in attrs}


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workspace = TemporaryDirectory()
        cls.addClassCleanup(workspace.cleanup)
        cls.output = Path(workspace.name) / "atlas"
        build_site(HTML / "content", cls.output)
        cls.catalogue = load_catalogue(HTML / "content", HTML.parent)
        cls.pages = {path.relative_to(cls.output).as_posix(): Page(path) for path in cls.output.rglob("*.html")}

    def hrefs(self, page):
        return {self.resolve(page, attrs["href"]) for attrs in self.pages[page].attributes("a") if "href" in attrs}

    def resolve(self, page, href):
        parts = urlsplit(href)
        if parts.scheme or parts.netloc:
            return href
        self.assertFalse(parts.path.startswith("/"), (page, href))
        target = (self.output / page).parent / unquote(parts.path) if parts.path else self.output / page
        if target.is_dir():
            target /= "index.html"
        return target.resolve().relative_to(self.output.resolve()).as_posix()

    def test_paths_are_stable_in_both_editions(self):
        self.assertEqual(localized_path("en", "lesson", "compare-quotes").as_posix(), "lessons/compare-quotes/index.html")
        self.assertEqual(localized_path("zh-Hant-HK", "lesson", "compare-quotes").as_posix(), "zh/lessons/compare-quotes/index.html")

    def test_both_indexes_reach_the_same_quotation_lesson(self):
        for prefix in ("", "zh/"):
            lesson = f"{prefix}lessons/compare-quotes/index.html"
            self.assertIn(lesson, self.hrefs(f"{prefix}topics/index.html"))
            self.assertIn(lesson, self.hrefs(f"{prefix}stages/quote-and-appoint/index.html"))
            self.assertIn(f"{prefix}topics/index.html", self.hrefs(lesson))
            self.assertIn(f"{prefix}stages/quote-and-appoint/index.html", self.hrefs(lesson))

    def test_languages_have_reciprocal_page_links(self):
        for page in self.pages:
            chinese = page.startswith("zh/")
            counterpart = page.removeprefix("zh/") if chinese else f"zh/{page}"
            self.assertEqual(self.pages[page].attributes("html")[0]["lang"], "zh-Hant-HK" if chinese else "en")
            links = [link for link in self.pages[page].attributes("a") if "data-language-switch" in link]
            self.assertEqual(len(links), 1)
            self.assertEqual(self.resolve(page, links[0]["href"]), counterpart)

    def test_every_topic_is_represented_and_build_stage_reaches_timeline(self):
        for prefix in ("", "zh/"):
            topic_page = self.pages[f"{prefix}topics/index.html"]
            self.assertTrue(set(self.catalogue.topics) <= topic_page.anchors())
            stage = f"{prefix}stages/build-and-inspect/index.html"
            self.assertIn(f"{prefix}explore/index.html", self.hrefs(stage))
            self.assertIn("trade-timeline", self.pages[f"{prefix}explore/index.html"].anchors())

    def test_visual_catalogue_matches_the_fictional_flat_and_trade_order(self):
        views = self.catalogue.views
        self.assertEqual(list(views), ["flat-plan", "trade-timeline", "drawings", "bathroom-section"])
        self.assertEqual({item["id"] for item in views["flat-plan"]["selections"]}, set(self.catalogue.rooms))
        self.assertEqual([item["sheet_id"] for item in views["drawings"]["selections"]], self.catalogue.case["sheets"])
        self.assertEqual([item["label"]["zh-Hant-HK"] for item in views["trade-timeline"]["selections"]],
                         ["清拆", "水電", "坭水/防水", "木工（前期）", "油漆", "木工（後期）", "雜項", "交收"])
        self.assertEqual([lane["id"] for lane in views["trade-timeline"]["lanes"]], ["estate-permissions", "procurement", "inspections"])
        self.assertEqual([item["id"] for item in views["bathroom-section"]["selections"]],
                         ["finish", "bedding", "waterproofing", "screed", "substrate"])
        for prefix in ("", "zh/"):
            page = f"{prefix}explore/index.html"
            self.assertTrue(set(views) <= self.pages[page].anchors())
            self.assertIn(f"{prefix}lessons/joinery-and-appliances/index.html", self.hrefs(page))

    def test_worked_records_use_one_case_scope_and_link_back_to_lessons(self):
        records = self.catalogue.records
        self.assertEqual(set(records), {"quote-comparison", "handover-checklist", "sample-snag"})
        compare = records["quote-comparison"]
        self.assertEqual({(quote["scope_id"], quote["revision"]) for quote in compare["quotes"]},
                         {("kitchen-dishwasher", self.catalogue.case["drawing_revision"])})
        by_line = {line["id"]: line for line in compare["lines"]}
        self.assertTrue(all(price["status"] == "owner" for price in by_line["dishwasher-supply"]["pricing"].values()))
        self.assertEqual(by_line["connections"]["pricing"]["quote-a"]["status"], "excluded")
        self.assertEqual(by_line["connections"]["pricing"]["quote-b"]["status"], "allowance")
        self.assertEqual({room["id"] for room in records["handover-checklist"]["rooms"]}, set(self.catalogue.rooms))
        for prefix in ("", "zh/"):
            for key, record in records.items():
                path = f"{prefix}records/{key}/index.html"
                lesson = f"{prefix}lessons/{record['lesson_id']}/index.html"
                self.assertIn(lesson, self.hrefs(path))
                self.assertIn(path, self.hrefs(lesson))
                self.assertIn(path, self.hrefs(f"{prefix}reference/index.html"))

    def test_both_safety_cases_only_offer_cited_resolutions(self):
        for question_id in ("protected-wall-choice", "concealment-choice"):
            question = self.catalogue.questions[question_id]
            expected = "halt" if question_id == "protected-wall-choice" else "missing-evidence"
            self.assertTrue(all(choice["outcome"] == expected and choice["source_id"] in question["source_ids"] for choice in question["choices"]))
            for prefix in ("", "zh/"):
                page = f"{prefix}lessons/{question['lesson_id']}/index.html"
                self.assertIn(question_id, self.pages[page].anchors())

    def test_practice_links_share_stable_catalogue_ids(self):
        for prefix in ("", "zh/"):
            lesson = f"{prefix}lessons/compare-quotes/index.html"
            paths = [link["href"] for link in self.pages[lesson].attributes("a") if link.get("data-practice-question") == "quote-scope-choice"]
            self.assertEqual(len(paths), 1)
            self.assertIn("scope=lesson&key=compare-quotes&start=quote-scope-choice", paths[0])
            self.assertEqual(self.resolve(lesson, paths[0]), f"{prefix}practise/index.html")
            self.assertIn("study-data", self.pages[f"{prefix}practise/index.html"].anchors())
            self.assertIn("study-data", self.pages[f"{prefix}revision/index.html"].anchors())

    def test_local_links_and_anchors_resolve(self):
        for page, parser in self.pages.items():
            for tag, attribute in (("a", "href"), ("link", "href"), ("script", "src"), ("form", "action")):
                for node in parser.attributes(tag):
                    if attribute not in node:
                        continue
                    href = node[attribute]
                    parts = urlsplit(href)
                    if parts.scheme or parts.netloc:
                        self.assertIn(parts.scheme, {"https", "http"})
                        continue
                    target = self.resolve(page, href)
                    self.assertTrue((self.output / target).is_file(), (page, href, target))
                    if parts.fragment:
                        self.assertIn(unquote(parts.fragment), self.pages[target].anchors(), (page, href))

    def test_public_output_contains_only_site_pages_and_assets(self):
        expected = {"index.html", "assets/atlas.css", "assets/discovery.mjs", "assets/explore.mjs", "assets/diagrams/atlas-diagrams.css", "assets/progress.mjs", "assets/study.mjs"}
        shared_routes = ("topics", "stages", "explore", "practise", "reference", "revision", "search")
        for prefix in ("", "zh/"):
            expected.add(f"{prefix}index.html")
            expected.update(f"{prefix}{route}/index.html" for route in shared_routes)
            expected.update(f"{prefix}lessons/{slug}/index.html" for slug in self.catalogue.lessons)
            expected.update(f"{prefix}stages/{slug}/index.html" for slug in self.catalogue.stages)
            expected.update(f"{prefix}records/{slug}/index.html" for slug in ("quote-comparison", "handover-checklist", "sample-snag"))
        allowed = {path.relative_to(self.output).as_posix() for path in self.output.rglob("*") if path.is_file()}
        self.assertEqual(allowed, expected)
        for page in self.pages:
            text = (self.output / page).read_text(encoding="utf-8")
            self.assertNotIn("Reference/SS", text)
            self.assertNotIn('"sha256"', text)
            self.assertNotIn("interior-designer-hk/references/", text)

    def test_rebuild_rejects_extra_output_without_overwriting_or_deleting_it(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            (output / "index.html").write_text("Previous site", encoding="utf-8")
            extra = output / "editorial-note.md"
            extra.write_text("Private material", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "editorial-note.md"):
                build_site(HTML / "content", output)
            self.assertEqual((output / "index.html").read_text(encoding="utf-8"), "Previous site")
            self.assertEqual(extra.read_text(encoding="utf-8"), "Private material")

    def test_search_entries_point_to_public_pages_and_anchors(self):
        for prefix in ("", "zh/"):
            page = f"{prefix}search/index.html"
            markup = (self.output / page).read_text(encoding="utf-8")
            index = json.loads(re.search(r'<script type="application/json" id="search-index">(.*?)</script>', markup).group(1))
            collections = {"lesson": self.catalogue.lessons, "term": self.catalogue.terms, "source": self.catalogue.sources}
            for kind, records in collections.items():
                self.assertEqual({entry["id"] for entry in index if entry["kind"] == kind}, set(records))
            for entry in index:
                target = self.resolve(page, entry["href"])
                self.assertTrue(target.startswith(prefix))
                self.assertIn(target, self.pages)
                fragment = urlsplit(entry["href"]).fragment
                if fragment:
                    self.assertIn(fragment, self.pages[target].anchors())

    def test_filtered_search_index_includes_sources_via_glossary_usage(self):
        markup = (self.output / "search/index.html").read_text(encoding="utf-8")
        index = json.loads(re.search(r'<script type="application/json" id="search-index">(.*?)</script>', markup).group(1))
        glossary = next(entry for entry in index if entry["id"] == "domain-glossary")
        self.assertIn("FF&E", glossary["aliases"])
        self.assertTrue(any("interior-anthropometrics-ergonomics" in context.get("topic", [])
                            and "design-and-coordinate" in context.get("stage", []) for context in glossary["facets"]))


class ReleaseBuildTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.repo = Path(workspace.name)
        self.site = self.repo / "HTML"
        self.content = self.site / "content"
        self.output = self.site / "public"
        copytree(HTML / "content", self.content)
        copytree(HTML / "assets", self.site / "assets")
        references = json.loads((self.content / "references.json").read_text(encoding="utf-8"))
        self.sources = {source["id"]: source for source in references["sources"]}
        for source in self.sources.values():
            relative = source["internal"]["path"]
            destination = self.repo / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            copy2(HTML.parent / relative, destination)
        location = patch("build_site.SITE_ROOT", self.site)
        location.start()
        self.addCleanup(location.stop)
        self.build()
        self.previous = self.snapshot()

    def snapshot(self):
        return {path.relative_to(self.output).as_posix(): path.read_bytes()
                for path in self.output.rglob("*") if path.is_file()}

    def build(self):
        build_site(self.content, self.output, release=True)

    def mutate(self, filename, change):
        path = self.content / filename
        data = json.loads(path.read_text(encoding="utf-8"))
        change(data)
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def test_previous_release_survives_a_changed_source(self):
        source = self.repo / self.sources["ceiling-coordination"]["internal"]["path"]
        with source.open("ab") as stream:
            stream.write(b"\nUpdated test evidence\n")
        with self.assertRaisesRegex(ValueError, "ceiling-coordination.*ceiling-and-lighting"):
            self.build()
        self.assertEqual(self.snapshot(), self.previous)

    def test_previous_release_survives_a_missing_translation(self):
        def remove_translation(data):
            lesson = next(row for row in data["lessons"] if row["id"] == "compare-quotes")
            del lesson["content"]["zh-Hant-HK"]["answer"]

        self.mutate("study.json", remove_translation)
        with self.assertRaisesRegex(ValueError, "compare-quotes.*zh-Hant-HK.*answer"):
            self.build()
        self.assertEqual(self.snapshot(), self.previous)

    def test_release_requires_all_worked_records(self):
        self.mutate("records.json", lambda data: data["records"].pop(0))
        with self.assertRaisesRegex(ValueError, "Pilot records.*missing.*quote-comparison"):
            self.build()
        self.assertEqual(self.snapshot(), self.previous)

    def test_release_requires_the_registered_subskills_even_when_count_is_correct(self):
        def replace_topic(data):
            topic = next(row for row in data["topics"] if row["id"] == "interior-sustainability-wellness")
            topic["id"] = "interior-replacement-topic"

        def update_lesson_topic(data):
            lesson = next(row for row in data["lessons"] if row["id"] == "retain-or-replace")
            lesson["topic_id"] = "interior-replacement-topic"

        self.mutate("index.json", replace_topic)
        self.mutate("study.json", update_lesson_topic)
        with self.assertRaisesRegex(ValueError, "Pilot subskills.*missing.*interior-sustainability-wellness"):
            self.build()
        self.assertEqual(self.snapshot(), self.previous)

    def test_release_rejects_broken_generated_links(self):
        def broken_pages(catalogue):
            pages = generate_pages(catalogue)
            pages[localized_path("en", "home")] += '<a href="missing-release-page.html">Missing</a>'
            return pages

        with patch("build_site.generate_pages", broken_pages):
            with self.assertRaisesRegex(ValueError, "index.html.*missing-release-page.html"):
                self.build()
        self.assertEqual(self.snapshot(), self.previous)

    def test_release_rejects_incorrect_language_target(self):
        def broken_pages(catalogue):
            pages = generate_pages(catalogue)
            path = localized_path("en", "home")
            pages[path] = pages[path].replace('href="zh/index.html"', 'href="zh/explore/index.html"')
            return pages

        with patch("build_site.generate_pages", broken_pages):
            with self.assertRaisesRegex(ValueError, "index.html.*language"):
                self.build()
        self.assertEqual(self.snapshot(), self.previous)

    def test_failed_promotion_restores_the_previous_build(self):
        rename = Path.rename

        def fail_promotion(source, destination):
            if source.name == "candidate" and destination == self.output:
                raise OSError("simulated promotion failure")
            return rename(source, destination)

        with patch.object(Path, "rename", fail_promotion):
            with self.assertRaisesRegex(OSError, "simulated promotion failure"):
                self.build()
        self.assertEqual(self.snapshot(), self.previous)

    def test_release_requires_every_candidate_asset(self):
        def incomplete_write(output, pages):
            write_site(output, pages)
            (output / "assets" / "study.mjs").unlink()

        with patch("build_site.write_site", incomplete_write):
            with self.assertRaisesRegex(ValueError, "missing assets/study.mjs"):
                self.build()
        self.assertEqual(self.snapshot(), self.previous)

    def test_release_checks_practice_data_in_the_rendered_editions(self):
        def remove_question(data):
            data["questions"].pop()
            return data

        def swap_languages(data):
            targets = data["links"]["practise"]
            targets["en"], targets["zh-Hant-HK"] = targets["zh-Hant-HK"], targets["en"]
            return data

        for mutate, error in (
            (lambda _: None, "missing study-data"),
            (remove_question, "published questions.*missing"),
            (swap_languages, "study-data.*practise.*en"),
        ):
            with self.subTest(error=error):
                def broken_pages(catalogue):
                    pages = generate_pages(catalogue)
                    path = localized_path("zh-Hant-HK", "practise")

                    def replace_payload(match):
                        data = mutate(json.loads(match[2]))
                        if data is None:
                            return ""
                        return match[1] + json.dumps(data) + "</script>"

                    pages[path] = re.sub(r'(<script type="application/json" id="study-data">)(.*?)</script>',
                                         replace_payload, pages[path])
                    return pages

                with patch("build_site.generate_pages", broken_pages):
                    with self.assertRaisesRegex(ValueError, error):
                        self.build()
                self.assertEqual(self.snapshot(), self.previous)

    def test_release_checks_catalogue_references_in_deep_links(self):
        for route, identifier, valid, invalid, error in (
            ("lesson", "compare-quotes", "scope=lesson&amp;key=compare-quotes", "scope=lesson&amp;key=wrong", "practice link"),
            ("explore", None, "view=drawings&amp;selection=p3", "view=drawings&amp;selection=missing", "visual link"),
        ):
            with self.subTest(route=route):
                def broken_pages(catalogue):
                    pages = generate_pages(catalogue)
                    path = localized_path("en", route, identifier)
                    self.assertIn(valid, pages[path])
                    pages[path] = pages[path].replace(valid, invalid, 1)
                    return pages

                with patch("build_site.generate_pages", broken_pages):
                    with self.assertRaisesRegex(ValueError, error):
                        self.build()
                self.assertEqual(self.snapshot(), self.previous)


if __name__ == "__main__":
    unittest.main()
