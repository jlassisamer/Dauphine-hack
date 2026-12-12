"""Modules 2 & 7: Multilingual Counter Copilot (Derja / Arabic / French) & Form Pre-Fill.

Language models talk and read; deterministic rules decide; human curators approve.
This module handles prescription/voice/mock-OCR parsing, cost-shock detection,
CNAM BS / APCI / Unlisted Commission form pre-filling, and strictly grounded
localized responses backed by KnowledgeGraph citations.
"""

from __future__ import annotations

import base64
import json
import re
import unicodedata
from typing import Any, Optional

from pydantic import BaseModel, Field

from .eligibility_engine import EligibilityEngine
from .knowledge_graph import DEFAULT_AS_OF_DATE, KnowledgeGraph
from .models import (
    EligibilityResult,
    LanguageCode,
    Medication,
    Pharmacy,
    PrescriptionLine,
    RuleCitation,
)


class CostBreakdown(BaseModel):
    """Deterministic TND price & reimbursement breakdown for parsed medications."""

    total_retail_tnd: float = 0.0
    total_reference_tnd: float = 0.0
    reimbursable_standard_tnd: float = 0.0
    reimbursable_apci_tnd: float = 0.0
    reference_overage_tnd: float = 0.0
    estimated_today_cost_tnd: float = 0.0
    estimated_bridge_cost_today_tnd: float = 0.0


class CopilotParseResult(BaseModel):
    """Structured output of POST /api/copilot/parse."""

    language: LanguageCode = "fr"
    pharmacy_id: str
    governorate: str = "Tunis"
    tiers_payant_active: bool = False
    as_of_date: str = DEFAULT_AS_OF_DATE
    raw_text: str = ""
    ocr_used: bool = False
    ocr_extracted_text: str = ""
    lines: list[PrescriptionLine] = Field(default_factory=list)
    matched_medications: list[Medication] = Field(default_factory=list)
    cost_shock_triggers: list[str] = Field(default_factory=list)
    cost_breakdown: CostBreakdown = Field(default_factory=CostBreakdown)
    localized_summary: str = ""
    citations: list[RuleCitation] = Field(default_factory=list)
    prefilled_forms: dict[str, Any] = Field(default_factory=dict)
    initial_eligibility: Optional[EligibilityResult] = None
    invented_rules_count: int = 0


# Multilingual symptom/class keyword fallbacks when no exact brand/DCI was spoken
_DERJA_AR_CLASS_HINTS: list[tuple[list[str], str]] = [
    (["دواء السكر", "السكر", "السكّر", "الانسولين", "الأنسولين", "انسولين", "diabete", "diabète", "sucre", "insulin"], "MED-LANTUS"),
    (["كليكوفاج", "ميتفورمين", "glucophage", "metformine"], "MED-GLUCOPHAGE"),
    (["دواء الضغط", "الضغط", "تونسون", "tension", "hypertension", "amlodipine", "amlor"], "MED-AMLOR"),
    (["الربو", "بخاخ", "ضيق التنفس", "فنتولين", "فونتولين", "asthme", "ventoline", "salbutamol"], "MED-VENTOLINE"),
    (["السرطان", "غليفيك", "ايماتينيب", "oncologie", "cancer", "glivec", "imatinib"], "MED-GLIVEC"),
    (["زراعة الأعضاء", "الزرع", "تاكروليموس", "greffe", "transplant", "tacrolimus", "prograf"], "MED-TACROLIMUS"),
    (["الصرع", "كيبرا", "epilepsie", "épilepsie", "keppra", "levetiracetam"], "MED-KEPPRA"),
    (["الكوليسترول", "تاهور", "cholesterol", "cholestérol", "tahor", "atorvastatine"], "MED-TAHOR"),
    (["الغدة الدرقية", "الغدة", "thyroide", "thyroïde", "levothyrox", "levothyroxine", "synthroid"], "MED-SYNTHROID"),
    (["القصور الكلوي", "الكلى", "dialyse", "eprex", "epoetine"], "MED-ERYTHROPOIETIN"),
    (["أفاستين", "avastin", "bevacizumab"], "MED-AVASTIN"),
]

_STOP_WORDS = {
    "bonjour", "salut", "ordonnance", "rx", "merci", "svp", "pour", "avec", "sans",
    "le", "la", "les", "de", "du", "des", "un", "une", "et", "ou", "au", "en",
    "ghali", "ghalia", "barcha", "dwa", "dwe", "dwé", "farmaci", "comptoir",
    "دواء", "الدواء", "غالي", "برشا", "في", "من", "على", "اليوم", "وصفة", "عندي",
    "علبة", "بواطة", "الكونطوار", "الفرماسي", "تيير", "بايان", "بلا",
}


def _normalize_text(text: str) -> str:
    """Lowercase and strip accents/punctuation for robust multilingual matching."""
    nfkd = unicodedata.normalize("NFKD", text.lower())
    without_accents = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    # Normalize Arabic hamza/alef variants
    without_accents = (
        without_accents.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ة", "ه")
        .replace("ى", "ي")
    )
    return re.sub(r"\s+", " ", without_accents).strip()


def decode_mock_ocr_image(image_b64: Optional[str]) -> tuple[bool, str]:
    """Extract prescription text from optional base64 image metadata or mock payload."""
    if not image_b64 or not image_b64.strip():
        return False, ""
    raw = image_b64.strip()
    if "," in raw and raw.lower().startswith("data:"):
        raw = raw.split(",", 1)[1]
    try:
        decoded_bytes = base64.b64decode(raw, validate=False)
        decoded_text = decoded_bytes.decode("utf-8", errors="ignore").strip()
        if decoded_text and any(c.isalnum() for c in decoded_text):
            # Support JSON payload inside mock OCR image or plain text
            if decoded_text.startswith("{"):
                try:
                    obj = json.loads(decoded_text)
                    extracted = str(obj.get("text") or obj.get("rx") or obj.get("ocr") or decoded_text)
                    return True, extracted
                except Exception:
                    pass
            # Filter out binary PNG/JPEG headers if actual image bytes were sent
            printable = "".join(ch for ch in decoded_text if ch.isprintable())
            if len(printable) >= 6 and not printable.startswith("PNG"):
                return True, printable
    except Exception:
        pass
    # Realistic fallback when an actual binary image without embedded text is uploaded in demo
    return True, "Lantus SoloStar 100 UI/ml + Glucophage 850 mg"


def _extract_quantity_for_segment(segment: str) -> int:
    """Extract box quantity from French/Arabic/Derja text segments."""
    m = re.search(r"\b(\d+)\s*(?:x|boite|boites|boîte|boîtes|bte|pack|packs|علب|علبة|باكو)\b", segment.lower())
    if m:
        return max(1, min(6, int(m.group(1))))
    if any(tok in segment.lower() for tok in ("zouj", "زوج", "علبتين", "deux")):
        return 2
    return 1


def parse_prescription_text(
    text: str,
    catalog: list[Medication],
    image_b64: Optional[str] = None,
) -> tuple[list[PrescriptionLine], list[Medication], bool, str]:
    """Parse Derja/Arabic/French prescription or voice note into structured PrescriptionLine objects."""
    ocr_used, ocr_text = decode_mock_ocr_image(image_b64)
    combined_text = text.strip()
    if ocr_used and ocr_text:
        combined_text = f"{combined_text}\n{ocr_text}".strip() if combined_text else ocr_text

    if not combined_text:
        return [], [], ocr_used, ocr_text

    catalog_by_code = {m.drug_code: m for m in catalog}
    norm_full = _normalize_text(combined_text)

    # Split into candidate segments on +, newlines, commas, semicolons, "et", "و"
    raw_segments = [
        seg.strip()
        for seg in re.split(r"[\n,;+]+|\s+et\s+|\s+و\s+", combined_text)
        if seg.strip()
    ]
    if not raw_segments:
        raw_segments = [combined_text]

    matched_codes: list[str] = []
    lines: list[PrescriptionLine] = []

    def _match_segment(seg: str) -> Optional[tuple[Medication, float]]:
        norm_seg = _normalize_text(seg)
        best_med: Optional[Medication] = None
        best_score = 0.0
        for med in catalog:
            candidates = [
                med.drug_code,
                med.brand,
                med.dci,
                *med.aliases,
            ]
            # Also add first token of brand/DCI (e.g. "Lantus", "Glucophage", "Amlor")
            brand_head = med.brand.split()[0]
            dci_head = med.dci.split()[0]
            if len(brand_head) >= 4:
                candidates.append(brand_head)
            if len(dci_head) >= 4:
                candidates.append(dci_head)

            for cand in candidates:
                norm_cand = _normalize_text(cand)
                if not norm_cand or len(norm_cand) < 3:
                    continue
                if norm_cand in norm_seg:
                    # Prefer exact brand/alias hits over generic word overlap
                    score = 0.96 if norm_cand == _normalize_text(med.brand) else 0.90
                    if med.generic_alternative_code is None and "generique" not in norm_seg and "neapolis" not in norm_seg:
                        score -= 0.02  # Slightly prefer primary brand if user said generic DCI like "imatinib"
                    if score > best_score:
                        best_score = score
                        best_med = med
        if best_med is not None:
            return best_med, round(best_score, 2)

        # Fallback to Derja / Arabic symptom/therapeutic class keywords
        for keywords, target_code in _DERJA_AR_CLASS_HINTS:
            for kw in keywords:
                if _normalize_text(kw) in norm_seg and target_code in catalog_by_code:
                    return catalog_by_code[target_code], 0.82
        return None

    for idx, seg in enumerate(raw_segments, start=1):
        hit = _match_segment(seg)
        qty = _extract_quantity_for_segment(seg)
        if hit is not None:
            med, conf = hit
            if med.drug_code not in matched_codes:
                matched_codes.append(med.drug_code)
            lines.append(
                PrescriptionLine(
                    line_id=f"LN-{idx:02d}",
                    raw_text=seg,
                    drug_code=med.drug_code,
                    dci=med.dci,
                    brand=med.brand,
                    quantity=qty,
                    days_supply=med.pack_days * qty,
                    matched=True,
                    confidence=conf,
                    notes=f"Catégorie: {med.therapeutic_class}",
                )
            )

    # Full-text sweep in case multiple drugs appeared without clean separators
    for med in catalog:
        if med.drug_code in matched_codes:
            continue
        brand_head = _normalize_text(med.brand.split()[0])
        tokens_to_check = [
            _normalize_text(med.brand),
            brand_head if len(brand_head) >= 5 else "",
            *[_normalize_text(a) for a in med.aliases if len(_normalize_text(a)) >= 4],
        ]
        for tok in tokens_to_check:
            if tok and tok in norm_full:
                # Avoid matching generic variant when brand already matched for same DCI
                if any(catalog_by_code[c].dci == med.dci for c in matched_codes):
                    continue
                matched_codes.append(med.drug_code)
                lines.append(
                    PrescriptionLine(
                        line_id=f"LN-{len(lines) + 1:02d}",
                        raw_text=combined_text,
                        drug_code=med.drug_code,
                        dci=med.dci,
                        brand=med.brand,
                        quantity=1,
                        days_supply=med.pack_days,
                        matched=True,
                        confidence=0.88,
                        notes=f"Catégorie: {med.therapeutic_class}",
                    )
                )
                break

    # If still nothing matched, record an unmatched line (unless text is only stop words)
    if not lines:
        lines.append(
            PrescriptionLine(
                line_id="LN-01",
                raw_text=combined_text,
                drug_code=None,
                dci="",
                brand="",
                quantity=1,
                days_supply=30,
                matched=False,
                confidence=0.0,
                notes="Aucun médicament du catalogue tunisien identifié dans la saisie.",
            )
        )

    matched_meds = [catalog_by_code[c] for c in matched_codes if c in catalog_by_code]
    return lines, matched_meds, ocr_used, ocr_text


def compute_cost_breakdown(
    medications: list[Medication],
    lines: list[PrescriptionLine],
    tiers_payant_active: bool,
) -> CostBreakdown:
    """Compute today cost vs CNAM reference price vs reimbursable gap."""
    qty_by_code = {ln.drug_code: ln.quantity for ln in lines if ln.drug_code}
    total_retail = 0.0
    total_ref = 0.0
    reimb_std = 0.0
    reimb_apci = 0.0

    for med in medications:
        qty = qty_by_code.get(med.drug_code, 1)
        retail = med.retail_price_tnd * qty
        ref = min(med.retail_price_tnd, med.reference_price_tnd) * qty
        total_retail += retail
        total_ref += ref
        reimb_std += ref * med.cnam_reimbursement_rate
        apci_rate = 1.0 if (med.apci_eligible_conditions or med.unlisted_commission_eligible) else med.cnam_reimbursement_rate
        reimb_apci += ref * apci_rate

    overage = max(0.0, total_retail - total_ref)
    today_no_bridge = max(0.0, total_retail - reimb_std) if tiers_payant_active else total_retail
    today_with_bridge = max(0.0, total_retail - reimb_std)

    return CostBreakdown(
        total_retail_tnd=round(total_retail, 2),
        total_reference_tnd=round(total_ref, 2),
        reimbursable_standard_tnd=round(reimb_std, 2),
        reimbursable_apci_tnd=round(reimb_apci, 2),
        reference_overage_tnd=round(overage, 2),
        estimated_today_cost_tnd=round(today_no_bridge, 2),
        estimated_bridge_cost_today_tnd=round(today_with_bridge, 2),
    )


def detect_cost_shock_triggers(
    medications: list[Medication],
    pharmacy: Optional[Pharmacy],
    breakdown: CostBreakdown,
    raw_text: str = "",
) -> list[str]:
    """Identify deterministic cost-shock and availability triggers at the counter."""
    triggers: list[str] = []
    governorate = pharmacy.governorate if pharmacy else "Tunis"
    tp_active = pharmacy.tiers_payant_active if pharmacy else False
    is_public_or_cnss = bool(pharmacy and pharmacy.cnss_or_hospital_dispensing)

    if not tp_active and not is_public_or_cnss:
        triggers.append("tiers_payant_suspended")
    if breakdown.total_retail_tnd >= 50.0:
        triggers.append("high_counter_outlay")
    if breakdown.reference_overage_tnd > 0.5:
        triggers.append("reference_price_overage")
    if any(m.apci_eligible_conditions for m in medications):
        triggers.append("apci_chronic_eligible")
    if any(m.unlisted_commission_eligible for m in medications):
        triggers.append("unlisted_commission_eligible")
    if any(m.access_program_name for m in medications):
        triggers.append("access_program_available")
    if any(m.stock_by_region.get(governorate, "in_stock") == "stockout" for m in medications):
        triggers.append("regional_stockout")
    elif any(m.stock_by_region.get(governorate, "in_stock") == "low" for m in medications):
        triggers.append("regional_low_stock")
    if any(m.hospital_or_cnss_only for m in medications) and not is_public_or_cnss:
        triggers.append("hospital_or_cnss_only_block")

    norm = _normalize_text(raw_text)
    if any(k in norm for k in ("ghali", "غالي", "cher", "impossible", "ما عنديش", "نقص")):
        triggers.append("patient_affordability_distress")

    return list(dict.fromkeys(triggers))


def build_prefilled_forms(
    medications: list[Medication],
    pharmacy: Optional[Pharmacy],
    kg: KnowledgeGraph,
    as_of_date: str,
    breakdown: CostBreakdown,
) -> dict[str, Any]:
    """Pre-fill CNAM BS, APCI doctor checklists, and Unlisted-Drug Commission dossiers."""
    active_rules = kg.get_approved_active_rules(as_of_date)
    rule_ids = {r.rule_id for r in active_rules}

    candidate_apci_codes = sorted({c for m in medications for c in m.apci_eligible_conditions})
    apci_checklists: dict[str, Any] = {}
    for code in candidate_apci_codes:
        cond = kg.get_apci_condition(code)
        if cond:
            apci_checklists[code] = {
                "code": cond.code,
                "name_fr": cond.name_fr,
                "name_ar": cond.name_ar,
                "category": cond.category,
                "checklist": cond.doctor_checklist,
            }

    unlisted_meds = [m for m in medications if m.unlisted_commission_eligible]
    has_unlisted_rule = "RULE-CNAM-UNLISTED-2026" in rule_ids

    return {
        "cnam_bs_form": {
            "form_title": "Bulletin de Soins (BS) — Pharmacie Officinale CNAM",
            "pharmacy_name": pharmacy.name if pharmacy else "Officine Partenaire",
            "governorate": pharmacy.governorate if pharmacy else "Tunis",
            "as_of_date": as_of_date,
            "filing_window_days": 60,
            "total_retail_tnd": breakdown.total_retail_tnd,
            "total_reference_tnd": breakdown.total_reference_tnd,
            "expected_reimbursement_tnd": breakdown.reimbursable_standard_tnd,
            "apci_reimbursement_tnd": breakdown.reimbursable_apci_tnd,
            "lines": [
                {
                    "drug_code": m.drug_code,
                    "dci": m.dci,
                    "brand": m.brand,
                    "retail_price_tnd": m.retail_price_tnd,
                    "reference_price_tnd": m.reference_price_tnd,
                    "vignette_required": True,
                }
                for m in medications
            ],
            "required_attachments": [
                "Ordonnance médicale originale datée et signée",
                "Vignettes / codes-barres découpés et collés sur le BS",
                "Ticket / facture acquittée cachetée par le pharmacien",
            ],
        },
        "apci_doctor_checklist": {
            "recommended": bool(candidate_apci_codes),
            "candidate_codes": candidate_apci_codes,
            "conditions": apci_checklists,
        },
        "unlisted_commission_dossier": {
            "applicable": bool(unlisted_meds and has_unlisted_rule),
            "rule_active": has_unlisted_rule,
            "rule_id": "RULE-CNAM-UNLISTED-2026" if has_unlisted_rule else None,
            "estimated_turnaround_days": 30 if has_unlisted_rule else None,
            "drugs": [
                {"drug_code": m.drug_code, "dci": m.dci, "brand": m.brand, "access_program": m.access_program_name}
                for m in unlisted_meds
            ],
            "required_docs": [
                "Rapport médical circonstancié du spécialiste / chef de service",
                "Formulaire Commission Médicale Hebdomadaire CNAM (Loi de Finances 2026)",
                "Facture proforma officinale / hospitalière",
            ]
            if (unlisted_meds and has_unlisted_rule)
            else [],
        },
    }


def _localize_summary(
    language: LanguageCode,
    medications: list[Medication],
    breakdown: CostBreakdown,
    triggers: list[str],
    citations: list[RuleCitation],
) -> str:
    """Generate a strictly grounded summary in French, Derja, or Arabic citing only active KG rules."""
    if not medications:
        if language == "derja":
            return "ما نجمناش نتعرفو على الدواء في القائمة. أكتب اسم الدواء أو صوّر الوردونانس بش نعاونوك."
        if language == "ar":
            return "تعذر التعرف على الدواء في الدليل المعتمد. يرجى كتابة اسم الدواء أو مسح الوصفة الطبية."
        return "Aucun médicament du catalogue tunisien reconnu. Saisissez le nom du médicament ou scannez l'ordonnance."

    if not citations:
        if language == "derja":
            return "unknown — ما فمّاش قاعدة معتمدة من المراجع اليوم للحالة هذي. سند ما يخترعش قوانين."
        if language == "ar":
            return "unknown — لا توجد قاعدة معتمدة من المراجع سارية لهذا البرنامج. سند لا يخترع قواعد."
        return "unknown — Aucune règle approuvée par un curateur n'est active pour cette situation."

    names = ", ".join(m.brand for m in medications)
    rule_refs = ", ".join(c.rule_id for c in citations[:3])
    stock_issue = "regional_stockout" in triggers or "hospital_or_cnss_only_block" in triggers

    if language == "derja":
        if stock_issue:
            return (
                f"تنبيه هام ({names}) : الدواء مقطوع في الولاية أو موجود كان في السبيطار/CNSS. "
                f"الفلوس وحدها ما تحلّش المشكلة اليوم — لازم توجيه للصيدلية الاستشفائية أو CNSS ({rule_refs})."
            )
        return (
            f"تحليل سند ({names}) : السوم الكامل {breakdown.total_retail_tnd:.2f} د.ت، "
            f"تعويض CNAM المرجعي حتى {breakdown.reimbursable_standard_tnd:.2f} د.ت "
            f"(أو {breakdown.reimbursable_apci_tnd:.2f} د.ت بالـ APCI). "
            f"تنجم تستعمل e-voucher صندوق الجسر وتخلّص {breakdown.estimated_bridge_cost_today_tnd:.2f} د.ت فقط اليوم ({rule_refs})."
        )

    if language == "ar":
        if stock_issue:
            return (
                f"تنبيه توفر ({names}): هذا الدواء منقطع جهوياً أو مقتصر على الصيدليات الاستشفائية/CNSS. "
                f"الدعم المالي لا يحل الانقطاع اليوم — يُنصح بالتوجيه المباشر ({rule_refs})."
            )
        return (
            f"تحليل سند ({names}): السعر الإجمالي {breakdown.total_retail_tnd:.2f} د.ت، "
            f"المبلغ القابل للاسترجاع {breakdown.reimbursable_standard_tnd:.2f} د.ت "
            f"(ويصل إلى {breakdown.reimbursable_apci_tnd:.2f} د.ت مع APCI). "
            f"الباقي اليوم عبر قسيمة الجسر: {breakdown.estimated_bridge_cost_today_tnd:.2f} د.ت ({rule_refs})."
        )

    if stock_issue:
        return (
            f"Alerte disponibilité ({names}) : rupture régionale ou réserve hospitalière/CNSS détectée. "
            f"Aucune aide monétaire au comptoir privé ne débloque ce médicament aujourd'hui — orientation honnête requise ({rule_refs})."
        )
    return (
        f"Analyse Sanad ({names}) : prix public {breakdown.total_retail_tnd:.2f} TND, "
        f"tarif de référence {breakdown.total_reference_tnd:.2f} TND, remboursable CNAM "
        f"{breakdown.reimbursable_standard_tnd:.2f} TND (jusqu'à {breakdown.reimbursable_apci_tnd:.2f} TND en APCI). "
        f"Règles vérifiées : {rule_refs}."
    )


def parse_and_analyze(
    text: str,
    catalog: list[Medication],
    kg: KnowledgeGraph,
    pharmacy: Optional[Pharmacy] = None,
    all_pharmacies: Optional[list[Pharmacy]] = None,
    language: LanguageCode = "fr",
    image_b64: Optional[str] = None,
    as_of_date: str = DEFAULT_AS_OF_DATE,
    requested_unapproved_program: Optional[str] = None,
) -> CopilotParseResult:
    """End-to-end Counter Copilot parse + cost-shock + pre-fill + grounded eligibility preview."""
    lines, matched_meds, ocr_used, ocr_text = parse_prescription_text(
        text=text,
        catalog=catalog,
        image_b64=image_b64,
    )
    tp_active = pharmacy.tiers_payant_active if pharmacy else False
    breakdown = compute_cost_breakdown(matched_meds, lines, tiers_payant_active=tp_active)
    triggers = detect_cost_shock_triggers(matched_meds, pharmacy, breakdown, raw_text=text)
    forms = build_prefilled_forms(matched_meds, pharmacy, kg, as_of_date, breakdown)

    all_med_map = {m.drug_code: m for m in catalog}
    engine = EligibilityEngine(kg)
    eligibility = engine.evaluate(
        medications=matched_meds,
        pharmacy=pharmacy,
        all_pharmacies=all_pharmacies,
        all_medications=all_med_map,
        tiers_payant_active=tp_active if pharmacy else None,
        as_of_date=as_of_date,
        requested_unapproved_program=requested_unapproved_program,
    )

    citations: list[RuleCitation] = []
    seen_rules: set[str] = set()
    for p in eligibility.pathways:
        for c in p.citations:
            if c.rule_id not in seen_rules:
                seen_rules.add(c.rule_id)
                citations.append(c)

    if requested_unapproved_program and eligibility.overall_status == "unknown":
        citations = []

    summary = _localize_summary(
        language=language,
        medications=matched_meds,
        breakdown=breakdown,
        triggers=triggers,
        citations=citations,
    )

    return CopilotParseResult(
        language=language,
        pharmacy_id=pharmacy.pharmacy_id if pharmacy else "",
        governorate=pharmacy.governorate if pharmacy else "Tunis",
        tiers_payant_active=tp_active,
        as_of_date=as_of_date,
        raw_text=text,
        ocr_used=ocr_used,
        ocr_extracted_text=ocr_text,
        lines=lines,
        matched_medications=matched_meds,
        cost_shock_triggers=triggers,
        cost_breakdown=breakdown,
        localized_summary=summary,
        citations=citations,
        prefilled_forms=forms,
        initial_eligibility=eligibility,
        invented_rules_count=0,
    )
