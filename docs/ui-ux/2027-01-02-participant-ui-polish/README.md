# Participant UI polish: visual evidence (2027-01-02)

This folder documents the first UI/UX and accessibility iteration of the participant interface on the branch `feat/ui-ux-polish-v1`, prepared for the 7 January 2027 demonstration. It holds paired before and after screenshots and the review material for the pull request.

- **Scope:** every participant screen and state in `frontend/src/features/runtime/`, and the chat component from `frontend/src/features/ai-interaction/` that the participant view hosts.
- **Out of scope:** the researcher interface, the backend, the API, contracts, specifications, steering, task content and research behavior. None of them changed.
- **Baseline:** `main` at `3b8ed58` (PR #99). The "before" screenshots show that baseline and the "after" screenshots show this branch.

No accessibility compliance is claimed. The limits of this evidence are listed in [Known limitations](#known-limitations).

## Contents

- [How the evidence was produced](#how-the-evidence-was-produced)
- [Design decisions](#design-decisions)
- [Accessibility improvements](#accessibility-improvements)
- [Contribution of the two skills](#contribution-of-the-two-skills)
- [Desktop comparisons (1280 px)](#desktop-comparisons-1280-px)
- [Mobile comparisons (390 px)](#mobile-comparisons-390-px)
- [Text enlarged to 200 percent (640 px)](#text-enlarged-to-200-percent-640-px)
- [After-only evidence](#after-only-evidence)
- [Verification results](#verification-results)
- [Research integrity and condition parity](#research-integrity-and-condition-parity)
- [Known limitations](#known-limitations)
- [Decisions for Maor's review](#decisions-for-maors-review)
- [Proposed convention for future UI/UX iterations](#proposed-convention-for-future-uiux-iterations)
- [File inventory](#file-inventory)

## How the evidence was produced

- Headless Chrome, driven by Playwright from the local npx cache. Playwright is not a project dependency, and the capture script is kept outside the repository.
- The Vite dev server served the code. Every `/api` request was answered from fixed synthetic fixtures or aborted, so no request reached the backend or a database, and no participant progress was created or changed.
- Every fixture text is demonstration text that says it is synthetic ("טקסט הדגמה", "חבילת הדגמה", "תשובת הדגמה מדומה"). The entry screenshots show the placeholder code `DEMO`. The session credential was the placeholder `demo-credential` in browser storage, and it appears in no image.
- The same fixtures, viewports (1280×900, 390×844 and 640×900) and locale (`he-IL`) were used before and after. Screenshots are full page, so their heights follow the content.
- The "before" activity pages are wider than their viewport (1430, 1382 and 2756 px) because the page overflowed horizontally. That overflow is finding A10 and is part of the evidence.

## Design decisions

- **One reading column.** Every participant screen sits in one centered column at most 800 px wide. The hosted chat sits in the same column, so its width relative to the task is unchanged.
- **One surface style.** The heading, instructions and scenario sit directly on the page background. Task materials, the answer area and the chat sit on white cards with one border color and one light shadow, both derived from the primary color token. Cards are not nested.
- **Stage cards.** Entry, start and continue, retry, finished and blocked each show one card, 560 px wide and centered, with a small icon. The icon is decoration only: it is hidden from assistive technology and carries no meaning the text does not.
- **Offer cards.** The company, plan name and marketing text are grouped. A divider follows, then the data allowance and the price side by side with equal weight, so the card favors none of its fields. The offers stay stacked and in their stored order.
- **Offer dialog.** The tabs sit under the title with a divider, and the close button is in a dialog action bar. On narrow screens, tab scroll arrows appear. The order and labels of the four tabs are unchanged.
- **Chat.** The position, label, width and controls are unchanged. The padding matches the other cards. The participant's messages sit at the inline start with a light tint, and replies at the inline end. The sender name above each message still says who wrote it.
- **Tokens and dependencies.** The existing palette, Heebo, MUI, MUI Icons, Hebrew RTL and light mode are kept. No dependency was added.
- **Theme scope.** The participant presentation lives in a separate `participantTheme` that extends the shared theme, so researcher screens are not affected. `theme.ts` is unchanged.

## Accessibility improvements

| Finding | Change | Evidence |
| --- | --- | --- |
| A1 page titles | Each stage sets the tab title from its existing visible heading, identical in every condition | Vitest |
| A2 focus on stage change | Focus moves to the new heading, or to the notice area when a stage has no heading. It never lands on a control, and it does not move on the first view or while loading | Vitest, browser run |
| A4 headings | Participant headings use only theme variants | Code |
| A5 input borders | `#757575`: 4.6:1 on white, 4.3:1 on the page background | Vitest, calculated |
| A6 focus indicator | 2 px `#2563EB` outline (5.2:1 on white), drawn inside the tabs where the tab strip would clip it | Vitest, screenshot |
| A7 chat log | The log is focusable and named after the chat heading. Only messages are announced, and the newest message stays in view | Vitest |
| A10 long text | Unbroken strings wrap instead of overflowing | Browser measurement |
| A12 loading | Each wait has one visible status text, and the spinner is hidden from assistive technology | Vitest |

Browser measurements:

- **Horizontal overflow** at 200 percent text on a 640 px screen: 2116 px before, 0 px after.
- **Focus after a confirmed submission:** the stage container holding "התשובה נשמרה בהצלחה." and the continue button, not the button itself. Measured at both viewports.

## Contribution of the two skills

Before use, I checked both skills' local Project Overrides and licenses. UI/UX Pro Max is MIT, upstream commit `06e6878af77ac4043691a4eefed5063b56679892`, and its license file matches the upstream Git blob `1e71cbf`. Frontend Design is Apache-2.0 and its modified file is marked. Both skills stay Git-ignored and are not part of this change, and none of their scripts were run.

- **UI/UX Pro Max** (used as reference text only): guidance on visible focus, focus after a route change, wrapping long tokens, line length, 44 px touch targets, announcing a wait once, and focusable scroll regions.
- **Frontend Design**: restraint (no gradients, no decorative motion, no nested cards), one memorable element per page, structure that carries information (the divider between an offer's text and its values), and a self-critique pass against screenshots. Its instructions for a new palette, new typefaces and hero sections were not applied, as the project overrides require.

## Desktop comparisons (1280 px)

| Scenario | Before | After |
| --- | --- | --- |
| Entry | ![Entry, before, desktop](before/desktop-entry.png) | ![Entry, after, desktop](after/desktop-entry.png) |
| Start | ![Start, before, desktop](before/desktop-start.png) | ![Start, after, desktop](after/desktop-start.png) |
| Text activity, no AI | ![Text activity without AI, before, desktop](before/desktop-plain-noai.png) | ![Text activity without AI, after, desktop](after/desktop-plain-noai.png) |
| Text activity, AI with chat | ![Text activity with AI, before, desktop](before/desktop-plain-ai.png) | ![Text activity with AI, after, desktop](after/desktop-plain-ai.png) |
| Mobile-plan activity | ![Mobile-plan activity, before, desktop](before/desktop-plan.png) | ![Mobile-plan activity, after, desktop](after/desktop-plan.png) |
| Offer dialog | ![Offer dialog, before, desktop](before/desktop-plan-dialog.png) | ![Offer dialog, after, desktop](after/desktop-plan-dialog.png) |
| Finished | ![Finished, before, desktop](before/desktop-finished.png) | ![Finished, after, desktop](after/desktop-finished.png) |
| Blocked | ![Blocked, before, desktop](before/desktop-blocked.png) | ![Blocked, after, desktop](after/desktop-blocked.png) |

## Mobile comparisons (390 px)

| Scenario | Before | After |
| --- | --- | --- |
| Entry | ![Entry, before, mobile](before/mobile-entry.png) | ![Entry, after, mobile](after/mobile-entry.png) |
| Start | ![Start, before, mobile](before/mobile-start.png) | ![Start, after, mobile](after/mobile-start.png) |
| Text activity, no AI | ![Text activity without AI, before, mobile](before/mobile-plain-noai.png) | ![Text activity without AI, after, mobile](after/mobile-plain-noai.png) |
| Text activity, AI with chat | ![Text activity with AI, before, mobile](before/mobile-plain-ai.png) | ![Text activity with AI, after, mobile](after/mobile-plain-ai.png) |
| Mobile-plan activity | ![Mobile-plan activity, before, mobile](before/mobile-plan.png) | ![Mobile-plan activity, after, mobile](after/mobile-plan.png) |
| Offer dialog | ![Offer dialog, before, mobile](before/mobile-plan-dialog.png) | ![Offer dialog, after, mobile](after/mobile-plan-dialog.png) |
| Finished | ![Finished, before, mobile](before/mobile-finished.png) | ![Finished, after, mobile](after/mobile-finished.png) |
| Blocked | ![Blocked, before, mobile](before/mobile-blocked.png) | ![Blocked, after, mobile](after/mobile-blocked.png) |

## Text enlarged to 200 percent (640 px)

The root font size was set to 200 percent on a 640 px viewport, with the AI text activity and a long unbroken string in its source material. The "before" page is 2756 px wide because that string overflowed.

| Before | After |
| --- | --- |
| ![Text at 200 percent, before](before/zoom200-plain-ai.png) | ![Text at 200 percent, after](after/zoom200-plain-ai.png) |

## After-only evidence

These scenarios were added to the capture script after the "before" run, so they have no "before" image. No "before" image was reconstructed.

| Scenario | Desktop | Mobile |
| --- | --- | --- |
| Confirmed submission, then continue (mocked submission) | ![Saved notice and continue, desktop](after/desktop-saved.png) | ![Saved notice and continue, mobile](after/mobile-saved.png) |
| Keyboard focus on the entry button after Tab | ![Focus ring on the entry button, desktop](after/desktop-focus.png) | ![Focus ring on the entry button, mobile](after/mobile-focus.png) |

Missing comparisons:

- No "before" image of the confirmation screen or of keyboard focus.
- No screenshots of these states: loading, content error with retry, submission failure, session retry, chat history failure, chat send failure, or the chat unavailable notice. Vitest covers them, but no screenshot was taken.

## Verification results

Run on 2027-01-02 on this branch (working tree at `3b8ed58` plus the change), before committing.

| Command | Result |
| --- | --- |
| `npm run format:check` (frontend) | Passed |
| `npm run lint` (frontend) | Passed |
| `npm run typecheck` (frontend) | Passed |
| `npm test` (frontend) | 49 files, 376 tests passed: the 364 existing tests unchanged, plus 12 new |
| `npm run build` (frontend) | Passed. Warning: one chunk is over 500 kB. The warning already appears on `main`: 736.87 kB there, 745.49 kB here |
| `npm run gen:api` | No drift in `src/shared/api/generated` |
| `uv run ruff check .` and `uv run ruff format --check .` (backend) | Passed, 214 files formatted |
| `uv run python scripts/check_single_head.py` | One head `0006` |
| `python scripts/contract_sync.py check` | OK for the five specs |
| `python -m unittest discover -s scripts/tests` | 419 tests passed |
| `npx markdownlint-cli2 --no-globs` on this README | Passed |

Not run locally: backend `pytest`, because it needs the local PostgreSQL and no backend file changed. CI runs it on the pull request.

The 12 new tests:

- Border and focus contrast.
- Shared tokens kept by the participant theme.
- One loading status with no announced spinner.
- Focus after each stage change, never on a control, and no extra start request.
- Tab titles for entry, activity and finished, identical in every condition.
- Chat waits and errors kept out of the live log, and the log focusable and named.

## Research integrity and condition parity

- **Unchanged:** the backend, API contracts, database schema, generated types, timing and measurement, submission and idempotency logic, the session and start requests, assignment, chat availability rules, chat requests and all Hebrew wording. A string comparison of every changed file found no Hebrew text added or changed. The one string removed is the duplicate spinner label "טוען".
- **Spec 03, 10.3 and 16.4:** the existing parity tests pass unmodified. They compare the activity HTML across AI, no-AI and Minimum V1 payloads, with the chat host removed, and they check the order of the content, editor and submit blocks. Every presentation change is in shared runtime components and applies to every condition. The new title test confirms equal tab titles.
- **Spec 03, 16.1:** two cards in stored order, one "פרטים נוספים" button each, and four tabs in the fixed order with fixed labels. The existing tests pass unmodified.
- **Order and chat:** content, then editor, then submit, then chat. The chat is still appended after the submit control in the same column, and it is still mounted only when the existing conditions hold.
- **Focus:** focus never moves to a button, so it cannot start an activity, submit an answer or affect timing. Focusing is a client-side action and sends nothing.
- **No new research-facing elements:** no new instructions, hints, progress indicators or visual cues that favor an offer, an answer or a condition were added.

## Known limitations

- The submit and entry buttons still show an unnamed progress bar while a request is pending. An existing test expects a progress bar there, and naming it would need new wording.
- The static title in `frontend/index.html`, "מחקר פער דיגיטלי ובינה מלאכותית", mentions AI. Every participant sees it on first load and while a restored session loads. This is pre-existing, and `index.html` was out of scope.
- The start, continue and retry stages have no heading of their own, so they keep the previous tab title.
- No screen reader was used, contrast was calculated and not measured in a browser, the 200 percent check changed the root font size rather than using browser zoom, and no person tested the flow.
- Several states have no screenshots (see [After-only evidence](#after-only-evidence)).

## Decisions for Maor's review

1. **Chat prominence.** The bubble layout, the participant tint and the card padding changed. The position, label, width and controls did not. Is the chat's prominence relative to the task still acceptable, or should a research reader confirm it?
2. **Condition parity.** Please confirm that the new tab titles, stage cards and shared card styling raise no parity concern. They are identical in every condition, and the chat region is the only difference.
3. **Shared infrastructure.** `frontend/src/shared/theme/participantTheme.ts`, the new exports in `frontend/src/shared/theme/index.ts` and the new `frontend/src/shared/components/LoadingStatus.tsx` are shared files, so `development-workflow.md` requires your review before merge. Is a participant-scoped theme the right seam, or should some overrides move into the shared theme?
4. **New keyboard tab stops.** The chat log has one (AI condition only, inside the approved chat region), and the text panels of the offer dialog have one. Are both acceptable?
5. **Skipped as research-sensitive.** Side-by-side offer cards, a progress indicator, a skip link and any new wording were not added. Should any of them be proposed to the research side?
6. **The `index.html` title**, which mentions AI (see [Known limitations](#known-limitations)). Should it change, and who decides?
7. **This convention.** Should the convention below be adopted into the workflow documents?

## Proposed convention for future UI/UX iterations

This is a proposal for peer review. It changes no steering or workflow rule until both developers adopt it.

1. Each design iteration gets its own folder `docs/ui-ux/<yyyy-mm-dd>-<topic>/` with `before/`, `after/` and a `README.md`.
2. Screenshots come in pairs with the same file name in `before/` and `after/`, taken with the same fixtures, viewport and locale.
3. Every iteration covers desktop and mobile, and adds enlarged text where layout is affected.
4. Screenshots use synthetic data only: no real participant data, codes, credentials, tokens or research content. The capture mocks the API, so no database is read or changed.
5. The visual evidence is committed to GitHub with the change it documents, and missing comparisons are stated, never reconstructed.
6. The pull request embeds representative comparisons and links to the iteration README.
7. Peer review happens before merge, and research-sensitive presentation questions are listed for the reviewer.

## File inventory

- `before/`: 17 PNG files (8 desktop, 8 mobile, 1 at 200 percent text).
- `after/`: 21 PNG files (the same 17 names, plus `desktop-saved`, `mobile-saved`, `desktop-focus` and `mobile-focus`).
- The 38 images total about 1.0 MB. They were copied byte for byte from the originals, which stay outside the repository, and were not re-encoded. At this size, lossless optimization was not needed.
