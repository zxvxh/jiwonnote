# JiwonNote contributor rules
- Never commit directly to main or deploy without the owner's explicit approval. Use a review branch and draft PR.
- Keep demo and personal localStorage namespaces isolated. Never erase personal data when switching modes. No private documents or email bodies in fixtures, logs, analytics or repository.
- The published entry point is currently a bundled index.html with importer.min.js and discovery.js. Preserve the existing data schema and migrations; do not overwrite the app with an unrelated mockup. Prefer extracting maintainable modules in a separate PR.
- Derive active counts from the same four stages: 준비 중, 지원 완료, 서류 합격, 면접 예정. Final results (최종 합격, 취소, 종료) are not active.
- Calendar days use Korean calendar dates, not elapsed 24h rounding. Never infer an unconfirmed date, result, application or external calendar save. User must confirm before saving imported data.
- External URL ingestion is best-effort; browser CORS/login restrictions require a paste-text fallback. Do not claim server or live model integration.
- Validate backup format and dates, preview destructive restores and preserve existing records on errors.
- QA on desktop and 375px mobile, including mode switch, import, editing, counts, dates, calendar, backup and accessibility. Report what actually ran. No production deployment in QA.
