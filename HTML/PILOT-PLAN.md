# Hong Kong Interior Design Revision Atlas Pilot Implementation Plan

> **For agentic workers** Required sub-skill upon authorization to implement is `superpowers:subagent-driven-development` or `superpowers:executing-plans`. Steps use checkbox syntax for tracking.

**Goal** Publish a bilingual learning atlas that helps Hong Kong readers understand a compact flat renovation from briefing to defect follow-up.

**Architecture** Generate both language editions from one reviewed catalogue. Use ordinary linked pages and small browser modules for search, diagrams, practice and revision. Keep editorial evidence in the repository and publish only the generated site.

**Tech stack** Python 3.13 standard library, UTF-8 JSON, HTML and CSS, browser JavaScript modules, Node for state tests, and Playwright with Chromium for browser journeys. Node 24 was verified in this workspace. The local virtual environment’s Python launcher reports 3.13.2 and fails to load its standard library in the planning environment. Set up a working interpreter at implementation time. Playwright is a test dependency.

**Spec** [Approved pilot specification](SPEC.md)

## Global constraints

- Ship one fictional Hong Kong flat, 10 lessons and 16 practice items together in English and Traditional Chinese. Index all 16 subskills across six groups and all seven project stages. Show **Lesson available**, **Reviewed reading** or **Planned** from actual coverage.
- Keep **By topic** and **By renovation stage** equally prominent. Give each lesson one stable ID and one address per language. The same IDs drive both indexes, Explore, Practice and My revision.
- Start with the master skill’s Foundation Quick Reference. Use the owning subskills for technical detail, the domain glossary for trade terms, and the deliverables catalogue for teaching records. Follow Hong Kong applicability and safety rules. [Master skill](../interior-designer-hk/SKILL.md) · [Configuration](../interior-designer-hk/references/config.json) · [Compliance rules](../interior-designer-hk/references/compliance.md) · [Operational SOPs](../interior-designer-hk/references/operational.md) · [Glossary](../interior-designer-hk/references/domain_terms.json) · [Deliverables](../interior-designer-hk/references/templates/deliverables.md)
- Cite claims at the point of use. Label official requirements, estate or lease conditions, project contract terms, manufacturer evidence, industry guidance, educational references and field commentary by their role. Verify current applicability before publishing governed or product-dependent claims. Case content and diagrams use original fictional examples without raw archives or private material. [Source register](../interior-designer-hk/references/source-register.md)
- Support keyboard and narrow-screen use throughout. Give every interactive diagram an equivalent list, accessible labels and translated descriptions. Progress stays in the current browser. Handover checklist selections last for the current visit. Pilot scope excludes accounts, sync, uploads, live submissions and automated compliance scoring.
- Keep implementation under `HTML/` and publish only `HTML/public/`. Use the architecture repository as a reference for static generation, stable IDs and browser-local history. This plan is ready for review before implementation is authorized.

## Review focus

| Input or failure mode | Expected behaviour and test owner |
|---|---|
| A reviewed source changes before release | Name the affected record, stop release validation and preserve the last good output. Task 1 `test_changed_source_blocks_release`. |
| A reader enters a translated lesson directly on a site served under a subdirectory | Language and topic/stage links work without prior navigation. Task 4 `test_subdirectory_deep_link`. |
| A Chinese term or acronym is searched with a conflicting filter | Show empty results and a clear action. Keep the query on clearing filters and restore the previous URL on Back. Task 4 `test_search_filter_history`. |
| A room, detail or sequence link has a stale selection | Open the correct view with its list and a valid default selection. Task 5 `test_stale_selection_falls_back`. |
| Browser storage throws or contains an invalid payload | Study remains usable without corrupt counts or a blank page. Task 7 `test_unavailable_storage` and `test_invalid_state`. |

## Phase map and file ownership

Paths in the rest of the plan are relative to `HTML/`. Each phase ends with a local reviewable result. Phase 5 produces the release candidate.

| Phase | Tasks and dependencies | Files and exit milestone |
|---|---|---|
| **1. Content and evidence** | 1 catalogue contract → 2 pilot writing and review | `catalogue.py`, `content/index.json`, `content/study.json`, `content/references.json`, `content/EDITORIAL-REVIEW.md`, `tests/test_catalogue.py`. Ten reviewed lesson pairs and 16 question pairs validate against source records. |
| **2. Site and discovery** | 3 page generation → 4 search and references. Uses Phase 1. | `build_site.py`, `pages.py`, `assets/atlas.css`, `assets/discovery.mjs`, `tests/test_site.py`, `tests/journeys.mjs`. Both indexes link to readable pages in both languages. |
| **3. Visual learning** | 5 room, drawing and sequence views → 6 quotes, checklist and safety cases. Uses Phases 1–2. | `content/explore.json`, `content/records.json`, `assets/explore.mjs`, original art under `assets/diagrams/`, plus catalogue, page and browser checks. The case can be followed from plan to snag record. |
| **4. Practice and revision** | 7 progress model → 8 study interface. Uses Phases 1–3. | `assets/progress.mjs`, `assets/study.mjs`, `tests/progress.test.mjs`, plus page and journey checks. A session can be completed and resumed across language editions. |
| **5. Release verification** | 9 integrate and audit. Uses Phases 1–4. | `README.md`, editorial approval record, final browser journeys and generated `public/`. A maintainer can reproduce the candidate and verify every spec journey. |

**Local commands.** Run the task commands from `HTML/`. Set PowerShell’s `$atlasPython` to the working Python 3.13 executable and confirm `& $atlasPython -c 'import json, unittest, http.server'` succeeds. At Task 4, serve the build with `& $atlasPython -m http.server 8765 --bind 127.0.0.1 --directory public` and run the browser tests from another shell. The future browser harness accepts `ATLAS_BASE` for an existing server and one test name or group as an argument. Use Playwright only for tests. For subdirectory verification, serve a temporary parent directory containing the generated site at `/atlas/`.

## Phase 1 · Content and evidence

### Task 1 · Catalogue and publication validation

**Files** `catalogue.py`, `content/index.json`, `content/study.json`, `content/references.json`, `tests/test_catalogue.py`.

**Interfaces** `load_catalogue(content_dir: Path, repo_root: Path, *, release: bool = False) -> Catalogue`. `Catalogue` exposes ID-keyed collections for `groups`, `topics`, `stages`, `rooms`, `lessons`, `questions`, `terms`, `sources`, `views` and `records`. Views and records start empty and gain content in Tasks 5–6. `public_source(source: dict) -> dict` returns the allowed public fields only.

- [ ] Add failing tests for duplicate IDs, missing locale text, an invalid cross-reference and a missing required source field. In `test_changed_source_blocks_release`, change a local source fixture after recording its fingerprint and assert the release error identifies the source and affected lesson. Assert `public_source()` excludes internal paths, editorial notes and fingerprints.
- [ ] Run `& $atlasPython -m unittest discover -s tests -p test_catalogue.py`. Expect failures for the missing catalogue contract.
- [ ] Implement `load_catalogue()` and `public_source()`. Use `en` and `zh-Hant-HK` for localized fields and locale-independent IDs. A source record stores title, issuer, type, edition or date, locator, public URL where available, and verified date and applicability where required. Internal evidence stores a repo-relative path plus SHA-256 digest. Published content references source IDs. Check exact pilot totals in release mode once the fields required for the relevant phase exist, and enable the complete gate in Task 9.
- [ ] Run the catalogue suite. Expect green tests including the changed-source fixture and the public allowlist test. Commit the catalogue contract and fixtures.

### Task 2 · Author and review the bilingual flat case

**Files** `content/index.json`, `content/study.json`, `content/references.json`, `content/EDITORIAL-REVIEW.md`, `tests/test_catalogue.py`.

**Interfaces** Use Task 1’s catalogue. An `index.json` topic uses the existing subskill slug. Lessons carry `id`, `topic_id`, `stage_ids`, `room_ids`, `source_ids` and localized explanations. Questions carry `id`, `lesson_id`, `kind`, `source_ids` and localized content. Fixed `kind` values are `recall` and `scenario`. Scenario choice IDs and the correct choice stay the same in both languages.

- [ ] Add `test_pilot_content` asserting the lesson IDs below, eight `recall` and eight `scenario` questions with at least one item per lesson, all 16 subskills exactly once, six groups, seven stages and the five flat zones. Assert both locales have text, examples and sources. Assert every untaught topic has a reviewed public reading pointer or **Planned** status.
- [ ] Run the catalogue suite. Expect `test_pilot_content` to fail against the starter records.
- [ ] Author the ten lesson pairs below with one decision, a drawing or record reference, a short answer, a question to ask and source locators. Plan eight reveal-and-self-rate cards and eight scenarios, including drawing identification with a text-choice equivalent. Use one consistent room list, drawing revision and set of fictional records across the case.
- [ ] Review both languages against the sources. Record lesson ID, citation locator, applicability, language reviewer, technical reviewer where needed, decision and checked date. Have the maintainer approve the review record before release. When a claim is unresolved, hold it and use the coverage handling in the spec. [Editorial requirements](SPEC.md#6-editorial-and-publishing-requirements)
- [ ] Run the catalogue suite and review all ten pairs beside their sources. Commit content and approved review entries. Leave any unpublished correction visible in the editorial record.

| Lesson ID | Decision and owning skill sources |
|---|---|
| `brief-and-survey` | What stays and what must be remeasured? Use the HKRIDA brief and survey issue-control guidance. [Briefing](../interior-designer-hk/references/hkrida-design-research-communication.md) · [Drawing review](../interior-designer-hk/references/drawing-review-and-quantity-takeoff.md) |
| `furniture-delivery` | Identify the tight point on the route from lift to furniture position. [Residential FF&E fit](../interior-designer-hk/subskills/interior-anthropometrics-ergonomics/references/residential-ffe-fit-and-selection.md) |
| `pre-start-approvals` | Stop a fictional unapproved alteration and identify the professional or estate review path. Avoid implying that one approval settles all obligations. [Hard stops](../interior-designer-hk/references/compliance.md#hard-stops-halt-and-offer-remediated-options) · [Trade credentials](../interior-designer-hk/references/trade-credentials-and-service-evidence.md) |
| `read-the-drawings` | Trace a cabinet tag between P1 and P7 and check that the sheets share the issued revision. [Mini tender set](../interior-designer-hk/references/cases/hk-residential-mini-tender-set.md) |
| `ceiling-and-lighting` | Find a fitting conflict and ask about access and clear height. [MEP coordination](../interior-designer-hk/subskills/interior-mep-clash-detection/interior-mep-clash-detection.md) · [Lighting](../interior-designer-hk/subskills/interior-lighting-science/interior-lighting-science.md) |
| `bathroom-threshold` | Explain the wet-to-dry level difference and identify the measured datum and system detail to check. [Build-up](../interior-designer-hk/subskills/interior-thickness-build-up/references/hkedca-masonry-screed-waterproof.md) · [Interfaces](../interior-designer-hk/subskills/interior-interface-detailing/interior-interface-detailing.md) |
| `joinery-and-appliances` | Find a blocked appliance service path or missing ventilation allowance and identify required product evidence. [Appliance coordination](../interior-designer-hk/subskills/interior-mep-clash-detection/references/kitchen-appliance-coordination.md) · [Millwork](../interior-designer-hk/subskills/interior-millwork-technical/interior-millwork-technical.md) |
| `compare-quotes` | Identify an owner-supplied item, exclusions and an unresolved allowance. Ask for written scope clarification. [HKRG quotation and tender checks](../interior-designer-hk/subskills/interior-tendering-qa/references/hkrg-standard-quotation-contract.md) |
| `before-concealment` | Surface missing inspection, test or record evidence before closure. Explain what visual records can establish. [Stage inspections](../interior-designer-hk/subskills/interior-site-supervision/references/residential-stage-inspections.md#services-before-concealment) |
| `handover-and-defects` | Identify a room snag, a closeout document and a defect that needs follow-up. [HKRG self-inspection](../interior-designer-hk/subskills/interior-handover-dlp/references/hkrg-self-inspection-handover.md) · [Closeout agreements](../interior-designer-hk/subskills/interior-handover-dlp/references/residential-closeout-agreements.md) |

## Phase 2 · Site and discovery

### Task 3 · Generate both editions and the two study routes

**Files** `build_site.py`, `pages.py`, `assets/atlas.css`, `tests/test_site.py`.

**Interfaces** `build_site(content_dir: Path, output_dir: Path, *, release: bool = False) -> None`. `localized_path(locale: str, route: str, item_id: str | None = None) -> PurePosixPath` returns a relative output path. `pages.py` generates Home, Topics, Stages, Lesson, Explore, Practise, Reference and My revision templates. Later tasks fill the last four with their respective records and controls.

- [ ] Add failing site tests asserting index links converge on `lessons/compare-quotes/index.html` and `zh/lessons/compare-quotes/index.html` within each locale, with reciprocal language links. Assert a fresh lesson has topic and stage links and every subskill is represented. Add an output inventory check that accepts generated pages, public data and allowlisted assets only.
- [ ] Run `& $atlasPython -m unittest discover -s tests -p test_site.py`. Expect a failure before the generator exists.
- [ ] Implement generation with HTML escaping, relative URLs, correct document language, keyboard-visible focus, responsive navigation and readable source sections. The Home page exposes both main routes and a guided flat entry. Stage pages show decisions, roles, records, omissions and next steps. Set `Build and inspect` to link the trade timeline. Generate coverage and counts from published records.
- [ ] Run the site suite and `& $atlasPython -B build_site.py`. Expect all internal links, locale pairs and output inventory checks to pass. Commit the generator and page templates.

### Task 4 · Bilingual search, filters and source details

**Files** `assets/discovery.mjs`, `pages.py`, `content/references.json`, `tests/test_site.py`, `tests/journeys.mjs`.

**Interfaces** `matchIndex(entries, query, filters) -> SearchEntry[]`, where `filters` uses `topic`, `stage`, `room`, `project_type` and `coverage`. Build emits entries for `lesson`, `term` and `source` with localized labels, aliases, public URLs and applicable filters. A source control references a `source_id` from the catalogue.

- [ ] Add failing browser journeys. `test_search_filter_history` uses `假天花`, `false ceiling` and `RCP` to reach `ceiling-and-lighting`, combines filters, clears a conflicting filter and uses Back to restore the search. Assert the content explains a false ceiling and a reflected ceiling plan as different concepts. `test_subdirectory_deep_link` opens a Chinese lesson directly under `/atlas/` and follows language and index links. `test_source_focus` opens and closes a source by keyboard and checks focus returns to the same control.
- [ ] Serve the site and run `node tests/journeys.mjs discovery`. Expect failures where search, the source controls or URL context are missing.
- [ ] Implement `matchIndex()`, grouped search results and URL-backed filters. Index aliases from the domain glossary and cite term use in lessons. Add labelled source disclosures with source type, issuer and locator. Preserve the result URL in browser history and preserve focus when closing source details.
- [ ] Run the site suite and discovery journeys against the rebuilt output. Expect all three named behaviours to pass. Commit search, glossary and source controls.

## Phase 3 · Visual learning

### Task 5 · Room plan, trade timeline and drawing views

**Files** `content/explore.json`, `catalogue.py`, `pages.py`, `assets/explore.mjs`, `assets/diagrams/`, `tests/test_site.py`, `tests/journeys.mjs`.

**Interfaces** `selectView(views, viewId, selectionId) -> { view, selection }`. View records contain ordered, localized selections with `id`, `lesson_id` or reviewed `source_id`, labels, text descriptions and applicable evidence limits. The view URL carries a `selection` parameter. Use view IDs `flat-plan`, `trade-timeline`, `drawings` and `bathroom-section`.

- [ ] Add failing checks asserting five room selections, sheets `P1`, `P2`, `P3`, `P7`, the ordered eight HKEDCA trades and three parallel lanes for estate permissions, procurement and inspections. Add `test_stale_selection_falls_back` and keyboard journeys from the matching list to a canonical lesson and back.
- [ ] Run the site suite and `node tests/journeys.mjs explore`. Expect the view and selection checks to fail before the views exist.
- [ ] Create original flat and drawing diagrams with matching room IDs, cabinet tags, revision and legends. Implement addressable hotspot selection and equivalent lists. Publish a labelled substrate, waterproofing, bedding and finish layer view for the one authored threshold example. Add stage details that name evidence, responsible roles, overlaps and inspection hold points. Describe the model sequence as typical industry guidance. [HKEDCA sequence](../Reference/HKEDCA-INDEX.md#hk-residential-trade-sequence-summary) · [HKRG roles and acceptance](../Reference/HKRG-INDEX.md)
- [ ] Run the site suite and Explore journeys. On a 375 CSS px viewport, verify every required control is reachable by keyboard and equivalent text. Commit the four visual views.

### Task 6 · Quotation comparison, handover checklist and safety branches

**Files** `content/records.json`, `content/study.json`, `pages.py`, `assets/explore.mjs`, `tests/test_site.py`, `tests/journeys.mjs`.

**Interfaces** A record has stable `id`, `kind`, `lesson_id`, bilingual content and `source_ids`. IDs are `quote-comparison`, `handover-checklist` and `sample-snag`. A scenario choice with `outcome: 'halt'` carries explanatory text, an applicable citation and a referral or remediated option. `outcome: 'missing-evidence'` carries an evidence request and supporting citation.

- [ ] Add failing checks that the two quotes use the same fictional scope and distinguish owner supply, exclusions and allowances. Check that ticking a checklist item affects the current visit only. For the safety case, require a cited referral and no action that continues the stopped branch. For concealment, assert the outcome lists missing evidence and the reader can return to the lesson.
- [ ] Run the site suite and `node tests/journeys.mjs records`. Expect failures for missing records and outcomes.
- [ ] Create the linked fictional records, label each as teaching material, and implement the comparison, checklist and snag disclosure. Keep checklist selections in page memory while the checklist is open. Use the exact records and source pointers in both language editions. Provide cited stop and evidence outcomes from the affected lessons and supply the same outcome data to Task 8. [Snag log template](../interior-designer-hk/references/templates/snag-defect-log.md) · [Compliance hard stops](../interior-designer-hk/references/compliance.md#hard-stops-halt-and-offer-remediated-options)
- [ ] Run the site suite and records journeys. Expect quote differences, visit-only checklist state and both authored safety outcomes to pass. Commit the worked records and outcome data.

## Phase 4 · Practice and revision

### Task 7 · Revision state and storage

**Files** `assets/progress.mjs`, `tests/progress.test.mjs`.

**Interfaces** `openProgress(storage) -> { read, update, reset, persistent }`. `createSession(state, sessionId, questionIds) -> State` and `recordResult(state, sessionId, questionId, outcome) -> State` return revised state. Persist under `hk-interior-atlas:progress:v1` for both languages. Session outcomes are `correct`, `missed`, `skipped`, `recalled` and `review-again`. A question without an outcome remains pending. Bookmarks, study marks and last lesson use lesson IDs.

- [ ] Add failing Node tests for live progress, next pending item, skips outside scored totals, self-ratings outside scores, retry success clearing a miss without rewriting the first result, and reset. In `test_unavailable_storage`, throw on storage reads and writes and assert session actions still work in memory with `persistent === false`. In `test_invalid_state`, load malformed JSON or an unsupported version and assert empty safe state.
- [ ] Run `node --test tests/progress.test.mjs`. Expect failure before the state module exists.
- [ ] Implement explicit state transitions and separate session results from the retry queue. Snapshot the ordered IDs in each session. Use only currently published IDs when opening new sets. If a saved question disappears, show its unavailable status and allow the session to advance.
- [ ] Run the Node suite. Expect green state tests with storage available, unavailable and invalid. Commit the revision state module.

### Task 8 · Practice, language switching and My revision

**Files** `assets/study.mjs`, `pages.py`, `assets/atlas.css`, `tests/journeys.mjs`.

**Interfaces** `getSet(questionBank, scope, progress) -> string[]`, with `scope` set to topic, stage, flat case or missed questions. `study.mjs` consumes Task 6 outcome details and Task 7 state. With storage unavailable, retain progress for the current live study view and keep its locale switch in that view.

- [ ] Add a failing journey that starts a quotation scenario through each index, switches language on the current question, answers, reloads and resumes at the next unanswered item. Add checks for recall reveal and self-rating, explicit skip, correct retry, cited feedback, alternate text choices for drawing questions, and browser-local reset and storage status. Assert My revision exposes bookmarks, study marks, active sets and misses using stable IDs.
- [ ] Run `node tests/journeys.mjs study`. Expect failure before interactive practice and My revision exist.
- [ ] Implement question and feedback views, set entry points, the Home resume link, and My revision. Show reasoning and why a plausible alternative fails after answering. Use a separate retry set and ordinary labelled controls. Restore visit state where available, and let a blocked-storage user continue the live set with a visible status.
- [ ] Run the Node tests and study journeys against both language editions. Expect the original session result to survive retry and language switching. Commit practice and revision screens.

## Phase 5 · Release verification

### Task 9 · Review and produce the local release candidate

**Files** `build_site.py`, `catalogue.py`, `tests/test_catalogue.py`, `tests/test_site.py`, `tests/journeys.mjs`, `content/EDITORIAL-REVIEW.md`, `README.md`.

**Interfaces** `build_site.py --release` validates the complete catalogue and editorial evidence before replacing successful output. `node tests/journeys.mjs all` exercises both locales and all feature groups. Generated `public/` is the deployable artifact.

- [ ] Add final release checks for 10 published lesson pairs, 16 published question pairs, both routes, all 16 subskill entries, required visuals and records, all internal links and locale targets, reviewed source metadata and output allowlisting. Exercise a previously successful build followed by a changed source or missing translation. Assert validation reports the dependent item and leaves the previous build usable.
- [ ] Run the catalogue and site suites. Expect the new release-gate assertions to fail until complete validation is wired in.
- [ ] Implement the `--release` gate and document local setup, regeneration, verification and the public directory in `README.md`. Record the maintainer’s bilingual review of lessons, questions, UI text and final diagrams, qualified review where required, and official or manufacturer checks for governed claims. Keep raw source files and internal evidence outside public output.
- [ ] Run `& $atlasPython -m unittest discover -s tests`, `node --test tests/progress.test.mjs`, `& $atlasPython -B build_site.py --release` and `node tests/journeys.mjs all`. Expect green suites and a complete release candidate. Verify the subdirectory journey and manually complete the room, drawing, timeline and question flows at narrow width with keyboard and a screen reader.
- [ ] Compare the candidate with the specification’s five release checks and record the results. Commit the release checks and documentation. Deployment remains a separate action.
