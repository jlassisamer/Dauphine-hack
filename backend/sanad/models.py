"""Pydantic v2 domain models for Sanad (سند)."""

from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


LanguageCode = Literal["fr", "derja", "ar"]

RegimeType = Literal[
    "cnam_filiere_publique",
    "cnam_filiere_privee",
    "cnam_remboursement",
    "amg1",
    "amg2",
    "uninsured",
    "unknown",
]

IncomeBand = Literal["low", "middle", "higher", "unknown"]

RuleStatus = Literal["approved", "draft", "deprecated"]

PathwayType = Literal[
    "A_ENTITLEMENT",
    "B_BRIDGE",
    "C_LOWER_PRICE",
    "D_FUND_GAP",
    "E_ROUTE_AROUND",
]

EligibilityStatus = Literal["eligible", "not_eligible", "unknown"]

StockLevel = Literal["in_stock", "low", "stockout"]

VoucherStatus = Literal[
    "issued",
    "redeemed",
    "pharmacy_paid",
    "cnam_repaid",
    "expired",
    "cancelled",
]

FundingLineType = Literal[
    "revolving_bridge",
    "access_program",
    "association_grant",
    "zakat_csr_pool",
    "ministry_unlisted_fund",
]

AuditCauseCode = Literal["T", "L", "F", "M", "S"]


class ConsentRecord(BaseModel):
    """Explicit, provable patient consent entry (Tunisia Organic Law 2004-63)."""

    consent_id: str
    purpose: str
    granted: bool
    legal_basis: str = "Organic Law 2004-63"
    granted_at: str
    revoked_at: Optional[str] = None
    channel: str = "counter_mobile"
    recorded_by: str = "patient_self_service"


class RefillEvent(BaseModel):
    """Pseudonymized prescription refill event for gap and rupture analysis."""

    event_id: str
    date: str  # YYYY-MM-DD
    drug_code: str
    dci: str
    quantity_days: int = 30
    prescribed_days: int = 30
    paid_tnd: float = 0.0
    copay_rate: float = 1.0
    partial_fill: bool = False
    pack_downsized: bool = False
    pharmacy_id: str = ""
    apci_billed: bool = False


class Patient(BaseModel):
    """Pseudonymous Tunisian patient profile with explicit consent ledger."""

    patient_id: str
    pseudonym: str
    governorate: str
    age_band: str = "36-55"
    preferred_language: LanguageCode = "fr"
    regime: RegimeType = "unknown"
    income_band: IncomeBand = "unknown"
    apci_active: bool = False
    apci_codes: list[str] = Field(default_factory=list)
    national_health_id_ready: bool = False
    consent_ledger: list[ConsentRecord] = Field(default_factory=list)
    refill_history: list[RefillEvent] = Field(default_factory=list)

    def has_consent(self, purpose: Optional[str] = None) -> bool:
        """Return True when active non-revoked consent exists (optionally for a purpose)."""
        for entry in reversed(self.consent_ledger):
            if purpose is not None and entry.purpose != purpose:
                continue
            return entry.granted and entry.revoked_at is None
        return False


class APCICondition(BaseModel):
    """One of Tunisia's 24 official CNAM APCI chronic conditions."""

    code: str  # e.g. APCI-01
    name_fr: str
    name_ar: str
    category: str
    typical_dcis: list[str] = Field(default_factory=list)
    doctor_checklist: list[str] = Field(default_factory=list)


class ProgramRule(BaseModel):
    """Versioned, curator-governed Tunisian entitlement or funding rule."""

    rule_id: str
    program_name: str
    pathway_type: PathwayType
    title: str
    description: str
    valid_from: str  # YYYY-MM-DD
    valid_to: Optional[str] = None  # YYYY-MM-DD or None
    source_name: str
    source_url: str
    curator_approved_by: Optional[str] = None
    approved_at: Optional[str] = None
    status: RuleStatus = "draft"
    conditions: dict[str, Any] = Field(default_factory=dict)
    required_docs: list[str] = Field(default_factory=list)
    reimbursement_rate: Optional[float] = None
    filing_window_days: Optional[int] = None
    turnaround_days: Optional[int] = None
    notes: str = ""


class RuleCitation(BaseModel):
    """Traceable citation linking an eligibility decision to an approved ProgramRule."""

    rule_id: str
    program_name: str
    source_name: str
    source_url: str
    valid_from: str
    valid_to: Optional[str] = None
    curator_approved_by: str


class TimelineMilestone(BaseModel):
    """Policy timeline event for knowledge-graph time-travel."""

    milestone_id: str
    date: str
    title: str
    summary: str
    affected_rule_ids: list[str] = Field(default_factory=list)
    impact_tag: str = "policy_shift"


class Medication(BaseModel):
    """Tunisian drug catalog item with CNAM reference price & regional stock."""

    drug_code: str
    dci: str
    brand: str
    therapeutic_class: str = ""
    retail_price_tnd: float
    reference_price_tnd: float
    cnam_reimbursement_rate: float = 0.70
    apci_eligible_conditions: list[str] = Field(default_factory=list)
    generic_alternative_code: Optional[str] = None
    stock_by_region: dict[str, StockLevel] = Field(default_factory=dict)
    hospital_or_cnss_only: bool = False
    unlisted_commission_eligible: bool = False
    access_program_name: Optional[str] = None
    clinical_urgency_weight: float = 1.0
    pack_days: int = 30
    aliases: list[str] = Field(default_factory=list)


class Pharmacy(BaseModel):
    """Tunisian pharmacy or public/CNSS dispensing point."""

    pharmacy_id: str
    name: str
    governorate: str
    city: str
    tiers_payant_active: bool = True
    cnss_or_hospital_dispensing: bool = False
    phone_hint: str = ""


class PrescriptionLine(BaseModel):
    """Structured prescription line parsed from French, Arabic, or Derja input."""

    line_id: str = ""
    raw_text: str = ""
    drug_code: Optional[str] = None
    dci: str = ""
    brand: str = ""
    quantity: int = 1
    days_supply: int = 30
    matched: bool = False
    confidence: float = 1.0
    notes: str = ""


class Case(BaseModel):
    """Counter triage case linking patient, pharmacy, lines, and elicited facts."""

    case_id: str
    patient_id: Optional[str] = None
    pharmacy_id: str
    as_of_date: str
    language: LanguageCode = "fr"
    prescription_lines: list[PrescriptionLine] = Field(default_factory=list)
    facts: dict[str, Any] = Field(default_factory=dict)
    status: Literal["open", "triaged", "resolved", "unknown"] = "open"
    created_at: str


class PathwayOption(BaseModel):
    """Evaluated A-E pathway option grounded strictly in approved Knowledge Graph rules."""

    pathway_type: PathwayType
    rank: int = 1
    title: str
    summary: str
    eligibility_status: EligibilityStatus
    cost_today_tnd: float
    reimbursable_tnd: float
    net_out_of_pocket_tnd: float = 0.0
    time_to_cash: str
    approval_odds: float = Field(ge=0.0, le=1.0)
    required_docs: list[str] = Field(default_factory=list)
    citations: list[RuleCitation] = Field(default_factory=list)
    missing_facts: list[str] = Field(default_factory=list)
    no_money_fix_today: bool = False
    actionable_steps: list[str] = Field(default_factory=list)
    routed_pharmacies: list[str] = Field(default_factory=list)


class AdaptiveQuestion(BaseModel):
    """High-information-gain counter question in French, Derja, and Arabic."""

    question_id: str
    fact_key: str
    prompt_fr: str
    prompt_derja: str
    prompt_ar: str
    options: list[str] = Field(default_factory=list)
    information_gain: float


class EligibilityResult(BaseModel):
    """Deterministic output of the neuro-symbolic eligibility engine."""

    overall_status: EligibilityStatus
    as_of_date: str
    tiers_payant_effective: Optional[bool] = None
    missing_facts: list[str] = Field(default_factory=list)
    next_questions: list[AdaptiveQuestion] = Field(default_factory=list)
    pathways: list[PathwayOption] = Field(default_factory=list)
    prefilled_forms: dict[str, Any] = Field(default_factory=dict)
    data_tier: str = "Tier 1 (Counter Session - Pseudonymous)"
    rules_evaluated: list[str] = Field(default_factory=list)
    invented_rules_count: int = 0


class Voucher(BaseModel):
    """Drug-specific capped e-voucher (never cash) with 60-day CNAM filing countdown."""

    voucher_id: str
    pickup_code: str
    patient_id: str
    pharmacy_id: str
    drug_code: str
    drug_name: str = ""
    funding_line_id: str
    pathway_type: PathwayType = "B_BRIDGE"
    capped_amount_tnd: float
    reimbursable_expected_tnd: float = 0.0
    status: VoucherStatus = "issued"
    is_cash_payout: Literal[False] = False
    issued_at: str
    redeemed_at: Optional[str] = None
    pharmacy_paid_at: Optional[str] = None
    cnam_repaid_at: Optional[str] = None
    cnam_bs_filed_at: Optional[str] = None
    filing_deadline_date: str
    days_remaining_to_file: int = 60
    double_reimbursement_guard_hash: str = ""


class MedicationMonthUnit(BaseModel):
    """Demand unit for constrained funding allocation maximizing urgency * continuity."""

    unit_id: str
    patient_id: str
    drug_code: str
    dci: str
    brand: str
    amount_tnd: float
    clinical_urgency_weight: float
    continuity_days_secured: int = 30
    wait_days: int = 0
    priority_score: float = 0.0
    status: Literal["waiting", "matched", "funded", "fulfilled"] = "waiting"
    matched_funding_line_id: Optional[str] = None
    created_at: str


class FundingLine(BaseModel):
    """Traceable funding pool (Revolving Bridge, Access Program, Association, Ministry)."""

    funding_line_id: str
    name: str
    line_type: FundingLineType
    total_budget_tnd: float
    available_tnd: float
    allocated_tnd: float = 0.0
    repaid_tnd: float = 0.0
    target_scale_tnd: Optional[float] = None
    eligible_drug_codes: list[str] = Field(default_factory=list)
    notes: str = ""


class FloatSimulationResult(BaseModel):
    """Output of revolving float simulation: Float = N * A * D."""

    patients: int
    avg_advance_tnd: float
    delay_months: float
    float_required_tnd: float
    cycles_per_year: float
    annual_throughput_tnd: float
    medication_months_per_year: int


class GapAlert(BaseModel):
    """Probable unfiled APCI candidate flagged by the Entitlement-Gap Detector."""

    alert_id: str
    patient_id: str
    pseudonym: str
    governorate: str
    inferred_apci_code: str
    inferred_condition_name: str
    confidence: float = Field(ge=0.0, le=1.0)
    consent_verified: bool
    recent_copay_refills: int
    estimated_annual_savings_tnd: float
    supporting_drug_codes: list[str] = Field(default_factory=list)
    doctor_checklist: list[str] = Field(default_factory=list)
    status: Literal["flagged", "checklist_exported", "filed", "dismissed"] = "flagged"


class RuptureAlert(BaseModel):
    """Adherence & rupture survival/hazard alert — strictly outreach-only."""

    alert_id: str
    patient_id: str
    pseudonym: str
    governorate: str
    age_band: str
    drug_code: str
    dci: str
    hazard_score: float = Field(ge=0.0, le=1.0)
    days_to_rupture: int
    risk_level: Literal["high", "medium", "low"]
    signals: list[str] = Field(default_factory=list)
    outreach_only: Literal[True] = True
    recommended_outreach_action: str


class CounterAuditEvent(BaseModel):
    """Phase 0 Counter Audit cost-shock event categorized by T/L/F/M/S."""

    event_id: str
    timestamp: str
    pharmacy_id: str
    governorate: str
    cause_code: AuditCauseCode
    cause_label: str = ""
    drug_code: str = ""
    cost_gap_tnd: float = 0.0
    resolved_pathway: Optional[str] = None
    notes: str = ""


class EvalCaseResult(BaseModel):
    """Single gold-set or red-team evaluation case outcome."""

    case_id: str
    name: str
    category: Literal["gold_set", "red_team"]
    passed: bool
    expected_status: str
    actual_status: str
    invented_rule_detected: bool = False
    details: str = ""


class EvalResult(BaseModel):
    """Aggregated Module 8 trust & red-team regression evaluation suite result."""

    run_id: str
    run_at: str
    total_cases: int
    passed_cases: int
    failed_cases: int
    pass_rate: float
    invented_rule_incidents: int
    gold_set_verified: bool
    cases: list[EvalCaseResult] = Field(default_factory=list)
