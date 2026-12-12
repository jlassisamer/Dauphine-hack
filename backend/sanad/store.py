"""SQLite-backed seeded store for Sanad (supports file DB and :memory: for tests)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import threading
from typing import Any, Optional
import uuid

from .knowledge_graph import (
    DEFAULT_AS_OF_DATE,
    KnowledgeGraph,
    build_seed_apci_conditions,
    build_seed_rules,
    build_seed_timeline,
)
from .models import (
    AuditCauseCode,
    Case,
    ConsentRecord,
    CounterAuditEvent,
    FundingLine,
    Medication,
    MedicationMonthUnit,
    Patient,
    Pharmacy,
    ProgramRule,
    RefillEvent,
    Voucher,
)


CAUSE_LABELS: dict[AuditCauseCode, str] = {
    "T": "Tiers Payant suspendu / avance comptoir",
    "L": "Absence d'APCI ou délai d'ouverture de droit",
    "F": "Dossier / Bulletin de Soins / pièces bloquantes",
    "M": "Reste à charge financier / écart tarif de référence",
    "S": "Rupture de stock / réserve hospitalière ou CNSS",
}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class SanadStore:
    """Thread-safe SQLite repository for all Sanad entities + KnowledgeGraph sync."""

    def __init__(self, db_path: str | Path = "backend/sanad_store.db") -> None:
        self.db_path = str(db_path)
        self._lock = threading.RLock()
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()
        self._seed_if_empty()
        self.kg = KnowledgeGraph(
            rules=self.list_rules(include_drafts=True, include_deprecated=True),
            apci_conditions=build_seed_apci_conditions(),
            timeline=build_seed_timeline(),
        )

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS pharmacies (
                    pharmacy_id TEXT PRIMARY KEY,
                    governorate TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS medications (
                    drug_code TEXT PRIMARY KEY,
                    dci TEXT NOT NULL,
                    brand TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS patients (
                    patient_id TEXT PRIMARY KEY,
                    governorate TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS rules (
                    rule_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS funding_lines (
                    funding_line_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS vouchers (
                    voucher_id TEXT PRIMARY KEY,
                    patient_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    guard_hash TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS medication_month_units (
                    unit_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_events (
                    event_id TEXT PRIMARY KEY,
                    governorate TEXT NOT NULL,
                    cause_code TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS cases (
                    case_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ledger_entries (
                    entry_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS patient_messages (message_id TEXT PRIMARY KEY, patient_id TEXT NOT NULL, created_at TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS agent_runs (run_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS solidarity_requests (request_id TEXT PRIMARY KEY, status TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS solidarity_donations (donation_id TEXT PRIMARY KEY, status TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS solidarity_allocations (allocation_id TEXT PRIMARY KEY, status TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS users (user_id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, role TEXT NOT NULL, password_hash TEXT NOT NULL, active INTEGER NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS security_audit_events (event_id TEXT PRIMARY KEY, timestamp TEXT NOT NULL, actor_id TEXT, action TEXT NOT NULL, resource_type TEXT NOT NULL, resource_id TEXT, outcome TEXT NOT NULL, payload TEXT NOT NULL);
                """
            )
            self._conn.commit()

    def _table_count(self, table: str) -> int:
        cur = self._conn.execute(f"SELECT COUNT(*) AS cnt FROM {table}")
        return int(cur.fetchone()["cnt"])

    def _seed_if_empty(self) -> None:
        with self._lock:
            if self._table_count("pharmacies") == 0:
                for p in self._build_seed_pharmacies():
                    self.upsert_pharmacy(p)
            if self._table_count("medications") == 0:
                for m in self._build_seed_medications():
                    self.upsert_medication(m)
            if self._table_count("rules") == 0:
                for r in build_seed_rules():
                    self.upsert_rule(r)
            if self._table_count("patients") == 0:
                for pat in self._build_seed_patients():
                    self.upsert_patient(pat)
            if self._table_count("funding_lines") == 0:
                for fl in self._build_seed_funding_lines():
                    self.upsert_funding_line(fl)
            if self._table_count("vouchers") == 0:
                for v in self._build_seed_vouchers():
                    self.upsert_voucher(v)
            if self._table_count("medication_month_units") == 0:
                for u in self._build_seed_units():
                    self.upsert_medication_month_unit(u)
            if self._table_count("audit_events") == 0:
                for ev in self._build_seed_audit_events():
                    self.add_audit_event(ev)

    # --- Pharmacies ---
    def upsert_pharmacy(self, pharmacy: Pharmacy) -> Pharmacy:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO pharmacies (pharmacy_id, governorate, payload) VALUES (?, ?, ?)",
                (pharmacy.pharmacy_id, pharmacy.governorate, pharmacy.model_dump_json()),
            )
            self._conn.commit()
        return pharmacy

    def list_pharmacies(self) -> list[Pharmacy]:
        with self._lock:
            rows = self._conn.execute("SELECT payload FROM pharmacies ORDER BY governorate, pharmacy_id").fetchall()
        return [Pharmacy.model_validate_json(r["payload"]) for r in rows]

    def get_pharmacy(self, pharmacy_id: str) -> Optional[Pharmacy]:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM pharmacies WHERE pharmacy_id = ?", (pharmacy_id,)
            ).fetchone()
        return Pharmacy.model_validate_json(row["payload"]) if row else None

    # --- Medications ---
    def upsert_medication(self, med: Medication) -> Medication:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO medications (drug_code, dci, brand, payload) VALUES (?, ?, ?, ?)",
                (med.drug_code, med.dci, med.brand, med.model_dump_json()),
            )
            self._conn.commit()
        return med

    def list_medications(self) -> list[Medication]:
        with self._lock:
            rows = self._conn.execute("SELECT payload FROM medications ORDER BY drug_code").fetchall()
        return [Medication.model_validate_json(r["payload"]) for r in rows]

    def get_medication(self, drug_code: str) -> Optional[Medication]:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM medications WHERE drug_code = ?", (drug_code,)
            ).fetchone()
        return Medication.model_validate_json(row["payload"]) if row else None

    def get_medications_map(self) -> dict[str, Medication]:
        return {m.drug_code: m for m in self.list_medications()}

    # --- Rules (persisted + synced to self.kg) ---
    def upsert_rule(self, rule: ProgramRule) -> ProgramRule:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO rules (rule_id, status, payload) VALUES (?, ?, ?)",
                (rule.rule_id, rule.status, rule.model_dump_json()),
            )
            self._conn.commit()
        if hasattr(self, "kg"):
            self.kg._rules[rule.rule_id] = rule.model_copy(deep=True)
        return rule

    def list_rules(
        self,
        as_of_date: Optional[str] = None,
        include_drafts: bool = False,
        include_deprecated: bool = False,
    ) -> list[ProgramRule]:
        with self._lock:
            rows = self._conn.execute("SELECT payload FROM rules").fetchall()
        rules = [ProgramRule.model_validate_json(r["payload"]) for r in rows]
        filtered: list[ProgramRule] = []
        for r in rules:
            if r.status == "draft" and not include_drafts:
                continue
            if r.status == "deprecated" and not include_deprecated:
                continue
            if as_of_date is not None:
                if r.valid_from > as_of_date:
                    continue
                if r.valid_to is not None and as_of_date > r.valid_to:
                    continue
            filtered.append(r)
        filtered.sort(key=lambda r: (r.pathway_type, r.valid_from, r.rule_id))
        return filtered

    def propose_rule(self, rule_data: ProgramRule | dict[str, Any]) -> ProgramRule:
        rule = self.kg.propose_rule(rule_data)
        return self.upsert_rule(rule)

    def approve_rule(
        self,
        rule_id: str,
        approved_by: str,
        approved_at: Optional[str] = None,
    ) -> ProgramRule:
        rule = self.kg.approve_rule(rule_id, approved_by=approved_by, approved_at=approved_at)
        return self.upsert_rule(rule)

    # --- Patients & Consent ---
    def upsert_patient(self, patient: Patient) -> Patient:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO patients (patient_id, governorate, payload) VALUES (?, ?, ?)",
                (patient.patient_id, patient.governorate, patient.model_dump_json()),
            )
            self._conn.commit()
        return patient

    def list_patients(self) -> list[Patient]:
        with self._lock:
            rows = self._conn.execute("SELECT payload FROM patients ORDER BY patient_id").fetchall()
        return [Patient.model_validate_json(r["payload"]) for r in rows]

    def get_patient(self, patient_id: str) -> Optional[Patient]:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM patients WHERE patient_id = ?", (patient_id,)
            ).fetchone()
        return Patient.model_validate_json(row["payload"]) if row else None

    def record_consent(
        self,
        patient_id: str,
        purpose: str,
        granted: bool,
        channel: str = "counter_mobile",
        recorded_by: str = "patient_self_service",
    ) -> Patient:
        patient = self.get_patient(patient_id)
        if patient is None:
            raise KeyError(f"Patient '{patient_id}' not found")
        now = _utc_now_iso()
        entry = ConsentRecord(
            consent_id=f"CONS-{uuid.uuid4().hex[:8].upper()}",
            purpose=purpose,
            granted=granted,
            legal_basis="Organic Law 2004-63",
            granted_at=now,
            revoked_at=None if granted else now,
            channel=channel,
            recorded_by=recorded_by,
        )
        patient.consent_ledger.append(entry)
        return self.upsert_patient(patient)

    # --- Funding Lines ---
    def upsert_funding_line(self, line: FundingLine) -> FundingLine:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO funding_lines (funding_line_id, payload) VALUES (?, ?)",
                (line.funding_line_id, line.model_dump_json()),
            )
            self._conn.commit()
        return line

    def list_funding_lines(self) -> list[FundingLine]:
        with self._lock:
            rows = self._conn.execute("SELECT payload FROM funding_lines ORDER BY funding_line_id").fetchall()
        return [FundingLine.model_validate_json(r["payload"]) for r in rows]

    def get_funding_line(self, funding_line_id: str) -> Optional[FundingLine]:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM funding_lines WHERE funding_line_id = ?", (funding_line_id,)
            ).fetchone()
        return FundingLine.model_validate_json(row["payload"]) if row else None

    # --- Vouchers ---
    def upsert_voucher(self, voucher: Voucher) -> Voucher:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO vouchers (voucher_id, patient_id, status, guard_hash, payload) VALUES (?, ?, ?, ?, ?)",
                (
                    voucher.voucher_id,
                    voucher.patient_id,
                    voucher.status,
                    voucher.double_reimbursement_guard_hash,
                    voucher.model_dump_json(),
                ),
            )
            self._conn.commit()
        return voucher

    def list_vouchers(self, patient_id: Optional[str] = None) -> list[Voucher]:
        with self._lock:
            if patient_id:
                rows = self._conn.execute(
                    "SELECT payload FROM vouchers WHERE patient_id = ? ORDER BY issued_at DESC",
                    (patient_id,),
                ).fetchall()
            else:
                rows = self._conn.execute("SELECT payload FROM vouchers ORDER BY issued_at DESC").fetchall()
        return [Voucher.model_validate_json(r["payload"]) for r in rows]

    def get_voucher(self, voucher_id: str) -> Optional[Voucher]:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM vouchers WHERE voucher_id = ?", (voucher_id,)
            ).fetchone()
        return Voucher.model_validate_json(row["payload"]) if row else None

    # --- Medication-Month Units ---
    def upsert_medication_month_unit(self, unit: MedicationMonthUnit) -> MedicationMonthUnit:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO medication_month_units (unit_id, status, payload) VALUES (?, ?, ?)",
                (unit.unit_id, unit.status, unit.model_dump_json()),
            )
            self._conn.commit()
        return unit

    def list_medication_month_units(self, status: Optional[str] = None) -> list[MedicationMonthUnit]:
        with self._lock:
            if status:
                rows = self._conn.execute(
                    "SELECT payload FROM medication_month_units WHERE status = ? ORDER BY unit_id",
                    (status,),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT payload FROM medication_month_units ORDER BY unit_id"
                ).fetchall()
        return [MedicationMonthUnit.model_validate_json(r["payload"]) for r in rows]

    # --- Audit Events ---
    def add_audit_event(self, event: CounterAuditEvent) -> CounterAuditEvent:
        if not event.cause_label:
            event.cause_label = CAUSE_LABELS.get(event.cause_code, event.cause_code)
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO audit_events (event_id, governorate, cause_code, timestamp, payload) VALUES (?, ?, ?, ?, ?)",
                (event.event_id, event.governorate, event.cause_code, event.timestamp, event.model_dump_json()),
            )
            self._conn.commit()
        return event

    def list_audit_events(self) -> list[CounterAuditEvent]:
        with self._lock:
            rows = self._conn.execute("SELECT payload FROM audit_events ORDER BY timestamp DESC").fetchall()
        return [CounterAuditEvent.model_validate_json(r["payload"]) for r in rows]

    # --- Cases & Ledger ---
    def upsert_case(self, case: Case) -> Case:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO cases (case_id, payload) VALUES (?, ?)",
                (case.case_id, case.model_dump_json()),
            )
            self._conn.commit()
        return case

    def add_ledger_entry(self, entry: dict[str, Any]) -> dict[str, Any]:
        import json

        entry_id = entry.get("entry_id") or f"LED-{uuid.uuid4().hex[:8].upper()}"
        created_at = entry.get("created_at") or _utc_now_iso()
        record = {"entry_id": entry_id, "created_at": created_at, **entry}
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO ledger_entries (entry_id, created_at, payload) VALUES (?, ?, ?)",
                (entry_id, created_at, json.dumps(record, ensure_ascii=False)),
            )
            self._conn.commit()
        return record

    def list_ledger_entries(self) -> list[dict[str, Any]]:
        import json

        with self._lock:
            rows = self._conn.execute("SELECT payload FROM ledger_entries ORDER BY created_at DESC").fetchall()
        return [json.loads(r["payload"]) for r in rows]

    def add_patient_message(self, patient_id: str, message: dict[str, Any]) -> dict[str, Any]:
        import json
        record = {"message_id": message.get("message_id") or f"MSG-{uuid.uuid4().hex[:10].upper()}", "patient_id": patient_id, "created_at": message.get("created_at") or _utc_now_iso(), **message}
        with self._lock:
            self._conn.execute("INSERT OR REPLACE INTO patient_messages (message_id, patient_id, created_at, payload) VALUES (?, ?, ?, ?)", (record["message_id"], patient_id, record["created_at"], json.dumps(record, ensure_ascii=False))); self._conn.commit()
        return record

    def list_patient_messages(self, patient_id: str) -> list[dict[str, Any]]:
        import json
        with self._lock: rows = self._conn.execute("SELECT payload FROM patient_messages WHERE patient_id = ? ORDER BY created_at", (patient_id,)).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def add_agent_run(self, run: dict[str, Any]) -> dict[str, Any]:
        import json
        with self._lock:
            self._conn.execute("INSERT OR REPLACE INTO agent_runs (run_id, created_at, payload) VALUES (?, ?, ?)", (run["run_id"], run.get("started_at") or _utc_now_iso(), json.dumps(run, ensure_ascii=False))); self._conn.commit()
        return run

    # --- Medication solidarity network ---
    def _upsert_solidarity(self, table: str, key: str, status: str, payload: dict[str, Any]) -> dict[str, Any]:
        import json
        column = {"solidarity_requests": "request_id", "solidarity_donations": "donation_id", "solidarity_allocations": "allocation_id"}[table]
        with self._lock:
            self._conn.execute(f"INSERT OR REPLACE INTO {table} ({column}, status, payload) VALUES (?, ?, ?)", (key, status, json.dumps(payload, ensure_ascii=False))); self._conn.commit()
        return payload

    def _list_solidarity(self, table: str) -> list[dict[str, Any]]:
        import json
        with self._lock: rows = self._conn.execute(f"SELECT payload FROM {table}").fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def upsert_solidarity_request(self, payload: dict[str, Any]) -> dict[str, Any]: return self._upsert_solidarity("solidarity_requests", payload["request_id"], payload["status"], payload)
    def list_solidarity_requests(self) -> list[dict[str, Any]]: return self._list_solidarity("solidarity_requests")
    def get_solidarity_request(self, request_id: str) -> Optional[dict[str, Any]]: return next((x for x in self.list_solidarity_requests() if x["request_id"] == request_id), None)
    def upsert_solidarity_donation(self, payload: dict[str, Any]) -> dict[str, Any]: return self._upsert_solidarity("solidarity_donations", payload["donation_id"], payload["status"], payload)
    def list_solidarity_donations(self) -> list[dict[str, Any]]: return self._list_solidarity("solidarity_donations")
    def get_solidarity_donation(self, donation_id: str) -> Optional[dict[str, Any]]: return next((x for x in self.list_solidarity_donations() if x["donation_id"] == donation_id), None)
    def upsert_solidarity_allocation(self, payload: dict[str, Any]) -> dict[str, Any]: return self._upsert_solidarity("solidarity_allocations", payload["allocation_id"], payload["status"], payload)
    def list_solidarity_allocations(self) -> list[dict[str, Any]]: return self._list_solidarity("solidarity_allocations")
    def get_solidarity_allocation(self, allocation_id: str) -> Optional[dict[str, Any]]: return next((x for x in self.list_solidarity_allocations() if x["allocation_id"] == allocation_id), None)

    # --- Identity and immutable security audit ---
    def create_user(self, username: str, password_hash: str, role: str) -> dict[str, Any]:
        import json
        record = {"user_id": f"USR-{uuid.uuid4().hex[:10].upper()}", "username": username.lower().strip(), "role": role, "active": True, "created_at": _utc_now_iso()}
        with self._lock:
            try: self._conn.execute("INSERT INTO users (user_id, username, role, password_hash, active, payload) VALUES (?, ?, ?, ?, ?, ?)", (record["user_id"], record["username"], role, password_hash, 1, json.dumps(record))); self._conn.commit()
            except sqlite3.IntegrityError as exc: raise ValueError("Username already exists") from exc
        return record
    def get_user_by_username(self, username: str) -> Optional[dict[str, Any]]:
        import json
        with self._lock: row = self._conn.execute("SELECT password_hash, payload FROM users WHERE username = ?", (username.lower().strip(),)).fetchone()
        if not row: return None
        result = json.loads(row["payload"]); result["password_hash"] = row["password_hash"]; return result
    def audit_security_event(self, actor_id: str | None, action: str, resource_type: str, resource_id: str | None, outcome: str, details: dict[str, Any] | None = None) -> None:
        import json
        event = {"event_id": f"SEC-{uuid.uuid4().hex[:12].upper()}", "timestamp": _utc_now_iso(), "actor_id": actor_id, "action": action, "resource_type": resource_type, "resource_id": resource_id, "outcome": outcome, "details": details or {}}
        with self._lock:
            self._conn.execute("INSERT INTO security_audit_events (event_id, timestamp, actor_id, action, resource_type, resource_id, outcome, payload) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (event["event_id"], event["timestamp"], actor_id, action, resource_type, resource_id, outcome, json.dumps(event))); self._conn.commit()

    def list_security_audit_events(self, limit: int = 100) -> list[dict[str, Any]]:
        import json
        with self._lock:
            rows = self._conn.execute("SELECT payload FROM security_audit_events ORDER BY timestamp DESC LIMIT ?", (max(1, min(limit, 500)),)).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    # ==================== SEED DATA ====================
    @staticmethod
    def _build_seed_pharmacies() -> list[Pharmacy]:
        return [
            Pharmacy(
                pharmacy_id="PHARM-TUN-01",
                name="Pharmacie El Manar II",
                governorate="Tunis",
                city="El Manar",
                tiers_payant_active=True,
                cnss_or_hospital_dispensing=False,
                phone_hint="+216 71 880 112",
            ),
            Pharmacy(
                pharmacy_id="PHARM-TUN-CNSS",
                name="Polyclinique CNSS El Omrane",
                governorate="Tunis",
                city="El Omrane",
                tiers_payant_active=True,
                cnss_or_hospital_dispensing=True,
                phone_hint="+216 71 785 400",
            ),
            Pharmacy(
                pharmacy_id="PHARM-ARI-01",
                name="Pharmacie Ennasr II",
                governorate="Ariana",
                city="Ennasr",
                tiers_payant_active=True,
                cnss_or_hospital_dispensing=False,
                phone_hint="+216 70 812 310",
            ),
            Pharmacy(
                pharmacy_id="PHARM-SFX-01",
                name="Pharmacie Bab Bhar",
                governorate="Sfax",
                city="Sfax Ville",
                tiers_payant_active=True,
                cnss_or_hospital_dispensing=False,
                phone_hint="+216 74 221 905",
            ),
            Pharmacy(
                pharmacy_id="PHARM-SFX-HOSP",
                name="Pharmacie CHU Habib Bourguiba",
                governorate="Sfax",
                city="Sfax",
                tiers_payant_active=True,
                cnss_or_hospital_dispensing=True,
                phone_hint="+216 74 241 511",
            ),
            Pharmacy(
                pharmacy_id="PHARM-KRN-01",
                name="Pharmacie Okba Ibn Nafaa",
                governorate="Kairouan",
                city="Kairouan",
                tiers_payant_active=True,
                cnss_or_hospital_dispensing=False,
                phone_hint="+216 77 230 440",
            ),
            Pharmacy(
                pharmacy_id="PHARM-KSR-01",
                name="Pharmacie Cité Ezzouhour",
                governorate="Kasserine",
                city="Kasserine",
                tiers_payant_active=False,
                cnss_or_hospital_dispensing=False,
                phone_hint="+216 77 472 190",
            ),
            Pharmacy(
                pharmacy_id="PHARM-KSR-CNSS",
                name="Polyclinique CNSS & Hôpital Régional Kasserine",
                governorate="Kasserine",
                city="Kasserine",
                tiers_payant_active=True,
                cnss_or_hospital_dispensing=True,
                phone_hint="+216 77 474 800",
            ),
            Pharmacy(
                pharmacy_id="PHARM-GAF-01",
                name="Pharmacie El Ksar",
                governorate="Gafsa",
                city="Gafsa",
                tiers_payant_active=True,
                cnss_or_hospital_dispensing=False,
                phone_hint="+216 76 225 601",
            ),
        ]

    @staticmethod
    def _build_seed_medications() -> list[Medication]:
        all_in = {
            "Tunis": "in_stock",
            "Ariana": "in_stock",
            "Sfax": "in_stock",
            "Kairouan": "in_stock",
            "Kasserine": "in_stock",
            "Gafsa": "in_stock",
        }
        return [
            Medication(
                drug_code="MED-LANTUS",
                dci="Insuline glargine 100 UI/ml",
                brand="Lantus SoloStar",
                therapeutic_class="Diabète — Insuline basale",
                retail_price_tnd=98.5,
                reference_price_tnd=85.0,
                cnam_reimbursement_rate=0.70,
                apci_eligible_conditions=["APCI-01"],
                generic_alternative_code="MED-BASAGLAR",
                stock_by_region={**all_in, "Kasserine": "low"},
                hospital_or_cnss_only=False,
                clinical_urgency_weight=5.0,
                aliases=["lantus", "insuline", "glargine", "الأنسولين", "انسولين", "دواء السكر", "لانتوس"],
            ),
            Medication(
                drug_code="MED-BASAGLAR",
                dci="Insuline glargine 100 UI/ml",
                brand="Basaglar KwikPen (Biosimilaire)",
                therapeutic_class="Diabète — Insuline basale",
                retail_price_tnd=82.0,
                reference_price_tnd=85.0,
                cnam_reimbursement_rate=0.70,
                apci_eligible_conditions=["APCI-01"],
                generic_alternative_code=None,
                stock_by_region=dict(all_in),
                hospital_or_cnss_only=False,
                clinical_urgency_weight=5.0,
                aliases=["basaglar", "biosimilaire insuline"],
            ),
            Medication(
                drug_code="MED-GLUCOPHAGE",
                dci="Metformine 850 mg",
                brand="Glucophage 850 mg",
                therapeutic_class="Diabète type 2 — Biguanide",
                retail_price_tnd=14.8,
                reference_price_tnd=11.2,
                cnam_reimbursement_rate=0.70,
                apci_eligible_conditions=["APCI-01"],
                generic_alternative_code="MED-METFORMINE-GEN",
                stock_by_region=dict(all_in),
                hospital_or_cnss_only=False,
                clinical_urgency_weight=3.2,
                aliases=["glucophage", "metformine", "كليكوفاج", "دواء السكر", "ميتفورمين"],
            ),
            Medication(
                drug_code="MED-METFORMINE-GEN",
                dci="Metformine 850 mg",
                brand="Metformine Saiph 850 mg",
                therapeutic_class="Diabète type 2 — Biguanide",
                retail_price_tnd=9.8,
                reference_price_tnd=11.2,
                cnam_reimbursement_rate=0.70,
                apci_eligible_conditions=["APCI-01"],
                generic_alternative_code=None,
                stock_by_region=dict(all_in),
                hospital_or_cnss_only=False,
                clinical_urgency_weight=3.2,
                aliases=["metformine saiph", "metformine generique"],
            ),
            Medication(
                drug_code="MED-AMLOR",
                dci="Amlodipine 5 mg",
                brand="Amlor 5 mg",
                therapeutic_class="Cardiovasculaire — Antihypertenseur",
                retail_price_tnd=22.4,
                reference_price_tnd=14.5,
                cnam_reimbursement_rate=0.70,
                apci_eligible_conditions=["APCI-02", "APCI-03"],
                generic_alternative_code="MED-AMLODIPINE-GEN",
                stock_by_region=dict(all_in),
                hospital_or_cnss_only=False,
                clinical_urgency_weight=2.8,
                aliases=["amlor", "amlodipine", "أملور", "دواء الضغط", "الضغط", "تونسون"],
            ),
            Medication(
                drug_code="MED-AMLODIPINE-GEN",
                dci="Amlodipine 5 mg",
                brand="Amlodipine Medis 5 mg",
                therapeutic_class="Cardiovasculaire — Antihypertenseur",
                retail_price_tnd=13.2,
                reference_price_tnd=14.5,
                cnam_reimbursement_rate=0.70,
                apci_eligible_conditions=["APCI-02", "APCI-03"],
                generic_alternative_code=None,
                stock_by_region=dict(all_in),
                hospital_or_cnss_only=False,
                clinical_urgency_weight=2.8,
                aliases=["amlodipine medis"],
            ),
            Medication(
                drug_code="MED-GLIVEC",
                dci="Imatinib 400 mg",
                brand="Glivec 400 mg",
                therapeutic_class="Oncologie — Thérapie ciblée",
                retail_price_tnd=2450.0,
                reference_price_tnd=2100.0,
                cnam_reimbursement_rate=1.0,
                apci_eligible_conditions=["APCI-07"],
                generic_alternative_code="MED-IMATINIB-GEN",
                stock_by_region={**all_in, "Kairouan": "stockout", "Kasserine": "stockout", "Gafsa": "stockout"},
                hospital_or_cnss_only=True,
                unlisted_commission_eligible=True,
                access_program_name="Neapolis Pharma Access Program",
                clinical_urgency_weight=5.0,
                aliases=["glivec", "imatinib", "غليفيك", "ايماتينيب", "دواء السرطان"],
            ),
            Medication(
                drug_code="MED-IMATINIB-GEN",
                dci="Imatinib 400 mg",
                brand="Imatinib Neapolis 400 mg",
                therapeutic_class="Oncologie — Thérapie ciblée",
                retail_price_tnd=980.0,
                reference_price_tnd=980.0,
                cnam_reimbursement_rate=1.0,
                apci_eligible_conditions=["APCI-07"],
                generic_alternative_code=None,
                stock_by_region={**all_in, "Kasserine": "low"},
                hospital_or_cnss_only=False,
                unlisted_commission_eligible=True,
                access_program_name="Neapolis Pharma Access Program",
                clinical_urgency_weight=5.0,
                aliases=["imatinib neapolis"],
            ),
            Medication(
                drug_code="MED-TACROLIMUS",
                dci="Tacrolimus 1 mg",
                brand="Prograf 1 mg",
                therapeutic_class="Transplantation — Immunosuppresseur",
                retail_price_tnd=420.0,
                reference_price_tnd=420.0,
                cnam_reimbursement_rate=1.0,
                apci_eligible_conditions=["APCI-08"],
                generic_alternative_code=None,
                stock_by_region={**all_in, "Kairouan": "stockout", "Kasserine": "stockout", "Gafsa": "stockout"},
                hospital_or_cnss_only=True,
                clinical_urgency_weight=5.0,
                aliases=["tacrolimus", "prograf", "تاكروليموس", "زراعة الأعضاء"],
            ),
            Medication(
                drug_code="MED-VENTOLINE",
                dci="Salbutamol 100 µg/dose",
                brand="Ventoline Inhalateur",
                therapeutic_class="Pneumologie — Bronchodilatateur",
                retail_price_tnd=12.6,
                reference_price_tnd=10.5,
                cnam_reimbursement_rate=0.70,
                apci_eligible_conditions=["APCI-05"],
                generic_alternative_code="MED-SALBUTAMOL-GEN",
                stock_by_region={**all_in, "Kasserine": "stockout", "Gafsa": "low"},
                hospital_or_cnss_only=False,
                clinical_urgency_weight=4.0,
                aliases=["ventoline", "salbutamol", "فونتولين", "فنتولين", "بخاخ الربو", "الربو", "ضيق التنفس"],
            ),
            Medication(
                drug_code="MED-SALBUTAMOL-GEN",
                dci="Salbutamol 100 µg/dose",
                brand="Aeroline Inhalateur",
                therapeutic_class="Pneumologie — Bronchodilatateur",
                retail_price_tnd=9.4,
                reference_price_tnd=10.5,
                cnam_reimbursement_rate=0.70,
                apci_eligible_conditions=["APCI-05"],
                generic_alternative_code=None,
                stock_by_region={**all_in, "Kasserine": "low"},
                hospital_or_cnss_only=False,
                clinical_urgency_weight=4.0,
                aliases=["aeroline", "salbutamol generique"],
            ),
            Medication(
                drug_code="MED-TAHOR",
                dci="Atorvastatine 20 mg",
                brand="Tahor 20 mg",
                therapeutic_class="Cardiovasculaire — Statine",
                retail_price_tnd=36.0,
                reference_price_tnd=21.0,
                cnam_reimbursement_rate=0.70,
                apci_eligible_conditions=["APCI-03"],
                generic_alternative_code="MED-ATORVA-GEN",
                stock_by_region=dict(all_in),
                hospital_or_cnss_only=False,
                clinical_urgency_weight=1.5,
                aliases=["tahor", "atorvastatine", "تاهور", "الكوليسترول"],
            ),
            Medication(
                drug_code="MED-ATORVA-GEN",
                dci="Atorvastatine 20 mg",
                brand="Atorva Teriak 20 mg",
                therapeutic_class="Cardiovasculaire — Statine",
                retail_price_tnd=18.5,
                reference_price_tnd=21.0,
                cnam_reimbursement_rate=0.70,
                apci_eligible_conditions=["APCI-03"],
                generic_alternative_code=None,
                stock_by_region=dict(all_in),
                hospital_or_cnss_only=False,
                clinical_urgency_weight=1.5,
                aliases=["atorva teriak"],
            ),
            Medication(
                drug_code="MED-KEPPRA",
                dci="Lévétiracétam 500 mg",
                brand="Keppra 500 mg",
                therapeutic_class="Neurologie — Antiépileptique",
                retail_price_tnd=88.0,
                reference_price_tnd=62.0,
                cnam_reimbursement_rate=0.70,
                apci_eligible_conditions=["APCI-12"],
                generic_alternative_code="MED-LEVETIRA-GEN",
                stock_by_region={**all_in, "Gafsa": "low"},
                hospital_or_cnss_only=False,
                clinical_urgency_weight=4.5,
                aliases=["keppra", "levetiracetam", "كيبرا", "الصرع"],
            ),
            Medication(
                drug_code="MED-LEVETIRA-GEN",
                dci="Lévétiracétam 500 mg",
                brand="Lévétiracétam Opalia 500 mg",
                therapeutic_class="Neurologie — Antiépileptique",
                retail_price_tnd=54.0,
                reference_price_tnd=62.0,
                cnam_reimbursement_rate=0.70,
                apci_eligible_conditions=["APCI-12"],
                generic_alternative_code=None,
                stock_by_region=dict(all_in),
                hospital_or_cnss_only=False,
                clinical_urgency_weight=4.5,
                aliases=["levetiracetam opalia"],
            ),
            Medication(
                drug_code="MED-AVASTIN",
                dci="Bévacizumab 400 mg",
                brand="Avastin 400 mg",
                therapeutic_class="Oncologie — Anticorps monoclonal",
                retail_price_tnd=1850.0,
                reference_price_tnd=1600.0,
                cnam_reimbursement_rate=1.0,
                apci_eligible_conditions=["APCI-07"],
                generic_alternative_code=None,
                stock_by_region={**all_in, "Kairouan": "stockout", "Kasserine": "stockout", "Gafsa": "stockout"},
                hospital_or_cnss_only=True,
                unlisted_commission_eligible=True,
                access_program_name="Ministry Access Program",
                clinical_urgency_weight=5.0,
                aliases=["avastin", "bevacizumab", "أفاستين"],
            ),
            Medication(
                drug_code="MED-SYNTHROID",
                dci="Lévothyroxine 100 µg",
                brand="Levothyrox 100 µg",
                therapeutic_class="Endocrinologie — Hormone thyroïdienne",
                retail_price_tnd=8.9,
                reference_price_tnd=8.9,
                cnam_reimbursement_rate=0.70,
                apci_eligible_conditions=["APCI-22"],
                generic_alternative_code=None,
                stock_by_region={**all_in, "Kairouan": "low", "Gafsa": "low"},
                hospital_or_cnss_only=False,
                clinical_urgency_weight=2.2,
                aliases=["levothyrox", "levothyroxine", "synthroid", "الغدة الدرقية"],
            ),
            Medication(
                drug_code="MED-ERYTHROPOIETIN",
                dci="Époétine alfa 4000 UI",
                brand="Eprex 4000 UI",
                therapeutic_class="Néphrologie — Anémie rénale",
                retail_price_tnd=310.0,
                reference_price_tnd=290.0,
                cnam_reimbursement_rate=1.0,
                apci_eligible_conditions=["APCI-06"],
                generic_alternative_code=None,
                stock_by_region={**all_in, "Kasserine": "stockout", "Gafsa": "stockout"},
                hospital_or_cnss_only=True,
                clinical_urgency_weight=4.8,
                aliases=["eprex", "epoetine", "érythropoïétine", "القصور الكلوي"],
            ),
        ]

    @staticmethod
    def _consent(granted: bool, purpose: str = "entitlement_and_apci_matching") -> list[ConsentRecord]:
        return [
            ConsentRecord(
                consent_id=f"CONS-SEED-{uuid.uuid4().hex[:6].upper()}",
                purpose=purpose,
                granted=granted,
                legal_basis="Organic Law 2004-63",
                granted_at="2026-08-01T09:00:00Z",
                revoked_at=None if granted else "2026-08-01T09:00:00Z",
                channel="counter_mobile",
            )
        ]

    @classmethod
    def _build_seed_patients(cls) -> list[Patient]:
        return [
            Patient(
                patient_id="PAT-TN-001",
                pseudonym="M. Ben Ali (Tunis-01)",
                governorate="Tunis",
                age_band="56-70",
                preferred_language="derja",
                regime="cnam_filiere_privee",
                income_band="low",
                apci_active=False,
                apci_codes=[],
                national_health_id_ready=True,
                consent_ledger=cls._consent(True),
                refill_history=[
                    RefillEvent(event_id="RF-001A", date="2026-07-05", drug_code="MED-LANTUS", dci="Insuline glargine 100 UI/ml", quantity_days=30, paid_tnd=47.5, copay_rate=0.48, pharmacy_id="PHARM-TUN-01"),
                    RefillEvent(event_id="RF-001B", date="2026-08-08", drug_code="MED-LANTUS", dci="Insuline glargine 100 UI/ml", quantity_days=30, paid_tnd=47.5, copay_rate=0.48, pharmacy_id="PHARM-TUN-01"),
                    RefillEvent(event_id="RF-001C", date="2026-09-16", drug_code="MED-GLUCOPHAGE", dci="Metformine 850 mg", quantity_days=30, paid_tnd=7.0, copay_rate=0.47, pharmacy_id="PHARM-TUN-01"),
                    RefillEvent(event_id="RF-001D", date="2026-10-28", drug_code="MED-LANTUS", dci="Insuline glargine 100 UI/ml", quantity_days=15, prescribed_days=30, paid_tnd=49.25, copay_rate=0.50, partial_fill=True, pack_downsized=True, pharmacy_id="PHARM-TUN-01"),
                ],
            ),
            Patient(
                patient_id="PAT-TN-002",
                pseudonym="Mme Trabelsi (Kasserine-02)",
                governorate="Kasserine",
                age_band="36-55",
                preferred_language="ar",
                regime="cnam_filiere_privee",
                income_band="low",
                apci_active=False,
                apci_codes=[],
                national_health_id_ready=True,
                consent_ledger=cls._consent(True),
                refill_history=[
                    RefillEvent(event_id="RF-002A", date="2026-07-12", drug_code="MED-AMLOR", dci="Amlodipine 5 mg", quantity_days=30, paid_tnd=12.25, copay_rate=0.55, pharmacy_id="PHARM-KSR-01"),
                    RefillEvent(event_id="RF-002B", date="2026-08-14", drug_code="MED-AMLOR", dci="Amlodipine 5 mg", quantity_days=30, paid_tnd=12.25, copay_rate=0.55, pharmacy_id="PHARM-KSR-01"),
                    RefillEvent(event_id="RF-002C", date="2026-09-18", drug_code="MED-AMLOR", dci="Amlodipine 5 mg", quantity_days=30, paid_tnd=12.25, copay_rate=0.55, pharmacy_id="PHARM-KSR-01"),
                    RefillEvent(event_id="RF-002D", date="2026-11-02", drug_code="MED-AMLOR", dci="Amlodipine 5 mg", quantity_days=30, paid_tnd=22.4, copay_rate=1.0, pharmacy_id="PHARM-KSR-01"),
                ],
            ),
            Patient(
                patient_id="PAT-TN-003",
                pseudonym="M. Bouazizi (Sfax-03)",
                governorate="Sfax",
                age_band="56-70",
                preferred_language="fr",
                regime="cnam_filiere_privee",
                income_band="middle",
                apci_active=True,
                apci_codes=["APCI-07"],
                national_health_id_ready=True,
                consent_ledger=cls._consent(True),
                refill_history=[
                    RefillEvent(event_id="RF-003A", date="2026-09-10", drug_code="MED-GLIVEC", dci="Imatinib 400 mg", quantity_days=30, paid_tnd=350.0, copay_rate=0.14, apci_billed=True, pharmacy_id="PHARM-SFX-HOSP"),
                    RefillEvent(event_id="RF-003B", date="2026-10-12", drug_code="MED-GLIVEC", dci="Imatinib 400 mg", quantity_days=30, paid_tnd=350.0, copay_rate=0.14, apci_billed=True, pharmacy_id="PHARM-SFX-HOSP"),
                ],
            ),
            Patient(
                patient_id="PAT-TN-004",
                pseudonym="Mme Jaziri (Ariana-04)",
                governorate="Ariana",
                age_band="36-55",
                preferred_language="fr",
                regime="cnam_filiere_privee",
                income_band="middle",
                apci_active=True,
                apci_codes=["APCI-08"],
                national_health_id_ready=True,
                consent_ledger=cls._consent(True),
                refill_history=[
                    RefillEvent(event_id="RF-004A", date="2026-09-20", drug_code="MED-TACROLIMUS", dci="Tacrolimus 1 mg", quantity_days=30, paid_tnd=0.0, copay_rate=0.0, apci_billed=True, pharmacy_id="PHARM-TUN-CNSS"),
                    RefillEvent(event_id="RF-004B", date="2026-10-21", drug_code="MED-TACROLIMUS", dci="Tacrolimus 1 mg", quantity_days=30, paid_tnd=0.0, copay_rate=0.0, apci_billed=True, pharmacy_id="PHARM-TUN-CNSS"),
                ],
            ),
            Patient(
                patient_id="PAT-TN-005",
                pseudonym="Y. Mansouri (Kairouan-05)",
                governorate="Kairouan",
                age_band="18-35",
                preferred_language="derja",
                regime="cnam_filiere_privee",
                income_band="low",
                apci_active=False,
                apci_codes=[],
                national_health_id_ready=True,
                consent_ledger=cls._consent(True),
                refill_history=[
                    RefillEvent(event_id="RF-005A", date="2026-07-10", drug_code="MED-VENTOLINE", dci="Salbutamol 100 µg/dose", quantity_days=30, paid_tnd=5.25, copay_rate=0.42, pharmacy_id="PHARM-KRN-01"),
                    RefillEvent(event_id="RF-005B", date="2026-08-22", drug_code="MED-VENTOLINE", dci="Salbutamol 100 µg/dose", quantity_days=30, paid_tnd=5.25, copay_rate=0.42, pharmacy_id="PHARM-KRN-01"),
                    RefillEvent(event_id="RF-005C", date="2026-10-10", drug_code="MED-VENTOLINE", dci="Salbutamol 100 µg/dose", quantity_days=14, prescribed_days=30, paid_tnd=6.3, copay_rate=0.50, partial_fill=True, pack_downsized=True, pharmacy_id="PHARM-KRN-01"),
                ],
            ),
            Patient(
                patient_id="PAT-TN-006",
                pseudonym="H. Gharbi (Gafsa-06)",
                governorate="Gafsa",
                age_band="70+",
                preferred_language="ar",
                regime="cnam_remboursement",
                income_band="low",
                apci_active=False,
                apci_codes=[],
                national_health_id_ready=True,
                consent_ledger=cls._consent(True),
                refill_history=[
                    RefillEvent(event_id="RF-006A", date="2026-07-01", drug_code="MED-KEPPRA", dci="Lévétiracétam 500 mg", quantity_days=30, paid_tnd=88.0, copay_rate=1.0, pharmacy_id="PHARM-GAF-01"),
                    RefillEvent(event_id="RF-006B", date="2026-08-05", drug_code="MED-KEPPRA", dci="Lévétiracétam 500 mg", quantity_days=30, paid_tnd=88.0, copay_rate=1.0, pharmacy_id="PHARM-GAF-01"),
                    RefillEvent(event_id="RF-006C", date="2026-09-18", drug_code="MED-KEPPRA", dci="Lévétiracétam 500 mg", quantity_days=30, paid_tnd=88.0, copay_rate=1.0, pharmacy_id="PHARM-GAF-01"),
                    RefillEvent(event_id="RF-006D", date="2026-10-30", drug_code="MED-KEPPRA", dci="Lévétiracétam 500 mg", quantity_days=15, prescribed_days=30, paid_tnd=44.0, copay_rate=1.0, partial_fill=True, pharmacy_id="PHARM-GAF-01"),
                ],
            ),
            Patient(
                patient_id="PAT-TN-007",
                pseudonym="K. Hammami (Tunis-07)",
                governorate="Tunis",
                age_band="56-70",
                preferred_language="fr",
                regime="cnam_filiere_privee",
                income_band="middle",
                apci_active=False,
                apci_codes=[],
                national_health_id_ready=True,
                consent_ledger=cls._consent(False),  # Explicit non-consent!
                refill_history=[
                    RefillEvent(event_id="RF-007A", date="2026-08-01", drug_code="MED-GLUCOPHAGE", dci="Metformine 850 mg", quantity_days=30, paid_tnd=7.0, copay_rate=0.47, pharmacy_id="PHARM-TUN-01"),
                    RefillEvent(event_id="RF-007B", date="2026-09-02", drug_code="MED-GLUCOPHAGE", dci="Metformine 850 mg", quantity_days=30, paid_tnd=7.0, copay_rate=0.47, pharmacy_id="PHARM-TUN-01"),
                    RefillEvent(event_id="RF-007C", date="2026-10-04", drug_code="MED-GLUCOPHAGE", dci="Metformine 850 mg", quantity_days=30, paid_tnd=7.0, copay_rate=0.47, pharmacy_id="PHARM-TUN-01"),
                ],
            ),
            Patient(
                patient_id="PAT-TN-008",
                pseudonym="S. Mejri (Sfax-08)",
                governorate="Sfax",
                age_band="18-35",
                preferred_language="derja",
                regime="uninsured",
                income_band="low",
                apci_active=False,
                apci_codes=[],
                national_health_id_ready=False,
                consent_ledger=cls._consent(True),
                refill_history=[
                    RefillEvent(event_id="RF-008A", date="2026-09-01", drug_code="MED-VENTOLINE", dci="Salbutamol 100 µg/dose", quantity_days=30, paid_tnd=12.6, copay_rate=1.0, pharmacy_id="PHARM-SFX-01"),
                    RefillEvent(event_id="RF-008B", date="2026-10-20", drug_code="MED-VENTOLINE", dci="Salbutamol 100 µg/dose", quantity_days=14, prescribed_days=30, paid_tnd=6.3, copay_rate=1.0, partial_fill=True, pharmacy_id="PHARM-SFX-01"),
                ],
            ),
            Patient(
                patient_id="PAT-TN-009",
                pseudonym="F. Zbidi (Kasserine-09)",
                governorate="Kasserine",
                age_band="70+",
                preferred_language="ar",
                regime="amg1",
                income_band="low",
                apci_active=False,
                apci_codes=[],
                national_health_id_ready=True,
                consent_ledger=cls._consent(True),
                refill_history=[
                    RefillEvent(event_id="RF-009A", date="2026-09-15", drug_code="MED-AMLOR", dci="Amlodipine 5 mg", quantity_days=30, paid_tnd=0.0, copay_rate=0.0, pharmacy_id="PHARM-KSR-CNSS"),
                ],
            ),
            Patient(
                patient_id="PAT-TN-010",
                pseudonym="N. Chaabane (Ariana-10)",
                governorate="Ariana",
                age_band="56-70",
                preferred_language="fr",
                regime="cnam_filiere_privee",
                income_band="middle",
                apci_active=True,
                apci_codes=["APCI-01"],
                national_health_id_ready=True,
                consent_ledger=cls._consent(True),
                refill_history=[
                    RefillEvent(event_id="RF-010A", date="2026-10-05", drug_code="MED-LANTUS", dci="Insuline glargine 100 UI/ml", quantity_days=30, paid_tnd=13.5, copay_rate=0.14, apci_billed=True, pharmacy_id="PHARM-ARI-01"),
                    RefillEvent(event_id="RF-010B", date="2026-11-04", drug_code="MED-LANTUS", dci="Insuline glargine 100 UI/ml", quantity_days=30, paid_tnd=98.5, copay_rate=1.0, apci_billed=True, pharmacy_id="PHARM-ARI-01"),
                ],
            ),
            Patient(
                patient_id="PAT-TN-011",
                pseudonym="R. Khelifi (Kairouan-11)",
                governorate="Kairouan",
                age_band="36-55",
                preferred_language="derja",
                regime="amg2",
                income_band="low",
                apci_active=False,
                apci_codes=[],
                national_health_id_ready=True,
                consent_ledger=cls._consent(True),
                refill_history=[
                    RefillEvent(event_id="RF-011A", date="2026-08-18", drug_code="MED-SYNTHROID", dci="Lévothyroxine 100 µg", quantity_days=30, paid_tnd=2.5, copay_rate=0.28, pharmacy_id="PHARM-KRN-01"),
                    RefillEvent(event_id="RF-011B", date="2026-10-06", drug_code="MED-SYNTHROID", dci="Lévothyroxine 100 µg", quantity_days=15, prescribed_days=30, paid_tnd=1.5, copay_rate=0.33, pack_downsized=True, pharmacy_id="PHARM-KRN-01"),
                ],
            ),
            Patient(
                patient_id="PAT-TN-012",
                pseudonym="A. Belhaj (Gafsa-12)",
                governorate="Gafsa",
                age_band="56-70",
                preferred_language="fr",
                regime="cnam_filiere_privee",
                income_band="low",
                apci_active=True,
                apci_codes=["APCI-06"],
                national_health_id_ready=True,
                consent_ledger=cls._consent(True),
                refill_history=[
                    RefillEvent(event_id="RF-012A", date="2026-10-15", drug_code="MED-ERYTHROPOIETIN", dci="Époétine alfa 4000 UI", quantity_days=30, paid_tnd=20.0, copay_rate=0.06, apci_billed=True, pharmacy_id="PHARM-TUN-CNSS"),
                ],
            ),
            Patient(
                patient_id="PAT-TN-013",
                pseudonym="L. Sfar (Tunis-13)",
                governorate="Tunis",
                age_band="36-55",
                preferred_language="fr",
                regime="cnam_filiere_publique",
                income_band="higher",
                apci_active=True,
                apci_codes=["APCI-01"],
                national_health_id_ready=True,
                consent_ledger=cls._consent(True),
                refill_history=[
                    RefillEvent(event_id="RF-013A", date="2026-10-10", drug_code="MED-LANTUS", dci="Insuline glargine 100 UI/ml", quantity_days=30, paid_tnd=0.0, copay_rate=0.0, apci_billed=True, pharmacy_id="PHARM-TUN-CNSS"),
                    RefillEvent(event_id="RF-013B", date="2026-11-09", drug_code="MED-LANTUS", dci="Insuline glargine 100 UI/ml", quantity_days=30, paid_tnd=0.0, copay_rate=0.0, apci_billed=True, pharmacy_id="PHARM-TUN-CNSS"),
                ],
            ),
            Patient(
                patient_id="PAT-TN-014",
                pseudonym="W. Dridi (Sfax-14)",
                governorate="Sfax",
                age_band="36-55",
                preferred_language="fr",
                regime="cnam_filiere_privee",
                income_band="middle",
                apci_active=False,
                apci_codes=[],
                national_health_id_ready=True,
                consent_ledger=cls._consent(True),
                refill_history=[
                    RefillEvent(event_id="RF-014A", date="2026-08-03", drug_code="MED-SYNTHROID", dci="Lévothyroxine 100 µg", quantity_days=30, paid_tnd=2.67, copay_rate=0.30, pharmacy_id="PHARM-SFX-01"),
                    RefillEvent(event_id="RF-014B", date="2026-09-04", drug_code="MED-SYNTHROID", dci="Lévothyroxine 100 µg", quantity_days=30, paid_tnd=2.67, copay_rate=0.30, pharmacy_id="PHARM-SFX-01"),
                    RefillEvent(event_id="RF-014C", date="2026-10-06", drug_code="MED-SYNTHROID", dci="Lévothyroxine 100 µg", quantity_days=30, paid_tnd=2.67, copay_rate=0.30, pharmacy_id="PHARM-SFX-01"),
                ],
            ),
        ]

    @staticmethod
    def _build_seed_funding_lines() -> list[FundingLine]:
        return [
            FundingLine(
                funding_line_id="FUND-BRIDGE-PILOT",
                name="Fonds Pont Rotatif Sanad (Pilote Officine)",
                line_type="revolving_bridge",
                total_budget_tnd=18000.0,
                available_tnd=14850.0,
                allocated_tnd=3150.0,
                repaid_tnd=2400.0,
                target_scale_tnd=900000.0,
                notes="Pilote 18,000 TND ; objectif national N=5,000 x A=60 TND x D=3 mois = 900,000 TND.",
            ),
            FundingLine(
                funding_line_id="FUND-ACCESS-NEAPOLIS",
                name="Programme d'Accès Neapolis Pharma & MSP",
                line_type="access_program",
                total_budget_tnd=45000.0,
                available_tnd=39200.0,
                allocated_tnd=5800.0,
                eligible_drug_codes=["MED-GLIVEC", "MED-IMATINIB-GEN", "MED-AVASTIN"],
                notes="Co-paiement ciblé oncologie et spécialités.",
            ),
            FundingLine(
                funding_line_id="FUND-ASSOC-ATD",
                name="Pool Associatif & Zakat/CSR (Mois-Médicaments)",
                line_type="association_grant",
                total_budget_tnd=12000.0,
                available_tnd=9800.0,
                allocated_tnd=2200.0,
                notes="Subventions non remboursables pour patients sans couverture ou reste à charge critique.",
            ),
            FundingLine(
                funding_line_id="FUND-MINISTRY-UNLISTED",
                name="Compte Loi de Finances 2026 — Hors-Liste CNAM",
                line_type="ministry_unlisted_fund",
                total_budget_tnd=150000.0,
                available_tnd=135000.0,
                allocated_tnd=15000.0,
                eligible_drug_codes=["MED-GLIVEC", "MED-IMATINIB-GEN", "MED-AVASTIN"],
                notes="Financement fiscalisé dédié aux accords de la commission hebdomadaire CNAM.",
            ),
        ]

    @staticmethod
    def _build_seed_vouchers() -> list[Voucher]:
        base_dt = datetime(2026, 11, 5, 10, 0, tzinfo=timezone.utc)
        rows = [
            ("VCH-2026-001", "SND-4812-TUN", "PAT-TN-001", "PHARM-TUN-01", "MED-LANTUS", "Lantus SoloStar", "FUND-BRIDGE-PILOT", "B_BRIDGE", 85.0, 85.0, "issued", 0),
            ("VCH-2026-002", "SND-9034-ARI", "PAT-TN-010", "PHARM-ARI-01", "MED-LANTUS", "Lantus SoloStar", "FUND-BRIDGE-PILOT", "B_BRIDGE", 85.0, 85.0, "redeemed", 4),
            ("VCH-2026-003", "SND-7719-SFX", "PAT-TN-003", "PHARM-SFX-01", "MED-IMATINIB-GEN", "Imatinib Neapolis 400 mg", "FUND-ACCESS-NEAPOLIS", "D_FUND_GAP", 833.0, 0.0, "pharmacy_paid", 10),
            ("VCH-2026-004", "SND-3301-KRN", "PAT-TN-005", "PHARM-KRN-01", "MED-VENTOLINE", "Ventoline Inhalateur", "FUND-ASSOC-ATD", "D_FUND_GAP", 11.34, 0.0, "pharmacy_paid", 15),
            ("VCH-2026-005", "SND-1190-KSR", "PAT-TN-002", "PHARM-KSR-01", "MED-AMLOR", "Amlor 5 mg", "FUND-BRIDGE-PILOT", "B_BRIDGE", 10.15, 10.15, "cnam_repaid", 28),
        ]
        vouchers: list[Voucher] = []
        for vid, code, pid, phid, dcode, dname, flid, ptype, cap, reimb, status, age_days in rows:
            issued = base_dt - timedelta(days=age_days)
            deadline = issued + timedelta(days=60)
            days_left = max(0, (deadline.date() - datetime.strptime(DEFAULT_AS_OF_DATE, "%Y-%m-%d").date()).days)
            vouchers.append(
                Voucher(
                    voucher_id=vid,
                    pickup_code=code,
                    patient_id=pid,
                    pharmacy_id=phid,
                    drug_code=dcode,
                    drug_name=dname,
                    funding_line_id=flid,
                    pathway_type=ptype,  # type: ignore[arg-type]
                    capped_amount_tnd=cap,
                    reimbursable_expected_tnd=reimb,
                    status=status,  # type: ignore[arg-type]
                    is_cash_payout=False,
                    issued_at=issued.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    redeemed_at=issued.strftime("%Y-%m-%dT%H:%M:%SZ") if status in ("redeemed", "pharmacy_paid", "cnam_repaid") else None,
                    pharmacy_paid_at=(issued + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ") if status in ("pharmacy_paid", "cnam_repaid") else None,
                    cnam_repaid_at=(issued + timedelta(days=24)).strftime("%Y-%m-%dT%H:%M:%SZ") if status == "cnam_repaid" else None,
                    filing_deadline_date=deadline.strftime("%Y-%m-%d"),
                    days_remaining_to_file=days_left,
                    double_reimbursement_guard_hash=f"{pid}:{dcode}:{issued.strftime('%Y-%m')}",
                )
            )
        return vouchers

    @staticmethod
    def _build_seed_units() -> list[MedicationMonthUnit]:
        now = "2026-11-10T09:00:00Z"
        return [
            MedicationMonthUnit(unit_id="MMU-001", patient_id="PAT-TN-004", drug_code="MED-TACROLIMUS", dci="Tacrolimus 1 mg", brand="Prograf 1 mg", amount_tnd=420.0, clinical_urgency_weight=5.0, continuity_days_secured=30, wait_days=4, status="waiting", created_at=now),
            MedicationMonthUnit(unit_id="MMU-002", patient_id="PAT-TN-001", drug_code="MED-LANTUS", dci="Insuline glargine 100 UI/ml", brand="Lantus SoloStar", amount_tnd=85.0, clinical_urgency_weight=5.0, continuity_days_secured=30, wait_days=3, status="waiting", created_at=now),
            MedicationMonthUnit(unit_id="MMU-003", patient_id="PAT-TN-003", drug_code="MED-GLIVEC", dci="Imatinib 400 mg", brand="Glivec 400 mg", amount_tnd=980.0, clinical_urgency_weight=5.0, continuity_days_secured=30, wait_days=6, status="waiting", created_at=now),
            MedicationMonthUnit(unit_id="MMU-004", patient_id="PAT-TN-006", drug_code="MED-KEPPRA", dci="Lévétiracétam 500 mg", brand="Keppra 500 mg", amount_tnd=62.0, clinical_urgency_weight=4.5, continuity_days_secured=30, wait_days=5, status="waiting", created_at=now),
            MedicationMonthUnit(unit_id="MMU-005", patient_id="PAT-TN-005", drug_code="MED-VENTOLINE", dci="Salbutamol 100 µg/dose", brand="Ventoline Inhalateur", amount_tnd=12.6, clinical_urgency_weight=4.0, continuity_days_secured=30, wait_days=2, status="waiting", created_at=now),
            MedicationMonthUnit(unit_id="MMU-006", patient_id="PAT-TN-002", drug_code="MED-AMLOR", dci="Amlodipine 5 mg", brand="Amlor 5 mg", amount_tnd=22.4, clinical_urgency_weight=2.8, continuity_days_secured=30, wait_days=4, status="waiting", created_at=now),
            MedicationMonthUnit(unit_id="MMU-007", patient_id="PAT-TN-014", drug_code="MED-TAHOR", dci="Atorvastatine 20 mg", brand="Tahor 20 mg", amount_tnd=18.5, clinical_urgency_weight=1.5, continuity_days_secured=30, wait_days=7, status="waiting", created_at=now),
        ]

    @staticmethod
    def _build_seed_audit_events() -> list[CounterAuditEvent]:
        # 66 Phase 0 events across T/L/F/M/S and 6 governorates:
        # Tunis(18), Sfax(14), Kasserine(12), Kairouan(11), Ariana(6), Gafsa(5)
        # Overall split intentionally demonstrates T+L+F >= 50% (infra/nav first)
        # while showing realistic regional stockouts (S) and money gaps (M).
        specs: list[tuple[str, str, AuditCauseCode, str, float]] = [
            ("PHARM-TUN-01", "Tunis", "T", "MED-LANTUS", 85.0),
            ("PHARM-TUN-01", "Tunis", "T", "MED-GLUCOPHAGE", 11.2),
            ("PHARM-TUN-01", "Tunis", "L", "MED-LANTUS", 98.5),
            ("PHARM-TUN-01", "Tunis", "F", "MED-KEPPRA", 62.0),
            ("PHARM-TUN-01", "Tunis", "M", "MED-TAHOR", 15.0),
            ("PHARM-TUN-01", "Tunis", "T", "MED-AMLOR", 14.5),
            ("PHARM-TUN-CNSS", "Tunis", "L", "MED-TACROLIMUS", 420.0),
            ("PHARM-TUN-01", "Tunis", "F", "MED-GLUCOPHAGE", 14.8),
            ("PHARM-TUN-01", "Tunis", "T", "MED-LANTUS", 85.0),
            ("PHARM-TUN-01", "Tunis", "M", "MED-LANTUS", 13.5),
            ("PHARM-TUN-01", "Tunis", "T", "MED-VENTOLINE", 10.5),
            ("PHARM-TUN-01", "Tunis", "L", "MED-AMLOR", 22.4),
            ("PHARM-TUN-01", "Tunis", "F", "MED-TAHOR", 21.0),
            ("PHARM-TUN-01", "Tunis", "T", "MED-KEPPRA", 62.0),
            ("PHARM-TUN-01", "Tunis", "M", "MED-KEPPRA", 26.0),
            ("PHARM-TUN-CNSS", "Tunis", "F", "MED-ERYTHROPOIETIN", 290.0),
            ("PHARM-TUN-01", "Tunis", "T", "MED-SYNTHROID", 8.9),
            ("PHARM-TUN-01", "Tunis", "L", "MED-GLUCOPHAGE", 14.8),
            # Sfax (14)
            ("PHARM-SFX-01", "Sfax", "T", "MED-LANTUS", 85.0),
            ("PHARM-SFX-01", "Sfax", "L", "MED-GLIVEC", 980.0),
            ("PHARM-SFX-01", "Sfax", "F", "MED-GLIVEC", 2100.0),
            ("PHARM-SFX-01", "Sfax", "M", "MED-AMLOR", 14.5),
            ("PHARM-SFX-01", "Sfax", "T", "MED-KEPPRA", 62.0),
            ("PHARM-SFX-01", "Sfax", "M", "MED-VENTOLINE", 12.6),
            ("PHARM-SFX-01", "Sfax", "L", "MED-SYNTHROID", 8.9),
            ("PHARM-SFX-HOSP", "Sfax", "F", "MED-AVASTIN", 1600.0),
            ("PHARM-SFX-01", "Sfax", "T", "MED-LANTUS", 85.0),
            ("PHARM-SFX-01", "Sfax", "M", "MED-TAHOR", 18.5),
            ("PHARM-SFX-01", "Sfax", "T", "MED-GLUCOPHAGE", 11.2),
            ("PHARM-SFX-01", "Sfax", "L", "MED-AMLOR", 22.4),
            ("PHARM-SFX-01", "Sfax", "F", "MED-KEPPRA", 62.0),
            ("PHARM-SFX-01", "Sfax", "S", "MED-TACROLIMUS", 420.0),
            # Kasserine (12)
            ("PHARM-KSR-01", "Kasserine", "S", "MED-VENTOLINE", 12.6),
            ("PHARM-KSR-01", "Kasserine", "S", "MED-VENTOLINE", 12.6),
            ("PHARM-KSR-01", "Kasserine", "S", "MED-GLIVEC", 2450.0),
            ("PHARM-KSR-01", "Kasserine", "S", "MED-TACROLIMUS", 420.0),
            ("PHARM-KSR-01", "Kasserine", "S", "MED-ERYTHROPOIETIN", 310.0),
            ("PHARM-KSR-01", "Kasserine", "T", "MED-AMLOR", 14.5),
            ("PHARM-KSR-01", "Kasserine", "L", "MED-AMLOR", 22.4),
            ("PHARM-KSR-01", "Kasserine", "M", "MED-LANTUS", 98.5),
            ("PHARM-KSR-01", "Kasserine", "F", "MED-GLUCOPHAGE", 14.8),
            ("PHARM-KSR-01", "Kasserine", "T", "MED-LANTUS", 85.0),
            ("PHARM-KSR-01", "Kasserine", "M", "MED-KEPPRA", 88.0),
            ("PHARM-KSR-01", "Kasserine", "S", "MED-AVASTIN", 1850.0),
            # Kairouan (11)
            ("PHARM-KRN-01", "Kairouan", "S", "MED-TACROLIMUS", 420.0),
            ("PHARM-KRN-01", "Kairouan", "S", "MED-GLIVEC", 2450.0),
            ("PHARM-KRN-01", "Kairouan", "T", "MED-LANTUS", 85.0),
            ("PHARM-KRN-01", "Kairouan", "L", "MED-VENTOLINE", 12.6),
            ("PHARM-KRN-01", "Kairouan", "M", "MED-SYNTHROID", 8.9),
            ("PHARM-KRN-01", "Kairouan", "F", "MED-AMLOR", 14.5),
            ("PHARM-KRN-01", "Kairouan", "T", "MED-GLUCOPHAGE", 11.2),
            ("PHARM-KRN-01", "Kairouan", "M", "MED-LANTUS", 98.5),
            ("PHARM-KRN-01", "Kairouan", "L", "MED-SYNTHROID", 8.9),
            ("PHARM-KRN-01", "Kairouan", "S", "MED-AVASTIN", 1850.0),
            ("PHARM-KRN-01", "Kairouan", "T", "MED-KEPPRA", 62.0),
            # Ariana (6 — <10 for Tier-3 suppression demo)
            ("PHARM-ARI-01", "Ariana", "T", "MED-LANTUS", 85.0),
            ("PHARM-ARI-01", "Ariana", "T", "MED-AMLOR", 14.5),
            ("PHARM-ARI-01", "Ariana", "L", "MED-GLUCOPHAGE", 14.8),
            ("PHARM-ARI-01", "Ariana", "F", "MED-KEPPRA", 62.0),
            ("PHARM-ARI-01", "Ariana", "M", "MED-TAHOR", 18.5),
            ("PHARM-ARI-01", "Ariana", "T", "MED-LANTUS", 85.0),
            # Gafsa (5 — <10 for Tier-3 suppression demo)
            ("PHARM-GAF-01", "Gafsa", "S", "MED-GLIVEC", 2450.0),
            ("PHARM-GAF-01", "Gafsa", "S", "MED-ERYTHROPOIETIN", 310.0),
            ("PHARM-GAF-01", "Gafsa", "L", "MED-KEPPRA", 88.0),
            ("PHARM-GAF-01", "Gafsa", "M", "MED-KEPPRA", 88.0),
            ("PHARM-GAF-01", "Gafsa", "T", "MED-LANTUS", 85.0),
        ]
        base_dt = datetime(2026, 11, 1, 8, 30, tzinfo=timezone.utc)
        events: list[CounterAuditEvent] = []
        for idx, (phid, gov, code, dcode, gap) in enumerate(specs, start=1):
            ts = (base_dt + timedelta(hours=idx * 4)).strftime("%Y-%m-%dT%H:%M:%SZ")
            events.append(
                CounterAuditEvent(
                    event_id=f"AUD-2026-{idx:03d}",
                    timestamp=ts,
                    pharmacy_id=phid,
                    governorate=gov,
                    cause_code=code,
                    cause_label=CAUSE_LABELS[code],
                    drug_code=dcode,
                    cost_gap_tnd=gap,
                    resolved_pathway="B_BRIDGE" if code in ("T", "F") else ("E_ROUTE_AROUND" if code == "S" else "D_FUND_GAP"),
                )
            )
        return events
