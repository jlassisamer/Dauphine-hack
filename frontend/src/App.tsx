import { useEffect, useState } from 'react';
import {
  Activity,
  GitBranch,
  HeartHandshake,
  ShieldCheck,
  Smartphone,
  Stethoscope,
  Wallet,
} from 'lucide-react';
import { api } from './api';
import { isRTL, UI_COPY, type Lang, type SurfaceId } from './i18n';
import type { HealthResponse, TrustEvalResponse } from './types';
import { CounterCopilot } from './components/CounterCopilot';
import { PatientTracker } from './components/PatientTracker';
import { CuratorConsole } from './components/CuratorConsole';
import { BridgeFunder } from './components/BridgeFunder';
import { AuditTrust } from './components/AuditTrust';

const SURFACE_META: Array<{ id: SurfaceId; icon: typeof Stethoscope }> = [
  { id: 'copilot', icon: Stethoscope },
  { id: 'tracker', icon: Smartphone },
  { id: 'curator', icon: GitBranch },
  { id: 'funder', icon: Wallet },
  { id: 'audit', icon: ShieldCheck },
];

export function App() {
  const [surface, setSurface] = useState<SurfaceId>('copilot');
  const [lang, setLang] = useState<Lang>('fr');
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthOnline, setHealthOnline] = useState<boolean>(false);
  const [goldVerified, setGoldVerified] = useState<boolean>(true);

  const copy = UI_COPY[lang];
  const rtl = isRTL(lang);

  useEffect(() => {
    document.documentElement.dir = rtl ? 'rtl' : 'ltr';
    document.documentElement.lang = lang === 'ar' ? 'ar' : 'fr';
  }, [lang, rtl]);

  useEffect(() => {
    let active = true;
    const fetchHealth = async () => {
      try {
        const res = await api.getHealth();
        if (!active) return;
        setHealth(res);
        setHealthOnline(true);
        if (res.gold_set_passed !== undefined) {
          setGoldVerified(res.gold_set_passed);
        } else if (res.gold_set_verified !== undefined) {
          setGoldVerified(res.gold_set_verified);
        }
      } catch {
        if (!active) return;
        setHealthOnline(false);
      }
    };
    void fetchHealth();
    const timer = setInterval(fetchHealth, 20000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  function handleEvalComplete(evalRes: TrustEvalResponse) {
    setGoldVerified(evalRes.gold_set_verified && evalRes.invented_rule_incidents === 0);
  }

  return (
    <div dir={rtl ? 'rtl' : 'ltr'} className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
      {/* Top Civic-Healthtech Header */}
      <header className="sticky top-0 z-40 bg-white/95 backdrop-blur-md border-b border-slate-200 shadow-2xs">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <div className="py-3 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
            {/* Brand */}
            <div className="flex items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-700 to-teal-600 text-white flex items-center justify-center shadow-xs">
                  <HeartHandshake className="w-5 h-5" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <h1 className="text-lg font-extrabold tracking-tight text-slate-900">
                      Sanad <span className="text-teal-700 font-bold">سند</span>
                    </h1>
                    <span className="hidden sm:inline-flex items-center px-2 py-0.5 rounded-md text-[10px] font-bold uppercase tracking-wider bg-slate-100 text-slate-600">
                      Tunisia Rx Rail
                    </span>
                  </div>
                  <p className="text-xs text-slate-500">{copy.brandSubtitle}</p>
                </div>
              </div>
            </div>

            {/* Right Controls: Health + Gold-Set Badge + Language Switcher */}
            <div className="flex flex-wrap items-center gap-2.5">
              {/* Backend Health Badge */}
              <div
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold border ${
                  healthOnline
                    ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                    : 'bg-rose-50 border-rose-200 text-rose-800'
                }`}
              >
                <Activity className="w-3.5 h-3.5" />
                <span>{healthOnline ? copy.health.online : copy.health.offline}</span>
                {healthOnline && (health?.approved_rule_count ?? health?.rule_count) !== undefined && (
                  <span className="text-[11px] opacity-80 tabular-nums">
                    ({health?.approved_rule_count ?? health?.rule_count} {copy.health.rulesActive})
                  </span>
                )}
              </div>

              {/* Gold-Set Verified Badge */}
              <div
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold border ${
                  goldVerified
                    ? 'bg-teal-50 border-teal-200 text-teal-800'
                    : 'bg-amber-50 border-amber-200 text-amber-800'
                }`}
              >
                <ShieldCheck className="w-3.5 h-3.5" />
                <span>{copy.health.goldVerified}</span>
              </div>

              {/* Language Switcher */}
              <div className="inline-flex rounded-xl border border-slate-200 bg-slate-100 p-1 text-xs font-bold">
                {(['fr', 'derja', 'ar'] as Lang[]).map((l) => (
                  <button
                    key={l}
                    type="button"
                    onClick={() => setLang(l)}
                    className={`px-2.5 py-1 rounded-lg transition-all ${
                      lang === l
                        ? 'bg-white text-emerald-800 shadow-2xs'
                        : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    {copy.langNames[l]}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* 5-Surface Navigation Tabs */}
          <nav className="flex overflow-x-auto gap-1.5 pb-2.5 -mx-1 px-1">
            {SURFACE_META.map(({ id, icon: Icon }) => {
              const active = surface === id;
              const info = copy.nav[id];
              return (
                <button
                  key={id}
                  type="button"
                  onClick={() => setSurface(id)}
                  className={`shrink-0 flex items-center gap-2.5 px-3.5 py-2 rounded-xl text-start transition-all border ${
                    active
                      ? 'bg-emerald-700 text-white border-emerald-700 shadow-xs'
                      : 'bg-white text-slate-700 border-slate-200/80 hover:border-teal-300 hover:bg-teal-50/40'
                  }`}
                >
                  <Icon className={`w-4 h-4 shrink-0 ${active ? 'text-emerald-200' : 'text-teal-700'}`} />
                  <div>
                    <div className="text-xs font-bold leading-tight">{info.label}</div>
                    <div className={`text-[10px] leading-tight mt-0.5 ${active ? 'text-emerald-100' : 'text-slate-400'}`}>
                      {info.shortDesc}
                    </div>
                  </div>
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      {/* Principle Ribbon */}
      <div className="bg-sanad-grid border-b border-slate-200/80">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-2 flex items-center justify-between text-[11px] font-medium text-slate-600">
          <span>{copy.principleBanner}</span>
          <span className="hidden sm:inline font-mono text-slate-400">CNAM · APCI · Loi 2004-63</span>
        </div>
      </div>

      {/* Active Surface Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">
        {surface === 'copilot' && <CounterCopilot lang={lang} />}
        {surface === 'tracker' && <PatientTracker lang={lang} />}
        {surface === 'curator' && <CuratorConsole lang={lang} />}
        {surface === 'funder' && <BridgeFunder lang={lang} />}
        {surface === 'audit' && <AuditTrust lang={lang} onEvalComplete={handleEvalComplete} />}
      </main>
    </div>
  );
}

export default App;
