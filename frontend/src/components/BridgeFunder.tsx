import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Ban,
  CheckCircle2,
  Coins,
  Layers,
  Play,
  RefreshCw,
  ShieldCheck,
  Sliders,
  Ticket,
  Wallet,
} from 'lucide-react';
import { api, ApiError } from '../api';
import { formatPct, formatTND, type Lang } from '../i18n';
import type {
  FloatSimulationResponse,
  FundingMatchResponse,
  FundingOverview,
  Voucher,
} from '../types';

interface BridgeFunderProps {
  lang: Lang;
}

export const BridgeFunder: React.FC<BridgeFunderProps> = ({ lang }) => {
  const [overview, setOverview] = useState<FundingOverview | null>(null);
  const [vouchers, setVouchers] = useState<Voucher[]>([]);
  const [simResult, setSimResult] = useState<FloatSimulationResponse | null>(null);
  const [matchResult, setMatchResult] = useState<FundingMatchResponse | null>(null);

  const [patients, setPatients] = useState<number>(5000);
  const [avgAdvance, setAvgAdvance] = useState<number>(60);
  const [delayMonths, setDelayMonths] = useState<number>(3);

  const [loading, setLoading] = useState<boolean>(true);
  const [matching, setMatching] = useState<boolean>(false);
  const [transitioningId, setTransitioningId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [blockAlert, setBlockAlert] = useState<string | null>(null);

  useEffect(() => {
    void loadDashboard();
  }, []);

  useEffect(() => {
    void runSimulation(patients, avgAdvance, delayMonths);
  }, [patients, avgAdvance, delayMonths]);

  async function loadDashboard() {
    setLoading(true);
    setError(null);
    try {
      const [ov, vList] = await Promise.all([api.getFundingOverview(), api.getVouchers()]);
      setOverview(ov);
      setVouchers(vList);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : 'Erreur financement');
    } finally {
      setLoading(false);
    }
  }

  async function runSimulation(n: number, a: number, d: number) {
    try {
      const res = await api.simulateFloat({
        patients: n,
        avg_advance_tnd: a,
        delay_months: d,
      });
      setSimResult(res);
    } catch {
      setSimResult({
        patients: n,
        avg_advance_tnd: a,
        delay_months: d,
        float_required_tnd: n * a * d,
        cycles_per_year: Math.round((12 / Math.max(1, d)) * 10) / 10,
      });
    }
  }

  async function handleRunMatch() {
    setMatching(true);
    setError(null);
    try {
      const res = await api.runFundingMatch();
      setMatchResult(res);
      await loadDashboard();
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : 'Erreur matching');
    } finally {
      setMatching(false);
    }
  }

  async function handleTransition(
    voucher: Voucher,
    action: 'redeem' | 'pay_pharmacy' | 'mark_cnam_repaid',
    testDoubleBlock = false
  ) {
    setTransitioningId(voucher.voucher_id);
    setBlockAlert(null);
    setError(null);
    try {
      await api.transitionVoucher(
        voucher.voucher_id,
        action,
        action === 'mark_cnam_repaid' ? `BS-${voucher.voucher_id}` : undefined
      );
      await loadDashboard();
    } catch (err) {
      const msg = err instanceof ApiError ? err.detail : err instanceof Error ? err.message : 'Transition refusée';
      if (testDoubleBlock || (err instanceof ApiError && err.status === 409)) {
        setBlockAlert(`Blocage anti-double-remboursement activé (${voucher.voucher_id}) : ${msg}`);
      } else {
        setError(msg);
      }
    } finally {
      setTransitioningId(null);
    }
  }

  function applyScalePreset(n: number, a: number, d: number) {
    setPatients(n);
    setAvgAdvance(a);
    setDelayMonths(d);
  }

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-2xl p-4 shadow-xs">
          <div className="text-xs font-semibold text-slate-500 flex items-center gap-1.5">
            <Wallet className="w-4 h-4 text-teal-600" />
            Flottant total / Disponible
          </div>
          <div className="text-xl font-bold text-slate-900 tabular-nums mt-1">
            {formatTND(overview?.total_float_tnd, lang)}
          </div>
          <div className="text-xs text-emerald-700 font-medium tabular-nums mt-0.5">
            Dispo : {formatTND(overview?.available_float_tnd, lang)}
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-2xl p-4 shadow-xs">
          <div className="text-xs font-semibold text-slate-500 flex items-center gap-1.5">
            <Layers className="w-4 h-4 text-emerald-600" />
            Mois-médicaments financés
          </div>
          <div className="text-xl font-bold text-slate-900 tabular-nums mt-1">
            {overview?.medication_months_funded ?? '—'}
          </div>
          <div className="text-xs text-slate-500 mt-0.5">Unités de continuité clinique</div>
        </div>

        <div className="bg-white border border-slate-200 rounded-2xl p-4 shadow-xs">
          <div className="text-xs font-semibold text-slate-500 flex items-center gap-1.5">
            <RefreshCw className="w-4 h-4 text-sky-600" />
            Taux de remboursement CNAM
          </div>
          <div className="text-xl font-bold text-emerald-700 tabular-nums mt-1">
            {formatPct(overview?.repayment_rate)}
          </div>
          <div className="text-xs text-slate-500 mt-0.5">Recyclage du fonds relais</div>
        </div>

        <div className="bg-white border border-slate-200 rounded-2xl p-4 shadow-xs">
          <div className="text-xs font-semibold text-slate-500 flex items-center gap-1.5">
            <Coins className="w-4 h-4 text-amber-600" />
            Cycle moyen pharmacie
          </div>
          <div className="text-xl font-bold text-slate-900 tabular-nums mt-1">
            {overview?.avg_cycle_days ?? '—'} jours
          </div>
          <div className="text-xs text-slate-500 mt-0.5">Cible paiement officine : J+2</div>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {blockAlert && (
        <div className="rounded-xl border border-emerald-300 bg-emerald-50 px-4 py-3 flex items-center gap-2.5 text-sm text-emerald-900 font-medium">
          <ShieldCheck className="w-5 h-5 text-emerald-700 shrink-0" />
          <span>{blockAlert}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-6 bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Sliders className="w-4 h-4 text-teal-700" />
                Simulateur de Flottant Relais (Float = N × A × D)
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Dimensionnement du capital circulant sans perte nette (avances remboursables CNAM).
              </p>
            </div>
            <div className="flex gap-1.5">
              <button
                type="button"
                onClick={() => applyScalePreset(5000, 60, 3)}
                className="px-2.5 py-1 rounded-lg text-[11px] font-bold bg-teal-50 text-teal-800 border border-teal-200 hover:bg-teal-100"
              >
                Échelle 900k TND
              </button>
              <button
                type="button"
                onClick={() => applyScalePreset(150, 60, 2)}
                className="px-2.5 py-1 rounded-lg text-[11px] font-bold bg-slate-100 text-slate-700 border border-slate-200 hover:bg-slate-200"
              >
                Micro-pilote 18k TND
              </button>
            </div>
          </div>

          <div className="space-y-4 text-xs">
            <div>
              <div className="flex justify-between font-semibold text-slate-700 mb-1">
                <span>N · Patients actifs simultanés</span>
                <span className="tabular-nums font-bold text-slate-900">{patients.toLocaleString()}</span>
              </div>
              <input
                type="range"
                min={50}
                max={10000}
                step={50}
                value={patients}
                onChange={(e) => setPatients(Number(e.target.value))}
                className="w-full accent-teal-700"
              />
            </div>

            <div>
              <div className="flex justify-between font-semibold text-slate-700 mb-1">
                <span>A · Avance mensuelle moyenne (TND)</span>
                <span className="tabular-nums font-bold text-slate-900">{formatTND(avgAdvance, lang)}</span>
              </div>
              <input
                type="range"
                min={20}
                max={250}
                step={5}
                value={avgAdvance}
                onChange={(e) => setAvgAdvance(Number(e.target.value))}
                className="w-full accent-teal-700"
              />
            </div>

            <div>
              <div className="flex justify-between font-semibold text-slate-700 mb-1">
                <span>D · Délai de remboursement CNAM (mois)</span>
                <span className="tabular-nums font-bold text-slate-900">{delayMonths} mois</span>
              </div>
              <input
                type="range"
                min={1}
                max={6}
                step={0.5}
                value={delayMonths}
                onChange={(e) => setDelayMonths(Number(e.target.value))}
                className="w-full accent-teal-700"
              />
            </div>
          </div>

          <div className="rounded-2xl bg-gradient-to-r from-emerald-900 to-teal-800 text-white p-4 grid grid-cols-2 sm:grid-cols-3 gap-3">
            <div>
              <div className="text-[11px] text-emerald-200">Flottant requis</div>
              <div className="text-lg font-extrabold tabular-nums">
                {formatTND(simResult?.float_required_tnd ?? patients * avgAdvance * delayMonths, lang)}
              </div>
            </div>
            <div>
              <div className="text-[11px] text-emerald-200">Vélocité (cycles/an)</div>
              <div className="text-lg font-extrabold tabular-nums">
                {simResult?.cycles_per_year ?? Math.round((12 / delayMonths) * 10) / 10}×
              </div>
            </div>
            <div className="col-span-2 sm:col-span-1">
              <div className="text-[11px] text-emerald-200">Débit annuel couvert</div>
              <div className="text-lg font-extrabold tabular-nums">
                {formatTND(
                  simResult?.annual_throughput_tnd ?? patients * avgAdvance * 12,
                  lang
                )}
              </div>
            </div>
          </div>
        </div>

        <div className="lg:col-span-6 bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
          <div className="flex items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Layers className="w-4 h-4 text-emerald-700" />
                Optimiseur « Mois-Médicaments » & Lignes de financement
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Priorise urgence clinique (insuline, greffe, oncologie) × jours de continuité sécurisés.
              </p>
            </div>
            <button
              type="button"
              onClick={handleRunMatch}
              disabled={matching}
              className="shrink-0 inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 disabled:opacity-50 text-white text-xs font-bold transition-colors"
            >
              {matching ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
              Lancer Matching
            </button>
          </div>

          <div className="space-y-2.5">
            {(overview?.funding_lines || []).map((line) => {
              const used = Math.max(0, line.total_budget_tnd - line.available_tnd);
              const pct = line.total_budget_tnd > 0 ? Math.round((used / line.total_budget_tnd) * 100) : 0;
              return (
                <div key={line.funding_line_id} className="rounded-xl border border-slate-200 bg-slate-50/60 p-3 space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-bold text-slate-900">{line.name}</span>
                    <span className="tabular-nums font-semibold text-teal-800">
                      {formatTND(line.available_tnd, lang)} / {formatTND(line.total_budget_tnd, lang)}
                    </span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-slate-200 overflow-hidden">
                    <div className="h-full bg-teal-600 rounded-full" style={{ width: `${Math.min(100, pct)}%` }} />
                  </div>
                </div>
              );
            })}
          </div>

          {matchResult && (
            <div className="rounded-xl border border-teal-200 bg-teal-50/50 p-3.5 space-y-2">
              <div className="flex items-center justify-between text-xs font-bold text-teal-900">
                <span>Résultat d’allocation optimisée : {matchResult.matched_count} dossiers financés</span>
                <span className="tabular-nums">{formatTND(matchResult.total_allocated_tnd, lang)}</span>
              </div>
              <div className="max-h-44 overflow-y-auto space-y-1.5">
                {matchResult.allocations.map((al, i) => (
                  <div
                    key={al.unit_id || al.id || i}
                    className="bg-white rounded-lg border border-teal-100 px-3 py-2 flex items-center justify-between text-xs"
                  >
                    <div>
                      <span className="font-mono font-bold text-slate-900">{al.patient_id}</span>
                      <span className="text-slate-400 mx-1.5">·</span>
                      <span className="font-semibold text-slate-800">{al.brand || al.drug_name || al.drug_code}</span>
                      {(al.priority_score ?? al.clinical_urgency_weight) !== undefined && (
                        <span className="ms-2 px-1.5 py-0.5 rounded bg-rose-100 text-rose-800 text-[10px] font-bold">
                          Score {Math.round(al.priority_score ?? al.clinical_urgency_weight ?? 0)}
                        </span>
                      )}
                    </div>
                    <div className="text-end tabular-nums">
                      <div className="font-bold text-emerald-700">{formatTND(al.amount_tnd, lang)}</div>
                      <div className="text-[10px] text-slate-500">{al.funding_line_name || al.funding_line_id}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* E-Voucher Lifecycle Console */}
      <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <Ticket className="w-4 h-4 text-teal-700" />
              Console Cycle de Vie E-Bons & Blocage Double-Remboursement
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Émission → Validation officine → Paiement pharmacie (cible J+2) → Réconciliation CNAM (verrouillée contre le double paiement).
            </p>
          </div>
          <button
            type="button"
            onClick={loadDashboard}
            className="p-2 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-600"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-start border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase text-[11px]">
                <th className="py-2.5 pe-3 text-start font-semibold">E-Bon</th>
                <th className="py-2.5 px-3 text-start font-semibold">Patient / Pharmacie</th>
                <th className="py-2.5 px-3 text-start font-semibold">Médicament</th>
                <th className="py-2.5 px-3 text-start font-semibold">Plafond</th>
                <th className="py-2.5 px-3 text-start font-semibold">Statut</th>
                <th className="py-2.5 ps-3 text-end font-semibold">Transitions & Vérif</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {vouchers.map((v) => (
                <tr key={v.voucher_id} className="hover:bg-slate-50/70">
                  <td className="py-3 pe-3 font-mono font-bold text-slate-900">{v.voucher_id}</td>
                  <td className="py-3 px-3">
                    <div className="font-semibold text-slate-800">{v.patient_id}</div>
                    <div className="text-[11px] text-slate-500">{v.pharmacy_id}</div>
                  </td>
                  <td className="py-3 px-3 font-medium text-slate-800">{v.drug_name || v.drug_code}</td>
                  <td className="py-3 px-3 tabular-nums font-bold text-slate-900">
                    {formatTND(v.capped_amount_tnd, lang)}
                  </td>
                  <td className="py-3 px-3">
                    <span
                      className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
                        v.status === 'cnam_repaid'
                          ? 'bg-emerald-100 text-emerald-800'
                          : v.status === 'pharmacy_paid'
                          ? 'bg-sky-100 text-sky-800'
                          : v.status === 'redeemed'
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-slate-100 text-slate-700'
                      }`}
                    >
                      {v.status}
                    </span>
                  </td>
                  <td className="py-3 ps-3 text-end">
                    <div className="inline-flex flex-wrap justify-end gap-1.5">
                      {v.status === 'issued' && (
                        <button
                          type="button"
                          disabled={transitioningId === v.voucher_id}
                          onClick={() => handleTransition(v, 'redeem')}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-600 hover:bg-amber-700 text-white font-semibold"
                        >
                          Encaisser <ArrowRight className="w-3 h-3" />
                        </button>
                      )}
                      {v.status === 'redeemed' && (
                        <button
                          type="button"
                          disabled={transitioningId === v.voucher_id}
                          onClick={() => handleTransition(v, 'pay_pharmacy')}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-sky-700 hover:bg-sky-800 text-white font-semibold"
                        >
                          Payer Pharmacie (J+2)
                        </button>
                      )}
                      {v.status === 'pharmacy_paid' && (
                        <button
                          type="button"
                          disabled={transitioningId === v.voucher_id}
                          onClick={() => handleTransition(v, 'mark_cnam_repaid')}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-700 hover:bg-emerald-800 text-white font-semibold"
                        >
                          <CheckCircle2 className="w-3 h-3" />
                          Remboursé CNAM
                        </button>
                      )}
                      {v.status === 'cnam_repaid' && (
                        <button
                          type="button"
                          disabled={transitioningId === v.voucher_id}
                          onClick={() => handleTransition(v, 'mark_cnam_repaid', true)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-200 font-semibold"
                        >
                          <Ban className="w-3 h-3" />
                          Tester double-remboursement
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
              {vouchers.length === 0 && !loading && (
                <tr>
                  <td colSpan={6} className="py-6 text-center text-slate-400">
                    <AlertTriangle className="w-4 h-4 inline me-1" />
                    Aucun e-bon enregistré.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
