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

No accessibility compliance is claimed.
