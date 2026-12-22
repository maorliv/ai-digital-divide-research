# Known Gaps

Gaps of the active release that are accepted for synthetic demonstrations only and must be closed before the condition each entry names. This list records gaps, it does not approve closing them later and it claims no compliance. Module demo-checklist sections add their own gaps as their batches complete.

| Id | Gap | Accepted for | Must be closed before | Owner | Source |
| --- | --- | --- | --- | --- | --- |
| KG-01 | No researcher authentication and no server-side researcher authorization. Anyone who can reach the researcher route area or the researcher UI can read and change experiments, participants and results, and can see participant entry codes | Restricted synthetic V1 demonstrations with synthetic data only | Any real participant. Server-side authentication and authorization on `/api/v1/researcher/...`, an approved deployment and data-handling setup, and the ethics procedure are required. A frontend route guard is never a substitute | Maor (Specs 01, 02, 05), with Yehli for shared infrastructure | `docs/decisions.md` DEC-001, Spec 01 D6, Spec 02 OD-15, Spec 05 OD-14, `docs/open-decisions.md` XD-13 |
