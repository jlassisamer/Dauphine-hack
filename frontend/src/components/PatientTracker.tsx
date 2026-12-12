import React, { useEffect, useState } from 'react';
import {
  Check,
  CheckCheck,
  Clock,
  Lock,
  MessageCircle,
  QrCode,
  RefreshCw,
  Send,
  ShieldCheck,
  Smartphone,
  Ticket,
  UserCheck,
} from 'lucide-react';
import { api, ApiError } from '../api';
import { formatTND, type Lang } from '../i18n';
import type { PatientTrackerResponse, TrackerMessage } from '../types';

interface PatientTrackerProps {
  lang: Lang;
}

const SAMPLE_PATIENTS = [
  { id: 'PAT-TN-001', label: 'PAT-TN-001 · Diabète / Tiers Payant' },
  { id: 'PAT-TN-002', label: 'PAT-TN-002 · Écart APCI détecté' },
  { id: 'PAT-TN-003', label: 'PAT-TN-003 · Oncologie hors liste' },
  { id: 'PAT-TN-004', label: 'PAT-TN-004 · Risque rupture adhérence' },
  { id: 'PAT-TN-005', label: 'PAT-TN-005 · Rupture Kasserine' },
];

export const PatientTracker: React.FC<PatientTrackerProps> = ({ lang }) => {
  const [patientId, setPatientId] = useState<string>('PAT-TN-001');
  const [msgLang, setMsgLang] = useState<Lang>(lang);
  const [tracker, setTracker] = useState<PatientTrackerResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [updatingConsent, setUpdatingConsent] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [replyInput, setReplyInput] = useState<string>('');
  const [sendingMessage, setSendingMessage] = useState<boolean>(false);

  useEffect(() => {
    setMsgLang(lang);
  }, [lang]);

  useEffect(() => {
    void loadTracker(patientId);
  }, [patientId]);

  async function loadTracker(id: string) {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getPatientTracker(id);
      setTracker(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : 'Erreur chargement patient');
    } finally {
      setLoading(false);
    }
  }

  async function toggleConsent() {
    if (!tracker) return;
    setUpdatingConsent(true);
    setError(null);
    try {
      const nextGranted = !tracker.consent_granted;
      const updated = await api.updatePatientConsent(tracker.patient_id, {
        granted: nextGranted,
        consent_granted: nextGranted,
        purpose: 'apci_gap_and_reminders',
      });
      setTracker(updated);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : 'Erreur consentement');
    } finally {
      setUpdatingConsent(false);
    }
  }

  async function handleSendMessage(e: React.FormEvent) {
    e.preventDefault();
    if (!replyInput.trim()) return;
    setSendingMessage(true);
    setError(null);
    try {
      await api.sendPatientMessage(patientId, { text: replyInput.trim(), language: msgLang });
      setReplyInput('');
      await loadTracker(patientId);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : 'Agent indisponible');
    } finally {
      setSendingMessage(false);
    }
    /* Legacy simulated reply intentionally removed. It must never execute. 
    const now = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const userMsg: TrackerMessage = {
      id: `local-${Date.now()}`,
      sender: 'patient',
      channel: 'WhatsApp',
      timestamp: now,
      text: replyInput.trim(),
    };
    const autoBotText =
      msgLang === 'ar'
        ? 'تم استلام رسالتك. تذكير: لديك مهلة 60 يوماً لإيداع ملف الاسترجاع لدى الصندوق الوطني للتأمين على المرض (CNAM).'
        : msgLang === 'derja'
        ? 'وصلنا ميساجك! ثبت في كود البون متاعك وعندك 60 يوم باش تصب ورقة الاسترجاع في الكنام.'
        : 'Message reçu ! Votre bon Sanad est actif et votre rappel de dépôt CNAM (60 jours) reste programmé.';

    const botMsg: TrackerMessage = {
      id: `bot-${Date.now() + 1}`,
      sender: 'sanad',
      channel: 'WhatsApp',
      timestamp: now,
      text: autoBotText,
    };
    setLocalReplies((prev) => [...prev, userMsg, botMsg]);
    setReplyInput('');
    */
  }

  function getLocalizedMessageText(m: TrackerMessage): string {
    if (msgLang === 'derja' && m.text_derja) return m.text_derja;
    if (msgLang === 'ar' && m.text_ar) return m.text_ar;
    if (msgLang === 'fr' && m.text_fr) return m.text_fr;
    return m.text || m.text_derja || m.text_fr || m.text_ar || '';
  }

  const allMessages = tracker?.messages || [];
  const primaryVoucher = tracker?.vouchers?.[0];
  const daysRemaining =
    primaryVoucher?.days_remaining_to_file ?? tracker?.filing_countdown_days ?? 45;
  const pctElapsed = Math.min(100, Math.max(0, Math.round(((60 - daysRemaining) / 60) * 100)));

  return (
    <div className="space-y-6">
      <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-xs flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-teal-50 text-teal-700 border border-teal-200">
            <Smartphone className="w-3.5 h-3.5" />
            WhatsApp / SMS · Loi Organique 2004-63
          </span>
          <h2 className="text-xl font-bold text-slate-900 mt-1">
            {lang === 'ar'
              ? 'مساعد المريض ومرافق العائلة'
              : lang === 'derja'
              ? 'تطبيق المريض والعائلة (واتساب / SMS)'
              : 'Suivi Patient & Aidant'}
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            aria-label="Patient"
            value={patientId}
            onChange={(e) => setPatientId(e.target.value)}
            className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm font-semibold text-slate-800 focus:outline-none focus:border-teal-500"
          >
            {SAMPLE_PATIENTS.map((p) => (
              <option key={p.id} value={p.id}>
                {p.label}
              </option>
            ))}
          </select>

          <div className="flex rounded-xl border border-slate-200 bg-slate-50 p-1 text-xs font-semibold">
            {(['derja', 'ar', 'fr'] as Lang[]).map((l) => (
              <button
                key={l}
                type="button"
                onClick={() => setMsgLang(l)}
                className={`px-2.5 py-1 rounded-lg transition-colors ${
                  msgLang === l ? 'bg-emerald-700 text-white' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {l === 'derja' ? 'Derja' : l === 'ar' ? 'العربية' : 'FR'}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => loadTracker(patientId)}
            className="p-2 rounded-xl border border-slate-200 hover:bg-slate-50 text-slate-600"
            title="Actualiser"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-6 space-y-5">
          {/* Explicit Consent Ledger */}
          <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <Lock className="w-4 h-4 text-emerald-700" />
                  Registre de Consentement Explicite (Loi 2004-63)
                </h3>
                <p className="text-xs text-slate-500 mt-1">
                  Pseudonyme : <span className="font-mono font-semibold text-slate-700">{tracker?.pseudonym || tracker?.patient_id || patientId}</span>
                  {tracker?.governorate ? ` · ${tracker.governorate}` : ''}
                  {tracker?.regime ? ` · ${tracker.regime}` : ''}
                </p>
              </div>
              <button
                type="button"
                onClick={toggleConsent}
                disabled={updatingConsent || loading}
                className={`px-3.5 py-2 rounded-xl text-xs font-bold transition-colors inline-flex items-center gap-1.5 ${
                  tracker?.consent_granted
                    ? 'bg-emerald-100 text-emerald-800 hover:bg-emerald-200 border border-emerald-300'
                    : 'bg-amber-100 text-amber-900 hover:bg-amber-200 border border-amber-300'
                }`}
              >
                <UserCheck className="w-3.5 h-3.5" />
                {tracker?.consent_granted ? 'Consentement ACTIF' : 'Consentement NON DONNÉ'}
              </button>
            </div>

            <div className="rounded-xl bg-slate-50 border border-slate-200/80 p-3 text-xs space-y-1.5">
              <div className="flex justify-between">
                <span className="text-slate-500">Horodatage preuve :</span>
                <span className="font-mono text-slate-800">
                  {tracker?.consent_timestamp ||
                    tracker?.consent_ledger?.[tracker.consent_ledger.length - 1]?.granted_at ||
                    'En attente de validation patient'}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Base légale :</span>
                <span className="font-medium text-slate-800">
                  {tracker?.consent_law_reference || 'Loi Organique n°2004-63 (INPDP Tunisie)'}
                </span>
              </div>
            </div>
          </div>

          {/* 60-Day CNAM Filing Window Countdown */}
          <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <Clock className="w-4 h-4 text-amber-600" />
                Compte à rebours dépôt CNAM (fenêtre 60 jours)
              </h3>
              <span
                className={`px-2.5 py-0.5 rounded-full text-xs font-bold tabular-nums ${
                  daysRemaining <= 15
                    ? 'bg-rose-100 text-rose-800'
                    : 'bg-emerald-100 text-emerald-800'
                }`}
              >
                {daysRemaining} jours restants
              </span>
            </div>
            <div className="w-full h-3 rounded-full bg-slate-100 overflow-hidden">
              <div
                className={`h-full rounded-full transition-all ${
                  daysRemaining <= 15 ? 'bg-rose-500' : 'bg-emerald-600'
                }`}
                style={{ width: `${Math.max(8, 100 - pctElapsed)}%` }}
              />
            </div>
            <p className="text-xs text-slate-600">
              {msgLang === 'ar'
                ? `متبقي ${daysRemaining} يوماً لإيداع بطاقة الاسترجاع (BS) مع الفاتورة لدى مركز الكنام.`
                : msgLang === 'derja'
                ? `مازالولك ${daysRemaining} يوم باش تصبّ ورقة الكنام (BS) والفاتورة الأصلية قبل ما يفوت الأجل.`
                : `Il reste ${daysRemaining} jours sur le délai légal de 60 jours pour déposer le BS CNAM + vignette originale.`}
            </p>
          </div>

          {/* E-Voucher Pickup Card */}
          <div className="bg-gradient-to-br from-emerald-900 via-teal-900 to-slate-900 text-white rounded-2xl p-5 shadow-md space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-300">
                  <Ticket className="w-3.5 h-3.5" />
                  Sanad E-Voucher · Retrait Pharmacie
                </div>
                <h4 className="text-lg font-bold mt-1">
                  {primaryVoucher
                    ? primaryVoucher.drug_name || primaryVoucher.drug_code
                    : 'Aucun e-bon actif pour ce patient'}
                </h4>
                <p className="text-xs text-emerald-100/80 mt-0.5">
                  {primaryVoucher
                    ? `Plafond autorisé : ${formatTND(primaryVoucher.capped_amount_tnd, lang)} · Statut : ${primaryVoucher.status}`
                    : 'Émettez un e-bon depuis le Copilote Comptoir pour l’afficher ici.'}
                </p>
              </div>

              <div className="bg-white text-slate-900 p-2.5 rounded-xl shrink-0 flex flex-col items-center">
                <QrCode className="w-12 h-12 text-slate-900" />
                <span className="font-mono text-[10px] font-bold mt-1">
                  {primaryVoucher?.pickup_code || primaryVoucher?.voucher_id || 'SND-QR-00'}
                </span>
              </div>
            </div>

            {primaryVoucher && (
              <div className="grid grid-cols-3 gap-2 pt-3 border-t border-white/15 text-xs">
                <div>
                  <div className="text-emerald-200/70">Pharmacie</div>
                  <div className="font-semibold">{primaryVoucher.pharmacy_id}</div>
                </div>
                <div>
                  <div className="text-emerald-200/70">Plafond</div>
                  <div className="font-semibold tabular-nums">
                    {formatTND(primaryVoucher.capped_amount_tnd, lang)}
                  </div>
                </div>
                <div>
                  <div className="text-emerald-200/70">Sécurité</div>
                  <div className="font-semibold inline-flex items-center gap-1">
                    <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
                    Anti-double
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Right: Patient Support Agent */}
        <div className="lg:col-span-6 flex justify-center">
          <div className="w-full max-w-md bg-slate-900 rounded-[2.2rem] p-3 shadow-xl border-4 border-slate-800">
            <div className="bg-[#efeae2] rounded-[1.7rem] overflow-hidden flex flex-col h-[560px]">
              <div className="bg-emerald-800 text-white px-4 py-3 flex items-center justify-between">
                <div className="flex items-center gap-2.5">
                  <div className="w-9 h-9 rounded-full bg-emerald-600 flex items-center justify-center font-bold text-sm">
                    سند
                  </div>
                  <div>
                    <div className="text-sm font-bold leading-tight">Sanad · سند Care</div>
                    <div className="text-[11px] text-emerald-200">
                      {msgLang === 'ar' ? 'مساعد رقمي موثق' : msgLang === 'derja' ? 'معاونك الصحي · متصل' : 'Assistant officinal vérifié'}
                    </div>
                  </div>
                </div>
                <MessageCircle className="w-4 h-4 text-emerald-200" />
              </div>

              <div
                dir={msgLang === 'ar' || msgLang === 'derja' ? 'rtl' : 'ltr'}
                className="flex-1 overflow-y-auto p-3.5 space-y-3"
              >
                {allMessages.length === 0 && !loading && (
                  <div className="text-center text-xs text-slate-500 py-8">
                    Aucun message pour ce patient.
                  </div>
                )}
                {allMessages.map((m, idx) => {
                  const isPatient = m.sender === 'patient' || m.sender === 'user';
                  return (
                    <div
                      key={m.id || idx}
                      className={`flex ${isPatient ? 'justify-end' : 'justify-start'}`}
                    >
                      <div
                        className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-xs shadow-xs leading-relaxed ${
                          isPatient
                            ? 'bg-emerald-100 text-slate-900 rounded-ee-sm'
                            : 'bg-white text-slate-800 rounded-es-sm'
                        }`}
                      >
                        <div className="whitespace-pre-line">{getLocalizedMessageText(m)}</div>
                        <div className="flex items-center justify-end gap-1 mt-1 text-[10px] text-slate-400">
                          <span>{m.timestamp || '09:30'}</span>
                          {isPatient ? (
                            <CheckCheck className="w-3 h-3 text-sky-600" />
                          ) : (
                            <Check className="w-3 h-3 text-emerald-600" />
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>

              <form
                onSubmit={handleSendMessage}
                className="bg-slate-100 p-2.5 flex items-center gap-2 border-t border-slate-200"
              >
                <input
                  type="text"
                  value={replyInput}
                  onChange={(e) => setReplyInput(e.target.value)}
                  placeholder={
                    msgLang === 'ar'
                      ? 'اكتب رد المريض هنا...'
                      : msgLang === 'derja'
                      ? 'جاوب بالدارجة...'
                      : 'Écrire au support Sanad…'
                  }
                  className="flex-1 bg-white rounded-full px-3.5 py-2 text-xs text-slate-800 border border-slate-200 focus:outline-none focus:border-teal-500"
                />
                <button
                  type="submit"
                  disabled={sendingMessage || !replyInput.trim()}
                  className="p-2 rounded-full bg-emerald-700 hover:bg-emerald-800 text-white transition-colors"
                >
                  <Send className="w-3.5 h-3.5" />
                </button>
              </form>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
