# Mobile quick-study review

**30 November 2026 · Hold scope · Completed with concerns**

The Hong Kong Interior Design Revision Atlas at revision `398f0f5` supports a complete two-question quotation lesson in English and Hong Kong Traditional Chinese. A learner can compare the dishwasher exclusions in two fictional bids, answer a scenario, read why the choices differ, and retry a mistake. The main obstacle is continuing an interrupted lesson through the route the learner remembers.

## Walkthrough

```mermaid
flowchart TD
    H[Home] --> T[By topic]
    H --> S[By renovation stage]
    T --> L[Comparing quotes]
    S --> Q[Quote and appoint]
    Q --> L
    L --> P[Two-question practice]
    P --> F[Answer and bilingual feedback]
    F --> R[Return to Home]
    R -->|Resume practice| N[Next unanswered question]
    R -->|Resume reading| L
    L -->|Practise this lesson again| D[New set starts at question one]
    N --> M[Results and My revision]
    M -->|Retry a miss| F
```

Each edition started in a fresh Chrome context with touch and mobile emulation at 375 × 812 CSS pixels. Both topic and renovation-stage routes reached the same lesson. Both runs recorded a deliberately wrong scenario answer, switched language on the feedback, resumed the recall card through Home, finished the set and retried correctly. The retry queue cleared and the first attempt remained recorded. The measured Home, topic, lesson, question, feedback and summary screens all fit the viewport width. Neither walkthrough raised a browser script error.

## Priorities

1. **Make the lesson's practice link recognize unfinished work.** After completing the recall card, returning via *Resume reading → Practise this lesson* opened another set at question 1 of 2 in both editions. Two unfinished sets then existed for the same lesson. The original answers survived. A returning learner should see a clearly labelled way to continue at question 2, with a separate action for a deliberate fresh attempt. Preserve the existing ability to practise again. See `HTML/pages.py` line 313 and `HTML/assets/study.mjs` line 402.
2. **Bring Resume practice into the first phone screen.** On a return visit its top edge was 1,144 CSS px down the English homepage and 1,007 px down the Chinese homepage. Both positions follow the flat-case introduction. Move the existing resume controls above the browse routes when a set is active. Also consider labelling the lesson practice link with its two-question length. On the lesson itself the short answer started at 406/408 px and the practice link at 1,264/1,113 px (English/Chinese). See `HTML/pages.py` lines 227 and 313.
3. **Carry the selected answer across a language switch.** Selecting the option that assumes Quote B's allowance is fixed, then changing language before tapping *Check answer*, preserved the session and scenario but cleared the radio selection in both directions. Switching after submission preserved the feedback. Keep the pending choice tied to the session, question and stable choice ID, and leave the scored attempt untouched until submission. See `HTML/assets/study.mjs` lines 396, 515 and 541.

## Review coverage

| Area | Evidence and assessment |
|---|---|
| Architecture | The Python build generates localised pages. Shared question IDs connect the page-specific JavaScript to one browser-local progress record. The lesson entry point always creates a session, which accounts for priority 1. |
| Errors and recovery | The browser suite exercised unavailable storage, a missing question and a set removed in another tab. The storage notice and skip route let a reader continue. Invalid JSON recovers to empty progress. The mobile re-entry and draft-loss cases give no indication that prior context changed. |
| Security and privacy | The reviewed path uses local static assets and browser storage. The language-switch URL can include the submitted choice and question while transferring feedback. This is a local pilot review. Hosting logs, headers and third-party integrations were outside the inspected environment. |
| Interactions and data flow | Fresh and returning visits, wrong and correct submissions, translated feedback, a retry and a partially completed set were exercised. A fresh session has no resume link, an unanswered selection exists only in the current view, and submitted results survive language changes. |
| Code quality | Translations share the study controller and stable IDs. The separation between scope-based start URLs and session-based resume URLs is explicit in code but the lesson link gives no cue about which operation it performs. |
| Tests | The release build, 45 Python tests, 10 Node tests and 20 repository Chrome journeys passed. Two additional phone-sized walkthroughs exposed the three priorities. Add assertions for pending selection across language changes, unfinished sets reopened from the lesson, and resume visibility in both languages. |
| Observability | Build and journey failures are visible to maintainers. No existing test measured the returning user's first-screen resume position or asserted draft selection across an ordinary language change. These local checks can cover both without collecting readers' study histories. |
| Database and state | Each locale reads the same versioned storage key. A correct retry cleared the queue while preserving the original miss. Separate session IDs explain how two unfinished copies coexist. Browser-local storage can become unavailable, and the progress unit tests cover its fallback and reset. |
| API and URL contracts | The study journey uses static routes with scope, session and question parameters. A session link resolved in both editions on the same origin. Reopening scope and reopening session have different observed outcomes. There is no application server API on this path. |
| Performance | On the local preview, the practice page's navigation and resource transfer sizes totalled about 134 KB in either language. The page embeds both languages' question content. Remote latency, low-end device speed and a larger catalogue were unmeasured. |
| Design and accessibility | The short answer begins within the first screen. In the unfiltered topic list the first quotation lesson link sits 2,675 px down in English and 2,227 px down in Chinese. Search, filters and stage navigation provide alternate routes. Touch operation and viewport fit were exercised. Physical iOS/Android, spoken screen readers and human time-to-completion remain unverified. |

**Recommended decision.** Prioritize continuation of an existing set from the lesson. Keep the current fictional flat, two languages, stage/topic routes and practice bank. New lessons, accounts, hosting changes and a guided-session redesign fall outside the agreed review. The separate publication checks remain recorded in `HTML/content/EDITORIAL-REVIEW.md`.

**Test environment.** The first browser runner could not read the workspace preview across execution contexts. A fresh release build in an isolated temporary directory ran the unchanged repository journeys successfully. The additional walkthroughs used that same local build. No application code or catalogue content was edited.
