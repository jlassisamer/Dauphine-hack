import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  BadgeCheck,
  BookOpen,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  FileText,
  HelpCircle,
  MapPin,
  Mic,
  Pill,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Ticket,
  X,
} from 'lucide-react';
import { api, ApiError } from '../api';
import { formatPct, formatTND, type Lang } from '../i18n';
import type {
  AdaptiveQuestion,
  CopilotParseResponse,
  EligibilityEvaluateResponse,
  Medication,
  PathwayOption,
  Pharmacy,
  Voucher,
} from '../types';

interface CounterCopilotProps {
  lang: Lang;
  onVoucherIssued?: (voucher: Voucher) => void;
}

interface PresetScenario {
  id: string;
  label: Record<Lang, string>;
  badge: string;
  text: string;
  language: Lang;
  pharmacyHint?: string;
  defaults: {
    regime: string;
    apci_active: boolean;
    apci_codes: string[];
    income_band: string;
    tiers_payant_active?: boolean;
  };
}

const PRESETS: PresetScenario[] = [
  {
    id: 'insulin-suspended',
    label: {
      fr: 'Insuline Lantus + Glucophage — Tiers Payant suspendu',
      derja: 'أنسولين لانتوس + غلوكوفاج — الدفع المؤجل موقوف',
      ar: 'أنسولين لانتوس + غلوكوفاج — تعليق الطرف الدافع',
    },
    badge: 'Tiers Payant OFF',
    text: 'Ordonnance: Insuline Lantus 100 UI/ml stylo + Glucophage 1000mg comprimés. Patient diabétique type 2, pharmacie tiers payant suspendu.',
    language: 'fr',
    pharmacyHint: 'Tunis',
    defaults: {
      regime: 'cnam_filiere_privee',
      apci_active: true,
      apci_codes: ['APCI-01'],
      income_band: 'low',
      tiers_payant_active: false,
    },
  },
  {
    id: 'oncology-imatinib',
    label: {
      fr: 'Oncologie hors nomenclature — Glivec (Imatinib)',
      derja: 'دواء سرطان خارج القائمة — جليفيك (إيماتينيب)',
      ar: 'دواء أورام خارج القائمة — غليفيك (إيماتينيب)',
    },
    badge: 'Hors CNAM',
    text: 'Glivec 400mg Imatinib pour leucémie myéloïde chronique, médicament hors nomenclature CNAM, coût très élevé.',
    language: 'fr',
    defaults: {
      regime: 'cnam_filiere_privee',
      apci_active: true,
      apci_codes: ['APCI-07'],
      income_band: 'low',
      tiers_payant_active: false,
    },
  },
  {
    id: 'stockout-kasserine',
    label: {
      fr: 'Rupture Ventoline à Kasserine',
      derja: 'فانتولين مقطوع في القصرين',
      ar: 'انقطاع دواء فانتولين في القصرين',
    },
    badge: 'Rupture Stock',
    text: 'Ventoline 100mcg aérosol introuvable en officine à Kasserine, besoin urgent asthme.',
    language: 'fr',
    pharmacyHint: 'Kasserine',
    defaults: {
      regime: 'cnam_filiere_privee',
      apci_active: false,
      apci_codes: [],
      income_band: 'low',
    },
  },
  {
    id: 'derja-voice',
    label: {
      fr: 'Note vocale Derja : « دواء السكر غالي »',
      derja: 'رسالة صوتية: دواء السكر غالي برشا',
      ar: 'تسجيل صوتي بالدارجة: دواء السكر غالي',
    },
    badge: 'Derja Voice',
    text: 'دواء السكر غالي برشا، لانتوس وغلوكوفاج، عندي بطاقة علاج وما عنديش فلوس الكل اليوم في الفرمسي.',
    language: 'derja',
    defaults: {
      regime: 'cnam_filiere_privee',
      apci_active: false,
      apci_codes: [],
      income_band: 'low',
      tiers_payant_active: false,
    },
  },
];

const REGIMES = [
  { value: 'cnam_filiere_privee', label: { fr: 'CNAM Filière Privée', derja: 'كنام قطاع خاص', ar: 'الكنام - قطاع خاص' } },
  { value: 'cnam_filiere_publique', label: { fr: 'CNAM Filière Publique', derja: 'كنام قطاع عام', ar: 'الكنام - قطاع عام' } },
  { value: 'cnam_remboursement', label: { fr: 'CNAM Remboursement (BS)', derja: 'كنام استرجاع (BS)', ar: 'الكنام - استرجاع' } },
  { value: 'amg1', label: { fr: 'AMG1 (Assistance Gratuite)', derja: 'بطاقة علاج مجاني AMG1', ar: 'علاج مجاني AMG1' } },
  { value: 'amg2', label: { fr: 'AMG2 (Tarif réduit)', derja: 'بطاقة علاج مخفض AMG2', ar: 'علاج منخفض التعريفة AMG2' } },
  { value: 'uninsured', label: { fr: 'Sans couverture', derja: 'بدون تغطية', ar: 'بدون تغطية' } },
];

const INCOME_BANDS = [
  { value: 'low', label: { fr: 'Modeste / Vulnérable (< 600 TND)', derja: 'محدود (< 600 د)', ar: 'محدود الدخل (< 600 د.ت)' } },
  { value: 'middle', label: { fr: 'Moyen (600–1500 TND)', derja: 'متوسط (600–1500 د)', ar: 'متوسط الدخل' } },
  { value: 'higher', label: { fr: 'Supérieur (> 1500 TND)', derja: 'مرتفع (> 1500 د)', ar: 'دخل مرتفع' } },
];

function pathwayBadgeStyle(code: string): { letter: string; border: string; pill: string } {
  if (code.startsWith('A')) return { letter: 'A', border: 'border-emerald-200', pill: 'bg-emerald-600 text-white' };
  if (code.startsWith('B')) return { letter: 'B', border: 'border-teal-200', pill: 'bg-teal-600 text-white' };
  if (code.startsWith('C')) return { letter: 'C', border: 'border-sky-200', pill: 'bg-sky-600 text-white' };
  if (code.startsWith('D')) return { letter: 'D', border: 'border-indigo-200', pill: 'bg-indigo-600 text-white' };
  return { letter: 'E', border: 'border-amber-200', pill: 'bg-amber-600 text-white' };
}

function getQuestionPrompt(q: AdaptiveQuestion, lang: Lang): string {
  if (lang === 'ar' && q.prompt_ar) return q.prompt_ar;
  if (lang === 'derja' && q.prompt_derja) return q.prompt_derja;
  return q.prompt_fr || q.prompt_derja || q.prompt_ar;
}

export const CounterCopilot: React.FC<CounterCopilotProps> = ({ lang, onVoucherIssued }) => {
  const [pharmacies, setPharmacies] = useState<Pharmacy[]>([]);
  const [medications, setMedications] = useState<Medication[]>([]);
  const [pharmacyId, setPharmacyId] = useState<string>('');
  const [inputText, setInputText] = useState<string>(PRESETS[0].text);
  const [inputLang, setInputLang] = useState<Lang>('fr');
  const [asOfDate, setAsOfDate] = useState<string>('2026-11-15');
  const [patientId, setPatientId] = useState<string>('PAT-001');

  // 5 adaptive counter questions
  const [regime, setRegime] = useState<string>('cnam_filiere_privee');
  const [apciActive, setApciActive] = useState<boolean>(true);
  const [apciCodes, setApciCodes] = useState<string[]>(['APCI-01']);
  const [tiersPayantActive, setTiersPayantActive] = useState<boolean>(false);
  const [incomeBand, setIncomeBand] = useState<string>('low');
  const [selectedDrugCodes, setSelectedDrugCodes] = useState<string[]>([]);

  const [parseResult, setParseResult] = useState<CopilotParseResponse | null>(null);
  const [evalResult, setEvalResult] = useState<EligibilityEvaluateResponse | null>(null);
  const [loadingCatalog, setLoadingCatalog] = useState<boolean>(true);
  const [parsing, setParsing] = useState<boolean>(false);
  const [evaluating, setEvaluating] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [voiceSimActive, setVoiceSimActive] = useState<boolean>(false);

  // Action drawer state
  const [drawerOpen, setDrawerOpen] = useState<boolean>(false);
  const [activePathway, setActivePathway] = useState<PathwayOption | null>(null);
  const [issuingVoucher, setIssuingVoucher] = useState<boolean>(false);
  const [issuedVoucher, setIssuedVoucher] = useState<Voucher | null>(null);
  const [voucherError, setVoucherError] = useState<string | null>(null);

  const selectedPharmacy = useMemo(
    () => pharmacies.find((p) => p.pharmacy_id === pharmacyId) || pharmacies[0],
    [pharmacies, pharmacyId]
  );

  const medByCode = useMemo(() => {
    const map: Record<string, Medication> = {};
    for (const m of medications) map[m.drug_code] = m;
    return map;
  }, [medications]);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        setLoadingCatalog(true);
        const [phList, medList] = await Promise.all([api.getPharmacies(), api.getMedications()]);
        if (!active) return;
        setPharmacies(phList);
        setMedications(medList);
        if (phList.length > 0) {
          const initialPh = phList[0];
          setPharmacyId(initialPh.pharmacy_id);
          setTiersPayantActive(initialPh.tiers_payant_active);
        }
      } catch (err) {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Erreur de chargement du catalogue');
      } finally {
        if (active) setLoadingCatalog(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!pharmacyId) return;
    void runParseAndEvaluate(inputText, inputLang, pharmacyId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pharmacyId]);

  useEffect(() => {
    if (!pharmacyId || selectedDrugCodes.length === 0) return;
    void runEvaluateOnly(selectedDrugCodes);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [regime, apciActive, tiersPayantActive, incomeBand, asOfDate, apciCodes.join(','), selectedDrugCodes.join(',')]);

  async function runParseAndEvaluate(text: string, reqLang: Lang, phId: string) {
    if (!text.trim() || !phId) return;
    setError(null);
    setParsing(true);
    try {
      const parsed = await api.parseCopilot({
        text,
        language: reqLang,
        pharmacy_id: phId,
      });
      setParseResult(parsed);
      const codes =
        parsed.drug_codes && parsed.drug_codes.length > 0
          ? parsed.drug_codes
          : (parsed.parsed_lines || [])
              .map((l) => l.drug_code)
              .filter((c): c is string => Boolean(c));
      setSelectedDrugCodes(codes);
      if (codes.length > 0) {
        await runEvaluateOnly(codes, phId);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : 'Erreur parse');
    } finally {
      setParsing(false);
    }
  }

  async function runEvaluateOnly(codes: string[], phId = pharmacyId) {
    if (!phId || codes.length === 0) return;
    setEvaluating(true);
    setError(null);
    try {
      const evaluated = await api.evaluateEligibility({
        patient_id: patientId || null,
        regime,
        apci_active: apciActive,
        apci_codes: apciActive ? apciCodes : [],
        tiers_payant_active: tiersPayantActive,
        income_band: incomeBand,
        drug_codes: codes,
        pharmacy_id: phId,
        as_of_date: asOfDate,
      });
      setEvalResult(evaluated);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : 'Erreur évaluation');
    } finally {
      setEvaluating(false);
    }
  }

  function applyPreset(preset: PresetScenario) {
    setInputText(preset.text);
    setInputLang(preset.language);
    setRegime(preset.defaults.regime);
    setApciActive(preset.defaults.apci_active);
    setApciCodes(preset.defaults.apci_codes);
    setIncomeBand(preset.defaults.income_band);

    let targetPh = pharmacyId;
    if (preset.pharmacyHint && pharmacies.length > 0) {
      const match = pharmacies.find((p) =>
        p.governorate.toLowerCase().includes(preset.pharmacyHint!.toLowerCase())
      );
      if (match) {
        targetPh = match.pharmacy_id;
        setPharmacyId(match.pharmacy_id);
        setTiersPayantActive(
          preset.defaults.tiers_payant_active !== undefined
            ? preset.defaults.tiers_payant_active
            : match.tiers_payant_active
        );
      }
    } else if (preset.defaults.tiers_payant_active !== undefined) {
      setTiersPayantActive(preset.defaults.tiers_payant_active);
    }
    void runParseAndEvaluate(preset.text, preset.language, targetPh);
  }

  function handleVoiceSim() {
    setVoiceSimActive(true);
    const derjaVoice =
      'السلامة، أمي مريضة بالسكر والضغط، الدكتور كتبلها لانتوس وأملور، الفرمسي قال الدفع المؤجل موقوف والكل يجي غالي برشا.';
    setInputLang('derja');
    setInputText(derjaVoice);
    setTimeout(() => {
      setVoiceSimActive(false);
      if (pharmacyId) {
        void runParseAndEvaluate(derjaVoice, 'derja', pharmacyId);
      }
    }, 550);
  }

  function toggleDrugCode(code: string) {
    setSelectedDrugCodes((prev) =>
      prev.includes(code) ? prev.filter((c) => c !== code) : [...prev, code]
    );
  }

  function openActionDrawer(pathway: PathwayOption) {
    setActivePathway(pathway);
    setIssuedVoucher(null);
    setVoucherError(null);
    setDrawerOpen(true);
  }

  async function handleIssueVoucher() {
    if (!activePathway || selectedDrugCodes.length === 0 || !pharmacyId) return;
    setIssuingVoucher(true);
    setVoucherError(null);
    try {
      const cap =
        activePathway.reimbursable_tnd > 0 ? activePathway.reimbursable_tnd : activePathway.cost_today_tnd;
      const voucher = await api.issueVoucher({
        patient_id: patientId || 'PAT-001',
        pharmacy_id: pharmacyId,
        drug_code: selectedDrugCodes[0],
        capped_amount_tnd: Math.max(10, Math.round((cap || 60) * 100) / 100),
      });
      setIssuedVoucher(voucher);
      onVoucherIssued?.(voucher);
    } catch (err) {
      setVoucherError(err instanceof ApiError ? err.detail : err instanceof Error ? err.message : 'Erreur émission');
    } finally {
      setIssuingVoucher(false);
    }
  }

  function applyAdaptiveAnswer(factKey: string, value: string) {
    const low = value.toLowerCase();
    if (factKey === 'regime') setRegime(value);
    if (factKey === 'apci_active') setApciActive(low === 'true' || low === 'oui' || low === 'yes');
    if (factKey === 'tiers_payant_active') setTiersPayantActive(low === 'true' || low === 'oui' || low === 'yes');
    if (factKey === 'income_band') setIncomeBand(value);
  }

  const headerTitle =
    lang === 'ar'
      ? 'مساعد الصيدلي السريع (60 ثانية)'
      : lang === 'derja'
      ? 'معاون الفرمسيان (60 ثانية في الكونتوار)'
      : 'Copilote Comptoir · Workflow 60 secondes';

  const prefilledEntries = evalResult?.prefilled_forms ? Object.entries(evalResult.prefilled_forms) : [];

  return (
    <div className="space-y-6">
      {/* Top Bar: Presets + Pharmacy Selector */}
      <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                <Sparkles className="w-3.5 h-3.5" />
                Tier 0–1 · Neuro-Symbolic
              </span>
              <span className="text-xs text-slate-500">
                {evalResult?.data_tier || 'Tier 1 (Counter Session - Pseudonymous)'}
              </span>
            </div>
            <h2 className="text-xl font-bold text-slate-900 mt-1">{headerTitle}</h2>
          </div>

          {/* Pharmacy & Date Picker */}
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-2 bg-slate-50 border border-slate-200 rounded-xl px-3 py-2">
              <MapPin className="w-4 h-4 text-teal-600 shrink-0" />
              <select
                aria-label="Pharmacy"
                value={pharmacyId}
                onChange={(e) => {
                  const id = e.target.value;
                  setPharmacyId(id);
                  const ph = pharmacies.find((p) => p.pharmacy_id === id);
                  if (ph) setTiersPayantActive(ph.tiers_payant_active);
                }}
                disabled={loadingCatalog}
                className="bg-transparent text-sm font-medium text-slate-800 focus:outline-none"
              >
                {pharmacies.map((ph) => (
                  <option key={ph.pharmacy_id} value={ph.pharmacy_id}>
                    {ph.name} ({ph.governorate})
                  </option>
                ))}
              </select>
              {selectedPharmacy && (
                <span
                  className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-xs font-semibold ${
                    selectedPharmacy.tiers_payant_active
                      ? 'bg-emerald-100 text-emerald-800'
                      : 'bg-rose-100 text-rose-800'
                  }`}
                >
                  {selectedPharmacy.tiers_payant_active ? 'Tiers Payant ON' : 'Tiers Payant OFF'}
                </span>
              )}
            </div>

            <div className="flex items-center gap-1.5 bg-slate-50 border border-slate-200 rounded-xl px-3 py-2">
              <Clock className="w-4 h-4 text-slate-500" />
              <input
                type="date"
                value={asOfDate}
                onChange={(e) => setAsOfDate(e.target.value)}
                className="bg-transparent text-xs font-medium text-slate-700 focus:outline-none tabular-nums"
              />
              <button
                type="button"
                onClick={() => setAsOfDate(asOfDate === '2026-10-15' ? '2026-11-15' : '2026-10-15')}
                className="text-[11px] font-semibold text-teal-700 hover:underline ms-1"
                title="Basculer avant / après suspension du 1er Nov 2026"
              >
                {asOfDate === '2026-10-15' ? '→ 15/11' : '→ 15/10'}
              </button>
            </div>
          </div>
        </div>

        {/* Realistic Tunisian Preset Scenarios */}
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
            {lang === 'ar'
              ? 'سيناريوهات تونسية جاهزة للاختبار'
              : lang === 'derja'
              ? 'حالات واقعية في الصيدلية التونسية'
              : 'Scénarios réalistes au comptoir tunisien'}
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-2.5">
            {PRESETS.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => applyPreset(p)}
                className="text-start p-3 rounded-xl border border-slate-200 hover:border-teal-400 hover:bg-teal-50/40 transition-all group"
              >
                <div className="flex items-center justify-between gap-2 mb-1">
                  <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 group-hover:bg-teal-100 group-hover:text-teal-800">
                    {p.badge}
                  </span>
                  <span className="text-[11px] text-slate-400 uppercase">{p.language}</span>
                </div>
                <div className="text-xs font-semibold text-slate-800 leading-snug">
                  {p.label[lang]}
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* Custom Text / Derja Voice Input */}
        <div className="flex flex-col md:flex-row gap-3">
          <div className="flex-1 relative">
            <textarea
              rows={2}
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              placeholder={
                lang === 'ar'
                  ? 'أدخل الوصفة أو كلام المريض (دارجة / عربي / فرنسي)...'
                  : 'Collez l’ordonnance ou dictez en Derja / Arabe / Français…'
              }
              className="w-full rounded-xl border border-slate-200 bg-slate-50/70 px-4 py-2.5 text-sm text-slate-900 focus:bg-white focus:border-teal-500 focus:outline-none focus:ring-2 focus:ring-teal-500/20"
            />
          </div>
          <div className="flex md:flex-col gap-2 shrink-0">
            <button
              type="button"
              onClick={() => runParseAndEvaluate(inputText, inputLang, pharmacyId)}
              disabled={parsing || !pharmacyId}
              className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 disabled:opacity-50 text-white text-sm font-semibold shadow-xs transition-colors"
            >
              {parsing ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
              {lang === 'ar' ? 'تحليل وتوجيه' : lang === 'derja' ? 'حلّل وأعطيني الحل' : 'Analyser & Évaluer'}
            </button>
            <button
              type="button"
              onClick={handleVoiceSim}
              className={`inline-flex items-center justify-center gap-2 px-4 py-2 rounded-xl border text-xs font-semibold transition-colors ${
                voiceSimActive
                  ? 'bg-rose-50 border-rose-300 text-rose-700'
                  : 'bg-white border-slate-200 hover:bg-slate-50 text-slate-700'
              }`}
            >
              <Mic className={`w-3.5 h-3.5 ${voiceSimActive ? 'animate-pulse text-rose-600' : ''}`} />
              {voiceSimActive ? 'Écoute Derja…' : 'Simuler Vocal Derja'}
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 flex items-center justify-between gap-3 text-rose-800 text-sm">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => runParseAndEvaluate(inputText, inputLang, pharmacyId)}
            className="text-xs font-semibold underline"
          >
            Réessayer
          </button>
        </div>
      )}

      {/* Main 2-column workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Column (5 cols) */}
        <div className="lg:col-span-5 space-y-5">
          {/* Parsed Drug Lines & Cost Shock */}
          <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <Pill className="w-4 h-4 text-teal-600" />
                {lang === 'ar'
                  ? 'الأدوية المستخرجة وصدمة التكلفة'
                  : lang === 'derja'
                  ? 'الدوايات المطلوبة وتكلفة اليوم'
                  : 'Lignes détectées & Choc financier'}
              </h3>
              {parseResult?.cost_shock_detected && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold bg-rose-100 text-rose-700">
                  <ShieldAlert className="w-3.5 h-3.5" />
                  Cost-Shock
                </span>
              )}
            </div>

            {parseResult?.localized_summary && (
              <div className="rounded-xl bg-teal-50/70 border border-teal-200/70 p-3 text-xs text-teal-900 leading-relaxed">
                {parseResult.localized_summary}
              </div>
            )}

            <div className="space-y-2.5">
              {(parseResult?.parsed_lines || []).map((line, idx) => {
                const med = line.drug_code ? medByCode[line.drug_code] : undefined;
                const retail = line.retail_price_tnd ?? med?.retail_price_tnd;
                const refPrice = line.reference_price_tnd ?? med?.reference_price_tnd;
                return (
                  <div
                    key={`${line.drug_code || line.line_id || idx}`}
                    className="p-3 rounded-xl border border-slate-200 bg-slate-50/60 flex items-start justify-between gap-3"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-bold text-slate-900">
                          {line.brand || med?.brand || line.dci || line.raw_text || 'Médicament'}
                        </span>
                        {line.drug_code && (
                          <span className="text-[11px] font-mono px-1.5 py-0.5 rounded bg-slate-200/80 text-slate-700">
                            {line.drug_code}
                          </span>
                        )}
                      </div>
                      {(line.dci || med?.dci) && (
                        <div className="text-xs text-slate-500 mt-0.5">DCI : {line.dci || med?.dci}</div>
                      )}
                      {(line.cost_shock_reason || line.notes) && (
                        <div className="text-xs font-medium text-amber-700 mt-1">
                          {line.cost_shock_reason || line.notes}
                        </div>
                      )}
                    </div>
                    <div className="text-end shrink-0 tabular-nums">
                      <div className="text-sm font-bold text-slate-900">
                        {formatTND(retail, lang)}
                      </div>
                      {refPrice !== undefined && (
                        <div className="text-[11px] text-slate-500">
                          Réf: {formatTND(refPrice, lang)}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            {medications.length > 0 && (
              <div className="pt-2 border-t border-slate-100">
                <p className="text-[11px] font-semibold text-slate-500 mb-2">
                  Ajuster les molécules évaluées :
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {medications.slice(0, 8).map((m) => {
                    const active = selectedDrugCodes.includes(m.drug_code);
                    return (
                      <button
                        key={m.drug_code}
                        type="button"
                        onClick={() => toggleDrugCode(m.drug_code)}
                        className={`px-2.5 py-1 rounded-lg text-xs font-medium border transition-colors ${
                          active
                            ? 'bg-teal-700 text-white border-teal-700'
                            : 'bg-white text-slate-600 border-slate-200 hover:border-teal-300'
                        }`}
                      >
                        {m.brand}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          {/* Adaptive 5-Question Panel */}
          <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-xs space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <HelpCircle className="w-4 h-4 text-emerald-700" />
                {lang === 'ar'
                  ? 'الأسئلة التكيفية (5 كحد أقصى)'
                  : lang === 'derja'
                  ? '5 أسئلة سريعة للتثبت من الحقوق'
                  : 'Qualification adaptative (max 5 questions)'}
              </h3>
              {evaluating && <RefreshCw className="w-3.5 h-3.5 animate-spin text-teal-600" />}
            </div>

            {evalResult?.next_questions && evalResult.next_questions.length > 0 && (
              <div className="space-y-2">
                {evalResult.next_questions.slice(0, 3).map((q) => (
                  <div
                    key={q.question_id}
                    className="p-2.5 rounded-xl bg-amber-50/70 border border-amber-200/80 text-xs space-y-1.5"
                  >
                    <div className="font-semibold text-amber-950">{getQuestionPrompt(q, lang)}</div>
                    {q.options && q.options.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {q.options.map((opt, i) => (
                          <button
                            key={i}
                            type="button"
                            onClick={() => applyAdaptiveAnswer(q.fact_key, opt)}
                            className="px-2 py-0.5 rounded-md bg-white border border-amber-300 text-amber-900 hover:bg-amber-100 font-medium"
                          >
                            {opt}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div>
                <label className="block font-semibold text-slate-600 mb-1">1. Régime / Couverture</label>
                <select
                  value={regime}
                  onChange={(e) => setRegime(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-slate-800 font-medium focus:bg-white focus:border-teal-500 focus:outline-none"
                >
                  {REGIMES.map((r) => (
                    <option key={r.value} value={r.value}>
                      {r.label[lang]}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-semibold text-slate-600 mb-1">2. Tranche de revenu</label>
                <select
                  value={incomeBand}
                  onChange={(e) => setIncomeBand(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-slate-800 font-medium focus:bg-white focus:border-teal-500 focus:outline-none"
                >
                  {INCOME_BANDS.map((b) => (
                    <option key={b.value} value={b.value}>
                      {b.label[lang]}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-semibold text-slate-600 mb-1">3. Statut APCI</label>
                <div className="grid grid-cols-2 gap-1.5">
                  <button
                    type="button"
                    onClick={() => setApciActive(true)}
                    className={`py-2 rounded-xl font-semibold border transition-colors ${
                      apciActive
                        ? 'bg-emerald-700 text-white border-emerald-700'
                        : 'bg-slate-50 text-slate-600 border-slate-200'
                    }`}
                  >
                    APCI Actif
                  </button>
                  <button
                    type="button"
                    onClick={() => setApciActive(false)}
                    className={`py-2 rounded-xl font-semibold border transition-colors ${
                      !apciActive
                        ? 'bg-amber-600 text-white border-amber-600'
                        : 'bg-slate-50 text-slate-600 border-slate-200'
                    }`}
                  >
                    Sans APCI
                  </button>
                </div>
              </div>

              <div>
                <label className="block font-semibold text-slate-600 mb-1">4. Tiers Payant aujourd’hui</label>
                <div className="grid grid-cols-2 gap-1.5">
                  <button
                    type="button"
                    onClick={() => setTiersPayantActive(true)}
                    className={`py-2 rounded-xl font-semibold border transition-colors ${
                      tiersPayantActive
                        ? 'bg-emerald-700 text-white border-emerald-700'
                        : 'bg-slate-50 text-slate-600 border-slate-200'
                    }`}
                  >
                    Actif (ON)
                  </button>
                  <button
                    type="button"
                    onClick={() => setTiersPayantActive(false)}
                    className={`py-2 rounded-xl font-semibold border transition-colors ${
                      !tiersPayantActive
                        ? 'bg-rose-600 text-white border-rose-600'
                        : 'bg-slate-50 text-slate-600 border-slate-200'
                    }`}
                  >
                    Suspendu (OFF)
                  </button>
                </div>
              </div>

              <div className="sm:col-span-2">
                <label className="block font-semibold text-slate-600 mb-1">
                  5. Identifiant Patient Pseudonyme (optionnel pour bon / dossier)
                </label>
                <input
                  type="text"
                  value={patientId}
                  onChange={(e) => setPatientId(e.target.value)}
                  placeholder="PAT-001"
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-slate-800 font-mono text-xs focus:bg-white focus:border-teal-500 focus:outline-none"
                />
              </div>
            </div>
          </div>
        </div>

        {/* Right Column (7 cols): Ranked Pathways A–E */}
        <div className="lg:col-span-7 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <ShieldCheck className="w-5 h-5 text-emerald-700" />
              {lang === 'ar'
                ? 'المسارات المرتبة (A–E) بناءً على القواعد المعتمدة'
                : lang === 'derja'
                ? 'الحلول الممكنة (A–E) مرتبة حسب القواعد المصادق عليها'
                : 'Voies classées A–E (moteur neuro-symbolique)'}
            </h3>
            <span className="text-xs text-slate-500 tabular-nums">Date règle : {asOfDate}</span>
          </div>

          {!evalResult && !evaluating && (
            <div className="bg-white border border-dashed border-slate-300 rounded-2xl p-8 text-center text-sm text-slate-500">
              Sélectionnez un scénario ou saisissez une ordonnance pour afficher les voies A–E.
            </div>
          )}

          <div className="space-y-3.5">
            {(evalResult?.pathways || []).map((pw) => {
              const style = pathwayBadgeStyle(pw.pathway_type);
              const isEligible = pw.eligibility_status === 'eligible';
              const isUnknown = pw.eligibility_status === 'unknown';

              return (
                <div
                  key={pw.pathway_type}
                  className={`rounded-2xl border p-4 sm:p-5 bg-white shadow-xs transition-all ${style.border}`}
                >
                  <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                    <div className="flex items-start gap-3">
                      <div
                        className={`w-9 h-9 rounded-xl flex items-center justify-center font-bold text-sm shrink-0 ${style.pill}`}
                      >
                        {style.letter}
                      </div>
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h4 className="font-bold text-slate-900 text-sm sm:text-base">{pw.title}</h4>
                          <span
                            className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                              isEligible
                                ? 'bg-emerald-100 text-emerald-800'
                                : isUnknown
                                ? 'bg-amber-100 text-amber-800'
                                : 'bg-slate-100 text-slate-600'
                            }`}
                          >
                            {isEligible ? 'Éligible' : isUnknown ? 'À vérifier (unknown)' : 'Non éligible'}
                          </span>
                          {pw.no_money_fix_today && (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-rose-100 text-rose-800 border border-rose-200">
                              <AlertTriangle className="w-3 h-3" />
                              Pas de solution monétaire aujourd’hui (Rupture)
                            </span>
                          )}
                        </div>
                        {pw.summary && (
                          <p className="text-xs text-slate-600 mt-1 leading-relaxed">{pw.summary}</p>
                        )}
                        {pw.routed_pharmacies && pw.routed_pharmacies.length > 0 && (
                          <div className="mt-2 inline-flex items-center gap-1.5 text-xs font-semibold text-amber-800 bg-amber-50 border border-amber-200 px-2.5 py-1 rounded-lg">
                            <MapPin className="w-3.5 h-3.5" />
                            Orientation : {pw.routed_pharmacies.join(' · ')}
                          </div>
                        )}
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() => openActionDrawer(pw)}
                      className="shrink-0 inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold transition-colors"
                    >
                      <ClipboardCheck className="w-3.5 h-3.5" />
                      Ouvrir Dossier / Bon
                    </button>
                  </div>

                  {/* Metrics Grid */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 mt-4 pt-3 border-t border-slate-100">
                    <div className="bg-slate-50 rounded-xl p-2.5">
                      <div className="text-[11px] text-slate-500">Coût aujourd’hui</div>
                      <div className="text-sm font-bold text-slate-900 tabular-nums mt-0.5">
                        {formatTND(pw.cost_today_tnd, lang)}
                      </div>
                    </div>
                    <div className="bg-slate-50 rounded-xl p-2.5">
                      <div className="text-[11px] text-slate-500">Remboursable</div>
                      <div className="text-sm font-bold text-emerald-700 tabular-nums mt-0.5">
                        {formatTND(pw.reimbursable_tnd, lang)}
                      </div>
                    </div>
                    <div className="bg-slate-50 rounded-xl p-2.5">
                      <div className="text-[11px] text-slate-500">Délai / Cash</div>
                      <div className="text-sm font-bold text-slate-800 mt-0.5">{pw.time_to_cash}</div>
                    </div>
                    <div className="bg-slate-50 rounded-xl p-2.5">
                      <div className="text-[11px] text-slate-500">Probabilité accord</div>
                      <div className="text-sm font-bold text-teal-700 tabular-nums mt-0.5">
                        {formatPct(pw.approval_odds)}
                      </div>
                    </div>
                  </div>

                  {/* Required Docs */}
                  <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs">
                    <span className="font-semibold text-slate-500">Pièces :</span>
                    {(pw.required_docs || []).length > 0 ? (
                      pw.required_docs.map((doc, i) => (
                        <span
                          key={i}
                          className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 font-medium"
                        >
                          {doc}
                        </span>
                      ))
                    ) : (
                      <span className="text-slate-400">Aucune pièce requise</span>
                    )}
                  </div>

                  {/* Grounded Citations */}
                  {pw.citations && pw.citations.length > 0 && (
                    <div className="mt-2.5 pt-2.5 border-t border-slate-100 flex flex-wrap gap-2">
                      {pw.citations.map((cit, i) => (
                        <div
                          key={`${cit.rule_id}-${i}`}
                          className="inline-flex items-center gap-1.5 text-[11px] text-slate-600 bg-slate-50 border border-slate-200/80 rounded-lg px-2 py-1"
                        >
                          <BookOpen className="w-3 h-3 text-teal-600" />
                          <span className="font-semibold text-slate-700">{cit.source_name}</span>
                          <span className="text-slate-400">·</span>
                          <span className="tabular-nums">valid_from: {cit.valid_from}</span>
                          {cit.curator_approved_by && (
                            <>
                              <span className="text-slate-400">·</span>
                              <span className="inline-flex items-center gap-0.5 text-emerald-700 font-medium">
                                <BadgeCheck className="w-3 h-3" />
                                {cit.curator_approved_by}
                              </span>
                            </>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* 1-Tap Action Drawer */}
      {drawerOpen && activePathway && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-[1px]">
          <div className="w-full max-w-xl bg-white h-full overflow-y-auto shadow-2xl border-s border-slate-200 p-6 space-y-6">
            <div className="flex items-start justify-between gap-4 border-b border-slate-200 pb-4">
              <div>
                <span className="text-xs font-bold uppercase tracking-wider text-teal-700">
                  Action 1-Tap · {activePathway.pathway_type}
                </span>
                <h3 className="text-lg font-bold text-slate-900 mt-0.5">{activePathway.title}</h3>
              </div>
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                className="p-2 rounded-xl hover:bg-slate-100 text-slate-500"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Instant E-Voucher Issuance Section */}
            <div className="rounded-2xl border border-teal-200 bg-teal-50/60 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 font-bold text-teal-900 text-sm">
                  <Ticket className="w-4 h-4 text-teal-700" />
                  Émission instantanée d’e-bon (plafonné par médicament)
                </div>
                <span className="text-xs font-semibold text-teal-700">Jamais en espèces</span>
              </div>
              <p className="text-xs text-teal-800 leading-relaxed">
                Génère un bon électronique traçable lié à la pharmacie ({selectedPharmacy?.name || pharmacyId})
                et au médicament <span className="font-mono font-bold">{selectedDrugCodes[0] || '—'}</span>.
              </p>

              {voucherError && (
                <div className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg px-3 py-2">
                  {voucherError}
                </div>
              )}

              {issuedVoucher ? (
                <div className="rounded-xl bg-white border border-emerald-300 p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-700">
                      <CheckCircle2 className="w-4 h-4" />
                      E-Bon émis avec succès
                    </span>
                    <span className="font-mono text-xs font-bold bg-slate-100 px-2 py-0.5 rounded">
                      {issuedVoucher.voucher_id}
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-xs pt-1">
                    <div>
                      <span className="text-slate-500">Plafond :</span>{' '}
                      <strong className="tabular-nums">{formatTND(issuedVoucher.capped_amount_tnd, lang)}</strong>
                    </div>
                    <div>
                      <span className="text-slate-500">Code retrait :</span>{' '}
                      <strong className="font-mono">{issuedVoucher.pickup_code || issuedVoucher.voucher_id}</strong>
                    </div>
                  </div>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={handleIssueVoucher}
                  disabled={issuingVoucher || activePathway.no_money_fix_today || selectedDrugCodes.length === 0}
                  className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl bg-teal-700 hover:bg-teal-800 disabled:opacity-50 text-white text-sm font-semibold transition-colors"
                >
                  {issuingVoucher ? (
                    <RefreshCw className="w-4 h-4 animate-spin" />
                  ) : (
                    <Ticket className="w-4 h-4" />
                  )}
                  Émettre e-bon maintenant ({formatTND(activePathway.reimbursable_tnd || activePathway.cost_today_tnd || 60, lang)})
                </button>
              )}
            </div>

            {/* Pre-filled Forms Preview */}
            <div className="space-y-4">
              <h4 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <FileText className="w-4 h-4 text-slate-700" />
                Formulaires & Checklists pré-remplis
              </h4>

              {prefilledEntries.length > 0 ? (
                prefilledEntries.map(([key, value]) => (
                  <div key={key} className="rounded-2xl border border-slate-200 p-4 space-y-2 bg-slate-50/50 text-xs">
                    <div className="font-bold text-slate-900 uppercase tracking-wide text-[11px]">
                      {key.replace(/_/g, ' ')}
                    </div>
                    <pre className="whitespace-pre-wrap font-sans text-slate-700 leading-relaxed">
                      {typeof value === 'string' ? value : JSON.stringify(value, null, 2)}
                    </pre>
                  </div>
                ))
              ) : (
                <div className="rounded-xl border border-slate-200 p-4 text-xs text-slate-600 space-y-2">
                  <div className="font-semibold text-slate-800">Pièces à préparer :</div>
                  <ul className="list-disc ps-5 space-y-1">
                    {(activePathway.required_docs || []).map((d, i) => (
                      <li key={i}>{d}</li>
                    ))}
                  </ul>
                </div>
              )}

              {activePathway.actionable_steps && activePathway.actionable_steps.length > 0 && (
                <div className="rounded-xl border border-slate-200 p-4 space-y-2 text-xs">
                  <div className="font-bold text-slate-900">Étapes recommandées :</div>
                  <ul className="space-y-1.5">
                    {activePathway.actionable_steps.map((st, idx) => (
                      <li key={idx} className="flex items-start gap-2 text-slate-700">
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                        <span>{st}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
