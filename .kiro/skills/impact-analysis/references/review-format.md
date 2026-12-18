# Review format

## Impact classes

- **Direct**: the artifact states or depends on text that changed (an operation, DTO, error, ownership, allowed direction, invariant, or a steering rule).
- **Indirect**: the artifact does not mention the change but depends on something directly impacted (a task implementing an impacted requirement, code calling a changed signature, a test asserting changed behavior).
- **Absent**: reviewed, no dependency. Record absent areas in one line each (for example "design: no reference to the changed section"), not file by file.

## Blocking or non-blocking

- **Blocking**: the artifact contradicts the new text, an owner or direction or invariant changed, a research guardrail would be violated, or a completed task is no longer correct.
- **Non-blocking**: clarifications, optional or additive items, other consumers, documentation.

## Findings table (in `## Findings`)

| id | change | artifact | location | impact | severity | note |
|---|---|---|---|---|---|---|
| F1 | contract runtime-results-access | design | design.md:40-52 | direct | blocking | result DTO gained a field |

`change` names the contract or steering file. `location` is `file:lines`. One row per finding, one sentence per note.

## Plan (in `## Plan`, about 15 lines)

1. Blocking items and their repair.
2. Document edits (file and section).
3. Corrective tasks to append.
4. The test command the developer should pass to `record`, or why none applies.

## Corrective tasks

Append at the end of `tasks.md` under a `## Corrective tasks` heading (create it once). Number the tasks after the highest existing number. Never change completed tasks.

```
## Corrective tasks

- [ ] 12. Corrective (impact review): align the submission result with runtime-results-access
  - Reworks completed task 4.2; its checkbox stays checked.
  - _Requirements: 3.1_
```
