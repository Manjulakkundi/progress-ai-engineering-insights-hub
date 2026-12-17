# Part C: AI Working Log & Reflection (Milestone 1 Starter)

> *To be finalized (<= 1 page) prior to final assessment submission.*

## Milestone 1 Notes
- **How AI was used:** Used as an architecture and scaffolding assistant to analyze the assignment PDF, design the normalized relational schema + RLS policies, scaffold independently testable FastAPI modules (`collectors`, `processing`, `storage`, `api`), and build a responsive React + Recharts dashboard starter.
- **Verification discipline:** Every generated backend module, RBAC rule, and frontend build is verified locally via automated `pytest` suites and `vite build` rather than accepted blindly.
## Milestone 2 Notes
- **How AI was used:** Inspected the Milestone 1 codebase, identified the non-hex UUID bug in `database/seed/001_demo_seed.sql` and missing `user_roles` RLS policy in `002_rls_policies.sql`, wrote corrective migration `003_milestone2_pipeline_and_fixes.sql`, implemented `PostgresRepository`, upgraded all 3 collectors with pagination/validation, built `IngestionService` with provider-level fault isolation, wired the React dashboard to live `/api/dashboard/*` & `/api/records` endpoints, and expanded the `pytest` suite to 27 passing tests.
- **Bugs/Issues caught during inspection & verification:**
  1. `001_demo_seed.sql` originally used non-hex UUID characters (`p`, `r`, `d`), which PostgreSQL rejects; caught by inspecting the SQL file before database execution and fixed in Milestone 2.
  2. `npm` failed with `ENOSPC` when writing logs to a full `C:` drive; verified the production frontend bundle directly with `node ./node_modules/vite/bin/vite.js build` (`453 modules transformed`).
- **Open items to complete in later milestones:**
  - Document 3 most useful AI interactions + prompts.
  - Complete final <= 1-page reflection before submission.
