# Sanad (سند) — Architecture & API Contract

**Sanad** is an AI-driven entitlement and funding rail at the Tunisian pharmacy counter.
Core principle: **Language models talk and read; deterministic rules decide; human curators approve.**

## Directory Layout
- `backend/sanad/` — Python 3.12 + FastAPI neuro-symbolic engine, knowledge graph, voucher rail, predictors, SQLite store, and trust evaluation suite.
- `backend/tests/` — Comprehensive `pytest` suite (unit, integration, red-team zero-hallucination tests).
- `frontend/` — Vite + React + TypeScript + Tailwind CSS multi-surface application:
  1. **Counter Copilot (Pharmacist)** — 60-second cost-shock flow (scan/dictate in Derja/Arabic/French, max 5 adaptive questions, ranked A–E pathways, 1-tap APCI/CNAM pre-fill & e-voucher issuance).
  2. **Patient Tracker** — Mobile messaging-first flow (Derja/Arabic/French, consent ledger, e-voucher pickup code, 60-day filing countdown).
  3. **Knowledge Graph & Curator Console** — Versioned rules with `valid_from`/`valid_to` time-travel (e.g. pre/post 1 Nov 2026 tiers payant suspension), curator approval workflow, APCI gap detector queue & 1-page doctor checklists.
  4. **Bridge Fund & Funder Rail** — Medication-months marketplace, revolving float simulator ($N \times A \times D$), priority allocation queue, traceable dinar ledger.
  5. **Policy, Audit & Trust Layer** — Phase 0 Counter Audit (`T/L/F/M/S` breakdown + decision rule engine), Tier-3 ($k \ge 10$) regional stockout signals, Trust & Red-Team regression runner.

## API Contract (`/api`)
All endpoints return JSON and run on `http://127.0.0.1:8000` (proxied via Vite `/api` in dev).

### Health & Meta
- `GET /api/health` — Service status, rule count, gold-set pass status.
- `GET /api/catalog/medications` — Tunisian drug catalog (DCI, brand, retail vs reference price, APCI coverage, stock status).
- `GET /api/catalog/pharmacies` — Pilot pharmacy network (governorate, tiers_payant_active, CNSS/hospital flag).

### 1. Counter Copilot & Neuro-Symbolic Eligibility
- `POST /api/copilot/parse` — Input `{ text, language, pharmacy_id, image_b64? }`. Parses Derja/Arabic/French prescription or voice note into structured drug lines, cost-shock analysis, and suggested first questions.
- `POST /api/eligibility/evaluate` — Input `{ patient_id?, regime, apci_active, apci_codes, tiers_payant_active, income_band, drug_codes, pharmacy_id, as_of_date? }`. Returns:
  - `next_questions` (up to 5 highest-information-gain questions remaining)
  - `pathways` (ranked A–E `PathwayOption[]` with `cost_today_tnd`, `reimbursable_tnd`, `time_to_cash`, `approval_odds`, `required_docs`, `citations`, `eligibility_status`)
  - `prefilled_forms` (CNAM BS / APCI dossier / Unlisted commission checklists)
  - `data_tier` (`Tier 0`..`Tier 3` compliance metadata)

### 2. Knowledge Graph & Curator Workflow
- `GET /api/knowledge/rules?as_of_date=YYYY-MM-DD&include_drafts=bool` — List versioned program rules active on `as_of_date`.
- `POST /api/knowledge/rules` — Propose a draft rule (from notice/change detection).
- `POST /api/knowledge/rules/{rule_id}/approve` — Curator (pharmacist/social worker) signs off and activates a rule.
- `GET /api/knowledge/timeline` — Historical policy timeline (e.g., Oct 2025, Dec 2025, 1 Nov 2026 tiers payant suspensions, 2026 Finance Law unlisted drug fund).

### 3. Bridge Fund, Vouchers & Funder Matching
- `GET /api/funding/overview` — Revolving float metrics, medication-months funded, repayment rate, cycle days, active funding lines.
- `POST /api/funding/simulate-float` — Input `{ patients, avg_advance_tnd, delay_months }` -> float required + cycle velocity.
- `GET /api/funding/vouchers` — List vouchers & 60-day filing window countdowns.
- `POST /api/funding/vouchers` — Issue drug-specific capped e-voucher for a verified reimbursable bridge or donor medication-month.
- `POST /api/funding/vouchers/{voucher_id}/transition` — Advance lifecycle (`redeem`, `pay_pharmacy`, `mark_cnam_repaid`) with double-reimbursement check.
- `POST /api/funding/match` — Run constrained priority optimizer across waiting medication-month requests.

### 4. Gap Detector & Rupture Predictor
- `GET /api/analytics/apci-gaps` — Flagged probable unfiled APCI cases (with consent status, inferred chronic condition out of 24 APCI codes, confidence, and doctor-ready checklist).
- `GET /api/analytics/rupture-risks` — Survival/hazard refill-cadence flags (outreach-only notice + regional/age fairness metrics).

### 5. Patient Tracker, Phase 0 Audit & Trust Eval
- `GET /api/patients/{patient_id}/tracker` — Consent ledger, active pathways, vouchers, 60-day CNAM reminders in Derja/Arabic/French.
- `POST /api/patients/{patient_id}/consent` — Record explicit provable consent.
- `GET /api/audit/counter-events` — Phase 0 Counter Audit summary (`T`, `L`, `F`, `M`, `S` shares, $k \ge 10$ suppression check, decision-rule recommendation).
- `POST /api/audit/counter-events` — Log a new counter cost-shock event.
- `POST /api/trust/run-eval` — Execute the Module 8 gold-set & red-team regression suite live and return per-case pass/fail + invented-rule count (must be 0).
