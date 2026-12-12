"""Medication-solidarity domain: requests, donations, approvals and fulfillment.

AI may explain a case, but priority and allocation are transparent deterministic
recommendations. A named reviewer must approve every allocation.
"""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Literal
import uuid
from pydantic import BaseModel, Field

RequestStatus = Literal["submitted", "under_review", "eligible", "allocated", "ready_for_pickup", "dispensed", "rejected", "needs_information"]
DonationStatus = Literal["pledged", "confirmed", "partially_allocated", "fully_allocated", "cancelled"]
AllocationStatus = Literal["proposed", "approved", "released", "fulfilled", "cancelled"]

def now() -> str: return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

class AssistanceRequest(BaseModel):
    request_id: str = Field(default_factory=lambda: f"REQ-{uuid.uuid4().hex[:8].upper()}")
    beneficiary_id: str
    governorate: str
    pharmacy_id: str
    drug_code: str
    medication_name: str
    requested_amount_tnd: float = Field(gt=0)
    verified_gap_tnd: float = Field(gt=0)
    clinical_urgency: int = Field(ge=1, le=5, description="Clinician/reviewer supplied; never inferred by AI")
    financial_need: Literal["low", "medium", "high"]
    access_barrier: Literal["none", "moderate", "high"] = "none"
    preferred_language: Literal["fr", "derja", "ar"] = "fr"
    intake_channel: Literal["self_service", "pharmacy", "caseworker", "phone", "paper"] = "self_service"
    consent_granted: bool
    status: RequestStatus = "submitted"
    reviewer_note: str = ""
    submitted_at: str = Field(default_factory=now)
    reviewed_at: str | None = None
    priority_score: float | None = None
    priority_explanation: list[str] = Field(default_factory=list)

class Donation(BaseModel):
    donation_id: str = Field(default_factory=lambda: f"DON-{uuid.uuid4().hex[:8].upper()}")
    donor_label: str
    amount_tnd: float = Field(gt=0)
    remaining_tnd: float = Field(gt=0)
    governorate_preference: str | None = None
    medication_category: str | None = None
    status: DonationStatus = "pledged"
    committed_at: str = Field(default_factory=now)
    payment_reference: str | None = None

class Allocation(BaseModel):
    allocation_id: str = Field(default_factory=lambda: f"ALC-{uuid.uuid4().hex[:8].upper()}")
    request_id: str
    donation_id: str
    amount_tnd: float = Field(gt=0)
    priority_score: float
    rationale: list[str]
    status: AllocationStatus = "proposed"
    proposed_at: str = Field(default_factory=now)
    approved_by: str | None = None
    approved_at: str | None = None
    pharmacy_confirmation_id: str | None = None
    dispensed_at: str | None = None

def priority(request: AssistanceRequest, waiting_days: int = 0) -> tuple[float, list[str]]:
    # Published rubric: health urgency 50%, financial hardship 25%, access 15%, waiting 10%.
    need = {"low": 1, "medium": 3, "high": 5}[request.financial_need]
    barrier = {"none": 0, "moderate": 2, "high": 3}[request.access_barrier]
    wait = min(waiting_days, 10)
    score = round(request.clinical_urgency * 10 + need * 5 + barrier * 5 + wait, 1)
    return score, [f"Clinical urgency verified: {request.clinical_urgency}/5", f"Financial need verified: {request.financial_need}", f"Access barrier: {request.access_barrier}", f"Waiting-time points: {wait}/10", "Human approval required before release."]
