import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  BadgeCheck,
  Calendar,
  CheckCircle2,
  ClipboardList,
  FileCheck2,
  GitBranch,
  History,
  Plus,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  X,
} from 'lucide-react';
import { api, ApiError } from '../api';
import { formatPct, formatTND, type Lang } from '../i18n';
import type { GapAlert, ProgramRule, TimelineEvent } from '../types';

interface CuratorConsoleProps {
  lang: Lang;
}

const CURATORS = [
  'Dr. Amira Ben Salah (Pharmacienne Curatrice)',
  'Nadia Trabelsi (Assistante Sociale CNAM)',
  'Dr. Karim Gharbi (Médecin Conseil)',
];

export const CuratorConsole: React.FC<CuratorConsoleProps> = ({ lang }) => {
  const [asOfDate, setAsOfDate] = useState<string>('2026-11-15');
  const [includeDrafts, setIncludeDrafts] = useState<boolean>(true);
  const [rules, setRules] = useState<ProgramRule[]>([]);
  const [timeline, setTimeline] = useState<TimelineEvent[]>([]);
  const [gaps, setGaps] = useState<GapAlert[]>([]);
  const [curatorName, setCuratorName] = useState<string>(CURATORS[0]);

  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [approvingId, setApprovingId] = useState<string | null>(null);

  const [showProposeForm, setShowProposeForm] = useState<boolean>(false);
  const [draftTitle, setDraftTitle] = useState<string>('');
  const [draftProgram, setDraftProgram] = useState<string>('CNAM Extension Couverture');
  const [draftPathway, setDraftPathway] = useState<string>('A_ENTITLEMENT');
  const [draftDescription, setDraftDescription] = useState<string>('');
  const [draftValidFrom, setDraftValidFrom] = useState<string>('2026-12-01');
  const [draftSource, setDraftSource] = useState<string>('Circulaire CNAM / Ministère de la Santé');
  const [submittingDraft, setSubmittingDraft] = useState<boolean>(false);

  const [selectedGap, setSelectedGap] = useState<GapAlert | null>(null);

  useEffect(() => {
    void loadAll(asOfDate, includeDrafts);
  }, [asOfDate, includeDrafts]);

  async function loadAll(dateVal: string, drafts: boolean) {
    setLoading(true);
    setError(null);
    try {
      const [rulesRes, timelineRes, gapsRes] = await Promise.all([
        api.getRules(dateVal, drafts),
        api.getTimeline(),
        api.getApciGaps(),
      ]);
      setRules(rulesRes);
      setTimeline(timelineRes);
      setGaps(gapsRes);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : 'Erreur chargement console');
    } finally {
      setLoading(false);
    }
  }

  async function handleApproveRule(ruleId: string) {
    setApprovingId(ruleId);
    setError(null);
    try {
      await api.approveRule(ruleId, curatorName);
      await loadAll(asOfDate, includeDrafts);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : 'Erreur approbation');
    } finally {
      setApprovingId(null);
    }
  }

  async function handleProposeDraft(e: React.FormEvent) {
    e.preventDefault();
    if (!draftTitle.trim() || !draftDescription.trim()) return;
    setSubmittingDraft(true);
    setError(null);
    try {
      await api.proposeRule({
        title: draftTitle.trim(),
        program_name: draftProgram.trim() || 'Programme CNAM',
        pathway_type: draftPathway,
        description: draftDescription.trim(),
        valid_from: draftValidFrom,
        source_name: draftSource.trim() || 'Notice officielle',
        source_url: 'https://www.cnam.nat.tn',
      });
      setDraftTitle('');
      setDraftDescription('');
      setShowProposeForm(false);
      await loadAll(asOfDate, true);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : 'Erreur proposition règle');
    } finally {
      setSubmittingDraft(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
              <GitBranch className="w-3.5 h-3.5" />
              Graphe de connaissances versionné · Human-in-the-Loop
            </span>
            <h2 className="text-xl font-bold text-slate-900 mt-1">
              {lang === 'ar'
                ? 'قاعدة القواعد الزمنية وإدارة المشرفين'
                : lang === 'derja'
                ? 'القواعد الزمنية ومراقبة فجوات APCI'
                : 'Graphe de Règles (Time-Travel) & Console Curateur'}
            </h2>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-xl">
              <button
                type="button"
                onClick={() => setAsOfDate('2026-10-15')}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors tabular-nums ${
                  asOfDate === '2026-10-15'
                    ? 'bg-emerald-700 text-white shadow-xs'
                    : 'text-slate-700 hover:bg-white'
                }`}
              >
                2026-10-15 (Avant suspension)
              </button>
              <button
                type="button"
                onClick={() => setAsOfDate('2026-11-15')}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors tabular-nums ${
                  asOfDate === '2026-11-15'
                    ? 'bg-rose-700 text-white shadow-xs'
                    : 'text-slate-700 hover:bg-white'
                }`}
              >
                2026-11-15 (Post 1er Nov)
              </button>
            </div>

            <div className="flex items-center gap-2 bg-slate-50 border border-slate-200 rounded-xl px-3 py-1.5">
              <Calendar className="w-4 h-4 text-teal-600" />
              <input
                type="date"
                value={asOfDate}
                onChange={(e) => setAsOfDate(e.target.value)}
                className="bg-transparent text-xs font-semibold text-slate-800 focus:outline-none tabular-nums"
              />
            </div>

            <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 cursor-pointer">
              <input
                type="checkbox"
                checked={includeDrafts}
                onChange={(e) => setIncludeDrafts(e.target.checked)}
                className="rounded text-teal-600 focus:ring-teal-500"
              />
              Afficher brouillons (drafts)
            </label>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-3 border-t border-slate-100">
          <div className="flex items-center gap-2 text-xs">
            <span className="font-semibold text-slate-500">Curateur actif :</span>
            <select
              value={curatorName}
              onChange={(e) => setCuratorName(e.target.value)}
              className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 font-semibold text-slate-800 focus:outline-none"
            >
              {CURATORS.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            onClick={() => setShowProposeForm((v) => !v)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold transition-colors"
          >
            <Plus className="w-4 h-4" />
            Proposer une règle (Draft)
          </button>
        </div>

        {showProposeForm && (
          <form
            onSubmit={handleProposeDraft}
            className="rounded-2xl border border-amber-200 bg-amber-50/50 p-4 space-y-3"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-amber-900 flex items-center gap-1.5">
                <AlertCircle className="w-4 h-4 text-amber-600" />
                Nouveau brouillon (isolé du moteur tant qu’un curateur n’a pas signé)
              </span>
              <button
                type="button"
                onClick={() => setShowProposeForm(false)}
                className="text-slate-500 hover:text-slate-700"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
              <input
                type="text"
                required
                value={draftTitle}
                onChange={(e) => setDraftTitle(e.target.value)}
                placeholder="Titre de la règle (ex: Plafond insuline CNAM 2026)"
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 focus:outline-none focus:border-teal-500"
              />
              <select
                value={draftPathway}
                onChange={(e) => setDraftPathway(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 focus:outline-none"
              >
                <option value="A_ENTITLEMENT">Voie A · Droits / APCI</option>
                <option value="B_BRIDGE">Voie B · Fonds Relais</option>
                <option value="C_LOWER_PRICE">Voie C · Générique / Fractionnement</option>
                <option value="D_FUND_GAP">Voie D · Programme Accès / Aide</option>
                <option value="E_ROUTE_AROUND">Voie E · Rupture / Orientation</option>
              </select>
              <input
                type="date"
                value={draftValidFrom}
                onChange={(e) => setDraftValidFrom(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 tabular-nums focus:outline-none"
              />
              <input
                type="text"
                value={draftProgram}
                onChange={(e) => setDraftProgram(e.target.value)}
                placeholder="Nom du programme (ex: CNAM Officine)"
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 focus:outline-none"
              />
              <input
                type="text"
                value={draftSource}
                onChange={(e) => setDraftSource(e.target.value)}
                placeholder="Source officielle (JORT / Circulaire CNAM)"
                className="md:col-span-2 rounded-xl border border-slate-200 bg-white px-3 py-2 focus:outline-none"
              />
              <textarea
                rows={2}
                required
                value={draftDescription}
                onChange={(e) => setDraftDescription(e.target.value)}
                placeholder="Description précise de la règle et critères déterministes…"
                className="md:col-span-3 rounded-xl border border-slate-200 bg-white px-3 py-2 focus:outline-none"
              />
            </div>
            <div className="flex justify-end">
              <button
                type="submit"
                disabled={submittingDraft}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-bold"
              >
                {submittingDraft ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Plus className="w-3.5 h-3.5" />}
                Enregistrer en brouillon
              </button>
            </div>
          </form>
        )}
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-8 bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <FileCheck2 className="w-4 h-4 text-teal-700" />
              Règles actives à la date {asOfDate} ({rules.length})
            </h3>
            {loading && <RefreshCw className="w-4 h-4 animate-spin text-teal-600" />}
          </div>

          <div className="space-y-3">
            {rules.map((rule) => {
              const isDraft = rule.status === 'draft';
              const isApproved = rule.status === 'approved';
              return (
                <div
                  key={rule.rule_id}
                  className={`rounded-xl border p-4 transition-colors ${
                    isDraft ? 'border-amber-300 bg-amber-50/40' : 'border-slate-200 bg-slate-50/40'
                  }`}
                >
                  <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-[11px] font-bold px-2 py-0.5 rounded bg-slate-200 text-slate-700">
                          {rule.rule_id}
                        </span>
                        <h4 className="text-sm font-bold text-slate-900">{rule.title}</h4>
                        <span
                          className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
                            isApproved
                              ? 'bg-emerald-100 text-emerald-800'
                              : isDraft
                              ? 'bg-amber-100 text-amber-800'
                              : 'bg-slate-200 text-slate-600'
                          }`}
                        >
                          {isApproved ? 'Approuvée' : isDraft ? 'Brouillon (Non active)' : rule.status}
                        </span>
                      </div>
                      <p className="text-xs text-slate-600 leading-relaxed">{rule.description}</p>
                      <div className="flex flex-wrap items-center gap-3 pt-1 text-[11px] text-slate-500 tabular-nums">
                        <span>Source : <strong className="text-slate-700">{rule.source_name}</strong></span>
                        <span>valid_from : <strong>{rule.valid_from}</strong></span>
                        <span>valid_to : <strong>{rule.valid_to || 'En cours'}</strong></span>
                        {rule.curator_approved_by && (
                          <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold">
                            <BadgeCheck className="w-3.5 h-3.5" />
                            {rule.curator_approved_by}
                          </span>
                        )}
                      </div>
                    </div>

                    {isDraft && (
                      <button
                        type="button"
                        onClick={() => handleApproveRule(rule.rule_id)}
                        disabled={approvingId === rule.rule_id}
                        className="shrink-0 inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-bold transition-colors"
                      >
                        {approvingId === rule.rule_id ? (
                          <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                        ) : (
                          <CheckCircle2 className="w-3.5 h-3.5" />
                        )}
                        Approuver (Curateur)
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="lg:col-span-4 bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
          <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <History className="w-4 h-4 text-teal-700" />
            Chronologie réglementaire (2025–2026)
          </h3>
          <div className="relative ps-4 border-s-2 border-teal-200 space-y-4">
            {timeline.map((ev, idx) => (
              <div key={ev.milestone_id || idx} className="relative">
                <div className="absolute -start-[21px] top-1 w-2.5 h-2.5 rounded-full bg-teal-600 ring-4 ring-white" />
                <div className="text-[11px] font-bold text-teal-700 tabular-nums">{ev.date}</div>
                <div className="text-xs font-bold text-slate-900 mt-0.5">{ev.title}</div>
                <p className="text-xs text-slate-600 mt-0.5 leading-relaxed">{ev.summary}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Entitlement-Gap Detector Table */}
      <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <div>
            <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-amber-600" />
              Détecteur d’écarts de droits (APCI probables non déposés)
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Patients chroniques ayant consenti dont les renouvellements montrent un ticket modérateur sans code APCI actif (sur les 24 affections).
            </p>
          </div>
          <span className="text-xs font-semibold px-3 py-1 rounded-full bg-amber-100 text-amber-900">
            {gaps.length} dossiers détectés
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-start border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 uppercase text-[11px]">
                <th className="py-2.5 pe-3 text-start font-semibold">Patient</th>
                <th className="py-2.5 px-3 text-start font-semibold">Affection APCI probable</th>
                <th className="py-2.5 px-3 text-start font-semibold">Confiance</th>
                <th className="py-2.5 px-3 text-start font-semibold">Économie annuelle est.</th>
                <th className="py-2.5 px-3 text-start font-semibold">Consentement</th>
                <th className="py-2.5 ps-3 text-end font-semibold">Checklist Médecin</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {gaps.map((g) => (
                <tr key={g.alert_id || g.patient_id} className="hover:bg-slate-50/70">
                  <td className="py-3 pe-3">
                    <div className="font-mono font-bold text-slate-900">{g.pseudonym || g.patient_id}</div>
                    {g.governorate && <div className="text-[11px] text-slate-500">{g.governorate}</div>}
                  </td>
                  <td className="py-3 px-3">
                    <span className="inline-flex items-center gap-1.5 font-semibold text-slate-900">
                      <span className="px-1.5 py-0.5 rounded bg-teal-100 text-teal-800 font-mono text-[11px]">
                        {g.inferred_apci_code}
                      </span>
                      {g.inferred_condition_name}
                    </span>
                  </td>
                  <td className="py-3 px-3 tabular-nums font-bold text-emerald-700">
                    {formatPct(g.confidence)}
                  </td>
                  <td className="py-3 px-3 tabular-nums font-bold text-slate-900">
                    {formatTND(g.estimated_annual_savings_tnd, lang)} / an
                  </td>
                  <td className="py-3 px-3">
                    {g.consent_verified ? (
                      <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold">
                        <CheckCircle2 className="w-3.5 h-3.5" /> Loi 2004-63 OK
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-amber-700 font-semibold">
                        <ShieldAlert className="w-3.5 h-3.5" /> À recueillir
                      </span>
                    )}
                  </td>
                  <td className="py-3 ps-3 text-end">
                    <button
                      type="button"
                      onClick={() => setSelectedGap(g)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-teal-700 hover:bg-teal-800 text-white font-semibold"
                    >
                      <ClipboardList className="w-3.5 h-3.5" />
                      Checklist 1 page
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* 1-Page Doctor-Ready APCI Checklist Modal */}
      {selectedGap && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4">
          <div className="bg-white rounded-2xl max-w-xl w-full p-6 shadow-2xl border border-slate-200 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-start justify-between gap-4 border-b border-slate-200 pb-3">
              <div>
                <span className="text-[11px] font-bold uppercase tracking-wider text-teal-700">
                  Dossier Médecin Traitant · {selectedGap.inferred_apci_code}
                </span>
                <h3 className="text-lg font-bold text-slate-900 mt-0.5">
                  Demande APCI — {selectedGap.inferred_condition_name}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setSelectedGap(null)}
                className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-500"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="bg-slate-50 rounded-xl p-3 border border-slate-200/70">
                <div className="text-slate-500">Patient (Pseudonyme)</div>
                <div className="font-mono font-bold text-slate-900 mt-0.5">
                  {selectedGap.pseudonym || selectedGap.patient_id}
                </div>
              </div>
              <div className="bg-emerald-50 rounded-xl p-3 border border-emerald-200/70">
                <div className="text-emerald-700">Gain patient estimé</div>
                <div className="font-bold text-emerald-900 tabular-nums mt-0.5">
                  {formatTND(selectedGap.estimated_annual_savings_tnd, lang)} / an
                </div>
              </div>
            </div>

            {selectedGap.doctor_checklist && selectedGap.doctor_checklist.length > 0 && (
              <div>
                <h4 className="text-xs font-bold text-slate-900 mb-2">
                  Checklist prête pour le médecin traitant (1 page) :
                </h4>
                <ul className="space-y-1.5 text-xs text-slate-700">
                  {selectedGap.doctor_checklist.map((item, i) => (
                    <li key={i} className="flex items-start gap-2">
                      <CheckCircle2 className="w-3.5 h-3.5 text-teal-600 shrink-0 mt-0.5" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <div className="flex justify-end pt-2 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setSelectedGap(null)}
                className="px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800"
              >
                Fermer l’aperçu
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
