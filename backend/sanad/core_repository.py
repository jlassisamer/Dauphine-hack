"""Repository boundary for normalized production security and solidarity data."""
from __future__ import annotations
from datetime import datetime, timezone
import json, uuid
from typing import Any
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from .database import AllocationRow, AssistanceRequestRow, Database, DonationRow, MedicationRow, PharmacyRow, SecurityAuditRow, UserRow

def stamp() -> str: return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
class CoreRepository:
    def __init__(self, db: Database): self.db = db
    def seed_reference_catalog(self, pharmacies, medications) -> None:
        with self.db.transaction() as s:
            for p in pharmacies:
                if not s.get(PharmacyRow, p.pharmacy_id): s.add(PharmacyRow(pharmacy_id=p.pharmacy_id, name=p.name, governorate=p.governorate, city=p.city, active=True))
            for m in medications:
                if not s.get(MedicationRow, m.drug_code): s.add(MedicationRow(drug_code=m.drug_code, brand=m.brand, therapeutic_class=m.therapeutic_class, active=True))
    def create_user(self, user_id: str, username: str, password_hash: str, role: str) -> dict:
        row=UserRow(user_id=user_id, username=username.lower().strip(), password_hash=password_hash, role=role)
        try:
            with self.db.transaction() as s: s.add(row)
        except IntegrityError as exc: raise ValueError("Username already exists") from exc
        return self._user(row)
    def get_user_by_username(self, username: str) -> dict | None:
        with self.db.transaction() as s: row=s.scalar(select(UserRow).where(UserRow.username==username.lower().strip()))
        return self._user(row, True) if row else None
    def create_request(self, payload: dict) -> dict:
        row=AssistanceRequestRow(request_id=payload["request_id"], beneficiary_id=payload["beneficiary_id"], pharmacy_id=payload["pharmacy_id"], drug_code=payload["drug_code"], governorate=payload["governorate"], requested_amount_tnd=payload["requested_amount_tnd"], verified_gap_tnd=payload["verified_gap_tnd"], clinical_urgency=payload["clinical_urgency"], financial_need=payload["financial_need"], access_barrier=payload["access_barrier"], preferred_language=payload["preferred_language"], intake_channel=payload["intake_channel"], consent_granted=payload["consent_granted"], status=payload["status"], reviewer_note=payload.get("reviewer_note", ""), priority_explanation_json=json.dumps(payload.get("priority_explanation", [])))
        with self.db.transaction() as s: s.add(row)
        return self._request(row)
    def get_request(self, request_id: str) -> dict | None:
        with self.db.transaction() as s: row=s.get(AssistanceRequestRow, request_id)
        return self._request(row) if row else None
    def list_requests(self) -> list[dict]:
        with self.db.transaction() as s: rows=s.scalars(select(AssistanceRequestRow).order_by(AssistanceRequestRow.submitted_at)).all()
        return [self._request(x) for x in rows]
    def update_request(self, payload: dict) -> dict:
        with self.db.transaction() as s:
            row=s.get(AssistanceRequestRow, payload["request_id"])
            if not row: raise KeyError(payload["request_id"])
            row.status=payload["status"]; row.reviewer_note=payload.get("reviewer_note", ""); row.reviewed_at=datetime.fromisoformat(payload["reviewed_at"].replace("Z","+00:00")) if payload.get("reviewed_at") else None; row.priority_score=payload.get("priority_score"); row.priority_explanation_json=json.dumps(payload.get("priority_explanation", [])); s.flush(); result=self._request(row)
        return result
    def create_donation(self, payload: dict) -> dict:
        row=DonationRow(donation_id=payload["donation_id"], donor_label=payload["donor_label"], amount_tnd=payload["amount_tnd"], remaining_tnd=payload["remaining_tnd"], governorate_preference=payload.get("governorate_preference"), medication_category=payload.get("medication_category"), status=payload["status"], payment_reference=payload.get("payment_reference"))
        with self.db.transaction() as s: s.add(row)
        return self._donation(row)
    def list_donations(self) -> list[dict]:
        with self.db.transaction() as s: rows=s.scalars(select(DonationRow).order_by(DonationRow.committed_at)).all()
        return [self._donation(x) for x in rows]
    def get_donation(self, donation_id: str) -> dict | None:
        with self.db.transaction() as s: row=s.get(DonationRow, donation_id)
        return self._donation(row) if row else None
    def create_allocation(self, payload: dict) -> dict:
        row=AllocationRow(allocation_id=payload["allocation_id"], request_id=payload["request_id"], donation_id=payload["donation_id"], amount_tnd=payload["amount_tnd"], priority_score=payload["priority_score"], rationale_json=json.dumps(payload["rationale"]), status=payload["status"])
        with self.db.transaction() as s: s.add(row)
        return self._allocation(row)
    def list_allocations(self) -> list[dict]:
        with self.db.transaction() as s: rows=s.scalars(select(AllocationRow).order_by(AllocationRow.proposed_at)).all()
        return [self._allocation(x) for x in rows]
    def get_allocation(self, allocation_id: str) -> dict | None:
        with self.db.transaction() as s: row=s.get(AllocationRow, allocation_id)
        return self._allocation(row) if row else None
    def approve_allocation(self, allocation_id: str, reviewer_id: str) -> dict:
        with self.db.transaction() as s:
            allocation=s.get(AllocationRow, allocation_id)
            if not allocation or allocation.status != "proposed": raise ValueError("Only proposed allocations can be approved")
            donation=s.get(DonationRow, allocation.donation_id); request=s.get(AssistanceRequestRow, allocation.request_id)
            if not donation or not request or float(donation.remaining_tnd) < float(allocation.amount_tnd): raise ValueError("Allocation dependencies changed")
            donation.remaining_tnd=float(donation.remaining_tnd)-float(allocation.amount_tnd); donation.status="fully_allocated" if donation.remaining_tnd == 0 else "partially_allocated"; allocation.status="approved"; allocation.approved_by=reviewer_id; allocation.approved_at=datetime.now(timezone.utc); request.status="allocated"; s.flush(); return self._allocation(allocation)
    def fulfill_allocation(self, allocation_id: str, confirmation: str) -> dict:
        with self.db.transaction() as s:
            allocation=s.get(AllocationRow, allocation_id)
            if not allocation or allocation.status != "approved": raise ValueError("Only approved allocations can be fulfilled by a pharmacy")
            request=s.get(AssistanceRequestRow, allocation.request_id); allocation.status="fulfilled"; allocation.pharmacy_confirmation_id=confirmation; allocation.dispensed_at=datetime.now(timezone.utc); request.status="dispensed"; s.flush(); return self._allocation(allocation)
    def audit(self, actor_id: str | None, action: str, resource_type: str, resource_id: str | None, outcome: str, details: dict | None=None) -> None:
        with self.db.transaction() as s: s.add(SecurityAuditRow(event_id=f"SEC-{uuid.uuid4().hex[:12].upper()}", actor_id=actor_id, action=action, resource_type=resource_type, resource_id=resource_id, outcome=outcome, details_json=json.dumps(details or {})))
    def list_audit(self, limit=100) -> list[dict]:
        with self.db.transaction() as s: rows=s.scalars(select(SecurityAuditRow).order_by(SecurityAuditRow.timestamp.desc()).limit(max(1,min(limit,500)))).all()
        return [{"event_id":x.event_id,"timestamp":x.timestamp.isoformat(),"actor_id":x.actor_id,"action":x.action,"resource_type":x.resource_type,"resource_id":x.resource_id,"outcome":x.outcome,"details":json.loads(x.details_json)} for x in rows]
    @staticmethod
    def _user(x, include_hash=False):
        d={"user_id":x.user_id,"username":x.username,"role":x.role,"active":x.active,"created_at":x.created_at.isoformat()};
        if include_hash: d["password_hash"]=x.password_hash
        return d
    @staticmethod
    def _request(x): return {"request_id":x.request_id,"beneficiary_id":x.beneficiary_id,"governorate":x.governorate,"pharmacy_id":x.pharmacy_id,"drug_code":x.drug_code,"medication_name":x.drug_code,"requested_amount_tnd":float(x.requested_amount_tnd),"verified_gap_tnd":float(x.verified_gap_tnd),"clinical_urgency":x.clinical_urgency,"financial_need":x.financial_need,"access_barrier":x.access_barrier,"preferred_language":x.preferred_language,"intake_channel":x.intake_channel,"consent_granted":x.consent_granted,"status":x.status,"reviewer_note":x.reviewer_note,"submitted_at":x.submitted_at.isoformat(),"reviewed_at":x.reviewed_at.isoformat() if x.reviewed_at else None,"priority_score":float(x.priority_score) if x.priority_score is not None else None,"priority_explanation":json.loads(x.priority_explanation_json)}
    @staticmethod
    def _donation(x): return {"donation_id":x.donation_id,"donor_label":x.donor_label,"amount_tnd":float(x.amount_tnd),"remaining_tnd":float(x.remaining_tnd),"governorate_preference":x.governorate_preference,"medication_category":x.medication_category,"status":x.status,"committed_at":x.committed_at.isoformat(),"payment_reference":x.payment_reference}
    @staticmethod
    def _allocation(x): return {"allocation_id":x.allocation_id,"request_id":x.request_id,"donation_id":x.donation_id,"amount_tnd":float(x.amount_tnd),"priority_score":float(x.priority_score),"rationale":json.loads(x.rationale_json),"status":x.status,"approved_by":x.approved_by,"pharmacy_confirmation_id":x.pharmacy_confirmation_id}
