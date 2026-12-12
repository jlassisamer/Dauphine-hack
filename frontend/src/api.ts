import type {
  CounterAuditSummary,
  CopilotParseResponse,
  EligibilityEvaluateResponse,
  FloatSimulationResponse,
  FundingMatchResponse,
  FundingOverview,
  GapAlert,
  HealthResponse,
  LanguageCode,
  Medication,
  PatientTrackerResponse,
  Pharmacy,
  ProgramRule,
  RuptureRisksResponse,
  TimelineEvent,
  TrustEvalResponse,
  Voucher,
} from './types';

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers || {}),
    },
    ...init,
  });

  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text };
    }
  }

  if (!res.ok) {
    const rawDetail =
      data && typeof data === 'object' && 'detail' in data
        ? String((data as { detail: unknown }).detail)
        : '';
    const detail = rawDetail || `HTTP ${res.status}`;
    throw new ApiError(res.status, detail);
  }

  return data as T;
}

export const api = {
  getHealth: () => request<HealthResponse>('/health'),

  getMedications: () => request<Medication[]>('/catalog/medications'),

  getPharmacies: () => request<Pharmacy[]>('/catalog/pharmacies'),

  parseCopilot: (payload: {
    text: string;
    language: LanguageCode;
    pharmacy_id: string;
    image_b64?: string | null;
  }) =>
    request<CopilotParseResponse>('/copilot/parse', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  evaluateEligibility: (payload: {
    patient_id?: string | null;
    regime: string;
    apci_active: boolean;
    apci_codes: string[];
    tiers_payant_active: boolean;
    income_band: string;
    drug_codes: string[];
    pharmacy_id: string;
    as_of_date?: string;
  }) =>
    request<EligibilityEvaluateResponse>('/eligibility/evaluate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getRules: (asOfDate?: string, includeDrafts = true) => {
    const params = new URLSearchParams();
    if (asOfDate) params.set('as_of_date', asOfDate);
    params.set('include_drafts', String(includeDrafts));
    return request<ProgramRule[]>(`/knowledge/rules?${params.toString()}`);
  },

  proposeRule: (payload: {
    rule_id?: string;
    program_name?: string;
    pathway_type: string;
    title: string;
    description: string;
    valid_from: string;
    valid_to?: string | null;
    source_name: string;
    source_url?: string;
  }) =>
    request<ProgramRule>('/knowledge/rules', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  approveRule: (ruleId: string, curatorName: string) =>
    request<ProgramRule>(`/knowledge/rules/${encodeURIComponent(ruleId)}/approve`, {
      method: 'POST',
      body: JSON.stringify({ curator_approved_by: curatorName, approved_by: curatorName }),
    }),

  getTimeline: () => request<TimelineEvent[]>('/knowledge/timeline'),

  getFundingOverview: () => request<FundingOverview>('/funding/overview'),

  simulateFloat: (payload: {
    patients: number;
    avg_advance_tnd: number;
    delay_months: number;
  }) =>
    request<FloatSimulationResponse>('/funding/simulate-float', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getVouchers: () => request<Voucher[]>('/funding/vouchers'),

  issueVoucher: (payload: {
    patient_id: string;
    pharmacy_id: string;
    drug_code: string;
    capped_amount_tnd?: number;
    funding_line_id?: string;
  }) =>
    request<Voucher>('/funding/vouchers', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  transitionVoucher: (
    voucherId: string,
    action: 'redeem' | 'pay_pharmacy' | 'mark_cnam_repaid',
    cnamBsRef?: string
  ) =>
    request<Voucher>(`/funding/vouchers/${encodeURIComponent(voucherId)}/transition`, {
      method: 'POST',
      body: JSON.stringify({
        action,
        cnam_bs_reference: cnamBsRef,
      }),
    }),

  runFundingMatch: () =>
    request<FundingMatchResponse>('/funding/match', {
      method: 'POST',
      body: JSON.stringify({}),
    }),

  getApciGaps: () => request<GapAlert[]>('/analytics/apci-gaps'),

  getRuptureRisks: () => request<RuptureRisksResponse>('/analytics/rupture-risks'),

  getPatientTracker: (patientId: string) =>
    request<PatientTrackerResponse>(`/patients/${encodeURIComponent(patientId)}/tracker`),

  updatePatientConsent: (
    patientId: string,
    payload: { granted: boolean; consent_granted?: boolean; purpose?: string }
  ) =>
    request<PatientTrackerResponse>(`/patients/${encodeURIComponent(patientId)}/consent`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getCounterAudit: () => request<CounterAuditSummary>('/audit/counter-events'),

  logCounterEvent: (payload: {
    governorate: string;
    cause_code: string;
    drug_code?: string;
    cost_gap_tnd?: number;
    pharmacy_id?: string;
    notes?: string;
  }) =>
    request<CounterAuditSummary>('/audit/counter-events', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  runTrustEval: () =>
    request<TrustEvalResponse>('/trust/run-eval', {
      method: 'POST',
      body: JSON.stringify({}),
    }),
};
