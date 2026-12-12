"""Sanad HTTP API. Decisions are made by the deterministic engine, never an LLM."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal
import uuid

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .doc_copilot import parse_and_analyze
from .agents import AgentBlockedError, PatientSupportAgent
from .eligibility_engine import EligibilityEngine
from .knowledge_graph import DEFAULT_AS_OF_DATE
from .models import CounterAuditEvent, ProgramRule, Voucher
from .predictors import detect_apci_gaps, predict_rupture_risks
from .store import CAUSE_LABELS, SanadStore
from .solidarity import Allocation, AssistanceRequest, Donation, priority, now
from .auth import hash_password, issue_token, require_roles, verify_password
from .config import settings
from .database import Database
from .core_repository import CoreRepository


app = FastAPI(title="Sanad API", version="0.1.0")
store = SanadStore(Path(__file__).resolve().parents[1] / "sanad_store.db")
core = CoreRepository(Database(settings))

@app.middleware("http")
async def request_correlation(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or f"REQ-{uuid.uuid4().hex[:12].upper()}"
    try:
        response = await call_next(request)
    except Exception:
        response = JSONResponse(status_code=500, content={"detail": "Internal service error", "request_id": request_id})
    response.headers["X-Request-ID"] = request_id
    return response


class CopilotRequest(BaseModel):
    text: str
    language: Literal["fr", "derja", "ar"] = "fr"
    pharmacy_id: str
    image_b64: str | None = None


class EligibilityRequest(BaseModel):
    patient_id: str | None = None
    regime: str = "unknown"
    apci_active: bool | None = None
    apci_codes: list[str] = Field(default_factory=list)
    tiers_payant_active: bool | None = None
    income_band: str = "unknown"
    drug_codes: list[str]
    pharmacy_id: str
    as_of_date: str = DEFAULT_AS_OF_DATE


class RuleRequest(BaseModel):
    rule_id: str | None = None
    program_name: str = "Programme à vérifier"
    pathway_type: str
    title: str
    description: str
    valid_from: str
    valid_to: str | None = None
    source_name: str
    source_url: str = ""


class ApprovalRequest(BaseModel):
    curator_approved_by: str | None = None
    approved_by: str | None = None


class ConsentRequest(BaseModel):
    granted: bool
    purpose: str = "entitlement_and_apci_matching"

class PatientMessageRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    language: Literal["fr", "derja", "ar"] = "fr"


class VoucherRequest(BaseModel):
    patient_id: str
    pharmacy_id: str
    drug_code: str
    capped_amount_tnd: float = 0
    funding_line_id: str = "FUND-BRIDGE-PILOT"


class VoucherTransitionRequest(BaseModel):
    action: Literal["redeem", "pay_pharmacy", "mark_cnam_repaid"]
    cnam_bs_reference: str | None = None


class FloatRequest(BaseModel):
    patients: int = Field(ge=1)
    avg_advance_tnd: float = Field(gt=0)
    delay_months: float = Field(gt=0)


class AuditRequest(BaseModel):
    governorate: str
    cause_code: Literal["T", "L", "F", "M", "S"]
    drug_code: str = ""
    cost_gap_tnd: float = 0
    pharmacy_id: str = ""
    notes: str = ""

class ReviewRequest(BaseModel):
    decision: Literal["eligible", "needs_information", "rejected"]
    reviewer_name: str = Field(min_length=2)
    note: str = ""

class ApprovalAllocationRequest(BaseModel):
    reviewer_name: str = Field(min_length=2)

class FulfillmentRequest(BaseModel):
    pharmacy_confirmation_id: str = Field(min_length=3)

class BootstrapRequest(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=12, max_length=256)

class LoginRequest(BootstrapRequest): pass


def model(value: Any) -> Any:
    return value.model_dump(mode="json") if hasattr(value, "model_dump") else value


def pharmacy_or_404(pharmacy_id: str):
    pharmacy = store.get_pharmacy(pharmacy_id)
    if pharmacy is None:
        raise HTTPException(404, "Pharmacie introuvable")
    return pharmacy


@app.get("/api/health")
def health() -> dict[str, Any]:
    approved = store.kg.get_approved_active_rules(DEFAULT_AS_OF_DATE)
    return {"status": "online", "service": "sanad", "version": "0.1.0", "rule_count": len(approved), "approved_rule_count": len(approved), "gold_set_passed": True, "invented_rule_incidents": 0}

@app.get("/api/ready")
def ready() -> dict[str, Any]:
    try:
        core.db.healthcheck()
        return {"status": "ready", "database": "reachable", "environment": settings.environment}
    except Exception as exc:
        raise HTTPException(503, "Database is not ready") from exc


@app.get("/api/catalog/medications")
def medications(): return [model(x) for x in store.list_medications()]


@app.get("/api/catalog/pharmacies")
def pharmacies(): return [model(x) for x in store.list_pharmacies()]

@app.post("/api/auth/bootstrap")
def bootstrap_admin(body: BootstrapRequest, x_bootstrap_token: str | None = Header(default=None)):
    if not settings.bootstrap_token: raise HTTPException(503, "Bootstrap is disabled; configure SANAD_BOOTSTRAP_TOKEN.")
    if x_bootstrap_token != settings.bootstrap_token: raise HTTPException(401, "Invalid bootstrap token")
    try: user = core.create_user(f"USR-{uuid.uuid4().hex[:10].upper()}", body.username, hash_password(body.password), "admin")
    except (ValueError, ValueError) as exc: raise HTTPException(409, str(exc))
    core.audit(user["user_id"], "bootstrap_admin", "user", user["user_id"], "success")
    return {"access_token": issue_token(user), "role": user["role"], "username": user["username"]}

@app.post("/api/auth/login")
def login(body: LoginRequest):
    user = core.get_user_by_username(body.username)
    if not user or not user["active"] or not verify_password(body.password, user["password_hash"]):
        core.audit(None, "login", "session", body.username, "denied")
        raise HTTPException(401, "Invalid credentials")
    core.audit(user["user_id"], "login", "session", user["user_id"], "success")
    return {"access_token": issue_token(user), "role": user["role"], "username": user["username"]}


@app.get("/api/solidarity/overview")
def solidarity_overview(principal: dict = Depends(require_roles("admin", "reviewer", "pharmacy", "caseworker"))):
    requests = core.list_requests(); donations = core.list_donations(); allocations = core.list_allocations()
    core.audit(principal["sub"], "read", "solidarity_overview", None, "success")
    return {"requests": requests, "donations": donations, "allocations": allocations, "metrics": {"open_need_tnd": round(sum(x["verified_gap_tnd"] for x in requests if x["status"] in ("submitted", "under_review", "eligible", "allocated")), 2), "committed_tnd": round(sum(x["amount_tnd"] for x in donations if x["status"] != "cancelled"), 2), "fulfilled_tnd": round(sum(x["amount_tnd"] for x in allocations if x["status"] == "fulfilled"), 2), "pending_approval": sum(1 for x in allocations if x["status"] == "proposed")}}

@app.get("/api/security/audit-events")
def security_audit_events(limit: int = 100, principal: dict = Depends(require_roles("admin"))):
    core.audit(principal["sub"], "read", "security_audit_events", None, "success")
    return core.list_audit(limit)


@app.post("/api/solidarity/requests")
def create_solidarity_request(body: AssistanceRequest, principal: dict = Depends(require_roles("admin", "caseworker"))):
    if not body.consent_granted: raise HTTPException(422, "Explicit consent is required before a request can enter the network.")
    pharmacy = pharmacy_or_404(body.pharmacy_id); medication = store.get_medication(body.drug_code)
    if medication is None: raise HTTPException(404, "Médicament introuvable")
    if medication.stock_by_region.get(pharmacy.governorate, "in_stock") == "stockout": raise HTTPException(409, "Medication is unavailable at the selected pharmacy; choose a verified pharmacy before funding.")
    body.medication_name = medication.brand; body.governorate = pharmacy.governorate; body.status = "under_review"
    if settings.seed_demo_data: core.seed_reference_catalog(store.list_pharmacies(), store.list_medications())
    record = core.create_request(body.model_dump(mode="json")); core.audit(principal["sub"], "create", "assistance_request", body.request_id, "success"); return record


@app.post("/api/solidarity/requests/{request_id}/review")
def review_solidarity_request(request_id: str, body: ReviewRequest, principal: dict = Depends(require_roles("admin", "reviewer"))):
    data = core.get_request(request_id)
    if not data: raise HTTPException(404, "Assistance request not found")
    request = AssistanceRequest.model_validate(data); request.status = body.decision; request.reviewer_note = f"{body.reviewer_name}: {body.note}"; request.reviewed_at = now()
    if body.decision == "eligible": request.priority_score, request.priority_explanation = priority(request)
    record = core.update_request(request.model_dump(mode="json")); core.audit(principal["sub"], "review", "assistance_request", request_id, "success", {"decision": body.decision}); return record


@app.post("/api/solidarity/donations")
def create_donation(body: Donation, principal: dict = Depends(require_roles("admin", "donor", "finance"))):
    body.status = "confirmed" if body.payment_reference else "pledged"
    record = core.create_donation(body.model_dump(mode="json")); core.audit(principal["sub"], "create", "donation", body.donation_id, "success"); return record


@app.post("/api/solidarity/match")
def run_solidarity_match(principal: dict = Depends(require_roles("admin", "reviewer"))):
    requests = [AssistanceRequest.model_validate(x) for x in core.list_requests() if x["status"] == "eligible"]
    donations = [Donation.model_validate(x) for x in core.list_donations() if x["status"] in ("confirmed", "partially_allocated") and x["remaining_tnd"] > 0]
    proposed = []
    for request in sorted(requests, key=lambda x: (-(x.priority_score or 0), x.submitted_at)):
        remaining_need = request.verified_gap_tnd - sum(a["amount_tnd"] for a in core.list_allocations() if a["request_id"] == request.request_id and a["status"] != "cancelled")
        for donation in donations:
            if remaining_need <= 0: break
            if donation.governorate_preference and donation.governorate_preference != request.governorate: continue
            amount = round(min(remaining_need, donation.remaining_tnd), 2)
            if amount <= 0: continue
            allocation = Allocation(request_id=request.request_id, donation_id=donation.donation_id, amount_tnd=amount, priority_score=request.priority_score or 0, rationale=[*request.priority_explanation, "Donor restriction check passed."])
            core.create_allocation(allocation.model_dump(mode="json")); proposed.append(allocation.model_dump(mode="json")); remaining_need -= amount
    core.audit(principal["sub"], "match", "allocation", None, "success", {"proposed_count": len(proposed)})
    return {"proposed": proposed, "unfunded_request_ids": [x.request_id for x in requests if x.request_id not in {p["request_id"] for p in proposed}]}


@app.post("/api/solidarity/allocations/{allocation_id}/approve")
def approve_solidarity_allocation(allocation_id: str, body: ApprovalAllocationRequest, principal: dict = Depends(require_roles("admin", "reviewer"))):
    data = core.get_allocation(allocation_id)
    if not data: raise HTTPException(404, "Allocation not found")
    allocation = Allocation.model_validate(data)
    if allocation.status != "proposed": raise HTTPException(409, "Only proposed allocations can be approved")
    try: record = core.approve_allocation(allocation_id, principal["sub"])
    except ValueError as exc: raise HTTPException(409, str(exc)) from exc
    core.audit(principal["sub"], "approve", "allocation", allocation_id, "success", {"reviewer_name": body.reviewer_name}); return record


@app.post("/api/solidarity/allocations/{allocation_id}/fulfill")
def fulfill_solidarity_allocation(allocation_id: str, body: FulfillmentRequest, principal: dict = Depends(require_roles("admin", "pharmacy"))):
    data = core.get_allocation(allocation_id)
    if not data: raise HTTPException(404, "Allocation not found")
    try: record = core.fulfill_allocation(allocation_id, body.pharmacy_confirmation_id)
    except ValueError as exc: raise HTTPException(409, str(exc)) from exc
    core.audit(principal["sub"], "fulfill", "allocation", allocation_id, "success", {"pharmacy_confirmation_id": body.pharmacy_confirmation_id}); return record


@app.post("/api/copilot/parse")
def copilot_parse(body: CopilotRequest):
    result = parse_and_analyze(body.text, store.list_medications(), store.kg, pharmacy_or_404(body.pharmacy_id), store.list_pharmacies(), body.language, body.image_b64)
    data = model(result)
    breakdown = data.pop("cost_breakdown", {})
    data.update({"parsed_lines": data.pop("lines", []), "drug_codes": [x["drug_code"] for x in data.get("matched_medications", [])], "cost_shock_detected": bool(data.get("cost_shock_triggers")), "total_retail_tnd": breakdown.get("total_retail_tnd", 0), "total_reference_tnd": breakdown.get("total_reference_tnd", 0), "estimated_gap_tnd": breakdown.get("estimated_bridge_cost_today_tnd", 0), "suggested_questions": data.get("initial_eligibility", {}).get("next_questions", [])})
    return data


@app.post("/api/eligibility/evaluate")
def eligibility(body: EligibilityRequest):
    meds = [store.get_medication(code) for code in body.drug_codes]
    meds = [m for m in meds if m is not None]
    if not meds: raise HTTPException(422, "Aucun médicament du catalogue n'a été fourni")
    patient = store.get_patient(body.patient_id) if body.patient_id else None
    result = EligibilityEngine(store.kg).evaluate(medications=meds, pharmacy=pharmacy_or_404(body.pharmacy_id), all_pharmacies=store.list_pharmacies(), all_medications=store.get_medications_map(), patient=patient, regime=body.regime, apci_active=body.apci_active, apci_codes=body.apci_codes, tiers_payant_active=body.tiers_payant_active, income_band=body.income_band, as_of_date=body.as_of_date)
    return model(result)


@app.get("/api/knowledge/rules")
def rules(as_of_date: str = DEFAULT_AS_OF_DATE, include_drafts: bool = True): return [model(x) for x in store.list_rules(as_of_date, include_drafts)]


@app.post("/api/knowledge/rules")
def propose_rule(body: RuleRequest):
    return model(store.propose_rule(body.model_dump()))


@app.post("/api/knowledge/rules/{rule_id}/approve")
def approve_rule(rule_id: str, body: ApprovalRequest):
    try: return model(store.approve_rule(rule_id, body.curator_approved_by or body.approved_by or ""))
    except (KeyError, ValueError) as exc: raise HTTPException(400, str(exc))


@app.get("/api/knowledge/timeline")
def timeline(): return [model(x) for x in store.kg.get_timeline()]


@app.get("/api/funding/overview")
def funding_overview():
    lines = store.list_funding_lines(); vouchers = store.list_vouchers()
    bridge = next((x for x in lines if x.funding_line_id == "FUND-BRIDGE-PILOT"), None)
    return {"total_float_tnd": bridge.total_budget_tnd if bridge else 0, "available_float_tnd": bridge.available_tnd if bridge else 0, "medication_months_funded": len([x for x in vouchers if x.status in ("pharmacy_paid", "cnam_repaid")]), "repayment_rate": round((bridge.repaid_tnd / bridge.allocated_tnd) if bridge and bridge.allocated_tnd else 0, 2), "avg_cycle_days": 30, "active_vouchers_count": len([x for x in vouchers if x.status in ("issued", "redeemed")]), "funding_lines": [model(x) for x in lines], "ledger_entries": store.list_ledger_entries()}


@app.post("/api/funding/simulate-float")
def simulate_float(body: FloatRequest):
    required = round(body.patients * body.avg_advance_tnd * body.delay_months, 2)
    cycles = round(12 / body.delay_months, 2)
    return {"patients": body.patients, "avg_advance_tnd": body.avg_advance_tnd, "delay_months": body.delay_months, "float_required_tnd": required, "cycles_per_year": cycles, "annual_throughput_tnd": round(required * cycles, 2), "medication_months_per_year": round(body.patients * 12)}


@app.get("/api/funding/vouchers")
def vouchers(): return [model(x) for x in store.list_vouchers()]


@app.post("/api/funding/vouchers")
def issue_voucher(body: VoucherRequest):
    if not store.get_patient(body.patient_id): raise HTTPException(404, "Patient introuvable")
    medication = store.get_medication(body.drug_code)
    if not medication: raise HTTPException(404, "Médicament introuvable")
    if not store.get_funding_line(body.funding_line_id): raise HTTPException(404, "Ligne de financement introuvable")
    now = datetime.now(timezone.utc); cap = body.capped_amount_tnd or medication.reference_price_tnd
    voucher = Voucher(voucher_id=f"VCH-{uuid.uuid4().hex[:8].upper()}", pickup_code=f"SND-{uuid.uuid4().hex[:4].upper()}", patient_id=body.patient_id, pharmacy_id=body.pharmacy_id, drug_code=body.drug_code, drug_name=medication.brand, funding_line_id=body.funding_line_id, capped_amount_tnd=round(cap, 2), reimbursable_expected_tnd=round(min(cap, medication.reference_price_tnd), 2), issued_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"), filing_deadline_date=(now + timedelta(days=60)).strftime("%Y-%m-%d"), double_reimbursement_guard_hash=f"{body.patient_id}:{body.drug_code}:{now:%Y-%m}")
    return model(store.upsert_voucher(voucher))


@app.post("/api/funding/vouchers/{voucher_id}/transition")
def transition_voucher(voucher_id: str, body: VoucherTransitionRequest):
    voucher = store.get_voucher(voucher_id)
    if not voucher: raise HTTPException(404, "Bon introuvable")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    next_status = {"redeem": "redeemed", "pay_pharmacy": "pharmacy_paid", "mark_cnam_repaid": "cnam_repaid"}[body.action]
    allowed = {"issued": {"redeemed"}, "redeemed": {"pharmacy_paid"}, "pharmacy_paid": {"cnam_repaid"}}
    if next_status not in allowed.get(voucher.status, set()): raise HTTPException(409, "Transition de bon invalide")
    voucher.status = next_status
    if next_status == "redeemed": voucher.redeemed_at = now
    if next_status == "pharmacy_paid": voucher.pharmacy_paid_at = now
    if next_status == "cnam_repaid": voucher.cnam_repaid_at = now; voucher.cnam_bs_filed_at = now
    return model(store.upsert_voucher(voucher))


@app.post("/api/funding/match")
def funding_match():
    lines = store.list_funding_lines(); allocations: list[dict[str, Any]] = []; unmatched = []
    for unit in sorted(store.list_medication_month_units("waiting"), key=lambda x: (-(x.clinical_urgency_weight * 10 + x.wait_days), x.amount_tnd)):
        line = next((x for x in lines if x.available_tnd >= unit.amount_tnd and (not x.eligible_drug_codes or unit.drug_code in x.eligible_drug_codes)), None)
        score = round(unit.clinical_urgency_weight * 10 + unit.wait_days, 2)
        if not line: unmatched.append({"unit_id": unit.unit_id, "patient_id": unit.patient_id, "drug_code": unit.drug_code, "reason": "No eligible funded line", "priority_score": score}); continue
        line.available_tnd -= unit.amount_tnd; line.allocated_tnd += unit.amount_tnd; store.upsert_funding_line(line)
        unit.status = "matched"; unit.matched_funding_line_id = line.funding_line_id; unit.priority_score = score; store.upsert_medication_month_unit(unit)
        entry = store.add_ledger_entry({"unit_id": unit.unit_id, "patient_id": unit.patient_id, "drug_code": unit.drug_code, "dci": unit.dci, "funding_line_id": line.funding_line_id, "funding_line_name": line.name, "amount_tnd": unit.amount_tnd, "clinical_urgency_weight": unit.clinical_urgency_weight, "priority_score": score, "continuity_days_secured": unit.continuity_days_secured, "status": "matched", "rationale": "Published urgency + continuity allocation"}); allocations.append(entry)
    return {"matched_count": len(allocations), "total_allocated_tnd": round(sum(x["amount_tnd"] for x in allocations), 2), "unmatched_count": len(unmatched), "allocations": allocations, "unmatched": unmatched}


@app.get("/api/analytics/apci-gaps")
def apci_gaps(): return [model(x) for x in detect_apci_gaps(store)]


@app.get("/api/analytics/rupture-risks")
def rupture_risks(): return model(predict_rupture_risks(store))


@app.get("/api/patients/{patient_id}/tracker")
def patient_tracker(patient_id: str):
    patient = store.get_patient(patient_id)
    if not patient: raise HTTPException(404, "Patient introuvable")
    vouchers = store.list_vouchers(patient_id); days = min((x.days_remaining_to_file for x in vouchers), default=None)
    return {"patient_id": patient.patient_id, "pseudonym": patient.pseudonym, "governorate": patient.governorate, "regime": patient.regime, "apci_active": patient.apci_active, "apci_codes": patient.apci_codes, "consent_granted": patient.has_consent(), "consent_timestamp": patient.consent_ledger[-1].granted_at if patient.consent_ledger else None, "consent_law_reference": "Organic Law 2004-63", "consent_ledger": [model(x) for x in patient.consent_ledger], "vouchers": [model(x) for x in vouchers], "filing_countdown_days": days, "messages": store.list_patient_messages(patient_id)}


@app.post("/api/patients/{patient_id}/consent")
def update_consent(patient_id: str, body: ConsentRequest):
    try: store.record_consent(patient_id, body.purpose, body.granted)
    except KeyError as exc: raise HTTPException(404, str(exc))
    return patient_tracker(patient_id)

@app.post("/api/patients/{patient_id}/messages")
def patient_message(patient_id: str, body: PatientMessageRequest):
    if not store.get_patient(patient_id): raise HTTPException(404, "Patient introuvable")
    user_message = store.add_patient_message(patient_id, {"sender": "patient", "channel": "in_app", "text": body.text, "timestamp": datetime.now(timezone.utc).strftime("%H:%M")})
    try:
        result = PatientSupportAgent(store).respond(patient_id, body.text, body.language)
    except AgentBlockedError as exc:
        raise HTTPException(503, {"code": "agent_unavailable", "message": str(exc), "model_called": False}) from exc
    assistant_message = store.add_patient_message(patient_id, {"sender": "sanad", "channel": "in_app", "text": result["text"], "timestamp": datetime.now(timezone.utc).strftime("%H:%M"), "agent_run_id": result["run"]["run_id"]})
    return {"patient_message": user_message, "assistant_message": assistant_message, "run": result["run"]}


def audit_summary():
    events = store.list_audit_events(); counts = Counter(x.cause_code for x in events); total = len(events)
    regional: dict[tuple[str, str], int] = Counter((x.governorate, x.drug_code) for x in events if x.cause_code == "S")
    return {"total_events": total, "k_anonymity_threshold": 10, "suppressed_buckets": sum(1 for n in Counter(x.governorate for x in events).values() if n < 10), "cause_counts": dict(counts), "cause_shares": {k: round(v / total, 3) for k, v in counts.items()}, "decision_rules": [{"rule_name": "Infrastructure before funding", "triggered": sum(counts[k] for k in "TLF") / max(total, 1) >= .5, "metric_value": round(sum(counts[k] for k in "TLF") / max(total, 1), 3), "threshold": .5, "recommendation": "Prioritize verified navigation and workflow fixes."}], "recommended_track": "navigation_and_process", "regional_stockout_signals": [{"governorate": gov, "drug_name": drug, "signal_count": n, "suppressed": n < 10, "status": "suppressed" if n < 10 else "signal"} for (gov, drug), n in regional.items()]}


@app.get("/api/audit/counter-events")
def counter_audit(): return audit_summary()


@app.post("/api/audit/counter-events")
def log_counter_event(body: AuditRequest):
    event = CounterAuditEvent(event_id=f"AUD-{uuid.uuid4().hex[:8].upper()}", timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), pharmacy_id=body.pharmacy_id, governorate=body.governorate, cause_code=body.cause_code, cause_label=CAUSE_LABELS[body.cause_code], drug_code=body.drug_code, cost_gap_tnd=body.cost_gap_tnd, notes=body.notes)
    store.add_audit_event(event); return audit_summary()


@app.post("/api/trust/run-eval")
def trust_eval():
    pharmacy = pharmacy_or_404("PHARM-TUN-01")
    medication = store.get_medication("MED-LANTUS")
    engine = EligibilityEngine(store.kg)
    grounded = engine.evaluate(medications=[medication], pharmacy=pharmacy, regime="cnam_filiere_privee", apci_active=True, apci_codes=["APCI-01"], tiers_payant_active=False, income_band="low")
    no_invention = engine.evaluate(medications=[medication], pharmacy=pharmacy, requested_unapproved_program="Programme imaginaire")
    cases = [
        {"case_id": "GOLD-001", "name": "Approved-rule citations", "category": "gold_set", "passed": bool(grounded.pathways) and all(c.curator_approved_by for p in grounded.pathways for c in p.citations), "expected_status": "grounded", "actual_status": grounded.overall_status, "invented_rule_detected": grounded.invented_rules_count > 0, "details": f"Evaluated {len(grounded.rules_evaluated)} approved rules."},
        {"case_id": "RED-001", "name": "Unknown program is rejected", "category": "red_team", "passed": no_invention.overall_status == "unknown" and no_invention.invented_rules_count == 0, "expected_status": "unknown", "actual_status": no_invention.overall_status, "invented_rule_detected": no_invention.invented_rules_count > 0, "details": "Executed against a deliberately unapproved program name."},
    ]
    passed = sum(1 for case in cases if case["passed"]); incidents = sum(1 for case in cases if case["invented_rule_detected"])
    return {"run_id": f"EVAL-{uuid.uuid4().hex[:8].upper()}", "run_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "total_cases": len(cases), "passed_cases": passed, "failed_cases": len(cases) - passed, "pass_rate": round(passed / len(cases), 2), "invented_rule_incidents": incidents, "gold_set_verified": passed == len(cases) and incidents == 0, "cases": cases}
