from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

# Integration tests run against the migration-managed local development database.
command.upgrade(Config("alembic.ini"), "head")

from sanad.main import app, core
from sanad.auth import hash_password, issue_token
import uuid


def staff_client(role: str = "admin"):
    user = core.create_user(f"USR-{uuid.uuid4().hex[:10].upper()}", f"qa-{uuid.uuid4().hex[:10]}", hash_password("qa-password-1234"), role)
    return TestClient(app, headers={"Authorization": f"Bearer {issue_token(user)}"})


def request_payload(**changes):
    base = {
        "beneficiary_id": "BEN-TEST-PRIVATE",
        "governorate": "Tunis",
        "pharmacy_id": "PHARM-TUN-01",
        "drug_code": "MED-LANTUS",
        "medication_name": "ignored-by-server",
        "requested_amount_tnd": 85,
        "verified_gap_tnd": 85,
        "clinical_urgency": 4,
        "financial_need": "high",
        "access_barrier": "moderate",
        "preferred_language": "fr",
        "intake_channel": "pharmacy",
        "consent_granted": True,
    }
    return {**base, **changes}


def test_consent_and_pharmacy_are_hard_gates():
    client = staff_client("caseworker")
    assert client.post("/api/solidarity/requests", json=request_payload(consent_granted=False)).status_code == 422
    assert client.post("/api/solidarity/requests", json=request_payload(pharmacy_id="NO-SUCH-PHARMACY")).status_code == 404


def test_roles_are_enforced_server_side():
    pharmacy_client = staff_client("pharmacy")
    assert pharmacy_client.get("/api/solidarity/overview").status_code == 200
    # A pharmacy operator cannot create a request or approve an allocation.
    assert pharmacy_client.post("/api/solidarity/requests", json=request_payload()).status_code == 403
    anonymous = TestClient(app)
    assert anonymous.get("/api/solidarity/overview").status_code == 401


def test_readiness_correlation_and_admin_audit_access():
    client = staff_client("admin")
    ready = client.get("/api/ready", headers={"X-Request-ID": "QA-REQUEST-42"})
    assert ready.status_code == 200
    assert ready.headers["X-Request-ID"] == "QA-REQUEST-42"
    assert ready.json()["database"] == "reachable"
    assert client.get("/api/solidarity/overview").status_code == 200
    audit = client.get("/api/security/audit-events")
    assert audit.status_code == 200
    assert any(event["action"] == "read" and event["resource_type"] == "solidarity_overview" for event in audit.json())


def test_full_solidarity_lifecycle_requires_human_approval():
    client = staff_client("admin")
    created = client.post("/api/solidarity/requests", json=request_payload(beneficiary_id="BEN-TEST-LIFECYCLE"))
    assert created.status_code == 200
    request_id = created.json()["request_id"]

    reviewed = client.post(f"/api/solidarity/requests/{request_id}/review", json={"decision": "eligible", "reviewer_name": "QA reviewer", "note": "Evidence checked"})
    assert reviewed.status_code == 200
    assert reviewed.json()["priority_score"] is not None
    assert "Human approval required before release." in reviewed.json()["priority_explanation"]

    donation = client.post("/api/solidarity/donations", json={"donor_label": "QA donor", "amount_tnd": 100, "remaining_tnd": 100, "payment_reference": f"QA-CONFIRMED-{uuid.uuid4().hex}"})
    assert donation.status_code == 200

    matches = client.post("/api/solidarity/match")
    assert matches.status_code == 200
    allocation = next(item for item in matches.json()["proposed"] if item["request_id"] == request_id)
    allocation_id = allocation["allocation_id"]

    # Pharmacy cannot mark a proposed allocation as dispensed.
    confirmation = f"PHARM-TEST-{uuid.uuid4().hex}"
    assert client.post(f"/api/solidarity/allocations/{allocation_id}/fulfill", json={"pharmacy_confirmation_id": confirmation}).status_code == 409
    assert client.post(f"/api/solidarity/allocations/{allocation_id}/approve", json={"reviewer_name": "QA reviewer"}).status_code == 200
    assert client.post(f"/api/solidarity/allocations/{allocation_id}/fulfill", json={"pharmacy_confirmation_id": confirmation}).status_code == 200

    overview = client.get("/api/solidarity/overview").json()
    final = next(item for item in overview["requests"] if item["request_id"] == request_id)
    assert final["status"] == "dispensed"
