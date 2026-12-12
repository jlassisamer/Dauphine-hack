export type Lang = 'fr' | 'derja' | 'ar';

export type SurfaceId = 'copilot' | 'tracker' | 'curator' | 'funder' | 'audit';

export function isRTL(lang: Lang): boolean {
  return lang === 'ar';
}

export function formatTND(amount: number | null | undefined, lang: Lang = 'fr'): string {
  if (amount === null || amount === undefined || Number.isNaN(amount)) {
    return '—';
  }
  const formatted = new Intl.NumberFormat(lang === 'ar' ? 'ar-TN' : 'fr-TN', {
    minimumFractionDigits: amount % 1 === 0 ? 0 : 2,
    maximumFractionDigits: 2,
  }).format(amount);
  return lang === 'ar' ? `${formatted} د.ت` : `${formatted} TND`;
}

export function formatPct(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return '—';
  const pct = val <= 1 ? val * 100 : val;
  return `${Math.round(pct)}%`;
}

export const UI_COPY: Record<
  Lang,
  {
    brandSubtitle: string;
    principleBanner: string;
    nav: Record<SurfaceId, { label: string; shortDesc: string }>;
    health: {
      online: string;
      offline: string;
      goldVerified: string;
      rulesActive: string;
    };
    langNames: Record<Lang, string>;
    common: {
      loading: string;
      errorTitle: string;
      retry: string;
      noData: string;
      source: string;
      validFrom: string;
      approvedBy: string;
      costToday: string;
      reimbursable: string;
      timeToCash: string;
      approvalOdds: string;
      requiredDocs: string;
      tier: string;
    };
  }
> = {
  fr: {
    brandSubtitle: 'Navigateur d’accès et de financement des médicaments · Tunisie',
    principleBanner: 'Les modèles parlent et lisent · Les règles déterministes décident · Les curateurs approuvent',
    nav: {
      copilot: { label: 'Copilote Comptoir', shortDesc: 'Flux 60s · Voies A–E' },
      tracker: { label: 'Suivi Patient', shortDesc: 'Derja/AR/FR · Consentement' },
      curator: { label: 'Graphe & Curateur', shortDesc: 'Règles datées · Écarts APCI' },
      funder: { label: 'Réseau de solidarité', shortDesc: 'Besoins · Contributions · Délivrance' },
      audit: { label: 'Politique, Audit & Confiance', shortDesc: 'Phase 0 · Tier-3 · Red-Team' },
    },
    health: {
      online: 'API Connectée',
      offline: 'API Hors ligne',
      goldVerified: 'Gold-Set Vérifié (0 règle inventée)',
      rulesActive: 'règles actives',
    },
    langNames: { fr: 'FR', derja: 'Derja', ar: 'العربية' },
    common: {
      loading: 'Chargement des données Sanad…',
      errorTitle: 'Impossible de joindre le moteur Sanad',
      retry: 'Réessayer',
      noData: 'Aucune donnée disponible',
      source: 'Source',
      validFrom: 'Valide dès',
      approvedBy: 'Approuvé par',
      costToday: 'Coût aujourd’hui',
      reimbursable: 'Remboursable',
      timeToCash: 'Délai',
      approvalOdds: 'Probabilité',
      requiredDocs: 'Pièces requises',
      tier: 'Niveau de données',
    },
  },
  derja: {
    brandSubtitle: 'سند · معاون الصيدلي والمريض لتغطية الدواء · تونس',
    principleBanner: 'الذكاء يقرأ ويفهم · القواعد الموثقة تقرر · الخبراء يصادقوا',
    nav: {
      copilot: { label: 'معاون الفرمسيان', shortDesc: '60 ثانية · حلول A–E' },
      tracker: { label: 'متابعة المريض', shortDesc: 'دارجة/عربي · موافقة' },
      curator: { label: 'القواعد والخبراء', shortDesc: 'سفر بالزمن · APCI' },
      funder: { label: 'صندوق التسبيق والمانحين', shortDesc: 'سيولة · وصولات · توزيع' },
      audit: { label: 'التدقيق والثقة', shortDesc: 'أسباب التكلفة · Tier-3' },
    },
    health: {
      online: 'السيرفر يخدم',
      offline: 'السيرفر مقطوع',
      goldVerified: 'مفحوص (0 قاعدة مخترعة)',
      rulesActive: 'قاعدة مفعّلة',
    },
    langNames: { fr: 'FR', derja: 'Derja', ar: 'العربية' },
    common: {
      loading: 'جاري تحميل معطيات سند…',
      errorTitle: 'تعذر الاتصال بمحرك سند',
      retry: 'عاود جرب',
      noData: 'لا توجد معطيات',
      source: 'المرجع',
      validFrom: 'ساري من',
      approvedBy: 'مصادق عليه من',
      costToday: 'الخلاص اليوم',
      reimbursable: 'قابل للاسترجاع',
      timeToCash: 'المدة',
      approvalOdds: 'نسبة القبول',
      requiredDocs: 'الأوراق المطلوبة',
      tier: 'مستوى المعطيات',
    },
  },
  ar: {
    brandSubtitle: 'سند · منظومة التوجيه والتمويل الدوائي بالصيدليات التونسية',
    principleBanner: 'النماذج اللغوية تقرأ وتشرح · القواعد القطعية تقرر · المشرفون يعتمدون',
    nav: {
      copilot: { label: 'مساعد الصيدلي', shortDesc: '60 ثانية · المسارات A–E' },
      tracker: { label: 'متابعة المريض', shortDesc: 'رسائل · موافقة · تذكير' },
      curator: { label: 'قاعدة القواعد والإشراف', shortDesc: 'السجل الزمني · فجوات APCI' },
      funder: { label: 'صندوق الجسر والتمويل', shortDesc: 'السيولة · القسائم · المطابقة' },
      audit: { label: 'السياسات والتدقيق والثقة', shortDesc: 'المرحلة 0 · Tier-3 · Red-Team' },
    },
    health: {
      online: 'الخادم متصل',
      offline: 'الخادم غير متصل',
      goldVerified: 'مجموعة الاختبار موثقة (0 قواعد مختلقة)',
      rulesActive: 'قاعدة نشطة',
    },
    langNames: { fr: 'FR', derja: 'Derja', ar: 'العربية' },
    common: {
      loading: 'جاري تحميل بيانات سند…',
      errorTitle: 'تعذر الاتصال بمحرك سند الخلفي',
      retry: 'إعادة المحاولة',
      noData: 'لا توجد بيانات متاحة',
      source: 'المصدر',
      validFrom: 'ساري من',
      approvedBy: 'اعتماد',
      costToday: 'التكلفة اليوم',
      reimbursable: 'قابل للاسترجاع',
      timeToCash: 'المدة الزمنية',
      approvalOdds: 'احتمال القبول',
      requiredDocs: 'الوثائق المطلوبة',
      tier: 'مستوى الخصوصية',
    },
  },
};
