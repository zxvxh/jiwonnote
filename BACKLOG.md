# JiwonNote review backlog
## Review branch changes (implementation, pending browser QA)
- [x] Explicit demo/personal actions and quick capture
- [x] Diversified new demo seed
- [x] Shared active-stage definition and calendar-day offset
- [x] Consistent interview preparation action labels
- [x] JSON workspace backup/restore with confirmation
- [x] Calendar save confirmation and stale status; no claim of remote sync
- [x] Keyword evidence and preparation point
- [x] Kanban/list and drawer layout
- [x] Desktop/mobile CSS adjustments
## Before merge
- [ ] Run Playwright smoke tests; review screenshots at 1440px and 375px.
- [ ] Verify DOCX, EML, public URL and blocked URL fixtures; ensure unconfirmed facts remain blank.
- [ ] Test backup round trip, invalid data, duplicate IDs, localStorage quota and existing personal data.
- [ ] Test modified/deleted/canceled schedule and manual external calendar deletion instructions.
- [ ] Test existing saved demo data; never silently reset edited demo records.
- [ ] Audit drawer keyboard focus, escape, close, screen readers and mobile navigation.
- [ ] Owner approves draft PR; no auto-merge or auto-deploy.
## Next iterations
- [ ] Recover unpushed ai-dev/p0-kr-platform-email-parsers changes and reconcile rather than overwrite.
- [ ] Extract readable source and reproducible build for bundled HTML/importer.
- [ ] Add platform-specific fixtures (Korean hiring sites and email notices), verified matching between application document and official posting, ambiguity handling and source evidence.
- [ ] Consider notification architecture and optional real calendar sync with explicit permission. Static pages cannot guarantee background alerts or calendar writes.

## Product priorities — 80% function / reliability, 20% UI
- [x] Implement single registration entry point across menus; keep supplemental import collapsed, support image uploads and paste. Pending new QA.
- [ ] P0: multi-major document parsing fixtures (engineering, humanities, business, arts); reject unsupported or uncertain fields instead of guessing.
- [ ] P0: verified posting identity and timeline enrichment; ambiguous matches require explicit review; preserve confirmed dates.
- [ ] P0: link new mail to existing record safely; no stage downgrade or duplicate records without review.
- [ ] P1: reliable reminders and cross-device sync; require explicit opt-in and backend architecture before claiming background notifications.
- [ ] P1: recommendation relevance and source coverage across majors.
- [ ] P2: interview preparation and optional mail integration; maintain simple interface.

- [x] P0 data integrity: conservative date parsing, protect identity and stage, preserve prior steps and require choice for ambiguous records; 11 isolated function checks passed. Browser and file-type QA pending.

- [x] Improve table/column parsing and Korean encodings; distinguish job title/role; require specific organization and posting identity; remove hard-coded schedule. Browser/file regression pending.

- [x] Add generated DOCX, HWPX XML ZIP, UTF-8 EML, CP949 TXT, corrupt-file browser tests. Execution pending; PDF/image OCR and external site end-to-end checks remain.
