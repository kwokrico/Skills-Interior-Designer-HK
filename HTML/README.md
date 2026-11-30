# Hong Kong Interior Design Revision Atlas

A static, bilingual revision site for readers learning how a Hong Kong flat renovation works. Start **By topic** to answer a specific question or **By renovation stage** to follow the job. **Explore** shows the fictional flat, its four drawing sheets, a trade timeline and a bathroom threshold. **Practise** and **My revision** cover the 22 recall and scenario items across 13 lessons. **Reference** contains the glossary, source notes and worked records.

The pilot draws on the [Interior Designer HK skill](../interior-designer-hk/SKILL.md) and its subskills. The compact flat, quotes and handover records are fictional teaching examples. The [editorial review](content/EDITORIAL-REVIEW.md) records source applicability and the reviews needed before publication.

## Build and preview

From the repository’s `HTML/` directory, use Python 3.12 or later. The build uses the standard library and needs the source files in the repository for evidence checks.

```powershell
$atlasPython = 'python'
& $atlasPython -B build_site.py
& $atlasPython -m http.server 8836 --bind 127.0.0.1 --directory public
```

Set `$atlasPython` to the full path of a working interpreter if needed. Open the [English preview](http://127.0.0.1:8836/) or the [Hong Kong Traditional Chinese preview](http://127.0.0.1:8836/zh/). Refresh after rebuilding. Use the HTTP preview so browser modules and storage work.

Progress belongs to the browser and site origin. The two language editions share lesson status, first attempts and retry history. A different browser, host or port has its own progress. If storage is unavailable, the site shows a notice and keeps progress in memory. Reloading or leaving the study flow can discard that temporary progress. **My revision** can clear this site’s saved study data.

## Build and verify the release candidate

The release build checks bilingual content, source metadata and fingerprints, rendered links and language targets, and the output file inventory before replacing `public/`. A failed validation preserves the previous candidate. If the output directory contains unrelated files, use an empty directory with `--output`.

Run these commands from `HTML/`. Browser journeys require Node.js and Playwright. Install Playwright and its Chromium browser in your test environment, or set `PLAYWRIGHT_MODULE` to an existing Playwright installation and `CHROME_BINARY` to a local Chrome executable.

```powershell
& $atlasPython -B -m unittest discover -s tests
node --test tests/progress.test.mjs
& $atlasPython -B build_site.py --release
node tests/journeys.mjs all
```

The browser suite serves the generated site locally and includes a subdirectory journey. Leave `ATLAS_BASE` unset to use that test server. The generated `public/` directory is the local release candidate. After publication review and approval, copy only its contents to a static host. Relative links support a site root or subdirectory. Generated files are ignored by Git.

## Update the catalogue

Edit the JSON in [content/](content/) and update the [editorial review](content/EDITORIAL-REVIEW.md) when a source, claim or coverage decision changes. Use the [specification](SPEC.md) and [pilot plan](PILOT-PLAN.md) to check scope. If local evidence changes, review the affected entries before refreshing the recorded fingerprint and rebuilding.
