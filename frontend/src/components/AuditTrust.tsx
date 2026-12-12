import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  EyeOff,
  Lock,
  Play,
  Plus,
  RefreshCw,
  Scale,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import { api, ApiError } from '../api';
import { formatPct, type Lang } from '../i18n';
import type { CounterAuditSummary, RuptureRisksResponse, TrustEvalResponse } from '../types';

interface AuditTrustProps {
  lang: Lang;
  onEvalComplete?: (evalRes: TrustEvalResponse) => void;
}

const CAUSE_META: Record<string, { label: string; color: string; bar: string }> = {
  T: { label: 'T · Tiers Payant / Système', color: 'text-amber-800 bg-amber-100', bar: 'bg-amber-500' },
  L: { label: 'L · Hors Liste / Règle', color: 'text-indigo-800 bg-indigo-100', bar: 'bg-indigo-500' },
  F: { label: 'F · Dossier / APCI manquant', color: 'text-sky-800 bg-sky-100', bar: 'bg-sky-500' },
  M: { label: 'M · Manque de fonds (Coût)', color: 'text-rose-800 bg-rose-100', bar: 'bg-rose-500' },
  S: { label: 'S · Rupture de stock (Supply)', color: 'text-emerald-800 bg-emerald-100', bar: 'bg-emerald-600' },
};

export const AuditTrust: React.FC<AuditTrustProps> = ({ onEvalComplete }) => {
  const [audit, setAudit] = useState<CounterAuditSummary | null>(null);
  const [ruptures, setRuptures] = useState<RuptureRisksResponse | null>(null);
  const [evalRes, setEvalRes] = useState<TrustEvalResponse | null>(null);

  const [loading, setLoading] = useState<boolean>(true);
  const [runningEval, setRunningEval] = useState<boolean>(false);
  const [loggingEvent, setLoggingEvent] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const [gov, setGov] = useState<string>('Tunis');
  const [causeCode, setCauseCode] = useState<string>('T');
  const [drugCode, setDrugCode] = useState<string>('DRG-LANTUS');
  const [gapTnd, setGapTnd] = useState<string>('65');
  const [notes, setNotes] = useState<string>('Tiers payant suspendu au comptoir');

  useEffect(() => {
    void loadData();
  }, []);

  async function loadData() {
    setLoading(true);
    setError(null);
    try {
      const [auditData, ruptureData] = await Promise.all([
        api.getCounterAudit(),
        api.getRuptureRisks(),
      ]);
      setAudit(auditData);
      setRuptures(ruptureData);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : 'Erreur chargement audit');
    } finally {
      setLoading(false);
    }
  }

  async function handleRunEval() {
    setRunningEval(true);
    setError(null);
    try {
      const res = await api.runTrustEval();
      setEvalRes(res);
      onEvalComplete?.(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : 'Erreur évaluation trust');
    } finally {
      setRunningEval(false);
    }
  }

  async function handleLogEvent(e: React.FormEvent) {
    e.preventDefault();
    setLoggingEvent(true);
    setError(null);
    try {
      const updated = await api.logCounterEvent({
        governorate: gov,
        cause_code: causeCode,
        drug_code: drugCode.trim() || undefined,
        cost_gap_tnd: Number(gapTnd) || 0,
        notes: notes.trim() || undefined,
      });
      setAudit(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : 'Erreur enregistrement');
    } finally {
      setLoggingEvent(false);
    }
  }

  const causeOrder = ['T', 'L', 'F', 'M', 'S'];
  const allPassed = evalRes ? evalRes.failed_cases === 0 && evalRes.invented_rule_incidents === 0 : false;

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {/* Phase 0 Counter Audit + Decision Rules */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-7 bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-slate-100 text-slate-700">
                <BarChart3 className="w-3.5 h-3.5 text-teal-700" />
                Audit Phase 0 · Agrégation Tier 3 (k ≥ {audit?.k_anonymity_threshold ?? 10})
              </span>
              <h3 className="text-base font-bold text-slate-900 mt-1">
                Répartition des causes T / L / F / M / S ({audit?.total_events ?? 0} incidents)
              </h3>
            </div>
            <button
              type="button"
              onClick={loadData}
              className="p-2 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-600"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>

          {audit && (
            <div className="space-y-3">
              <div className="h-5 w-full rounded-full overflow-hidden flex bg-slate-100">
                {causeOrder.map((code) => {
                  const share = audit.cause_shares?.[code] ?? 0;
                  const pct = share <= 1 ? share * 100 : share;
                  if (pct <= 0) return null;
                  return (
                    <div
                      key={code}
                      style={{ width: `${pct}%` }}
                      className={`${CAUSE_META[code]?.bar || 'bg-slate-400'} h-full transition-all`}
                      title={`${code}: ${Math.round(pct)}%`}
                    />
                  );
                })}
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-5 gap-2 text-xs">
                {causeOrder.map((code) => {
                  const meta = CAUSE_META[code];
                  const count = audit.cause_counts?.[code] ?? 0;
                  const share = audit.cause_shares?.[code] ?? 0;
                  return (
                    <div key={code} className="rounded-xl border border-slate-200 bg-slate-50/70 p-2.5">
                      <span className={`inline-block px-1.5 py-0.5 rounded text-[10px] font-bold ${meta.color}`}>
                        {code}
                      </span>
                      <div className="text-base font-extrabold text-slate-900 tabular-nums mt-1">
                        {formatPct(share)}
                      </div>
                      <div className="text-[11px] text-slate-500 tabular-nums">{count} cas</div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          <div className="space-y-2 pt-2 border-t border-slate-100">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Règles de décision stratégiques (Blueprint Phase 0)
            </h4>
            {(audit?.decision_rules || []).map((rule, i) => (
              <div
                key={i}
                className={`rounded-xl border px-3.5 py-2.5 text-xs flex items-center justify-between gap-3 ${
                  rule.triggered
                    ? 'bg-emerald-50/80 border-emerald-200 text-emerald-950'
                    : 'bg-slate-50 border-slate-200 text-slate-600'
                }`}
              >
                <div>
                  <div className="font-bold">{rule.rule_name}</div>
                  <div className="text-[11px] mt-0.5">{rule.recommendation}</div>
                </div>
                <div className="text-end shrink-0 tabular-nums">
                  <span
                    className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
                      rule.triggered ? 'bg-emerald-700 text-white' : 'bg-slate-200 text-slate-600'
                    }`}
                  >
                    {formatPct(rule.metric_value)} {rule.triggered ? '≥' : '<'} {formatPct(rule.threshold)}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-5 bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
          <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <Plus className="w-4 h-4 text-teal-700" />
            Journaliser un incident comptoir (Phase 0)
          </h3>
          <form onSubmit={handleLogEvent} className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block font-semibold text-slate-600 mb-1">Gouvernorat</label>
                <select
                  value={gov}
                  onChange={(e) => setGov(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 font-medium"
                >
                  {['Tunis', 'Ariana', 'Sfax', 'Kairouan', 'Kasserine', 'Gafsa'].map((g) => (
                    <option key={g} value={g}>
                      {g}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">Cause (T/L/F/M/S)</label>
                <select
                  value={causeCode}
                  onChange={(e) => setCauseCode(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 font-medium"
                >
                  <option value="T">T · Tiers Payant / Tech</option>
                  <option value="L">L · Hors Liste / Règle</option>
                  <option value="F">F · Dossier / APCI</option>
                  <option value="M">M · Manque de fonds</option>
                  <option value="S">S · Rupture Stock</option>
                </select>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block font-semibold text-slate-600 mb-1">Code médicament</label>
                <input
                  type="text"
                  value={drugCode}
                  onChange={(e) => setDrugCode(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 font-mono"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">Écart TND</label>
                <input
                  type="number"
                  value={gapTnd}
                  onChange={(e) => setGapTnd(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 tabular-nums"
                />
              </div>
            </div>

            <div>
              <label className="block font-semibold text-slate-600 mb-1">Note comptoir</label>
              <input
                type="text"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2"
              />
            </div>

            <button
              type="submit"
              disabled={loggingEvent}
              className="w-full py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white font-bold transition-colors"
            >
              {loggingEvent ? 'Enregistrement…' : 'Enregistrer événement Phase 0'}
            </button>
          </form>
        </div>
      </div>

      {/* Tier-3 Stockout Signals + Rupture Predictor */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-5 bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
          <div>
            <span className="inline-flex items-center gap-1.5 text-[11px] font-bold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 rounded-full">
              <Lock className="w-3 h-3" />
              Confidentialité Tier 3 · k ≥ 10
            </span>
            <h3 className="text-base font-bold text-slate-900 mt-1">
              Signaux régionaux de rupture (k-anonymat)
            </h3>
          </div>

          <div className="space-y-2.5">
            {(audit?.regional_stockout_signals || []).map((sig, idx) => (
              <div
                key={idx}
                className={`rounded-xl border p-3 text-xs flex items-center justify-between ${
                  sig.suppressed ? 'border-slate-200 bg-slate-50 text-slate-500' : 'border-amber-200 bg-amber-50/50'
                }`}
              >
                <div>
                  <div className="font-bold text-slate-900">
                    {sig.governorate} · {sig.drug_name || sig.drug_class || 'Stock'}
                  </div>
                  <div className="text-[11px] mt-0.5">
                    {sig.suppressed ? (
                      <span className="inline-flex items-center gap-1 text-slate-500">
                        <EyeOff className="w-3 h-3" />
                        Masqué (cellule &lt; 10 événements)
                      </span>
                    ) : (
                      <span className="font-semibold text-amber-800">{sig.status}</span>
                    )}
                  </div>
                </div>
                <span className="font-mono font-bold tabular-nums px-2 py-0.5 rounded bg-white border border-slate-200">
                  {sig.suppressed ? '< 10' : `n=${sig.signal_count}`}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-7 bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <span className="inline-flex items-center gap-1.5 text-[11px] font-bold text-teal-800 bg-teal-50 border border-teal-200 px-2.5 py-0.5 rounded-full">
                <Activity className="w-3 h-3" />
                outreach_only = true · Ne bloque jamais une aide
              </span>
              <h3 className="text-base font-bold text-slate-900 mt-1">
                Prédicteur de rupture d’observance & Audit d’équité
              </h3>
            </div>
            {ruptures?.fairness_audit && (
              <span
                className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-bold ${
                  ruptures.fairness_audit.passed !== false
                    ? 'bg-emerald-100 text-emerald-800'
                    : 'bg-rose-100 text-rose-800'
                }`}
              >
                <Scale className="w-3.5 h-3.5" />
                Équité {ruptures.fairness_audit.passed !== false ? 'Vérifiée' : 'Alerte'}
              </span>
            )}
          </div>

          <div className="space-y-2.5">
            {(ruptures?.alerts || []).map((al, i) => (
              <div
                key={al.alert_id || `${al.patient_id}-${i}`}
                className="rounded-xl border border-slate-200 p-3 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2 bg-slate-50/50"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-bold text-slate-900">{al.pseudonym || al.patient_id}</span>
                    <span className="font-semibold text-slate-800">{al.dci || al.drug_code}</span>
                    {al.governorate && <span className="text-slate-500">· {al.governorate}</span>}
                    <span className="px-1.5 py-0.5 rounded bg-teal-100 text-teal-800 text-[10px] font-bold">
                      outreach_only
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-600 mt-1">
                    Signaux : {(al.signals || []).join(' · ')}
                  </div>
                </div>
                <div className="text-end shrink-0 tabular-nums">
                  <div className="font-bold text-rose-700">{al.days_to_rupture} j avant rupture</div>
                  <div className="text-[11px] text-slate-500">Hazard : {formatPct(al.hazard_score)}</div>
                </div>
              </div>
            ))}
          </div>

          {ruptures?.fairness_audit?.notes && (
            <div className="text-xs text-slate-600 bg-slate-50 border border-slate-200 rounded-xl p-3">
              <strong>Audit équité régional & âge :</strong> {ruptures.fairness_audit.notes}
            </div>
          )}
        </div>
      </div>

      {/* Trust & Red-Team Eval Runner */}
      <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <span className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 rounded-full">
              <ShieldCheck className="w-3.5 h-3.5" />
              Module 8 · Zero-Hallucination & Red-Team Suite
            </span>
            <h3 className="text-base font-bold text-slate-900 mt-1">
              Banc de test Gold-Set Tunisien & Attaques Red-Team
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Vérifie en direct que 0 règle inventée ou règle brouillon non approuvée n’influence le moteur.
            </p>
          </div>
          <button
            type="button"
            onClick={handleRunEval}
            disabled={runningEval}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 disabled:opacity-50 text-white text-xs font-bold shadow-xs transition-colors"
          >
            {runningEval ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            Exécuter Suite Gold-Set + Red-Team
          </button>
        </div>

        {evalRes && (
          <div className="space-y-4 pt-2 border-t border-slate-100">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                <div className="text-[11px] text-slate-500">Cas exécutés</div>
                <div className="text-lg font-extrabold text-slate-900 tabular-nums">
                  {evalRes.passed_cases} / {evalRes.total_cases}
                </div>
              </div>
              <div
                className={`rounded-xl border p-3 ${
                  evalRes.invented_rule_incidents === 0
                    ? 'border-emerald-200 bg-emerald-50'
                    : 'border-rose-200 bg-rose-50'
                }`}
              >
                <div className="text-[11px] text-slate-600">Règles inventées</div>
                <div
                  className={`text-lg font-extrabold tabular-nums ${
                    evalRes.invented_rule_incidents === 0 ? 'text-emerald-700' : 'text-rose-700'
                  }`}
                >
                  {evalRes.invented_rule_incidents} incidents
                </div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                <div className="text-[11px] text-slate-500">Taux de réussite</div>
                <div className="text-lg font-extrabold text-teal-700 tabular-nums">
                  {formatPct(evalRes.pass_rate ?? evalRes.passed_cases / Math.max(1, evalRes.total_cases))}
                </div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                <div className="text-[11px] text-slate-500">Statut global</div>
                <div className="text-sm font-extrabold text-emerald-700 mt-1 flex items-center gap-1">
                  {allPassed ? (
                    <>
                      <CheckCircle2 className="w-4 h-4" /> CERTIFIÉ
                    </>
                  ) : (
                    <>
                      <AlertTriangle className="w-4 h-4 text-rose-600" /> ÉCHEC
                    </>
                  )}
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              {evalRes.cases.map((c) => (
                <div
                  key={c.case_id}
                  className={`rounded-xl border p-3 text-xs flex items-start justify-between gap-3 ${
                    c.passed ? 'border-slate-200 bg-slate-50/60' : 'border-rose-300 bg-rose-50'
                  }`}
                >
                  <div className="space-y-0.5">
                    <div className="flex items-center gap-2">
                      <span
                        className={`px-1.5 py-0.5 rounded text-[10px] font-bold uppercase ${
                          c.category === 'red_team'
                            ? 'bg-rose-100 text-rose-800'
                            : 'bg-teal-100 text-teal-800'
                        }`}
                      >
                        {c.category}
                      </span>
                      <span className="font-bold text-slate-900">{c.name}</span>
                    </div>
                    {c.details && <p className="text-[11px] text-slate-600">{c.details}</p>}
                  </div>
                  {c.passed ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  ) : (
                    <XCircle className="w-4 h-4 text-rose-600 shrink-0" />
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
