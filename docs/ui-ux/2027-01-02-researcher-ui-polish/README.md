# Researcher UI polish: visual evidence (2027-01-02)

This folder documents the first UI/UX and accessibility iteration of the researcher interface on the branch `feat/researcher-ui-ux-polish-v1`, prepared for the 7 January 2027 demonstration. It holds paired before and after screenshots and the review material for the pull request. It follows the method of the participant iteration in PR #100 and is independent of it: this branch does not contain PR #100.

- **Scope:** every researcher screen and state in `frontend/src/features/experiments/`, `frontend/src/features/participants/` and `frontend/src/features/monitoring/`, and the researcher area shell in `frontend/src/app/`.
- **Out of scope:** the participant interface, the backend, the API, generated types, contracts, specifications, steering, research protocol, timing, authorization, conditions, assignment behavior and data semantics. None of them changed.
- **Baseline:** `main` at `3b8ed58` (PR #99). The "before" screenshots show that baseline and the "after" screenshots show this branch.

No accessibility compliance is claimed. The limits of this evidence are listed in [Known limitations](#known-limitations).

## Contents

- [How the evidence was produced](#how-the-evidence-was-produced)
- [Scenarios](#scenarios)
- [Design decisions](#design-decisions)
- [Accessibility improvements](#accessibility-improvements)
- [Contribution of the two skills](#contribution-of-the-two-skills)
- [Desktop comparisons (1280 px)](#desktop-comparisons-1280-px)
- [Mobile comparisons (390 px)](#mobile-comparisons-390-px)
- [Text enlarged to 200 percent (640 px)](#text-enlarged-to-200-percent-640-px)
- [Verification results](#verification-results)
- [Research integrity](#research-integrity)
- [Known limitations](#known-limitations)
- [Decisions for Maor's review](#decisions-for-maors-review)
- [File inventory](#file-inventory)

## How the evidence was produced

- Headless Chromium 1208, driven by Playwright 1.56.1 from the local npx cache. Playwright is not a project dependency, and the capture script is kept outside the repository.
- The Vite dev server served the code. Every `/api` request was answered from fixed synthetic fixtures, answered with a synthetic `500`, or left unanswered for the loading states. No request reached the backend or a database.
- Every fixture text says it is demonstration text ("ניסוי הדגמה", "משימת כתיבה (הדגמה)", "תשובת הדגמה מדומה"). Participant codes are the placeholders `100101` to `100107`. No real participant data, entry credential, token or secret appears in any image.
- The same fixtures, routes, viewports (1280×900, 390×844 and 640×900), locale (`he-IL`), time zone (`Asia/Jerusalem`) and reduced motion were used before and after. Full-page scenarios follow the content height. Dialog scenarios capture the viewport.
- The "before" images come from a run on `3b8ed58` before any application code was edited. The "after" images come from the final branch state.

## Scenarios

File names are `<viewport>-<scenario>.png` and are identical in `before/` and `after/`.

| Scenario | Route | State |
| --- | --- | --- |
| `home` | `/researcher` | Area home |
| `experiments` | `/researcher/experiments` | Three experiments, one locked |
| `experiments-empty` | `/researcher/experiments` | No experiments |
| `experiments-error` | `/researcher/experiments` | List read returns 500 |
| `experiments-loading` | `/researcher/experiments` | List read never answers |
| `tasks` | `/researcher/experiments/e1/tasks` | Plain-text and mobile-plan tasks with variants |
| `tasks-frozen` | `/researcher/experiments/e2/tasks` | Locked (read-only) experiment |
| `paths` | `/researcher/experiments/e1/paths` | One assignable path, one with a validation issue |
| `unsaved-dialog` | `/researcher/experiments/e1/tasks` | Edited task name, then tab change |
| `participants` | `/researcher/experiments/e1/participants` | Six participants in three statuses |
| `participants-empty` | same | No participants |
| `participants-filtered-empty` | `...?status=unassigned&path=p1` | Filters leave no row |
| `participants-error` | same | Overview read returns 500 |
| `creation-dialog` | same | Creation dialog open |
| `creation-confirmed` | same | Creation confirmed, code shown (mocked) |
| `assignment-dialog` | same | Assignment dialog, path chosen |
| `assignment-warning` | same | First-assignment freeze warning |
| `assignment-preview-error` | same | Preview read returns 500 |
| `monitoring` | `/researcher/experiments/e1/monitoring` | Six rows, one per display state |
| `monitoring-loading` | same | Overview read never answers |
| `monitoring-empty` | same | No rows |
| `monitoring-error` | same | Overview read returns 500 |
| `monitoring-stale` | same | Refresh after a good read returns 500 |
| `detail` | `/researcher/experiments/e1/monitoring/participants/pt-3` | Detail with submission, partial output and chat history |
| `detail-history-error` | same | History read returns 500 |
| `focus-experiments` | `/researcher/experiments` | Keyboard focus on the first experiment after Tab |

## Design decisions

- **Researcher header.** Every researcher page now has a white header with "אזור החוקר" and a link to "ניסויים". Before, a researcher inside an experiment had no link back to the experiment list. The header appears only in the researcher area.
- **One surface style.** Forms, lists, tables and detail blocks sit on white cards with one border color and one light shadow derived from the primary token. Parts inside a card (variants, activities, offers) are tinted and flat, so cards are not stacked on cards.
- **Experiment list.** The creation form and the list each sit on a card. Rows are separated by dividers, and the editability chip stays beside the name.
- **Experiment header.** The name wraps on narrow screens instead of pushing the chip out. The path count is secondary text. The read-only statement of a locked experiment is an information note with a lock icon. Its text is unchanged. The tab bar has a full-width divider and scrolls on narrow screens.
- **Editors.** Task and variant pickers in a path activity, and short offer fields in a mobile-plan variant, sit two per row on wide screens. The reading and tab order is unchanged.
- **Participants.** The status filter, search and path filter sit together on a card. On a narrow screen the status filter is a vertical list, so no option is squeezed. Table headers are bold on a light tint, the creation date no longer wraps, and the table scrolls inside its card instead of squeezing columns.
- **Path choices.** Each path option in the creation and assignment dialogs has the same frame. None is highlighted, preselected or recommended.
- **Monitoring.** The freshness and source block, the participant header, the activity list, the activity detail and each history group sit on their own cards. Summary counts use the primary color. The selected activity has a bar at its start edge in addition to the tint. The back button has an arrow that points to the inline start.
- **Status chips.** Chips grow with their text, so a long or enlarged label wraps instead of being cut with an ellipsis.
- **Tokens and dependencies.** The palette, Heebo, MUI, MUI Icons, Hebrew RTL and light mode are kept. No dependency was added.
- **Theme scope.** The researcher presentation lives in `frontend/src/shared/theme/researcherTheme.ts`, which extends the shared theme. Only `ResearcherLayout` applies it. `theme.ts`, `AppThemeProvider.tsx` and `shared/theme/index.ts` are unchanged.

## Accessibility improvements

| Finding | Change | Evidence |
| --- | --- | --- |
| R1 way back | The header links to the area home and the experiment list on every researcher page | Vitest, browser run |
| R2 page titles | The tab title is built from texts already on screen: tab, experiment name and area. The earlier title returns when the area is left | Vitest, browser run |
| R3 nested tab state | The "מעקב" tab stays selected on a participant detail page. Before, no tab was selected there | Vitest, browser run |
| R4 first load | A visible, announced "טוען…" status shows while the first loader runs. Before, the page was blank | Vitest, screenshot `experiments-loading` |
| R5 input borders | `#757575`: 4.6:1 on white and 4.3:1 on the page background | Vitest, calculated |
| R6 focus indicator | 2 px `#2563EB` outline (5.2:1 on white) on buttons, links, tabs, list rows and toggles, drawn inside where a container would clip it | Browser run, screenshot `focus-experiments` |
| R7 toggle contrast | Unselected toggle text went from 4.51:1 to 16.07:1. The selected option is filled with the primary color (white text 11.5:1) instead of a light grey that differed little from the others | Browser measurement |
| R8 links | Participant codes in the monitoring table use the primary color with an underline instead of the browser default blue | Browser measurement |
| R9 chip text | Chip height follows the text, so a long label wraps instead of being cut with an ellipsis. In these fixtures the before chips still fit at 200 percent, so the screenshots show no difference in clipping | Code, screenshot `zoom200-participants` |
| R10 dialog actions | Actions wrap inside the dialog on narrow screens | Screenshot `mobile-unsaved-dialog` |
| R11 selected activity | The selected activity is marked by a bar as well as the tint and `aria-current` | Screenshot `detail` |

Browser measurements with the same fixtures:

- **Horizontal page overflow** at 200 percent text on a 640 px screen, and on a 640×450 viewport (a 1280×900 window at 200 percent zoom): 0 px before and 0 px after on all six checked routes. Wide tables scroll inside their card.
- **Contrast** of 15 representative text samples, computed from browser styles: every sample is at least 4.5:1 after. The lowest before was the unselected toggle at 4.51:1.

## Contribution of the two skills

Both skills were loaded explicitly, as the developers asked. Their Project Overrides were read first. No script of either skill was run, and neither skill is part of this change.

- **UI/UX Pro Max** (reference text only): visible focus, focus after navigation, page titles, predictable back navigation, no horizontal page scroll, chips and labels that wrap, one announced loading status, and not relying on color alone.
- **Frontend Design**: restraint inside the fixed identity (no gradients, no decorative motion, no nested cards), structure that carries information (dividers between a task and its variants, the bar on the selected activity), and a self-critique pass against the screenshots. That pass found and fixed three regressions before commit: chip labels broken into single letters at 200 percent, dialog actions stacked on mobile and the retry label of an alert split across two lines. Its instructions for a new palette, typefaces and hero treatments were not applied, as the overrides require.

## Desktop comparisons (1280 px)

| Scenario | Before | After |
| --- | --- | --- |
| Area home | ![Area home, before, desktop](before/desktop-home.png) | ![Area home, after, desktop](after/desktop-home.png) |
| Experiment list | ![Experiment list, before, desktop](before/desktop-experiments.png) | ![Experiment list, after, desktop](after/desktop-experiments.png) |
| Experiment list, empty | ![Empty experiment list, before, desktop](before/desktop-experiments-empty.png) | ![Empty experiment list, after, desktop](after/desktop-experiments-empty.png) |
| Experiment list, error | ![Experiment list error, before, desktop](before/desktop-experiments-error.png) | ![Experiment list error, after, desktop](after/desktop-experiments-error.png) |
| Experiment list, loading | ![Experiment list loading, before, desktop](before/desktop-experiments-loading.png) | ![Experiment list loading, after, desktop](after/desktop-experiments-loading.png) |
| Tasks and variants | ![Tasks, before, desktop](before/desktop-tasks.png) | ![Tasks, after, desktop](after/desktop-tasks.png) |
| Tasks, locked experiment | ![Locked tasks, before, desktop](before/desktop-tasks-frozen.png) | ![Locked tasks, after, desktop](after/desktop-tasks-frozen.png) |
| Paths and conditions | ![Paths, before, desktop](before/desktop-paths.png) | ![Paths, after, desktop](after/desktop-paths.png) |
| Unsaved changes dialog | ![Unsaved changes dialog, before, desktop](before/desktop-unsaved-dialog.png) | ![Unsaved changes dialog, after, desktop](after/desktop-unsaved-dialog.png) |
| Participants | ![Participants, before, desktop](before/desktop-participants.png) | ![Participants, after, desktop](after/desktop-participants.png) |
| Participants, empty | ![No participants, before, desktop](before/desktop-participants-empty.png) | ![No participants, after, desktop](after/desktop-participants-empty.png) |
| Participants, filtered empty | ![Filtered empty, before, desktop](before/desktop-participants-filtered-empty.png) | ![Filtered empty, after, desktop](after/desktop-participants-filtered-empty.png) |
| Participants, error | ![Participants error, before, desktop](before/desktop-participants-error.png) | ![Participants error, after, desktop](after/desktop-participants-error.png) |
| Creation dialog | ![Creation dialog, before, desktop](before/desktop-creation-dialog.png) | ![Creation dialog, after, desktop](after/desktop-creation-dialog.png) |
| Creation confirmed | ![Creation confirmed, before, desktop](before/desktop-creation-confirmed.png) | ![Creation confirmed, after, desktop](after/desktop-creation-confirmed.png) |
| Assignment dialog | ![Assignment dialog, before, desktop](before/desktop-assignment-dialog.png) | ![Assignment dialog, after, desktop](after/desktop-assignment-dialog.png) |
| Freeze warning | ![Freeze warning, before, desktop](before/desktop-assignment-warning.png) | ![Freeze warning, after, desktop](after/desktop-assignment-warning.png) |
| Assignment preview error | ![Preview error, before, desktop](before/desktop-assignment-preview-error.png) | ![Preview error, after, desktop](after/desktop-assignment-preview-error.png) |
| Monitoring | ![Monitoring, before, desktop](before/desktop-monitoring.png) | ![Monitoring, after, desktop](after/desktop-monitoring.png) |
| Monitoring, loading | ![Monitoring loading, before, desktop](before/desktop-monitoring-loading.png) | ![Monitoring loading, after, desktop](after/desktop-monitoring-loading.png) |
| Monitoring, empty | ![Monitoring empty, before, desktop](before/desktop-monitoring-empty.png) | ![Monitoring empty, after, desktop](after/desktop-monitoring-empty.png) |
| Monitoring, error | ![Monitoring error, before, desktop](before/desktop-monitoring-error.png) | ![Monitoring error, after, desktop](after/desktop-monitoring-error.png) |
| Monitoring, stale | ![Monitoring stale, before, desktop](before/desktop-monitoring-stale.png) | ![Monitoring stale, after, desktop](after/desktop-monitoring-stale.png) |
| Participant detail and chat history | ![Participant detail, before, desktop](before/desktop-detail.png) | ![Participant detail, after, desktop](after/desktop-detail.png) |
| History read error | ![History error, before, desktop](before/desktop-detail-history-error.png) | ![History error, after, desktop](after/desktop-detail-history-error.png) |
| Keyboard focus | ![Keyboard focus, before, desktop](before/desktop-focus-experiments.png) | ![Keyboard focus, after, desktop](after/desktop-focus-experiments.png) |

## Mobile comparisons (390 px)

| Scenario | Before | After |
| --- | --- | --- |
| Area home | ![Area home, before, mobile](before/mobile-home.png) | ![Area home, after, mobile](after/mobile-home.png) |
| Experiment list | ![Experiment list, before, mobile](before/mobile-experiments.png) | ![Experiment list, after, mobile](after/mobile-experiments.png) |
| Experiment list, empty | ![Empty experiment list, before, mobile](before/mobile-experiments-empty.png) | ![Empty experiment list, after, mobile](after/mobile-experiments-empty.png) |
| Experiment list, error | ![Experiment list error, before, mobile](before/mobile-experiments-error.png) | ![Experiment list error, after, mobile](after/mobile-experiments-error.png) |
| Experiment list, loading | ![Experiment list loading, before, mobile](before/mobile-experiments-loading.png) | ![Experiment list loading, after, mobile](after/mobile-experiments-loading.png) |
| Tasks and variants | ![Tasks, before, mobile](before/mobile-tasks.png) | ![Tasks, after, mobile](after/mobile-tasks.png) |
| Tasks, locked experiment | ![Locked tasks, before, mobile](before/mobile-tasks-frozen.png) | ![Locked tasks, after, mobile](after/mobile-tasks-frozen.png) |
| Paths and conditions | ![Paths, before, mobile](before/mobile-paths.png) | ![Paths, after, mobile](after/mobile-paths.png) |
| Unsaved changes dialog | ![Unsaved changes dialog, before, mobile](before/mobile-unsaved-dialog.png) | ![Unsaved changes dialog, after, mobile](after/mobile-unsaved-dialog.png) |
| Participants | ![Participants, before, mobile](before/mobile-participants.png) | ![Participants, after, mobile](after/mobile-participants.png) |
| Participants, empty | ![No participants, before, mobile](before/mobile-participants-empty.png) | ![No participants, after, mobile](after/mobile-participants-empty.png) |
| Participants, filtered empty | ![Filtered empty, before, mobile](before/mobile-participants-filtered-empty.png) | ![Filtered empty, after, mobile](after/mobile-participants-filtered-empty.png) |
| Participants, error | ![Participants error, before, mobile](before/mobile-participants-error.png) | ![Participants error, after, mobile](after/mobile-participants-error.png) |
| Creation dialog | ![Creation dialog, before, mobile](before/mobile-creation-dialog.png) | ![Creation dialog, after, mobile](after/mobile-creation-dialog.png) |
| Creation confirmed | ![Creation confirmed, before, mobile](before/mobile-creation-confirmed.png) | ![Creation confirmed, after, mobile](after/mobile-creation-confirmed.png) |
| Assignment dialog | ![Assignment dialog, before, mobile](before/mobile-assignment-dialog.png) | ![Assignment dialog, after, mobile](after/mobile-assignment-dialog.png) |
| Freeze warning | ![Freeze warning, before, mobile](before/mobile-assignment-warning.png) | ![Freeze warning, after, mobile](after/mobile-assignment-warning.png) |
| Assignment preview error | ![Preview error, before, mobile](before/mobile-assignment-preview-error.png) | ![Preview error, after, mobile](after/mobile-assignment-preview-error.png) |
| Monitoring | ![Monitoring, before, mobile](before/mobile-monitoring.png) | ![Monitoring, after, mobile](after/mobile-monitoring.png) |
| Monitoring, loading | ![Monitoring loading, before, mobile](before/mobile-monitoring-loading.png) | ![Monitoring loading, after, mobile](after/mobile-monitoring-loading.png) |
| Monitoring, empty | ![Monitoring empty, before, mobile](before/mobile-monitoring-empty.png) | ![Monitoring empty, after, mobile](after/mobile-monitoring-empty.png) |
| Monitoring, error | ![Monitoring error, before, mobile](before/mobile-monitoring-error.png) | ![Monitoring error, after, mobile](after/mobile-monitoring-error.png) |
| Monitoring, stale | ![Monitoring stale, before, mobile](before/mobile-monitoring-stale.png) | ![Monitoring stale, after, mobile](after/mobile-monitoring-stale.png) |
| Participant detail and chat history | ![Participant detail, before, mobile](before/mobile-detail.png) | ![Participant detail, after, mobile](after/mobile-detail.png) |
| History read error | ![History error, before, mobile](before/mobile-detail-history-error.png) | ![History error, after, mobile](after/mobile-detail-history-error.png) |
| Keyboard focus | ![Keyboard focus, before, mobile](before/mobile-focus-experiments.png) | ![Keyboard focus, after, mobile](after/mobile-focus-experiments.png) |

## Text enlarged to 200 percent (640 px)

The root font size was set to 200 percent on a 640 px viewport.

| Scenario | Before | After |
| --- | --- | --- |
| Experiment list | ![Experiments at 200 percent, before](before/zoom200-experiments.png) | ![Experiments at 200 percent, after](after/zoom200-experiments.png) |
| Tasks | ![Tasks at 200 percent, before](before/zoom200-tasks.png) | ![Tasks at 200 percent, after](after/zoom200-tasks.png) |
| Paths | ![Paths at 200 percent, before](before/zoom200-paths.png) | ![Paths at 200 percent, after](after/zoom200-paths.png) |
| Participants | ![Participants at 200 percent, before](before/zoom200-participants.png) | ![Participants at 200 percent, after](after/zoom200-participants.png) |
| Monitoring | ![Monitoring at 200 percent, before](before/zoom200-monitoring.png) | ![Monitoring at 200 percent, after](after/zoom200-monitoring.png) |
| Participant detail | ![Detail at 200 percent, before](before/zoom200-detail.png) | ![Detail at 200 percent, after](after/zoom200-detail.png) |

## Verification results

Run on 2027-01-02 on this branch (working tree at `3b8ed58` plus the change), before committing.

| Command | Result |
| --- | --- |
| `npm run format:check` (frontend) | Passed |
| `npm run lint` (frontend) | Passed |
| `npm run typecheck` (frontend) | Passed |
| `npm test` (frontend) | 49 files, 377 tests passed: the 364 existing tests unchanged, plus 13 new |
| `npm run build` (frontend) | Passed. Warning: one chunk is over 500 kB (756.56 kB here). PR #100 reports the same warning on `main` at 736.87 kB. It was not measured again on `main` for this PR |
| `npm run gen:api` | No drift in `src/shared/api/generated` |
| `uv run ruff check .` and `uv run ruff format --check .` (backend) | Passed, 214 files formatted |
| `uv run python scripts/check_single_head.py` | One head `0006` |
| `uv run pytest` (backend, local PostgreSQL) | See the pull request: the result is reported there |
| `python scripts/contract_sync.py check` | OK for the five specs |
| `python -m unittest discover -s scripts/tests` | 419 tests passed |
| `npx markdownlint-cli2 --no-globs` on this README | Passed |

The 13 new tests:

- Researcher header links, current-page marking, tab title, title restored on leaving the area and one loading status on first load (`ResearcherLayout.test.tsx`, 5 tests).
- The header renders in the researcher area only and never on the participant entry page (`researcherScope.test.tsx`, 1 test).
- The monitoring tab stays selected on a nested page, and the locked-experiment statement is a note with unchanged text (`ExperimentShell.test.tsx`, 2 tests).
- Border, focus and selected-toggle contrast, shared tokens kept and the shared theme unchanged (`researcherTheme.test.ts`, 5 tests).

Targeted browser checks, with the same mocked API, run against the baseline and the branch:

| Check | Before | After |
| --- | --- | --- |
| Tab order: header, name field, create button, list rows, each with a visible ring | Failed: the header does not exist | Passed |
| Shell tabs: arrow key moves in RTL order and Enter opens the tab | Passed | Passed |
| Tab title names the tab, the experiment and the area | Failed: static app title | Passed |
| Path editor: keyboard reorder, announcement, focus kept on a move control, no request sent | Passed | Passed |
| Assignment dialog: focus moves in, radio reachable, Escape returns focus to the row button, no write | Passed | Passed |
| Monitoring: link focus ring, focus to the heading on open, back to the row on return | Passed | Passed |
| Monitoring tab selected on the detail page | Failed | Passed |
| 15 contrast samples at 4.5:1 or more | 14 passed, 1 not present (header link) | 15 passed |
| No page overflow on a 640×450 viewport, six routes | Passed | Passed |
| RTL direction and Heebo heading font | Passed | Passed |
| Total | 34 of 39 | 39 of 39 |

Participant interface unaffected: the participant entry page rendered on the baseline and on the branch, at 1280 px and 390 px, gave byte-identical screenshots, identical DOM and an identical title. No file under `frontend/src/features/runtime/` or `frontend/src/features/ai-interaction/` changed.

## Research integrity

- **Unchanged:** the backend, API contracts, database schema, generated types, timing and measurement, submission logic, assignment, freeze and confirmation behavior, path validity (still decided by the server), monitoring reads and their refresh rules, message classes and all Hebrew wording.
- **Wording:** a string comparison of every changed source file found no Hebrew text added, changed or removed. The header reuses the existing labels "אזור החוקר" and "ניסויים". The loading status reuses the existing "טוען…". The tab title joins labels already on screen.
- **Statuses:** participant statuses, participation display states, occurrence states, freshness markers and review chips keep their labels, icons and order. None is conveyed by color alone.
- **Path choices:** the dialogs still show paths in preview order, with nothing preselected or recommended. Each option has the same frame.
- **Monitoring boundaries:** the synthetic-use warning (MC-20) stays on every monitoring view. Monitoring still offers no control that creates, changes or cancels anything.

## Known limitations

- Wide tables (participants, monitoring, unmatched records) scroll inside their card on narrow screens. The scroll container is not a separate tab stop. It scrolls when a focusable cell content (link or button) receives focus.
- The 200 percent check changed the root font size and emulated a 640×450 viewport. It did not use real browser zoom.
- No screen reader was used, contrast was computed from browser styles for 15 samples and not for every element, and no person tested the flows.
- The tab title now includes the experiment name. The names are synthetic in V1.
- The evidence images total about 9.5 MB, mostly the full-page task editor screenshots (up to about 14,000 px tall). They were copied byte for byte and not re-encoded.
- The browser checks and the capture script are kept outside the repository, like PR #100.

## Decisions for Maor's review

1. **Shared infrastructure.** `frontend/src/shared/theme/researcherTheme.ts` is a shared file and `frontend/src/app/routes.tsx` is a central integration file, so `development-workflow.md` requires your review before merge. Is a researcher-scoped theme applied by the researcher layout the right seam, next to the participant theme of PR #100?
2. **Merge order with PR #100.** This branch does not touch the files PR #100 changes. Both PRs add a file to `shared/theme/`, and PR #100 also edits `shared/theme/index.ts`, which this PR leaves alone. Whichever merges second needs a rebase but should not need a conflict resolution.
3. **Researcher header.** It adds two links on every researcher page and changes the tab title. Is that acceptable for the demonstration?
4. **Status filter on mobile.** The status filter becomes a vertical list below 600 px. Is that acceptable, or should it stay horizontal?
5. **Evidence convention.** This folder follows the convention proposed in PR #100. Should it be adopted in a separate PR?

## File inventory

- `before/`: 58 PNG files (26 desktop, 26 mobile, 6 at 200 percent text).
- `after/`: 58 PNG files with the same names.
- No "after" image has a missing "before" pair, and no image was reconstructed.
