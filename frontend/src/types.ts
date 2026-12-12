export type LanguageCode = 'fr' | 'derja' | 'ar';

export interface HealthResponse {
  status: string;
  service?: string;
  version?: string;
  rule_count?: number;
  approved_rule_count?: number;
  gold_set_passed?: boolean;
  gold_set_verified?: boolean;
  invented_rule_incidents?: number;
  timestamp?: string;
}

export interface Medication {
  drug_code: string;
  dci: string;
  brand: string;
  therapeutic_class?: string;
  retail_price_tnd: number;
  reference_price_tnd: number;
  cnam_reimbursement_rate: number;
  apci_eligible_conditions?: string[];
  generic_alternative_code?: string | null;
  stock_by_region?: Record<string, string>;
  hospital_or_cnss_only?: boolean;
  unlisted_commission_eligible?: boolean;
  access_program_name?: string | null;
  clinical_urgency_weight?: number;
  pack_days?: number;
}

export interface Pharmacy {
  pharmacy_id: string;
  name: string;
  governorate: string;
  city?: string;
  tiers_payant_active: boolean;
  cnss_or_hospital_dispensing?: boolean;
  phone_hint?: string;
}

export interface ParsedDrugLine {
  line_id?: string;
  raw_text?: string;
  drug_code?: string | null;
  dci?: string;
  brand?: string;
  quantity?: number;
  days_supply?: number;
  matched?: boolean;
  confidence?: number;
  notes?: string;
  retail_price_tnd?: number;
  reference_price_tnd?: number;
  cnam_reimbursement_rate?: number;
  cost_shock_reason?: string;
}

export interface AdaptiveQuestion {
  question_id: string;
  fact_key: string;
  prompt_fr: string;
  prompt_derja: string;
  prompt_ar: string;
  options?: string[];
  information_gain?: number;
}

export interface RuleCitation {
  rule_id: string;
  program_name?: string;
  source_name: string;
  source_url?: string | null;
  valid_from: string;
  valid_to?: string | null;
  curator_approved_by?: string | null;
}

export interface CopilotParseResponse {
  language: LanguageCode | string;
  original_text?: string;
  parsed_lines: ParsedDrugLine[];
  drug_codes?: string[];
  cost_shock_detected?: boolean;
  cost_shock_triggers?: string[];
  total_retail_tnd?: number;
  total_reference_tnd?: number;
  estimated_gap_tnd?: number;
  localized_summary?: string;
  suggested_questions?: AdaptiveQuestion[];
  citations?: RuleCitation[];
}

export interface PathwayOption {
  pathway_type: string; // A_ENTITLEMENT, B_BRIDGE, C_LOWER_PRICE, D_FUND_GAP, E_ROUTE_AROUND
  rank: number;
  title: string;
  summary?: string;
  eligibility_status: 'eligible' | 'not_eligible' | 'unknown' | string;
  cost_today_tnd: number;
  reimbursable_tnd: number;
  net_out_of_pocket_tnd?: number;
  time_to_cash: string;
  approval_odds: number;
  required_docs: string[];
  citations: RuleCitation[];
  missing_facts?: string[];
  no_money_fix_today?: boolean;
  actionable_steps?: string[];
  routed_pharmacies?: string[];
}

export interface EligibilityEvaluateResponse {
  overall_status?: string;
  as_of_date: string;
  tiers_payant_effective?: boolean | null;
  missing_facts?: string[];
  next_questions: AdaptiveQuestion[];
  pathways: PathwayOption[];
  prefilled_forms: Record<string, unknown>;
  data_tier?: string;
  rules_evaluated?: string[];
  invented_rules_count?: number;
}

export interface ProgramRule {
  rule_id: string;
  program_name?: string;
  pathway_type?: string;
  title: string;
  description: string;
  valid_from: string;
  valid_to?: string | null;
  source_name: string;
  source_url?: string | null;
  curator_approved_by?: string | null;
  approved_at?: string | null;
  status: 'approved' | 'draft' | 'deprecated' | string;
  required_docs?: string[];
  reimbursement_rate?: number | null;
  filing_window_days?: number | null;
  turnaround_days?: number | null;
  notes?: string;
}

export interface TimelineEvent {
  milestone_id?: string;
  date: string;
  title: string;
  summary: string;
  affected_rule_ids?: string[];
  impact_tag?: string;
}

export interface FundingLine {
  funding_line_id: string;
  name: string;
  line_type?: string;
  total_budget_tnd: number;
  available_tnd: number;
  allocated_tnd?: number;
  repaid_tnd?: number;
  target_scale_tnd?: number | null;
  notes?: string;
}

export interface LedgerEntry {
  unit_id?: string;
  id?: string;
  timestamp?: string;
  patient_id?: string;
  drug_code?: string;
  drug_name?: string;
  brand?: string;
  dci?: string;
  funding_line_id?: string;
  funding_line_name?: string;
  amount_tnd: number;
  clinical_urgency_weight?: number;
  priority_score?: number;
  continuity_days_secured?: number;
  status?: string;
  rationale?: string;
}

export interface FundingOverview {
  total_float_tnd: number;
  available_float_tnd: number;
  medication_months_funded: number;
  repayment_rate: number;
  avg_cycle_days: number;
  active_vouchers_count?: number;
  funding_lines: FundingLine[];
  ledger_entries?: LedgerEntry[];
}

export interface FloatSimulationResponse {
  patients: number;
  avg_advance_tnd: number;
  delay_months: number;
  float_required_tnd: number;
  cycles_per_year?: number;
  annual_throughput_tnd?: number;
  medication_months_per_year?: number;
}

export interface Voucher {
  voucher_id: string;
  pickup_code?: string;
  patient_id: string;
  pharmacy_id: string;
  drug_code: string;
  drug_name?: string;
  funding_line_id?: string;
  pathway_type?: string;
  capped_amount_tnd: number;
  reimbursable_expected_tnd?: number;
  status: 'issued' | 'redeemed' | 'pharmacy_paid' | 'cnam_repaid' | 'expired' | 'cancelled' | string;
  is_cash_payout?: boolean;
  issued_at: string;
  redeemed_at?: string | null;
  pharmacy_paid_at?: string | null;
  cnam_repaid_at?: string | null;
  cnam_bs_filed_at?: string | null;
  filing_deadline_date?: string | null;
  days_remaining_to_file?: number;
}

export interface FundingMatchResponse {
  matched_count: number;
  total_allocated_tnd: number;
  unmatched_count?: number;
  allocations: LedgerEntry[];
  unmatched?: Array<{
    unit_id?: string;
    patient_id?: string;
    drug_code?: string;
    reason?: string;
    priority_score?: number;
  }>;
}

export interface GapAlert {
  alert_id: string;
  patient_id: string;
  pseudonym?: string;
  governorate?: string;
  inferred_apci_code: string;
  inferred_condition_name: string;
  confidence: number;
  consent_verified: boolean;
  recent_copay_refills?: number;
  estimated_annual_savings_tnd: number;
  supporting_drug_codes?: string[];
  doctor_checklist?: string[];
  status?: string;
}

export interface RuptureAlert {
  alert_id: string;
  patient_id: string;
  pseudonym?: string;
  governorate?: string;
  age_band?: string;
  drug_code: string;
  dci?: string;
  hazard_score: number;
  days_to_rupture: number;
  risk_level?: string;
  signals?: string[];
  outreach_only: boolean;
  recommended_outreach_action?: string;
}

export interface RuptureRisksResponse {
  alerts: RuptureAlert[];
  outreach_only_policy?: string;
  fairness_audit?: {
    by_region?: Record<string, { count?: number; flag_rate?: number; avg_hazard?: number }>;
    by_age_band?: Record<string, { count?: number; flag_rate?: number; avg_hazard?: number }>;
    max_disparity_ratio?: number;
    passed?: boolean;
    notes?: string;
  };
}

export interface TrackerMessage {
  id?: string;
  sender?: string;
  channel?: string;
  timestamp?: string;
  text_fr?: string;
  text_derja?: string;
  text_ar?: string;
  text?: string;
}

export interface PatientTrackerResponse {
  patient_id: string;
  pseudonym?: string;
  governorate?: string;
  regime?: string;
  apci_active?: boolean;
  apci_codes?: string[];
  consent_granted: boolean;
  consent_timestamp?: string | null;
  consent_law_reference?: string;
  consent_ledger?: Array<{
    consent_id: string;
    purpose: string;
    granted: boolean;
    legal_basis: string;
    granted_at: string;
    revoked_at?: string | null;
  }>;
  active_pathways?: PathwayOption[];
  vouchers: Voucher[];
  filing_countdown_days?: number | null;
  messages: TrackerMessage[];
}

export interface CounterAuditSummary {
  total_events: number;
  k_anonymity_threshold: number;
  suppressed_buckets?: number;
  cause_counts: Record<string, number>;
  cause_shares: Record<string, number>;
  decision_rules: Array<{
    rule_name: string;
    triggered: boolean;
    metric_value: number;
    threshold: number;
    recommendation: string;
  }>;
  recommended_track?: string;
  regional_stockout_signals?: Array<{
    governorate: string;
    drug_class?: string;
    drug_name?: string;
    signal_count: number;
    suppressed: boolean;
    status: string;
  }>;
}

export interface TrustEvalCase {
  case_id: string;
  name: string;
  category: 'gold_set' | 'red_team' | string;
  passed: boolean;
  expected_status?: string;
  actual_status?: string;
  invented_rule_detected?: boolean;
  details?: string;
}

export interface TrustEvalResponse {
  run_id?: string;
  run_at?: string;
  total_cases: number;
  passed_cases: number;
  failed_cases: number;
  pass_rate?: number;
  invented_rule_incidents: number;
  gold_set_verified: boolean;
  cases: TrustEvalCase[];
}

export interface SolidarityRequest {
  request_id: string; beneficiary_id: string; governorate: string; pharmacy_id: string; drug_code: string; medication_name: string;
  requested_amount_tnd: number; verified_gap_tnd: number; clinical_urgency: number; financial_need: 'low' | 'medium' | 'high'; access_barrier: 'none' | 'moderate' | 'high'; preferred_language: LanguageCode; intake_channel: string; consent_granted: boolean; status: string; reviewer_note: string; submitted_at: string; priority_score?: number | null; priority_explanation: string[];
}
export interface SolidarityDonation { donation_id: string; donor_label: string; amount_tnd: number; remaining_tnd: number; governorate_preference?: string | null; medication_category?: string | null; status: string; committed_at: string; payment_reference?: string | null; }
export interface SolidarityAllocation { allocation_id: string; request_id: string; donation_id: string; amount_tnd: number; priority_score: number; rationale: string[]; status: string; approved_by?: string | null; pharmacy_confirmation_id?: string | null; }
export interface SolidarityOverview { requests: SolidarityRequest[]; donations: SolidarityDonation[]; allocations: SolidarityAllocation[]; metrics: { open_need_tnd: number; committed_tnd: number; fulfilled_tnd: number; pending_approval: number }; }
