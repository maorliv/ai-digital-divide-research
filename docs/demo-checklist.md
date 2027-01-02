# Manual end-to-end demo checklist

Each module adds its own section. The location of this combined file is still open (UD-27 in `docs/integration-plan.md`); this file starts it with the Spec 01 section written by batch `S01-B07`.

## Spec 01, Experiments: researcher interface (Batch 7)

Status values: `Not verified` means nobody ran the check in a browser. Automated tests (Vitest and React Testing Library under jsdom) cover logic only and do not replace these checks.

| Check | What to look at | Status |
| --- | --- | --- |
| RTL layout of the shell | Open `/researcher/experiments` and an experiment. Header, chip, tabs and forms are right-to-left, and mixed Hebrew and Latin text reads correctly. | Not verified |
| Keyboard reachability and focus | Tab through the tabs, task form, variant form and buttons. Every control is reachable and shows a visible focus indicator. | Not verified |
| Contrast of the status chip | Measure the text and icon of the "ניתן לעריכה" and "נעול לעריכה (קריאה בלבד)" chips against the page background. Target 4.5:1 for text and 3:1 for the icon. | Not verified |
| 200 percent zoom | At 200 percent zoom the list, shell, task editor and variant editor show all content and keep all functions without horizontal scrolling. | Not verified |

## Spec 01, Experiments: path editor and validation report (Batch 8)

Status values: `Not verified` means nobody ran the check in a browser or with a screen reader. Automated tests (Vitest and React Testing Library under jsdom) cover logic only and do not replace these checks. No accessibility compliance is claimed.

| Check | What to look at | Status |
| --- | --- | --- |
| Keyboard-only path build | Add rows, pick task, variant and AI toggle, move rows up and down, remove a row and save, using only the keyboard. After a move, focus stays on the moved row's button. | Verified (manual), 2026-12-28, except removal, which was checked separately. After a save, focus returns to the save button |
| Screen-reader pass | The editor rows, position-aware button labels, the live region announcing the new position, the inline note after a task change, and the validation report are read in a sensible order in Hebrew. | Not verified |
| 200 percent zoom | The path editor and the report keep all content and functions without horizontal scrolling. | Verified (manual), 2026-12-28, as a 640 px wide viewport: no horizontal scrolling |
| Contrast of the AI toggle | Measure the selected and unselected states of the AI toggle against their background. Target 4.5:1 for text and 3:1 for the state indicator. | Measured 2026-12-28: text 11.5:1 selected and 4.59:1 unselected, selected fill 11.5:1 against the page |
| Report beside rows | Save a path with several issues. Each issue appears beside its row and in the summary with its position. With unsaved changes the panel says it shows the last save. | Verified (manual), 2026-12-28 |

### Known gaps (Batch 8)

`Verified (manual)` means that Claude ran the check in Chrome against the real backend with scripted key presses, not that a person ran it. The screen-reader pass was not run. No accessibility compliance is claimed.

## Spec 01, Experiments: Minimum V1 demo steps and known gaps (Batch 11)

Scope: `plain_text` tasks only. The `mobile_plan` steps belong to `S01-B11.full`. `Verified (manual)` means that on 2026-12-29 Claude ran the step in Chrome with a script against the real backend at ccd2a5c, not that a person ran it. The automated check results are reported in the pull request.

Setup. Use a disposable database. `uv run python -m app.core.seeding reset` deletes every row of every application table, and it refuses unless `APP_ENV` is `development` or `test` and the database is one of the known local or CI databases. Never run it against a database that holds anything you want to keep. Then run `uv run python -m app.core.seeding seed --profile minimum`, start the backend and run `npm run dev`.

The first assignment freezes an experiment, and the seeded experiment is already frozen. Use a fresh experiment for every editing and freeze step below. Use the seeded experiment only to show the frozen state.

| Step | What to look at | Status |
| --- | --- | --- |
| Create an experiment | On `/researcher/experiments` create a new experiment. It opens in the editor with the editable status chip. | Verified (manual), 2026-12-29 |
| Create a `plain_text` task and two variants | Add one task of type `plain_text` and two variants with different text. Both variants are listed under the task. | Verified (manual), 2026-12-29 |
| Create two paths | Create two paths with rows that use the task and its variants, each row with its AI access value. Both paths save. | Verified (manual), 2026-12-29 |
| Validation report | Save a path that has issues. The validation report lists each issue with its position, and each issue also appears beside its row. | Verified (manual), 2026-12-29 |
| Header counts | The header shows how many paths are assignable out of all paths. | Verified (manual) in the Batch 10 section below, 2026-12-30. See the Full V1 additions of this section |
| Fix every reason code | Fix each reported issue in turn. Each reason code disappears after its fix, and finally the report shows no issue. | Verified (manual), 2026-12-29, for no activities, variant not selected, condition not selected and incomplete content. `REFERENCE_INVALID` cannot be produced from the interface |
| Reorder by keyboard | Move rows up and down with the keyboard only. Focus stays on the moved row's button and the live region announces the new position. | Verified (manual), 2026-12-29 |
| Assign through Spec 02 | In the roster tab assign a synthetic participant to a path of the fresh experiment. The assignment succeeds. | Verified (manual), 2026-12-29 |
| See the freeze | The fresh experiment now shows the frozen status chip and its editing controls are read-only. Open the seeded experiment to compare its frozen state. | Verified (manual), 2026-12-29 |
| Second open tab is rejected | Open a not yet frozen fresh experiment in two tabs. In tab B start an edit without saving. Freeze the experiment through an assignment from tab A, then save in tab B. Tab B shows the Hebrew read-only message and keeps the typed input. | Verified (manual), 2026-12-29, for the task form and the path editor. Nothing was stored |
| Header changes without a reload | With the fresh experiment open, assign its first participant. The header switches to the frozen state without a page reload. | Verified (manual), 2026-12-29 |

### Known gaps (Batch 11, Minimum V1)

- No researcher authorization (D6). Any caller can use the researcher endpoints.
- No unfreezing. A frozen experiment stays read-only.
- No deletion of experiments, tasks, variants or paths.
- No duplication of an experiment or a path.
- Assignment adoption depends on Spec 02, and the Runtime presentation of activities depends on Spec 03.
- The header counts and the unsaved-changes warning were added later, in `S01-B10` (see the Batch 10 section).
- The `mobile_plan` steps are not part of this section. See the Full V1 additions below.

### Full V1 additions (Batch 11, after Batches 9 and 10)

On 2026-12-31 Claude ran these steps in Chrome with a script, not a person, on commit `c2593fc` against the real backend with `release_scope` set to `full` and a scratch database seeded with `--profile full`. They are newer than the rows of the Batch 10 section below where both cover the same check.

| Step | What was done | Status |
| --- | --- | --- |
| Seeded Full experiment | "ניסוי דמה - פרופיל מלא" opened read-only with one `plain_text` and one `mobile_plan` task. All four variants were complete, both paths held four activities with no issue, and the header read that two of two paths are assignable. | Verified (manual) |
| Create a `mobile_plan` task with two variants and use them in both paths | In a fresh experiment one `mobile_plan` task got two variants, one for each path. While the second variant was incomplete, its path reported the incomplete content and the header read one of two. After it was completed, neither path had an issue and the header read two of two. | Verified (manual) |
| Visible focus in the variant form | Tab moved through 24 controls of the form and each showed a focus indicator. | Verified (manual) |
| Enlarged text | At a root text size of 200 percent the page did not scroll sideways, no label overlapped a value and nothing was cut off. | Verified (manual). The browser zoom itself was not changed |
| Stopped backend | With the backend stopped, a save showed an error and kept the typed text. After a restart the same text was saved. | Verified (manual) |

The automated checks over the `mobile_plan` code were run on 2026-12-31 at 4b8dfbd: Ruff check and format, the Alembic single-head check, `uv run pytest` (1574 passed), ESLint, Prettier, `tsc --noEmit`, Vitest (332 passed) and `npm run gen:api` (no drift in the working tree).

Known gaps added by the Full V1 work: a screen reader, contrast of the focus indicator and copying in the participant view were not run. The last one waits for `S03-B09`.

## Spec 01, Experiments: mobile-plan form and Full V1 refinements (Batch 10)

`Verified (manual)` means that on 2026-12-30 Claude ran the step in Chrome with a script against the real backend, not that a person ran it. Use a fresh, not yet frozen experiment with the same setup as the Minimum V1 section above.

| Step | What to look at | Status |
| --- | --- | --- |
| Author a `mobile_plan` variant by keyboard | Create a task of type `mobile_plan`, then fill the whole variant form (name, instructions, scenario, both offers with their five fields, three tab texts and countries) and save, using only Tab, Shift+Tab, Enter and Space. Every control is reachable, focus is always visible, and a field marked as missing loses its marker after a save that completes it. | Partly verified, 2026-12-30: the variant was filled and saved with Tab, typing and Enter, and all markers disappeared. The visible focus indicator was not checked |
| Task type is fixed after creation | The type selector exists only in the new-task form. An existing task shows its type as text. | Verified (manual), 2026-12-30 |
| Draft save | Save the variant with required fields empty. It saves, the missing fields are marked with text, and no error message appears. | Verified (manual), 2026-12-30 |
| Countries | Type countries one per line with blank lines between them. The live count ignores blank lines, and the saved list holds the lines without the blank ones. | Verified (manual), 2026-12-30 |
| Screen-reader pass | Go through the form with a screen reader. Each field is announced with its label and, where it applies, the missing-field text and the countries count. The offer groups are announced by name. | Not verified |
| 200 percent zoom | Zoom the browser to 200 percent. No label overlaps a value, nothing is cut off and every control still works. | Partly verified, 2026-12-30: at half the window width nothing overflowed. The browser zoom was not changed |
| Contrast of required markers | Measure the contrast of the missing-field text and of the focus indicator against their background. Text needs at least 4.5 to 1 and the indicator at least 3 to 1. | Not verified |
| Rejected values | Enter a company of 121 characters in offer 2 and a country of 101 characters, then save. Each message appears beside its own field and not in the other offer. | Verified (manual), 2026-12-30 |
| Use the variant in a path | Add the `mobile_plan` variant to a path and save. The path editor accepts it, and the validation report matches the missing fields shown in the form. | Verified (manual), 2026-12-30, for a complete variant. The report of an incomplete one was not run |
| Header counts | After saving a path that becomes assignable, the header count of assignable paths out of all paths changes without a reload. | Verified (manual), 2026-12-30 |
| Unsaved-changes guard | Type in any form, then switch tab. A dialog asks before leaving. After a save, or after typing the saved text back, no dialog appears. Reloading the page with typed text shows the browser warning. Filtering the participants tab never shows the dialog. | Verified (manual), 2026-12-30 |
| Failure and freeze keep the text | With text typed, stop the backend and save, then freeze the experiment from a second tab and save. In both cases the typed text stays on screen, and the frozen experiment is read-only. | Partly verified, 2026-12-30: the text stayed after a rejected save and after a freeze during the save. A stopped backend was not run |
| Copy in the participant view | After Spec 03 renders `mobile_plan` content, select and copy text in the participant view. Selection and copying work, and no copy or transfer control exists. | Not verified |

### Known gaps (Batch 10)

- The participant-view step depends on Spec 03 rendering `mobile_plan` content and cannot be run before then.
- There is no preview of the participant view in the researcher interface.

## Spec 05, Monitoring: roster page, cards and freshness (Batch 5)

Same status values as above. `Verified (manual)` means that on 2026-12-30 Claude ran the check in Chrome with a script against the real backend and the seeded experiment, not that a person ran it. The other rows were not run. Vitest covers the retained-load reducer, the earlier-state rule, the cards, the roster model and the Hebrew message catalog under jsdom only. This section does not claim accessibility compliance.

| Check | What to look at | Status |
| --- | --- | --- |
| Seven-row fixture (MT-1) | Open the Monitoring tab of the seven-row fixture. The six cards show 1, 1, 3, 1, 0 and 1, which sum to seven. The synthetic notice is visible and no total, rate or percentage is shown. | Not verified |
| P104 and P107 rows (MT-2, MT-3) | P104 reads "3 מתוך 4" and in progress. P107 reads unknown with the message that every planned activity has a confirmed submission and Runtime did not report completion. P108 reads completed. | Not verified |
| Progress failure for one participant (MT-4) | Make the progress read fail for P109. On a first load the row reads unknown with the retry wording and the cards count it as unknown with the coverage mark. After an earlier success the row also shows the earlier state with its original read time, and a second failed refresh keeps the same earlier state and time. | Partly verified, 2026-12-30: with the progress table unreadable for everyone, a started participant read unknown with the earlier state and its original time, also after a second failed refresh. A failure of one participant only was not run |
| Lost network (MT-5) | Disconnect the network and press refresh. The page keeps the earlier data marked stale with its original time and a retry. Reconnect and press retry. | Verified (manual), 2026-12-30 |
| Double press and context switch (MT-6) | Press refresh twice quickly: one request is sent. Change experiment during a refresh: no data of the previous experiment appears. | Partly verified, 2026-12-30: a double press sent one request. The change of experiment during a refresh was not run in a browser |
| Keyboard-only pass | Tab to the refresh button, the retry button, the participants link and the roster rows. Every control is reachable, operable and shows a visible focus indicator. Focus stays on the refresh button while a refresh runs and does not jump to the page top after a retry. | Partly verified, 2026-12-30: Tab reaches the participants link and the refresh button, and focus moves to refresh after a retry. The rows hold no control in this batch. The visible focus indicator was not checked |
| Reading of the count (MT-9) | A screen reader reads "3 מתוך 4 פעילויות עם הגשה מאושרת" for the count, and the dash row reads that no path is assigned. | Not verified |
| 200 percent zoom | At 200 percent text size the cards, the roster and the freshness bar keep all content, and no label overlaps a value. | Partly verified, 2026-12-30: at half the window width nothing overflowed and no label overlapped a value. The browser text size was not changed |
| Unmatched records | A response with an unmatched record shows the section "רשומות שלא הותאמו" with its kind, variant, times and duration, and no output or identifier. The coverage bar names no source. | Verified (manual), 2026-12-30, with an altered response, because the seed holds no such record |
| State not by color alone | Each state, source status and row indicator has text, and indicators have an icon as well. | Not verified |
| Contrast | Measure card figures, secondary text, chips and the focus indicator. Target 4.5:1 for text and 3:1 for essential indicators. | Not verified |

## Spec 05, Monitoring: participant detail page (Batch 6)

Same status values as above. `Verified (manual)` means that on 2026-12-30 Claude ran the check in Chrome with a script against the real backend and the seeded experiment, not that a person ran it. Vitest covers the time formatting, the plain-text rendering of an answer, the occurrence list, the not-found page and the return to the list under jsdom only. This section does not claim accessibility compliance.

| Check | What to look at | Status |
| --- | --- | --- |
| P104 detail with four occurrences (MT-2) | Open P104 from its code in the list. The four planned occurrences show in plan order, the one in progress is selected, and a later one can be selected and shows "המדידה טרם החלה" with no output. Planned and experienced configuration appear in separate blocks. Every occurrence states that the chat is unavailable and says nothing about AI use having been absent. | Partly verified, 2026-12-30, with a seeded participant of two activities, one completed and one future. The P104 fixture with four activities is not in the seed |
| Deep link with an unknown id (MT-8) | Open `/researcher/experiments/<id>/monitoring?participant=<unknown uuid>`. The address changes to the detail page. The page reads "המשתתף לא נמצא בניסוי זה" with a link back to the list, and no roster request is sent. | Verified (manual), 2026-12-30 |
| Deep link and return | Open a detail by its URL, then press "חזרה לרשימה". The list loads once. Open a detail from the list and return: the list keeps its data and scroll position and sends no new request. | Verified (manual), 2026-12-30 |
| Failed read after a successful one | With the progress table unreadable, a refresh shows the state as unknown with the earlier state and its time beside it, and no value is worded as absent. With the network down, the earlier detail stays and is marked stale. | Verified (manual), 2026-12-30 |
| Output as plain text | An answer with markup, line breaks and mixed Hebrew and English shows as typed, long text scrolls in a region that takes focus, and a saved partial text is labeled as not a submission. | Partly verified, 2026-12-30, for a submission. Saved partial text was not run |
| Times and durations | Start, end and duration show with the Runtime operation and an explicit time zone, a zero reads "0 מילישניות, נמדד", a negative duration shows unchanged with "ערך לא תקין", and an occurrence in progress shows no live clock. | Partly verified, 2026-12-30, for a completed and an in-progress activity. A zero and a negative duration are covered by Vitest only |
| Keyboard-only pass over tabs and rows | Tab to a roster code link, open it with Enter, move through the activity list and the detail, and return. Every control is reachable and shows a visible focus indicator. Focus is never lost after a retry or a selection. | Partly verified, 2026-12-30: a code link opened with Enter, focus moved to the page heading, and it returned to the same link. Focus stayed after a retry. The visible focus indicator was not checked |
| Narrow screen focus | Below the medium breakpoint, selecting an activity moves focus to the detail heading. | Verified (manual), 2026-12-30 |
| 200 percent zoom | At 200 percent text size the activity list, the timing block and the output keep all content, and no label overlaps a value. | Partly verified, 2026-12-30: at half the window width nothing overflowed. The browser text size was not changed |
| Screen-reader reading (MT-9) | A screen reader reads the activity list with the selected item, the permission as assigned access, and the output regions by name. | Not verified |

## Spec 02, Participants: roster tab (Batch 5)

Same status values as above. None of these checks was run in a browser.

| Check | What to look at | Status |
| --- | --- | --- |
| RTL layout of the tab | Open the "משתתפים" tab of an experiment. Filter, table, chips and the lock note are right-to-left. | Not verified |
| Keyboard-only pass over the roster | Tab through the status filter and the row actions. Every control is reachable, operable with the keyboard and shows a visible focus indicator. | Not verified |
| Screen-reader pass over the status chips | Each chip is announced with its text (not only its color or icon). | Not verified |
| 200 percent zoom | At 200 percent zoom the roster shows all columns and actions without loss of content. | Not verified |
| Contrast of the status chips | Measure text and icon of each chip against its background. Target 4.5:1 for text and 3:1 for the icon. | Not verified |
| No locked participant described as started | Read every text of a locked row, the filter and the lock note. None says the participant started or is in progress. | Not verified |

## Spec 03, Runtime: participant interface (Batch 7)

Same status values as above. None of these checks was run in a browser. Vitest covers the key helper, the stale-response guard, the message mapping and the finished and blocked stages under jsdom only.

| Check | What to look at | Status |
| --- | --- | --- |
| Keyboard-only pass | On `/participant`, enter a code, start, write an answer and submit using only the keyboard. Every control is reachable and operable and shows a visible focus indicator. | Not verified |
| Screen-reader pass | The headings, the answer field label, the progress indicator during a request and the saved, not-confirmed and not-known messages are announced. | Not verified |
| 200 percent zoom | At 200 percent zoom the entry, activity, finished and blocked screens show all content and keep all functions. | Not verified |
| Contrast | Measure task text, messages, the answer field outline, the focus indicator and the buttons. Target 4.5:1 for text and 3:1 for essential indicators. | Not verified |
| Refresh during an activity | Refresh the tab while an activity is in progress. The same activity returns with an empty editor and is resumed, not restarted. A refresh before pressing continue shows the continue button and starts nothing. | Not verified |
| Retry after a failed submission | Stop the backend during a submit, then restart it and press submit again. The not-known message is shown, the retry stays available and the retry is confirmed once with the same key. | Not verified |
| Double click on submit and continue | A double click sends one request and shows one result. | Not verified |
| Stale second tab | Open the same participant in a second tab and submit there. Submitting or continuing in the first tab shows the current state and never claims the first tab's text was saved. | Not verified |
| No AI element in Minimum V1 | No activity shows a chat, an AI label or any AI-related element in any condition. | Not verified |

No accessibility compliance is claimed.

## Spec 02, Participants: assignment dialogs and the freeze warning (Batch 6)

Same status values as above. Only the end-to-end row was run in a browser: on 2026-12-29 Claude ran it in Chrome with a script against the real backend. The Vitest tests use a mocked API module, so they do not show that the dialogs work against the real backend and the real Experiments service (IC-1).

| Check | What to look at | Status |
| --- | --- | --- |
| Keyboard-only pass over both dialogs | Open the assignment dialog and the removal confirmation from the roster. Focus stays inside the dialog, every control works by keyboard with a visible focus indicator, and focus returns to the opening button on close. | Not verified |
| Screen-reader pass over the warning and the disabled reasons | The freeze warning is announced when it appears, and each disabled path is announced together with its reasons. | Not verified |
| 200 percent zoom | At 200 percent zoom both dialogs show all text, reasons and actions without loss of content. | Not verified |
| Real assignment end to end (IC-1, needs Spec 01 Batch 7) | Assign the first participant of an unfrozen experiment against the real backend. The warning lists the real issues, and after confirmation the experiment header shows the experiment as read-only without a reload. | Verified (manual), 2026-12-29 |
| Removal button color | The removal confirmation uses the destructive color of the theme and contrasts 4.5:1 with its background. | Not verified |

No accessibility compliance is claimed.

## Spec 03, Runtime: Minimum V1 end-to-end flow (Batch 8)

Run on 2026-12-27 against the real `participants` and `experiments` modules, with the default `release_scope` (`minimum`), a scratch database seeded with `seed --profile minimum`, and one synthetic participant assigned to path "מסלול א" (activity 1 without AI access, activity 2 with AI access). The steps went through the HTTP API with `curl.exe`. Stored rows were read with `psql`. `list_submissions` and `get_progress` were called in process, because they have no HTTP route (PA-16). No browser was used, so every check that depends on the rendered page stays `Not verified`.

`Verified (API)` means the server responses and the stored rows were checked. It does not cover the rendered page.

| Step | What to look at | Status |
| --- | --- | --- |
| Enter with a code | `POST /runtime/entry` with the participant code returns a credential and stage `ready_to_start`. The participant overview still shows `assigned`, so entry does not lock. | Verified (API) |
| Start the first activity | `POST /runtime/activities/current/start` with no reference returns activity 1 with its plain-text content. The payload has no `ai_access_allowed` field. | Verified (API) |
| Refresh without resetting the start | `GET /runtime/session` returns the in-progress activity id without content. Three further start requests with that id return the same content, and the stored `started_at` stays unchanged. | Verified (API) |
| Submit without a lost response | Activity 2 confirmed on the first request. The session became `finished` and `session_finished_at` was set. | Verified (API) |
| Submit with a simulated lost response | The first activity 1 request was confirmed, and its response was then treated as lost. A retry with the same key and text returned the same `submission_id`, with one submission row and no interruption row. Same key with other text returned 409 `idempotency_key_reuse`, and a new key returned 409 `already_submitted`. | Verified (API) |
| Stale request after confirmation | A start addressed to activity 1 after its confirmation returned 409 `activity_changed`. It wrote nothing, and activity 2 stayed `not_started`. | Verified (API) |
| Finish the path | After the last confirmation, `GET /runtime/session` and a re-entry with the code both return `finished`. A further start returns 409 `activity_changed` with stage `finished` and no content. | Verified (API) |
| Read the results | `list_submissions` returned both confirmed submissions with the raw output, the condition, the variant, the `definition_ref` and `duration_ms`. `get_progress` returned both activities as `completed` and `measured`, together with `session_finished_at`. | Verified (API) |
| Condition stored, never sent | `activity_progress.ai_access_allowed` is false for activity 1 and true for activity 2. No start payload carried it. The activity 2 payload has the same fields as the activity 1 payload. | Verified (API) |
| No chat endpoint | The live `/api/v1/openapi.json` lists 16 paths and none under `ai-interaction`. `POST` and `GET /api/v1/ai-interaction/activities/{id}/messages` return 404. No `interaction_record` row exists. | Verified (API) |
| No AI element on the page | The runtime feature imports no `ChatPanel` and no `ai-interaction` code. The Vitest test in `ActivityPage.test.tsx` passes under jsdom. Nobody checked the page in a browser. | Not verified |
| Same flow in the browser | Repeat the steps above on `/participant` with `npm run dev`. | Not verified |

### Known gaps (Minimum V1)

- No browser run of the participant flow. Rendering, messages and the Batch 7 checks above are covered only by Vitest under jsdom.
- The lost response was simulated by repeating an identical request. Stopping the backend during a submit (the Batch 7 retry check) was not run.
- `started_at` is not in any participant response, so the refresh check reads it from the database.
- The committed `frontend/src/shared/api/generated/openapi.json` lists the `ai-interaction` routes, because `backend/scripts/export_openapi.py` always exports the Full V1 composition (Spec 04 JD-4). The running Minimum V1 app does not mount them.
- An activity that is started and never submitted stays `in_progress`. V1 has no time limit, no abandonment state and no researcher action (XD-6, AD-1).
- `list_submissions` and `get_progress` have no HTTP route. Researcher result screens belong to Spec 05.

### Full V1 steps (Batch 11, Task 11.2)

Run these steps with `release_scope` set to `full` on a database seeded with `--profile full`, using the participant screens on `/participant` and the Monitoring pages on `/researcher`. The statuses come from the Task 11.1 run on 2027-01-02, recorded in the Spec 03, Batch 11 section below. That run used a Playwright script in headless Chrome, and no person ran it.

| Step | What to look at | Status |
| --- | --- | --- |
| The AI condition shows the chat | Enter with a code whose path gives the current activity AI access and start it. The page shows one chat host with one mock label, and a sent message shows the participant message and the assistant reply. | Verified (manual) |
| The no-AI condition shows nothing | Start an activity without AI access. The page shows no chat host, no mock label and no chat or AI wording, and it sends no chat request. A direct chat request for that activity returns 403. | Verified (manual) |
| Same task presentation in both conditions | Compare the same position on two paths with the opposite condition. Apart from the chat region, the heading, the task content, the editor and the submit button are the same. | Verified (manual) by an HTML comparison. No research reader has reviewed it |
| Complete a mobile-plan activity | Start a `mobile_plan` activity, open an offer card, read its tabs, close the dialog with Escape, write an answer and submit it. After the confirmation the chat region, if shown, is gone and the next activity is offered. | Verified (manual) |
| Finish the path | Complete every activity of the path. The completion message is shown, and a re-entry with the code returns the finished state. | Verified (API) for `session_finished_at` only. The Full V1 run did not record the completion message or a re-entry |
| Read the results in Monitoring | Open the participant in Monitoring. The roster shows the completed count, and the detail page lists every activity as completed with its confirmed answer, its assigned AI access and its server times. | Verified (manual) |
| Read the history in Monitoring | On the same detail page, each activity with AI access lists its messages in order, and each activity without AI access lists none. An empty history means only that a valid read returned no recorded messages, and it is never read as evidence that no chat was attempted. | Verified (manual) |

### Known gaps (Full V1, Batch 11)

These are added to the Minimum V1 gaps above.

- The timing semantics are provisional. The start and end capture points (A1, A2), the state definitions (A3), the progression policy (A4), late submissions (A5) and the retention of partial output (A6) are not research-approved.
- The stopped-path dead end stays open. A participant whose activity reached a non-completed terminal state cannot continue and cannot finish, and there is no researcher action. V1 transitions never reach such a state (XD-6, A4).
- No abandonment detection and no time-limit enforcement. An activity that is never submitted stays `in_progress`, and `timed_out` is never applied (AD-1, PD-1).
- No welcome, consent, withdrawal or closing screens. Requirements 12 to 15 are proposals and are not built (PD-2).
- No autosave. An answer that was typed and not submitted exists only in the page and is lost on a refresh. Only persisted-state restoration is built.
- Entry attempts by code are not limited. Any caller can try participant codes on `POST /runtime/entry` without a limit. This gate is mandatory before any real participant takes part, and it is not built (`docs/release-scope.md`).
- No person ran the Full V1 steps, no screen reader was used, the browser zoom was not changed and no contrast was measured. No accessibility compliance is claimed.

## Spec 03, Runtime: chat hosting and layout parity (Batch 10)

Same status values as above. `ChatHost` mounts a stub `ChatPanel` that draws the mock label and makes no request. The real component replaces it at the joint checkpoint Spec 04, Batch 7. Vitest covers the availability rule, the unmount after confirmation, the independence of the editor from chat requests and the layout parity under jsdom only.

Layout parity finding (Task 10.3, 2026-12-31): the chat region is appended to the activity column after the submit button. Apart from that region, the heading, the task text, the source materials, the answer field and the submit button keep the same order, text and controls in every condition, and the region does not narrow the content or the editor. The remaining differences are the chat region itself, which Requirements 4.4 and 10.3 approve, and the longer page below the submit button. No research reader has reviewed this placement yet, so no research decision is claimed. If the review finds a condition difference, a layout change that removes it is a Batch 10 change, and one that needs a research decision is reported as a gap.

| Check | What to look at | Status |
| --- | --- | --- |
| Side-by-side review of both conditions | With `release_scope` `full`, open an activity with AI access and one without it in two windows. Apart from the chat region below the submit button, the content, the editor and the controls look the same. | Not verified |
| Research reader review of the chat region | A research reader decides whether the chat region's position or the longer page counts as a condition difference. Record the decision here. | Not verified |
| One mock label in an eligible activity | In an activity with AI access, exactly one mock label is shown. No label and no chat element appear in Minimum V1 or in an activity without AI access. | Not verified |
| Chat removed after the confirmation | After the confirmation the chat region disappears, and the browser's network log shows no further chat request from the view. | Not verified |
| Keyboard and focus in the host region | The host region keeps the right-to-left layout, and the editor and submit button remain reachable by keyboard with a visible focus indicator while the chat is mounted. | Not verified |

No accessibility compliance is claimed.

## Spec 03, Runtime: interactive mobile-plan task (Batch 9)

Same status values as above, plus `Verified (manual)`, which means that on 2027-01-02 Claude ran the check in Chrome with a script, not that a person ran it. The run used the real backend with `release_scope` set to `full` and a scratch database seeded with `--profile full`. Participants 200002 and 200003 each completed all four activities, two of them `mobile_plan`, with and without AI access.

| Check | What to look at | Status |
| --- | --- | --- |
| Keyboard only | Both offers opened with Enter and every tab was read with the arrow keys and Enter. The left arrow moved to the next tab. Tab stayed inside the dialog and each stop showed a focus indicator. Escape closed the dialog and focus returned to the opening button. | Verified (manual) |
| Screen reader | The dialog is announced with the plan name, the tabs are announced as a tab list with the selected tab, and the countries list can be read. Record the reader and browser used. | Not verified |
| Enlarged text | At a root text size of 200 percent neither the page nor the dialog scrolled sideways, and the tab row offered a scroll arrow for the tabs that did not fit. The browser zoom itself was not changed. | Verified (manual) |
| Mixed Hebrew and Latin text | Hebrew with digits and prices read in order in the cards and tabs. The seed holds no Latin text in the offers. | Verified for digits only |
| Select and copy | Text of a dialog tab was selected and copied to the clipboard. No control sends the text anywhere. | Verified (manual) |
| Nothing recorded | Opening both dialogs and all tabs sent no request and changed no browser storage. A refresh showed both cards with every dialog closed. | Verified (manual) |
| Content that fails to render | A start response without its offers, made in the browser, showed the error and no editor. The retry resumed the same activity with both offers, and the stored `started_at` did not change. | Verified (manual) |

No accessibility compliance is claimed.

## Spec 04, AI interaction: panel failure, retry and accessibility (Batch 6)

Same status values as above. Until the joint checkpoint Spec 04, Batch 7, Runtime mounts a stub, so the real `ChatPanel` cannot be opened in the running app and none of these checks was run in a browser. Vitest covers Retry with the same key, the 30-second timeout, the refresh that offers no Retry, Discard with its confirmation and focus moves, the Redirect Response and the mock label states (F-1, F-5, F-8) under jsdom only. The module's full checklist section follows in Batch 7.

| Check | What to look at | Status |
| --- | --- | --- |
| Keyboard use (M-5) | Tab reaches the composer, Send, Retry, Discard and both confirmation buttons with a visible focus indicator. Ctrl+Enter sends and Enter inserts a new line. Opening the Discard confirmation moves focus to its confirm button, Cancel returns it to Discard, and a confirmed Discard moves it to the composer. | Not verified |
| Right-to-left layout (M-5) | The panel, the sender labels and the failure and confirmation messages read right to left, and the send icon points in the reading direction. | Not verified |
| 200 percent text size (M-5) | At a root text size of 200 percent the message list scrolls, the failure buttons wrap below the message, and no text or control is cut off. | Not verified |
| Screen-reader pass | A screen reader announces each message with its sender label, the pending line, the failure message and the Discard confirmation through the polite message log. | Not verified |

Known gaps: none of the checks above was run, and no contrast was measured. No accessibility compliance is claimed.

## Spec 02, Participants: creation dialog and the request lifecycle (Batch 7)

Same status values as above, plus `Verified (manual)` for a check that was run by hand. The Vitest tests use a mocked API module and a fake `sessionStorage` under jsdom. The developer waived an automated Vitest run against the real backend for this batch. Instead, on 2026-12-28 at commit `31de8dd`, Claude ran the replay cases in Chrome against the real backend and PostgreSQL. All four passed:

1. Lost reply, reload, retry: the retry gave 200 and the database held one row.
2. A request that never arrived: the retry gave 201 and created one new row.
3. A reload alone sent no request.
4. A reused `request_id` with another path gave 409 and created nothing.

On the same day Claude also ran the keyboard pass with scripted key presses, and a creation request that never answers: the dialog left the sending state after 30 seconds and the retry created one participant. The screen-reader pass was not run.

| Check | What to look at | Status |
| --- | --- | --- |
| Reload during an unresolved submission | Stop the backend, press create, then restart it and reload the tab. The dialog opens as "unknown" with the notice and sends nothing. One press of the retry action sends one request and shows either "created now" (201) or "already existed" (200). | Verified (manual), 2026-12-28, cases 1 to 3 above |
| Keyboard-only pass over the dialog | Open the creation dialog, choose a path, confirm the freeze warning, and use the retry action with the keyboard only. Focus stays in the dialog and shows a visible focus indicator. | Verified (manual), 2026-12-28: choice, warning, retry and close by keyboard, and focus returned to the create button. The focus indicator was not measured |
| Screen-reader pass over the outcome messages | "Created now", "already existed", the refused and unknown assignment messages and the conflict message are announced as text. | Not verified |
| Reused request id with another path | Send the stored `request_id` with a different path. The answer is 409 `REQUEST_ID_MISMATCH` and no participant is created. | Verified (manual), 2026-12-28, case 4 above |
| Duplicate after a closed tab | Start a creation, close the tab before the answer, open a new tab and create again. The roster may show two participants, and the second is a new submission. | Not verified |

Accepted limit (DD-11, synthetic V1 only): a closed tab loses the pending metadata, so a creation started there can later appear as a visible duplicate. No accessibility compliance is claimed.

## Spec 02, Participants: roster usability for Full V1 (Batch 8)

Same status values as above. The Vitest tests cover the roster model, the URL filters, the copy fallback and create-another with a mocked API. `Verified (manual)` means that on 2026-12-30 Claude ran the check in Chrome with a script against the real backend, not that a person ran it.

| Check | What to look at | Status |
| --- | --- | --- |
| Copy on a secure address | On `localhost`, press the copy button of a roster code and of the new code in the creation dialog. The clipboard holds the code and "הקוד הועתק" is announced. | Verified (manual), 2026-12-30 |
| Copy on an insecure address | Open the app by a LAN IP over HTTP and press a copy button. The code text is selected, the page asks for a manual copy and "הקוד הועתק" is not shown. | Verified (manual), 2026-12-30 |
| Search stays in the browser | Type part of a code in the search field and watch the network panel, the address bar and the storage panel. No request is sent and the text appears in none of them. | Verified (manual), 2026-12-30 |
| Filters in the address bar | Choose a status and a path, reload the page, and check that both filters and the roster come back. Edit the address to an unknown status or path id: the page shows the whole roster. | Verified (manual), 2026-12-30 |
| No match and clearing | Combine filters that match nothing. The page says so and offers "ניקוי הסינון", which brings back the whole roster. | Verified (manual), 2026-12-30 |
| Create several in a row | Create a participant with a path, press create-another, and create one more without choosing a path. The roster shows two new participants and the second has no path. | Verified (manual), 2026-12-30 |
| Keyboard pass | Reach the summary buttons, search, path filter, copy buttons and create-another with the keyboard only, each with a visible focus indicator. After create-another, focus is on the dialog title. | Partly verified, 2026-12-30: Tab reaches every control, the buttons show a focus indicator, focus is on the title after create-another and on the search field after clearing the filters. The focus indicator of the search and path fields was not measured |

## Spec 02, Participants: Minimum V1 demo steps and known gaps (Batch 9)

Same status values as above. These steps cover Batches 1 to 7 only. The Batch 8 features (copy button, code search, status and path filter, create-another) are not part of this section and wait for the Full V1 additions. They use two experiments, because the first assignment freezes an experiment:

- **The seeded Minimum experiment** already has assignments, so it is frozen and shows no freeze warning. Use it for the roster and the locked state: 100001 is unassigned, 100002 and 100003 are assigned to different paths and 100004 is locked. Create it with `python -m app.core.seeding --profile minimum seed`.
- **A fresh experiment** for the steps below. Create an experiment, add a task with one complete variant in the tasks tab, and build two paths in the paths tab, each with one complete activity. Both paths must be assignable before the first step. Another run needs another fresh experiment. Resetting and seeding again does not give one.

**The reset command deletes every row of every application table, not only the four seeded participants.** That includes experiments, tasks, paths, participants and submissions that people created. Run `python -m app.core.seeding --profile minimum reset` only against a disposable demo database. It refuses any database other than the local development and test databases.

Seed run, 2026-12-29, by Claude with the real command on an empty PostgreSQL 16 database: the first run created 1 experiment and 4 participants. A second run changed no row. After a reset, which left 0 experiments and 0 participants, a new run created the same four codes and states.

`Verified (manual)` below means that on 2026-12-29 Claude ran the step in Chrome with a script against the real backend at ff7beff merged with main, not that a person ran it. The experiment, task and variant were created through the API and the two paths in the path editor.

| Step | What to look at | Status |
| --- | --- | --- |
| Create a participant without a path | In the roster of the fresh experiment, create a participant and leave the path empty. The row shows status unassigned and its code. Read the code. | Verified (manual) |
| Assign a path and see the freeze warning | Assign a path. The dialog lists the freeze warning and the real validation issues. | Verified (manual) for the warning with two assignable paths. The list of real issues was verified the same way in the `S01-B11.min` run of 2026-12-29, with one path that had no activities |
| Confirm and see the header turn read-only | Confirm the assignment. The experiment header shows the read-only state without a reload. | Verified (manual) |
| Enter the code in Runtime | Open `/participant` and enter the code. Entry succeeds and the row still shows assigned. | Verified (manual) |
| Reassign before the lock | Reassign the participant to the other path before starting. The row shows the new path. | Verified (manual) |
| Start the first activity | Start the first activity in Runtime. The roster row now shows locked, and reassign and unassign are unavailable. | Verified (manual) |
| No locked participant described as started | Read every text of the locked row and the lock note. None says the participant started or is in progress. | Verified (manual) |

### Full V1 additions (Batch 9, after Batch 8)

The four Batch 8 steps belong to the Spec 02 demo and are written in the section "roster usability for Full V1 (Batch 8)" above: copy a code with the copy button, find a participant by code search, filter by status and path, and create several participants with create-another and confirm that no path is preselected. Their status is the one recorded in that section. The Full V1 seed (`python -m app.core.seeding --profile full seed`) uses only the separate Full V1 experiment and does not change the Minimum experiment.

### Known gaps (Batch 9)

- Participant codes are guessable six-digit codes and entry has no attempt limit.
- There is no credential revocation.
- There is no authorization (see KG-01 in `docs/known-gaps.md`).
- There is no assignment history.
- There is no cancellation and no bulk creation of participants.
- Integration depends on Specs 01, 03, 04 and 05.
- No accessibility compliance is claimed.

## Spec 05, Monitoring: Minimum V1 integration checkpoint (Batch 8, Task 8.1)

Status values as above. On 2026-12-31 the commands below ran once on this branch against the local PostgreSQL container. The checkpoint uses the real Experiments, Participants and Runtime providers. The test modules `test_contract_experiments.py`, `test_contract_participants.py`, `test_contract_runtime_activity_context.py`, `test_contract_runtime_results_access.py` and `test_contract_real_providers.py` ran as part of the full backend suite. This section does not claim accessibility compliance.

| Command | Result |
| --- | --- |
| `uv run ruff check .` (backend) | Passed |
| `uv run ruff format --check .` (backend) | Passed, 207 files formatted |
| `uv run pytest` (backend, real PostgreSQL) | 1509 passed, 1 warning (httpx deprecation in Starlette's test client), 11 min 27 s |
| `uv run python -m alembic heads` | One head, `0006` |
| `npm run lint` (frontend) | Passed |
| `npm run format:check` (frontend) | Passed |
| `npm run typecheck` (frontend) | Passed |
| `npx vitest run` (frontend) | 33 files, 280 tests passed |
| `npm run gen:api` (frontend) | Regenerated files left the working tree unchanged, so there is no drift |

The `uv run alembic` entry point fails on that machine with "uv trampoline failed to canonicalize script path", so `python -m alembic` was used there. In a second environment on the same day `uv run alembic upgrade head` on an empty database passed and `uv run alembic check` found no new operations. Monitoring reads the real providers in `backend/tests/integration/monitoring/`.

### Seeded Minimum V1 checkpoint

This is the checkpoint that `docs/integration-plan.md` Section 4.7 requires. On 2026-12-31 Claude ran it in Chrome with a script, not a person, on commit `ac24006`, with `release_scope` set to `minimum` (the default) and a scratch database. The data came from `uv run python -m app.core.seeding --profile minimum reset` and then `uv run python -m app.core.seeding --profile minimum seed`: the experiment "ניסוי דמה - פרופיל מינימלי" with two activities per path and the participants 100001 to 100004. The submissions came from the participant screen only, and no seeded row was changed by hand.

| Participant | What the participant did | What the Monitoring tab showed after a refresh |
| --- | --- | --- |
| 100001 | Entered the code. The page said that no activities are defined yet. | No path, not assigned, a dash for the count |
| 100002 | Submitted both activities and reached the end page. | Path "מסלול ב", completed, "2 מתוך 2". The detail showed both answers exactly as submitted |
| 100003 | Submitted activity 1 and started activity 2. | Path "מסלול א", in progress, "1 מתוך 2". The detail showed the first answer, and no output for the second activity |
| 100004 | Entered the code and did not start. | Path "מסלול ב", assigned and not started, "0 מתוך 2" |

- The cards read 1, 3, 0, 0, 0 and 0 before the flow, and 1, 1, 1, 1, 0 and 0 after it. The database held three submissions of two participants.
- History off: the browser sent 24 API requests and none for interaction records or history. The running app mounted 18 paths and none under `ai-interaction`, `interaction_record` stayed empty, and each opened occurrence stated that the chat is unavailable. No activity screen mentioned AI or chat.

### Minimum V1 flow and manual scenarios

On 2026-12-31 Claude ran these checks in Chrome with a script, not a person, on commit `26090f3` with `release_scope` set to `minimum`, against the real backend and a scratch PostgreSQL database. The data was one synthetic experiment with a path of four plain-text activities and seven participants. This custom fixture covers edge cases that the seed does not hold and does not replace the seeded checkpoint above. The results are newer than the rows of the Batch 5 and Batch 6 sections above where both cover the same check.

| Check | What was done | Status |
| --- | --- | --- |
| Participant flow in the browser | One participant entered with a code, submitted three activities and started the fourth. A page reload during the second activity returned to the same activity. No participant screen mentioned AI or chat. | Verified (manual) |
| History off | The browser sent 54 API requests in the whole run and none for interaction records or history. The running app mounts no `ai-interaction` route and `interaction_record` stayed empty. Every occurrence states that the chat is unavailable. | Verified (manual) |
| MT-1 | The cards showed 1, 1, 3, 1, 0 and 1 for seven rows, with the synthetic notice and no percentage. | Verified (manual) |
| MT-2 | The participant read "3 מתוך 4" and in progress. Four occurrences showed in plan order, the one in progress was selected, and each could be selected. | Verified (manual), with plain-text activities only. Runtime blocks a mobile plan until S03-B09 |
| MT-3 | A participant with four confirmed submissions and no recorded end read unknown with the message that Runtime did not report completion. Another read completed. | Verified (manual). The missing end was made by clearing `session_finished_at` in the scratch database, because Runtime always records it |
| MT-4 | The progress read failed for one participant only, through a temporary database view. (a) On a first load that row read unknown with the retry wording. (b) After a success it also showed the earlier state and its time. (c) A second failed refresh kept both. The cards counted it as unknown with the coverage mark, and the other six rows did not change. | Verified (manual) |
| MT-5 | Offline, a refresh kept the seven rows marked stale with their time, and a retry recovered. | Verified (manual) |
| MT-6 | A participant and then an experiment were changed while a refresh was held. The late response showed no data of the previous one. The double press was verified in Batch 5. | Verified (manual) |
| MT-7 | Return to the list keeps its data and scroll position (Batch 6). The card filter and previous and next navigation are not in this plan. | Not applicable for the rest |
| MT-8 | An unknown participant id showed the not-found page. | Verified (manual) |
| MT-9 | Tab reached the links, refresh and every roster code with a visible focus indicator. At a root text size of 200 percent the list and the detail lost no content and had no overlap. The count carries the label "3 מתוך 4 פעילויות עם הגשה מאושרת". | Partly verified: no screen reader was run |
| MT-11 | An answer with markup, blank lines and mixed Hebrew and English showed exactly as typed, with no element created from it. | Verified (manual) |

### Known gaps (Batch 8, Minimum V1)

- Interaction history is not requested and every occurrence states that the chat is unavailable (MT-10 needs Full V1).
- A screen reader and contrast measurement were not run, and saved partial output was not shown.
- There are no review flags and no cancelled state, and the state-card filter is not built.
- There is no researcher authorization, so the screens are for synthetic demonstrations only.

## Minimum V1 acceptance run (ACC-0)

On 2026-12-31 Claude ran the whole Minimum V1 flow in Chrome with a script, not a person, on `main` at `f4b5c5d`, with `release_scope` set to `minimum` and a scratch PostgreSQL database seeded with `--profile minimum`. All steps used the real screens and the real backend. Defining and assigning used a new experiment, because the seeded one is already frozen. The same flow on the seeded participants 100001 to 100004 is in the section "Seeded Minimum V1 checkpoint" above. Both developers sign off in the pull request that adds this section.

| Step | Result | Status |
| --- | --- | --- |
| Define | One `plain_text` task with two variants, and two linear paths: "מסלול א" without and then with AI access, "מסלול ב" the reverse. No validation issue, and the header read that two of two paths are assignable. | Passed |
| Assign | Two participant codes were created. The first assignment warned that it freezes the experiment and then froze it. Each participant was assigned to a different path. | Passed |
| Enter and perform | Each participant entered with the code and completed two activities in path order. A page reload during an activity returned to the same activity. | Passed |
| Submit | Four answers were confirmed. For one, the response was lost after the server stored it: the page said that the outcome is unknown and kept the text, and sending again confirmed it without a second submission. | Passed |
| View results | Both participants read completed and "2 מתוך 2". The four answers showed exactly as submitted, each beside its variant, its assigned AI access and its server times. | Passed |
| Condition enforcement | No participant screen mentioned AI or chat in either condition, and the activity payload held no AI access field. A direct chat request returned 404, no `ai-interaction` route was mounted, the browser sent no chat or history request, and `interaction_record` stayed empty. | Passed |

Automated checks on the same commit:

| Check | Result |
| --- | --- |
| `uv run ruff check .` and `uv run ruff format --check .` | Passed |
| `uv run pytest` on real PostgreSQL | 1535 passed |
| `uv run alembic heads`, `upgrade head` on an empty database, `check` | One head `0006`, applied, no new operations |
| `npm run lint`, `format:check`, `typecheck`, `build` | Passed |
| `npx vitest run` | 39 files, 315 tests passed |
| `npm run gen:api` | No drift |
| `python scripts/contract_sync.py check --require-agreed` | OK for the five specs |
| CI on `main` | Green |

Not run: a pass by a person, a screen reader, contrast measurement, and a stopped backend during a submission. The known gaps are those of the module sections above and of `docs/known-gaps.md`. This run is a synthetic demonstration. It claims neither accessibility compliance nor readiness for real participants.

## Spec 04, AI interaction: Full V1 integration, demo steps and known gaps (Batch 7)

Runtime's `ChatHost` now mounts the real `ChatPanel` from `ai-interaction`, and the stub of Spec 03, Batch 10 is removed. The statuses of the Spec 03 (Batch 10) and Spec 04 (Batch 6) sections above still describe their own runs. `Verified (API)` means the server responses and the stored rows were checked. It does not cover the rendered page.

### Automated evidence

| Check | Where | Covers |
| --- | --- | --- |
| Real providers | `backend/tests/integration/ai_interaction/test_real_runtime_context.py` | The chat routes with the real `identify_participant` and `get_activity_context` on the request's session: served in the active AI activity, refused in every other state, in another path and after completion, 401 before any context read, and fail-closed 503 when the context read fails. |
| I-17 against the real Runtime commit | Same file | A chat read held inside the real submission transaction, after `ended_at` and before the commit, is authorized and stored. A read after the commit is refused with no row and no source call. After the commit no send, retry or history request returns content. |
| Host with the real panel | `frontend/src/features/runtime/ChatHost.realPanel.test.tsx` | The host passes only `activityId`, exactly one mock label shows in an eligible activity, and no chat element and no chat request exist when Full V1 is off, access is false, or the activity is not in progress. On confirmation the panel unmounts, aborts its pending send and never shows the response. |
| F-9 against the real host | Same file | Two real `ActivityPage` tabs on one fake backend in both orderings and with a host unmount. Tab A's submission is confirmed while tab B's chat request is pending. |
| Invariant scan (I-15) | `backend/tests/integration/ai_interaction/test_chat_concurrency.py` | A randomized mixed workload of turns, retries, key reuse, source failures and uncertain commits keeps complete turns, no gaps, adjacent pairs and one turn per key. |

Ruff, pytest on real PostgreSQL, the migration head check, ESLint, Prettier, TypeScript, Vitest and the `gen:api` drift check (the export always uses the `full` composition) run through `scripts/implementation_workflow/cli.py verify` and CI on pull request #97. Their results are reported there and are not repeated here.

### Stale-tab window (F-9, recorded under jsdom)

Tab B learns that tab A's submission completed the activity only from a refusal of its own next chat request or when its own host unmounts the panel (for example after a reload). Nothing else tells it. Until then tab B shows the activity, its editor and submit control, and the chat.

| Ordering | From tab A's confirmation | Until tab B learns | What tab B showed in between |
| --- | --- | --- | --- |
| 1. Tab B's request is authorized before the commit | Tab B still shows the chat with its request pending | Its next request is refused, then it shows only the unavailable notice | The response authorized before the commit (two messages), with the composer enabled. The turn is stored. |
| 2. Tab B's request is read after the commit | Tab B still shows the chat with its request pending | That same request is refused | Nothing of the request. No turn is stored. |
| 3. Tab B's host unmounts the panel | Tab B still shows the chat with its request pending | The unmount | Nothing. The late response of the authorized, stored turn is discarded. |

The window has no time bound. It lasts until one of those events happens.

### Manual Full V1 run

Run on 2027-01-02 at commit `e74ea2f`, with `release_scope` set to `full`, a scratch database seeded with `seed --profile full`, and the synthetic participants 200002 (path 0: activity 1 without AI access, activity 2 with it) and 200003 (path 1: activity 1 with AI access). The steps used the HTTP API from PowerShell. Stored rows were read with `psql`. No browser was used in that run. The scratch database was dropped afterwards.

The browser rows come from two later runs. In both, Claude ran Chrome with a script, not a person, against the real backend with synthetic seed data only. `Verified (manual)` below means such a scripted run.

- **Run A.** Claude's scripted Chrome run (not a person) on Maor's locally merged tree (c0c9d22 merged with b9e982a, plus his test-only patch), 2027-01-02, `release_scope=full`, scratch databases. Its results are reported in [PR #97, comment 8306160814](https://github.com/maorliv/ai-digital-divide-research/pull/97#issuecomment-8306160814) and are recorded here as reported. This was not the final head. `git merge-tree --write-tree c0c9d22 b9e982a` gives tree `6a466ad`, which differs from the tree of `6323549` only in `ChatHost.realPanel.test.tsx` and `PlanCatalogView.test.tsx`. The non-test files of that merge therefore equal those of `6323549`.
- **Run B.** On 2027-01-02 from 12:14 to 12:16 UTC at commit `6323549`, against a scratch database seeded with `--profile full` and `--profile minimum` and dropped afterwards, with no mock delay. It covered only what run A did not: M-4 and the `mobile_plan` start on this head. The browser tooling was installed outside the repository. The logs and screenshots, each with its UTC time and the commit tested, are on Yehli's machine under `C:\Users\User\s04-b07-browser-evidence\` and are not committed.

| Check | What was done and seen | Status |
| --- | --- | --- |
| M-1 AI activity: send, reload, no duplicates | History was empty. A send returned 200 with both messages. The same key and text sent again returned 200 with an identical body. The history read that a reload makes returned two messages with sequences 1 and 2, and `interaction_record` held one participant row and one assistant row. | Verified (API) |
| M-1 in the browser | Run A: a send and a page reload showed the same conversation once. After a lost response, Retry used the same key and stored one turn. | Verified (manual), run A |
| M-2 no-AI activity | In activity 1 of participant 200002, `GET` and `POST` on the chat route both returned 403. After activity 2 was submitted, both returned 403 there too. | Verified (API) |
| M-2 no chat element | Run A: the no-AI activities showed no chat element and no mock label. | Verified (manual), run A |
| M-3 submission while a chat request is pending | For participant 200003, a chat request and the submission were sent together. Both returned 200. At the server, the participant message was received 6 ms before `ended_at` and the reply was stored 3 ms after it (the late-response case). A later history read returned 403. The mock replies within milliseconds, so the overlap was only a few milliseconds. Submission latency was not measured in a browser. | Verified (API), short overlap only |
| M-3 in the browser | Run A: with a mock delay of 2.5 s, a submission made while the chat request was pending was confirmed in about 0.1 s. The chat left the page, the late reply never showed, and the turn was stored. The comment does not say how the delay was made. Run B did not repeat this check. | Verified (manual), run A, as reported |
| M-4 Minimum V1 build | A backend with `release_scope` `minimum` listed 18 paths in `/api/v1/openapi.json` and none under `ai-interaction`. `GET` and `POST` on the chat route returned 404. The page is covered by the next row. | Verified (API) |
| M-4 in the browser | Run B, backend with `release_scope` `minimum`. Participant 100002 opened activity 1 of the Minimum experiment, and participant 200002 opened activity 4 of the Full experiment, a `mobile_plan` activity. Both activities have AI access assigned. Neither page showed a chat element, the mock label or any chat wording. The start payloads had no `ai_access_allowed` field, and the pages sent no chat or history request. Direct `GET` and `POST` on the chat route returned 404 for both activities. `/api/v1/openapi.json` listed 18 paths, none under `ai-interaction` and no history route, and `interaction_record` stayed empty. | Verified (manual), run B |
| M-5 keyboard, right-to-left layout and 200 percent text size | Run A: the Tab order was the answer editor, submit, the composer and Send. The direction was right to left. At a root text size of 200 percent the page did not scroll sideways. Run A reported nothing else of M-5: not Retry, Discard or the confirmation by keyboard, Ctrl+Enter, the focus indicator, the send icon or the failure buttons at 200 percent. | Partly verified (manual), run A |
| M-5 browser zoom, screen reader and contrast | The browser zoom itself was not changed, no screen reader was used and no contrast was measured. | Not verified |
| M-6 backend stopped during a send | The backend was stopped before the send, not during it, because the mock replies within milliseconds. The send failed with a connection error. After the restart, a retry with the same key and text returned 200, a second retry returned an identical body, and the history held two messages with sequences 1 and 2. The panel's failure message and Retry were not seen in a browser in that run. | Verified (API), stop before the send |
| M-6 in the browser | Run A: the backend was killed while the send was pending. The failure message showed, the answer stayed editable and nothing was stored. After a restart, Retry stored one turn. Run B did not repeat this check. | Verified (manual), run A |
| Full seed in the browser | Run A: participant 200002 completed all four activities, both `mobile_plan` activities included. Monitoring read completed and 4 of 4, and showed messages only in the two AI activities. | Verified (manual), run A |
| `mobile_plan` start on `6323549` | Run B, backend with `release_scope` `full`: participant 200002 submitted activities 1 and 2, then started activity 3 (`mobile_plan`, no AI access) and activity 4 (`mobile_plan`, AI access). Both starts returned 200. Each page showed both offers and the answer editor and no content error, and activity 4 showed one chat panel. | Verified (manual), run B |
| History readable by Monitoring | `GET /researcher/experiments/{id}/monitoring/participants/{id}/history` for participant 200002 returned 200. The AI activity's occurrence listed its two messages with sequences 1 and 2, and the other occurrences listed none. | Verified (API) |

Resolved finding: in the API run at `e74ea2f`, starting activity 3 (a `mobile_plan` task) on the seeded `full` path returned 503 `content_unavailable`, so that run covered only the two `plain_text` activities of participant 200002. PR #96 (S03-B09, merged as `b9e982a`) resolved it. In run A participant 200002 completed both `mobile_plan` activities, and in run B both `mobile_plan` starts returned 200 at `6323549`.

### Known gaps (Batch 7)

- A failed turn loses its prompt. A send that fails technically stores nothing, and the text exists only in the panel's memory, so a refresh or an unmount loses it (OD-3, XD-9).
- The analysis treatment of a request that overlaps the end of an activity is open. Such a turn is stored, and its assistant message can be timestamped after `ended_at`, as in M-3 (OD-1, RD-1).
- A stale second tab can display a response that was authorized before the commit, for as long as the window above lasts. No cross-tab mechanism exists (R7).
- Unrelated questions are kept. Every stored message is retained whatever its relation to the task (OD-15, OD-16).
- Refused attempts are not recorded. A 401, a 403 or a validation failure leaves no research record (OD-6, OD-8).
- History has no pagination (OD-12), and neither chat route has a rate limit.
- There is no production access control. The participant credential is the only check on the chat routes, and the researcher routes, including the Monitoring history, have no authentication (KG-01).
- The mock is not pilot-ready. Its replies are deterministic synthetic fixtures, not a model, and the Hebrew wording has not been reviewed.
- M-1 to M-6 ran in a browser only as scripted runs, not by a person. Run A was not on the final head, and the comment does not say how its M-3 delay was made. The browser zoom itself was not changed, no screen reader was used and no contrast was measured. No accessibility compliance is claimed.

## Spec 05, Monitoring: Full V1 acceptance gate (Batch 8, Task 8.2)

On 2027-01-02 this gate ran on `76618c2` (main after Spec 04, Batch 7, PR 97), with the real Experiments, Participants, Runtime and AI interaction providers. `Verified (manual)` means that Claude ran the check in Chrome with a script, not that a person ran it.

### Automated checks

| Command | Result |
| --- | --- |
| `uv run pytest` on real PostgreSQL | 1577 passed |
| `uv run ruff check .`, `uv run ruff format --check .`, `uv run alembic heads` | Passed, one head `0006` |
| `npx vitest run` | 45 files, 364 tests passed |
| `npm run lint`, `format:check`, `typecheck`, `build`, `gen:api` | Passed, no API drift |
| `python scripts/contract_sync.py check --require-agreed` | OK |

The backend modules cover UT-7 and IT-11, IT-12, IT-14, IT-15 and IT-16 of `test_history_endpoint.py` and `test_history.py`. The no-AI occurrence with messages exists only as a synthetic integrity-test fixture at the provider level, and no test produces it through the participant authorization path.

### Manual scenarios with history on

The backend ran with `release_scope` set to `full` on a scratch database seeded with `--profile full`. All progress, submissions and messages came from the participant screens. Participant 200002 completed all four activities and chatted in both activities with AI access. Participant 200003 submitted two activities, started the third (`mobile_plan` with AI access), chatted there and did not submit. Participant 200001 stayed unassigned and 200004 did not start.

| Scenario | What the run showed | Status |
| --- | --- | --- |
| Roster | The cards read 1, 1, 1, 1, 0 and 0. The counts read "4 מתוך 4", "2 מתוך 4" and "0 מתוך 4", and a dash for the participant without a path. | Verified (manual) |
| MT-10, mobile-plan occurrence with AI access | Activity 4 of 200002 listed its two messages beside its confirmed answer. Activity 2 listed four messages in order 1 to 4. | Verified (manual) |
| MT-10, started occurrence without a submission | Activity 3 of 200003 read in progress, listed its two messages and showed no output. After one more chat turn, the page refresh showed four messages. | Verified (manual) |
| MT-10, AI occurrence with an empty history | Activity 1 of 200003 said only that a valid read returned no recorded messages. The page never said that no chat was attempted. | Verified (manual) |
| No-AI occurrences | They listed no messages, and a direct chat request by the participant returned 403. | Verified (manual) |
| MT-11 in the history | A message with markup, a blank line and mixed Hebrew and English showed exactly as sent, with no element created from it. | Verified (manual) |
| MT-4, history read fails | With the records table unreadable, every occurrence stated the read failure with a retry and claimed no message count. The rest of the detail stayed. The retry restored the history. | Verified (manual) |
| MT-4, progress read fails for one participant | (a) On a first load 200003 read unknown with the retry wording. (b) After a success the row also showed the earlier state and its time. (c) A second failure kept both. The other rows did not change. The detail page of 200003 stated the read problem above the history with a retry, which recovered. | Verified (manual) |
| MT-5 | Offline, the detail and the history stayed on screen marked stale with their time, and a refresh recovered both. | Verified (manual) |
| MT-6 | A double press of refresh sent one detail and one history request. A late response of 200003 after a switch to 200002 showed nothing of 200003. | Verified (manual) |

The two failures of MT-4 were made by changing the scratch database, and it was restored after each.

### Known gaps (Batch 8, Full V1)

- Unknown states under unapproved contracts, and history withheld without the linkage guarantees.
- No review flags, no cancelled state and no researcher authorization (KG-01). The state-card filter is not built.
- The mock history is not pilot-ready.
- No person ran these scenarios, no screen reader was used and no contrast was measured. No accessibility compliance is claimed.

## Spec 03, Runtime: Full V1 verification (Batch 11, Task 11.1)

On 2027-01-02 these checks ran on `36aa9ea` (main after Spec 05, Batch 8 Full V1, PR #98), with the real `ChatPanel` of Spec 04, Batch 7 and the real Monitoring history of Spec 05, Task 8.2. `Verified (manual)` means that the Kiro agent ran the check with a Playwright script in headless Chrome, not that a person ran it. `Verified (API)` means the server responses and the stored rows were checked.

### Automated checks

| Command | Result |
| --- | --- |
| `uv run ruff check .` and `uv run ruff format --check .` | Passed, 214 files formatted |
| `uv run pytest` on real PostgreSQL | 1577 passed |
| `uv run python scripts/check_single_head.py` | One head `0006` |
| `npm run lint`, `format:check`, `typecheck`, `build` | Passed |
| `npx vitest run` | 45 files, 364 tests passed |
| `npm run gen:api` | No drift in the working tree |
| `python scripts/contract_sync.py check --require-agreed` | OK for the five specs |

### Full V1 run

The backend ran with `release_scope` set to `full` and no mock delay, on a scratch database seeded with `--profile full` and `--profile minimum`. All progress, submissions and messages came from the participant screens. Participants 200002 (path "מסלול א") and 200003 (path "מסלול ב") each completed all four activities. At each position the two paths hold the same variant with the opposite condition. The participant sent one chat message in every activity with AI access.

| Check | What the run showed | Status |
| --- | --- | --- |
| AI condition shows the chat | In the four activities with AI access (two `plain_text`, two `mobile_plan`) the start payload carried `ai_access_allowed` true, the page showed one chat host and one mock label, and a sent message showed the participant and assistant messages. | Verified (manual) |
| No-AI condition shows nothing | In the four activities without AI access the page showed no chat host and no mock label, and the page sent no chat request while the activity was open. Direct `GET` and `POST` on the chat route for the no-AI activities of 200002 returned 403. | Verified (manual) |
| Same presentation in both conditions (10.3, 16.4) | For each position, the activity region of 200002 and 200003 without the chat host, with generated element ids and the heading text removed, was identical HTML. This holds for both `plain_text` and both `mobile_plan` positions. | Verified (manual) |
| Mobile-plan activity | Every `mobile_plan` activity showed two offer cards and the answer editor. The first dialog showed the tabs in the order פרטי החבילה, גלישה בארץ, הבהרות, מדינות and closed with Escape. | Verified (manual) |
| Chat removed after the confirmation | After each confirmation the chat host was gone, and no chat request followed within 0.8 s. | Verified (manual) |
| Stored rows | All eight activities are `completed` with one submission and a `duration_ms` value, both sessions have `session_finished_at`, `ai_access_allowed` matches the path, and `interaction_record` holds two rows for each AI activity and none for the others. | Verified (API) |
| Results in Monitoring | The roster read 1, 1, 0, 2, 0 and 0 on the state cards, "4 מתוך 4" for 200002 and 200003 and "0 מתוך 4" for 200004. Each detail page listed the four activities as completed and showed the selected fourth activity with its confirmed answer, its assigned AI access and its server times. | Verified (manual) |
| History in Monitoring | Both detail pages showed the recorded history heading. Each AI activity listed its two messages with sequences 1 and 2, and each no-AI activity showed zero messages with the wording that a valid read returned no recorded messages. The history endpoint returned 200 with the same occurrences. | Verified (manual) |

The script's own check that the detail page sent a history request failed, because it matched the URL without its query string. The history shown on both pages and the history endpoint response show that the history was read. Every AI activity in this run had a chat turn, so no AI occurrence with an empty history was produced, and no conclusion that a chat was not attempted is drawn from any empty history. That case is covered by the Spec 05, Task 8.2 section above.

### Minimum V1 fallback

The same backend was restarted with `release_scope` set to `minimum`. Participants 100002 and 100003 each completed both activities. Each has one activity with AI access assigned.

| Check | What the run showed | Status |
| --- | --- | --- |
| No chat route | `/api/v1/openapi.json` listed 18 paths, none under `ai-interaction` and no history route. Direct `GET` and `POST` on the chat route for both activities of 100003 returned 404. | Verified (API) |
| No AI element | No start payload carried `ai_access_allowed`. No page showed a chat host, the mock label or chat or AI wording, and the pages sent no chat request. `interaction_record` holds no row for these participants. | Verified (manual) |
| Results in Monitoring | Both detail pages listed two completed activities and showed the selected second activity with its confirmed answer. For 100003 that activity has AI access, and the page stated that the chat is not available in this version and that the value shown is the assigned access only. The pages sent no history request. | Verified (manual) |

The scratch database was dropped after the run. The script, its log and the screenshots are on Yehli's machine under `C:\Users\User\s03-b11-browser-evidence\` and are not committed.

Not run: a pass by a person, a screen reader, contrast measurement, the browser zoom, a stopped backend during a submission or a send, and a research reader review of the chat region.

## Full V1 acceptance run (ACC-1)

On 2027-01-02 Claude ran the Full V1 acceptance on `main` at `3b8ed58`, in Chrome with a script, not a person, with the real screens, the real backend and scratch PostgreSQL databases. The run used the seeded `full` profile and, for authoring, a new experiment, because the seeded one is already frozen. The numbers follow Section 9.2 of `docs/integration-plan.md`. Both developers sign off in the pull request that adds this section.

| Condition | Evidence | Status |
| --- | --- | --- |
| 1. All nodes merged | The 55 nodes before `ACC-1` are merged. `S03-B08` (PR 64) counts as reviewed through the retrospective exception DEC-002. | Met |
| 2. Contracts | `python scripts/contract_sync.py check --require-agreed` is OK for the five specs. | Met |
| 3. Minimum V1 flow | With `release_scope` set to `minimum`, the whole flow ran from defining an experiment to reading the results, also with a lost submission response. No participant page mentioned AI or chat, the 18 mounted paths held no chat or history route, direct chat requests returned 404, the browser sent no chat or history request, and `interaction_record` stayed empty. | Passed |
| 4. Full flow, both conditions | Four participants completed 12 activities. The six with AI access showed one chat with one mock label. In four of them one turn was sent, and it was still there after a reload. The six without AI access showed no chat and no AI wording, the page sent no chat request, and direct `GET` and `POST` returned 403. The database held four participant messages and four replies, none in a no-AI activity. Monitoring listed each conversation beside its own activity. | Passed |
| 5. Empty history | Participant 200003 sent nothing in two activities with AI access. Monitoring said only that a valid read returned no recorded messages. | Passed |
| 6. Mobile plan end to end | A `mobile_plan` task with two variants was authored in the form and used in two paths with opposite conditions. Two new participants were created and assigned, read the offers and a details dialog, and submitted. Their answers, with markup, a blank line and mixed Hebrew and English, showed in Monitoring exactly as typed. | Passed |
| 7. Submission resolution and fault injection | `test_submission_verification.py`, `test_submission_classification.py`, `test_submission_concurrency.py` and `test_submission_confirmation.py` in `backend/tests/integration/runtime/`. | Passed |
| 8. Two-tab ordering | `test_real_runtime_context.py` and `ChatHost.realPanel.test.tsx`. The stale-tab window is a known gap of the Spec 04, Batch 7 section. | Passed |
| 9. No-AI history anomaly | It exists only as a labeled synthetic fixture at the provider level (UT-7, IT-11). | Met |
| 10. CI and checks | CI on `main` is green. The local results are in the next table. | Passed |
| 11. Demo checklist | The module sections of `S01-B11`, `S02-B09`, `S03-B11`, `S04-B07` and `S05-B08` are in this file and were executed, with each unrun check marked. | Met |
| 12. Known gaps | They are listed in each section and in `docs/known-gaps.md`. | Met |

The end of a path was also checked. After the last submission the page said that all activities are complete. A reload and a second entry with the same code showed the same end page with no editor.

| Check on `3b8ed58` | Result |
| --- | --- |
| `uv run ruff check .`, `uv run ruff format --check .` | Passed |
| `uv run pytest` on real PostgreSQL | 1577 passed |
| `uv run alembic heads`, `upgrade head` on an empty database, `check` | One head `0006`, applied, no new operations |
| `npm run lint`, `format:check`, `typecheck`, `build`, `gen:api` | Passed, no API drift |
| `npx vitest run` | 45 files, 364 tests passed |
| Repository-wide `npx markdownlint-cli2` | 55 existing findings in three files: `steering-decisions.md`, `.kiro/steering/product.md` and a reference file of the `impact-analysis` skill. CI checks changed files only |

Not run: a recorded pass by a person, a screen reader, contrast measurement and the browser zoom. Full V1 acceptance is not a claim of pilot readiness, accessibility compliance, ethics approval or readiness for real participants. Entry-attempt limiting by code, researcher authorization and the open research decisions are required before any real study.
