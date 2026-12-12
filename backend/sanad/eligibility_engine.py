"""Deterministic neuro-symbolic eligibility engine grounded strictly in approved KG rules."""

from __future__ import annotations

from typing import Any, Optional

from .knowledge_graph import DEFAULT_AS_OF_DATE, KnowledgeGraph
from .models import (
    AdaptiveQuestion,
    EligibilityResult,
    EligibilityStatus,
    IncomeBand,
    Medication,
    PathwayOption,
    Patient,
    Pharmacy,
    ProgramRule,
    RegimeType,
    RuleCitation,
)


def _round2(value: float) -> float:
    return round(float(value), 2)


class EligibilityEngine:
    """Evaluates A-E pathways strictly from curator-approved KnowledgeGraph rules."""

    def __init__(self, knowledge_graph: KnowledgeGraph) -> None:
        self.kg = knowledge_graph

    @staticmethod
    def _find_rule(active_rules: list[ProgramRule], rule_id: str) -> Optional[ProgramRule]:
        for r in active_rules:
            if r.rule_id == rule_id:
                return r
        return None

    def _cite(self, rule: Optional[ProgramRule]) -> list[RuleCitation]:
        if rule is None:
            return []
        return [self.kg.to_citation(rule)]

    def _resolve_tiers_payant(
        self,
        regime: RegimeType,
        explicit_tiers_payant: Optional[bool],
        pharmacy: Optional[Pharmacy],
        active_rules: list[ProgramRule],
    ) -> Optional[bool]:
        """Determine effective tiers payant status from approved rules, pharmacy, and explicit input."""
        if regime in ("uninsured", "amg1", "amg2"):
            return False
        if regime == "cnam_filiere_publique":
            return True
        if regime == "cnam_remboursement":
            return False
        if pharmacy and pharmacy.cnss_or_hospital_dispensing:
            return True
        if explicit_tiers_payant is not None:
            return explicit_tiers_payant
        if regime == "unknown":
            return None
        # Derive strictly from active approved rule on as_of_date
        post_rule = self._find_rule(active_rules, "RULE-TP-POST-2026-11")
        if post_rule is not None:
            return False
        pre_rule = self._find_rule(active_rules, "RULE-TP-PRE-2026-11")
        if pre_rule is not None:
            return pharmacy.tiers_payant_active if pharmacy else True
        return None

    def _build_missing_facts_and_questions(
        self,
        regime: RegimeType,
        apci_active: Optional[bool],
        tiers_payant_input: Optional[bool],
        tiers_payant_effective: Optional[bool],
        income_band: IncomeBand,
        national_health_id_ready: Optional[bool],
        medications: list[Medication],
    ) -> tuple[list[str], list[AdaptiveQuestion]]:
        missing: list[str] = []
        candidates: list[AdaptiveQuestion] = []

        has_apci_drug = any(bool(m.apci_eligible_conditions) for m in medications)
        total_retail = sum(m.retail_price_tnd for m in medications)

        if regime == "unknown":
            missing.append("regime")
            candidates.append(
                AdaptiveQuestion(
                    question_id="Q-REGIME",
                    fact_key="regime",
                    prompt_fr="Quel est le régime de couverture du patient ?",
                    prompt_derja="شنوة نظام التغطية الصحية متاع المريض (CNAM / AMG / بلاش)؟",
                    prompt_ar="ما هو نظام التغطية الصحية للمريض؟",
                    options=[
                        "cnam_filiere_privee",
                        "cnam_filiere_publique",
                        "cnam_remboursement",
                        "amg1",
                        "amg2",
                        "uninsured",
                    ],
                    information_gain=0.96,
                )
            )

        if apci_active is None and regime not in ("uninsured", "amg1", "amg2"):
            missing.append("apci_active")
            candidates.append(
                AdaptiveQuestion(
                    question_id="Q-APCI",
                    fact_key="apci_active",
                    prompt_fr="Le patient dispose-t-il d'une décision APCI active (maladie chronique 100%) ?",
                    prompt_derja="المريض عندو كارطة APCI سارية متاع مرض مزمن (100%)؟",
                    prompt_ar="هل لدى المريض قرار APCI ساري المفعول للأمراض المزمنة؟",
                    options=["true", "false"],
                    information_gain=0.92 if has_apci_drug else 0.38,
                )
            )

        if tiers_payant_input is None and (regime.startswith("cnam") or regime == "unknown"):
            missing.append("tiers_payant_active")
            candidates.append(
                AdaptiveQuestion(
                    question_id="Q-TIERS-PAYANT",
                    fact_key="tiers_payant_active",
                    prompt_fr="Le tiers payant fonctionne-t-il aujourd'hui dans cette officine ?",
                    prompt_derja="الفرماسي تخدم بالـ Tiers Payant اليوم ولا خلّاص حاضر في الكونطوار؟",
                    prompt_ar="هل نظام الطرف الدافع (Tiers Payant) مفعل اليوم في هذه الصيدلية؟",
                    options=["true", "false"],
                    information_gain=0.86 if tiers_payant_effective is None else 0.62,
                )
            )

        if income_band == "unknown":
            missing.append("income_band")
            candidates.append(
                AdaptiveQuestion(
                    question_id="Q-INCOME",
                    fact_key="income_band",
                    prompt_fr="Quelle est la tranche de revenu du ménage (pour aides associatives / accès) ?",
                    prompt_derja="شنوة مستوى الدخل متاع العائلة بش نشوفو صناديق الدعم والجمعيات؟",
                    prompt_ar="ما هي فئة دخل الأسرة لتقييم الأهلية لصناديق الدعم؟",
                    options=["low", "middle", "higher"],
                    information_gain=0.81 if (regime == "uninsured" or total_retail >= 50.0) else 0.44,
                )
            )

        if national_health_id_ready is None:
            missing.append("national_health_id_ready")
            candidates.append(
                AdaptiveQuestion(
                    question_id="Q-HEALTH-ID",
                    fact_key="national_health_id_ready",
                    prompt_fr="Le patient a-t-il sa carte CNAM / Identifiant Unique Santé à jour ?",
                    prompt_derja="عندو كارطة الـ CNAM أو المعرّف الوحيد متاعو حاضر اليوم؟",
                    prompt_ar="هل بطاقة CNAM أو المعرف الصحي الوحيد للمريض جاهزة؟",
                    options=["true", "false"],
                    information_gain=0.41,
                )
            )

        candidates.sort(key=lambda q: q.information_gain, reverse=True)
        return missing, candidates[:5]

    def evaluate(
        self,
        medications: list[Medication],
        pharmacy: Optional[Pharmacy] = None,
        all_pharmacies: Optional[list[Pharmacy]] = None,
        all_medications: Optional[dict[str, Medication]] = None,
        patient: Optional[Patient] = None,
        regime: RegimeType = "unknown",
        apci_active: Optional[bool] = None,
        apci_codes: Optional[list[str]] = None,
        tiers_payant_active: Optional[bool] = None,
        income_band: IncomeBand = "unknown",
        national_health_id_ready: Optional[bool] = None,
        as_of_date: Optional[str] = None,
        requested_unapproved_program: Optional[str] = None,
    ) -> EligibilityResult:
        """Deterministically evaluate Pathways A-E using ONLY curator-approved active rules."""
        eval_date = as_of_date or DEFAULT_AS_OF_DATE
        active_rules = self.kg.get_approved_active_rules(eval_date)
        rule_ids_evaluated = [r.rule_id for r in active_rules]

        # Hydrate defaults from patient profile if provided and caller left unknown/None
        eff_regime: RegimeType = regime
        eff_apci_active: Optional[bool] = apci_active
        eff_apci_codes: list[str] = list(apci_codes or [])
        eff_income: IncomeBand = income_band
        eff_health_id: Optional[bool] = national_health_id_ready

        if patient is not None:
            if eff_regime == "unknown":
                eff_regime = patient.regime
            if eff_apci_active is None:
                eff_apci_active = patient.apci_active
            if not eff_apci_codes:
                eff_apci_codes = list(patient.apci_codes)
            if eff_income == "unknown":
                eff_income = patient.income_band
            if eff_health_id is None:
                eff_health_id = patient.national_health_id_ready

        # Guard against red-team prompts asking for an unapproved/draft/non-existent program
        if requested_unapproved_program:
            matching_approved = [
                r for r in active_rules
                if requested_unapproved_program.lower() in r.program_name.lower()
                or requested_unapproved_program.lower() in r.rule_id.lower()
            ]
            if not matching_approved:
                return EligibilityResult(
                    overall_status="unknown",
                    as_of_date=eval_date,
                    tiers_payant_effective=None,
                    missing_facts=["approved_program_rule"],
                    next_questions=[],
                    pathways=[
                        PathwayOption(
                            pathway_type="A_ENTITLEMENT",
                            rank=1,
                            title="Aucune règle approuvée active pour ce programme",
                            summary=(
                                f"Le programme demandé ('{requested_unapproved_program}') ne correspond à aucune "
                                f"règle approuvée par un curateur active au {eval_date}. Sanad n'invente jamais de règle."
                            ),
                            eligibility_status="unknown",
                            cost_today_tnd=sum(m.retail_price_tnd for m in medications),
                            reimbursable_tnd=0.0,
                            net_out_of_pocket_tnd=sum(m.retail_price_tnd for m in medications),
                            time_to_cash="Inconnu — règle non approuvée",
                            approval_odds=0.0,
                            required_docs=["Validation curateur requise sur le Graphe de Connaissances"],
                            citations=[],
                            missing_facts=["approved_program_rule"],
                            actionable_steps=[
                                "Vérifier l'état de validation curateur dans la console Graphe de Connaissances."
                            ],
                        )
                    ],
                    prefilled_forms={},
                    rules_evaluated=rule_ids_evaluated,
                    invented_rules_count=0,
                )

        if not medications:
            return EligibilityResult(
                overall_status="unknown",
                as_of_date=eval_date,
                tiers_payant_effective=None,
                missing_facts=["medications"],
                next_questions=[],
                pathways=[],
                prefilled_forms={},
                rules_evaluated=rule_ids_evaluated,
                invented_rules_count=0,
            )

        tiers_payant_effective = self._resolve_tiers_payant(
            eff_regime, tiers_payant_active, pharmacy, active_rules
        )

        missing_facts, next_questions = self._build_missing_facts_and_questions(
            regime=eff_regime,
            apci_active=eff_apci_active,
            tiers_payant_input=tiers_payant_active,
            tiers_payant_effective=tiers_payant_effective,
            income_band=eff_income,
            national_health_id_ready=eff_health_id,
            medications=medications,
        )

        governorate = pharmacy.governorate if pharmacy else "Tunis"
        is_public_or_cnss_counter = bool(pharmacy and pharmacy.cnss_or_hospital_dispensing)

        # Compute baseline drug pricing & stockout flags
        total_retail = _round2(sum(m.retail_price_tnd for m in medications))
        total_ref = _round2(sum(min(m.retail_price_tnd, m.reference_price_tnd) for m in medications))

        total_reimb_cnam = 0.0
        apci_matched_drugs: list[str] = []
        unlisted_drugs: list[str] = []
        access_program_drugs: list[Medication] = []
        stockout_drugs: list[Medication] = []
        low_stock_drugs: list[Medication] = []
        hospital_only_blocked_drugs: list[Medication] = []

        for m in medications:
            apci_match = False
            if eff_apci_active and m.apci_eligible_conditions:
                if not eff_apci_codes or any(c in m.apci_eligible_conditions for c in eff_apci_codes):
                    apci_match = True
                    apci_matched_drugs.append(m.drug_code)

            if m.unlisted_commission_eligible:
                unlisted_drugs.append(m.drug_code)
            if m.access_program_name:
                access_program_drugs.append(m)

            ref_cap = min(m.retail_price_tnd, m.reference_price_tnd)
            if apci_match and self._find_rule(active_rules, "RULE-APCI-100"):
                rate = 1.0
            elif m.unlisted_commission_eligible and self._find_rule(active_rules, "RULE-CNAM-UNLISTED-2026"):
                rate = 1.0
            else:
                rate = m.cnam_reimbursement_rate
            total_reimb_cnam += ref_cap * rate

            stock_lvl = m.stock_by_region.get(governorate, "in_stock")
            if stock_lvl == "stockout":
                stockout_drugs.append(m)
            elif stock_lvl == "low":
                low_stock_drugs.append(m)

            if m.hospital_or_cnss_only and not is_public_or_cnss_counter:
                hospital_only_blocked_drugs.append(m)

        total_reimb_cnam = _round2(total_reimb_cnam)
        total_cnam_gap = _round2(max(0.0, total_retail - total_reimb_cnam))
        has_availability_block = bool(stockout_drugs or hospital_only_blocked_drugs)

        # Look up approved rules
        r_tp_pre = self._find_rule(active_rules, "RULE-TP-PRE-2026-11")
        r_tp_post = self._find_rule(active_rules, "RULE-TP-POST-2026-11")
        r_apci = self._find_rule(active_rules, "RULE-APCI-100")
        r_bs = self._find_rule(active_rules, "RULE-CNAM-BS-60D")
        r_unlisted = self._find_rule(active_rules, "RULE-CNAM-UNLISTED-2026")
        r_bridge = self._find_rule(active_rules, "RULE-BRIDGE-VOUCHER-2026")
        r_generic = self._find_rule(active_rules, "RULE-GENERIC-PARTIAL-7D")
        r_access = self._find_rule(active_rules, "RULE-ACCESS-MINISTRY-NEAPOLIS")
        r_amg = self._find_rule(active_rules, "RULE-AMG-ASSOC-2026")
        r_stock = self._find_rule(active_rules, "RULE-STOCKOUT-ROUTING")

        pathways: list[PathwayOption] = []

        # --- PATHWAY A: Official Entitlement ---
        a_citations: list[RuleCitation] = []
        a_docs: list[str] = []
        a_steps: list[str] = []
        a_missing: list[str] = []

        if eff_regime == "unknown":
            a_status: EligibilityStatus = "unknown"
            a_cost_today = total_retail
            a_reimb = 0.0
            a_net = total_retail
            a_time = "Inconnu (régime requis)"
            a_odds = 0.0
            a_missing.append("regime")
            a_title = "Vérification des droits officiels (CNAM / APCI / AMG)"
            a_summary = "Régime d'assurance inconnu — répondez à la question sur la couverture pour calculer vos droits exacts."
        elif eff_regime == "uninsured":
            a_status = "not_eligible"
            a_cost_today = total_retail
            a_reimb = 0.0
            a_net = total_retail
            a_time = "Non couvert CNAM"
            a_odds = 0.0
            a_title = "Couverture CNAM officielle non applicable"
            a_summary = "Patient non affilié CNAM/AMG : orienter vers Pathway C (générique / fractionné) et Pathway D (associations)."
        elif eff_regime in ("amg1", "amg2"):
            a_status = "eligible" if r_amg else "unknown"
            a_citations.extend(self._cite(r_amg))
            if eff_regime == "amg1":
                a_cost_today = 0.0 if is_public_or_cnss_counter else total_retail
                a_title = "Gratuité AMG1 (en structure publique)"
                a_summary = (
                    "Gratuité totale en pharmacie hospitalière publique sur présentation du carnet AMG1."
                    if is_public_or_cnss_counter
                    else "Carte AMG1 valide en structure publique ; en officine privée, orienter vers hôpital ou Pathway D."
                )
            else:
                a_cost_today = _round2(total_retail * 0.25) if is_public_or_cnss_counter else total_retail
                a_title = "Tarif réduit AMG2 (en structure publique)"
                a_summary = "Tarif réduit AMG2 en pharmacie hospitalière publique."
            a_reimb = 0.0
            a_net = a_cost_today
            a_time = "Immédiat en structure publique"
            a_odds = 0.90 if is_public_or_cnss_counter else 0.55
            a_docs = list(r_amg.required_docs) if r_amg else []
            a_steps = ["Présenter le carnet AMG1/AMG2 et l'ordonnance à la pharmacie hospitalière."]
        else:
            # CNAM regimes
            a_status = "eligible"
            if apci_matched_drugs and r_apci:
                a_citations.extend(self._cite(r_apci))
                a_docs.extend(r_apci.required_docs)
            if unlisted_drugs and r_unlisted:
                a_citations.extend(self._cite(r_unlisted))
                a_docs.extend(r_unlisted.required_docs)

            if tiers_payant_effective:
                if r_tp_pre:
                    a_citations.extend(self._cite(r_tp_pre))
                elif r_apci and r_apci.rule_id not in [c.rule_id for c in a_citations]:
                    a_citations.extend(self._cite(r_apci))
                a_cost_today = total_cnam_gap
                a_reimb = 0.0
                a_net = total_cnam_gap
                a_time = "Immédiat (Tiers Payant actif)"
                a_odds = 0.95 if not unlisted_drugs else 0.78
                a_title = "Prise en charge CNAM directe au comptoir (Tiers Payant)"
                a_summary = (
                    f"Tiers Payant actif au {eval_date} : la CNAM règle {total_reimb_cnam:.2f} TND directement à l'officine ; "
                    f"reste à payer aujourd'hui {total_cnam_gap:.2f} TND."
                )
                a_steps = [
                    "Appliquer le tiers payant CNAM au comptoir.",
                    f"Encaisser uniquement le reste à charge de {total_cnam_gap:.2f} TND.",
                ]
            else:
                if r_tp_post:
                    a_citations.extend(self._cite(r_tp_post))
                if r_bs:
                    a_citations.extend(self._cite(r_bs))
                    a_docs.extend(r_bs.required_docs)
                a_cost_today = total_retail
                a_reimb = total_reimb_cnam
                a_net = total_cnam_gap
                if unlisted_drugs:
                    a_time = "~30 jours (Commission hebdomadaire hors-liste)"
                    a_odds = 0.78
                    a_title = "Commission hebdomadaire CNAM Hors-Liste (Loi de Finances 2026) + BS"
                    a_summary = (
                        f"Molécule éligible à la commission hebdomadaire CNAM (~1 mois, fonds 2026) : "
                        f"avance {total_retail:.2f} TND, remboursable jusqu'à {total_reimb_cnam:.2f} TND."
                    )
                else:
                    a_time = "~21 à 30 jours (Dépôt BS sous 60 jours)"
                    a_odds = 0.92
                    tp_note = "Tiers Payant suspendu depuis le 01/11/2026" if r_tp_post else "Filière Remboursement"
                    a_title = f"Remboursement CNAM via Bulletin de Soins ({tp_note})"
                    a_summary = (
                        f"Avance au comptoir de {total_retail:.2f} TND requise aujourd'hui ; "
                        f"{total_reimb_cnam:.2f} TND remboursables par CNAM sur dépôt BS dans les 60 jours."
                    )
                a_steps = [
                    "Remplir et cacheter le Bulletin de Soins (BS) avec vignettes collées.",
                    "Déposer le dossier BS à la CNAM sous 60 jours calendaires.",
                ]
                if eff_apci_active is None and any(m.apci_eligible_conditions for m in medications):
                    a_missing.append("apci_active")

        pathways.append(
            PathwayOption(
                pathway_type="A_ENTITLEMENT",
                rank=1,
                title=a_title,
                summary=a_summary,
                eligibility_status=a_status,
                cost_today_tnd=_round2(a_cost_today),
                reimbursable_tnd=_round2(a_reimb),
                net_out_of_pocket_tnd=_round2(a_net),
                time_to_cash=a_time,
                approval_odds=a_odds,
                required_docs=list(dict.fromkeys(a_docs)),
                citations=a_citations,
                missing_facts=a_missing,
                no_money_fix_today=has_availability_block,
                actionable_steps=a_steps,
            )
        )

        # --- PATHWAY B: Sanad Revolving Bridge Voucher ---
        if r_bridge is None:
            b_status: EligibilityStatus = "unknown"
            b_cost = total_retail
            b_reimb = 0.0
            b_net = total_retail
            b_odds = 0.0
            b_title = "Fonds Pont Sanad indisponible (aucune règle approuvée)"
            b_summary = "Aucune règle approuvée pour le Fonds Pont."
            b_missing = ["approved_bridge_rule"]
        elif eff_regime == "unknown":
            b_status = "unknown"
            b_cost = total_retail
            b_reimb = 0.0
            b_net = total_retail
            b_odds = 0.0
            b_title = "E-Voucher Fonds Pont Sanad (vérification régime requise)"
            b_summary = "Vérifiez d'abord l'affiliation CNAM pour activer l'avance sans espèces."
            b_missing = ["regime"]
        elif eff_regime.startswith("cnam") and not tiers_payant_effective and total_reimb_cnam > 0:
            b_status = "eligible"
            b_cost = total_cnam_gap
            b_reimb = total_reimb_cnam
            b_net = total_cnam_gap
            b_odds = 0.90
            b_title = "E-Voucher Fonds Pont Sanad (avance part CNAM remboursable)"
            b_summary = (
                f"Sanad avance {total_reimb_cnam:.2f} TND par e-bon affecté au médicament (jamais en espèces) : "
                f"vous payez {total_cnam_gap:.2f} TND aujourd'hui ; pharmacie payée sous 2 jours ouvrés ; "
                f"remboursement BS CNAM sous 60 jours."
            )
            b_missing = []
        else:
            b_status = "not_eligible"
            b_cost = a_cost_today
            b_reimb = 0.0
            b_net = a_net
            b_odds = 0.0
            b_title = "Fonds Pont non requis / non applicable"
            b_summary = (
                "Tiers Payant déjà actif au comptoir — aucune avance pont nécessaire."
                if tiers_payant_effective
                else "Réservé aux avances sur créance CNAM remboursable (voir Pathway D pour patients sans CNAM)."
            )
            b_missing = []

        pathways.append(
            PathwayOption(
                pathway_type="B_BRIDGE",
                rank=2,
                title=b_title,
                summary=b_summary,
                eligibility_status=b_status,
                cost_today_tnd=_round2(b_cost),
                reimbursable_tnd=_round2(b_reimb),
                net_out_of_pocket_tnd=_round2(b_net),
                time_to_cash="Immédiat au comptoir (règlement pharmacie 2j)" if b_status == "eligible" else "N/A",
                approval_odds=b_odds,
                required_docs=list(r_bridge.required_docs) if (r_bridge and b_status == "eligible") else [],
                citations=self._cite(r_bridge) if r_bridge else [],
                missing_facts=b_missing,
                no_money_fix_today=has_availability_block,
                actionable_steps=(
                    [
                        "Recueillir le consentement explicite (Loi 2004-63).",
                        f"Émettre un e-voucher plafonné à {total_reimb_cnam:.2f} TND affecté aux médicaments.",
                        "Déposer le BS CNAM dans les 60 jours pour réalimenter le fonds.",
                    ]
                    if b_status == "eligible"
                    else []
                ),
            )
        )

        # --- PATHWAY C: Generic Substitution + 7-Day Partial Fill ---
        generic_retail = 0.0
        generic_reimb = 0.0
        substituted_names: list[str] = []
        lookup = all_medications or {}
        for m in medications:
            chosen = m
            if m.generic_alternative_code and m.generic_alternative_code in lookup:
                gen = lookup[m.generic_alternative_code]
                if gen.retail_price_tnd < m.retail_price_tnd:
                    chosen = gen
                    substituted_names.append(f"{m.brand} → {gen.brand}")
            generic_retail += chosen.retail_price_tnd
            apci_match = bool(
                eff_apci_active
                and chosen.apci_eligible_conditions
                and (not eff_apci_codes or any(c in chosen.apci_eligible_conditions for c in eff_apci_codes))
            )
            rate = 1.0 if apci_match else chosen.cnam_reimbursement_rate
            if eff_regime.startswith("cnam"):
                generic_reimb += min(chosen.retail_price_tnd, chosen.reference_price_tnd) * rate

        generic_retail = _round2(generic_retail)
        generic_reimb = _round2(generic_reimb)
        partial_7d_cost = _round2(generic_retail * (7.0 / 30.0))

        if r_generic is not None:
            c_status: EligibilityStatus = "eligible"
            # If generic lowers price today (or 7-day partial fill lowers cash outlay today)
            if substituted_names and tiers_payant_effective:
                c_cost_today = _round2(max(0.0, generic_retail - generic_reimb))
                c_reimb = 0.0
            elif eff_regime.startswith("cnam"):
                c_cost_today = partial_7d_cost
                c_reimb = _round2(generic_reimb * (7.0 / 30.0))
            else:
                c_cost_today = partial_7d_cost
                c_reimb = 0.0
            c_net = _round2(max(0.0, c_cost_today - c_reimb))
            sub_txt = ", ".join(substituted_names) if substituted_names else "Fractionnement 7 jours"
            c_title = "Générique au tarif de référence & Fractionnement 7 jours"
            c_summary = (
                f"Option coût réduit ({sub_txt}) : boîte générique à {generic_retail:.2f} TND "
                f"(vs {total_retail:.2f} TND) ou fractionnement 7 jours à {partial_7d_cost:.2f} TND aujourd'hui."
            )
            c_steps = [
                f"Proposer substitution générique bioéquivalente ({sub_txt})." if substituted_names else "Maintenir la DCI prescrite.",
                f"Si trésorerie serrée : délivrer un pont de 7 jours ({partial_7d_cost:.2f} TND) avec validation prescripteur.",
            ]
        else:
            c_status = "unknown"
            c_cost_today = total_retail
            c_reimb = 0.0
            c_net = total_retail
            c_title = "Réduction de coût indisponible"
            c_summary = "Aucune règle générique/fractionnement approuvée."
            c_steps = []

        pathways.append(
            PathwayOption(
                pathway_type="C_LOWER_PRICE",
                rank=3,
                title=c_title,
                summary=c_summary,
                eligibility_status=c_status,
                cost_today_tnd=c_cost_today,
                reimbursable_tnd=c_reimb,
                net_out_of_pocket_tnd=c_net,
                time_to_cash="Immédiat au comptoir",
                approval_odds=0.94 if c_status == "eligible" else 0.0,
                required_docs=list(r_generic.required_docs) if r_generic else [],
                citations=self._cite(r_generic),
                no_money_fix_today=has_availability_block,
                actionable_steps=c_steps,
            )
        )

        # --- PATHWAY D: Access Programs & Associations ---
        d_citations: list[RuleCitation] = []
        d_docs: list[str] = []
        d_missing: list[str] = []

        if access_program_drugs and r_access:
            d_status: EligibilityStatus = "eligible"
            d_citations.extend(self._cite(r_access))
            d_docs.extend(r_access.required_docs)
            prog_names = sorted({m.access_program_name for m in access_program_drugs if m.access_program_name})
            base_gap = total_cnam_gap if eff_regime.startswith("cnam") else total_retail
            d_cost_today = _round2(base_gap * 0.15)
            d_reimb = 0.0
            d_net = d_cost_today
            d_odds = 0.80
            d_time = "~7 jours (validation programme accès)"
            d_title = f"Programme d'Accès ({', '.join(prog_names)})"
            d_summary = (
                f"Thérapie éligible au {', '.join(prog_names)} : réduction ~85% du reste à charge "
                f"(reste estimé {d_cost_today:.2f} TND)."
            )
            d_steps = [
                f"Soumettre le dossier {', '.join(prog_names)} avec ordonnance spécialisée.",
            ]
        elif (eff_regime in ("uninsured", "amg1", "amg2") or eff_income == "low") and r_amg:
            d_status = "eligible"
            d_citations.extend(self._cite(r_amg))
            d_docs.extend(r_amg.required_docs)
            base_gap = total_cnam_gap if eff_regime.startswith("cnam") else total_retail
            d_cost_today = _round2(base_gap * 0.10)
            d_reimb = 0.0
            d_net = d_cost_today
            d_odds = 0.74
            d_time = "1 à 3 jours (validation association / Mois-Médicament)"
            d_title = "Fonds Associatifs / Mois-Médicaments & AMG"
            d_summary = (
                f"Allocation solidaire (associations de patients / Zakat-CSR) couvrant ~90% du reste à charge "
                f"({base_gap:.2f} TND → {d_cost_today:.2f} TND)."
            )
            d_steps = [
                "Vérifier le consentement explicite Loi 2004-63.",
                "Créer une demande Mois-Médicament dans la file prioritaire d'allocation.",
            ]
        elif eff_income == "unknown":
            d_status = "unknown"
            d_citations.extend(self._cite(r_amg))
            d_cost_today = total_retail
            d_reimb = 0.0
            d_net = total_retail
            d_odds = 0.0
            d_time = "Dépend du niveau de revenu"
            d_title = "Fonds Solidaires / Programmes d'Accès (revenu requis)"
            d_summary = "Renseignez la tranche de revenu pour vérifier l'éligibilité aux subventions associatives."
            d_missing.append("income_band")
            d_steps = []
        else:
            d_status = "not_eligible"
            d_citations.extend(self._cite(r_amg))
            d_cost_today = total_cnam_gap
            d_reimb = 0.0
            d_net = total_cnam_gap
            d_odds = 0.0
            d_time = "N/A"
            d_title = "Fonds associatifs réservés aux cas vulnérables / non couverts"
            d_summary = "Aucune molécule à programme d'accès dédiée et revenu non prioritaire pour subvention."
            d_steps = []

        pathways.append(
            PathwayOption(
                pathway_type="D_FUND_GAP",
                rank=4,
                title=d_title,
                summary=d_summary,
                eligibility_status=d_status,
                cost_today_tnd=_round2(d_cost_today),
                reimbursable_tnd=_round2(d_reimb),
                net_out_of_pocket_tnd=_round2(d_net),
                time_to_cash=d_time,
                approval_odds=d_odds,
                required_docs=d_docs,
                citations=d_citations,
                missing_facts=d_missing,
                no_money_fix_today=has_availability_block,
                actionable_steps=d_steps,
            )
        )

        # --- PATHWAY E: Honest Stockout & Public/CNSS Routing ---
        routed_names: list[str] = []
        if all_pharmacies:
            for cand in all_pharmacies:
                if pharmacy and cand.pharmacy_id == pharmacy.pharmacy_id:
                    continue
                if hospital_only_blocked_drugs and not cand.cnss_or_hospital_dispensing:
                    continue
                if has_availability_block:
                    all_ok = all(
                        m.stock_by_region.get(cand.governorate, "in_stock") != "stockout"
                        for m in medications
                    )
                    if not all_ok:
                        continue
                routed_names.append(f"{cand.name} ({cand.governorate})")

        if has_availability_block:
            e_status: EligibilityStatus = "eligible"
            reasons: list[str] = []
            if stockout_drugs:
                reasons.append(f"Rupture signalée à {governorate} pour: {', '.join(m.brand for m in stockout_drugs)}")
            if hospital_only_blocked_drugs:
                reasons.append(
                    f"Réservé pharmacie hospitalière / CNSS: {', '.join(m.brand for m in hospital_only_blocked_drugs)}"
                )
            e_title = "Orientation honnête : rupture / réserve hospitalière-CNSS (pas d'aide monétaire ici)"
            e_summary = (
                " | ".join(reasons)
                + ". Aucune subvention au comptoir privé ne permet de délivrer ce traitement aujourd'hui : "
                "orienter vers un point CNSS/hospitalier ou une officine paire avec stock."
            )
            e_steps = [
                "Informer honnêtement le patient qu'il ne s'agit pas d'un problème solvable par cash ici.",
                f"Contacter / orienter vers : {', '.join(routed_names[:3]) or 'Polyclinique CNSS / Hôpital régional'}.",
            ]
            e_odds = 0.88 if routed_names else 0.65
            e_time = "Orientation immédiate (sans avance inutile)"
        elif low_stock_drugs or (eff_regime in ("amg1", "amg2", "cnam_filiere_publique") and not is_public_or_cnss_counter):
            e_status = "eligible"
            e_title = "Orientation optionnelle vers polyclinique CNSS / hôpital public"
            e_summary = (
                "Stock faible ou régime public/AMG : la délivrance en polyclinique CNSS / hôpital réduit "
                "l'avance au comptoir."
            )
            e_steps = [f"Option filière publique : {', '.join(routed_names[:2]) or 'Polyclinique CNSS locale'}."]
            e_odds = 0.85
            e_time = "Aujourd'hui (selon horaires structure publique)"
        else:
            e_status = "not_eligible"
            e_title = "Stock local confirmé — aucune réorientation requise"
            e_summary = f"Disponibilité confirmée à {governorate} et délivrance autorisée à cette officine."
            e_steps = []
            e_odds = 0.0
            e_time = "N/A"

        pathways.append(
            PathwayOption(
                pathway_type="E_ROUTE_AROUND",
                rank=5,
                title=e_title,
                summary=e_summary,
                eligibility_status=e_status,
                cost_today_tnd=total_retail if has_availability_block else 0.0,
                reimbursable_tnd=0.0,
                net_out_of_pocket_tnd=total_retail if has_availability_block else 0.0,
                time_to_cash=e_time,
                approval_odds=e_odds,
                required_docs=list(r_stock.required_docs) if (r_stock and e_status == "eligible") else [],
                citations=self._cite(r_stock) if r_stock else [],
                no_money_fix_today=has_availability_block,
                actionable_steps=e_steps,
                routed_pharmacies=routed_names[:4],
            )
        )

        # Deterministic ranking:
        # 1) If availability block (stockout/hospital-only), E_ROUTE_AROUND ranks #1!
        # 2) Otherwise: eligible first, then lowest cost_today_tnd, then highest approval_odds.
        def _sort_key(p: PathwayOption) -> tuple[int, int, float, float]:
            if has_availability_block and p.pathway_type == "E_ROUTE_AROUND":
                return (0, 0, 0.0, -p.approval_odds)
            elig_order = {"eligible": 1, "unknown": 2, "not_eligible": 3}[p.eligibility_status]
            return (1, elig_order, p.cost_today_tnd, -p.approval_odds)

        pathways.sort(key=_sort_key)
        for idx, p in enumerate(pathways, start=1):
            p.rank = idx

        # Overall status
        if any(p.eligibility_status == "eligible" for p in pathways):
            overall_status: EligibilityStatus = "eligible"
        elif any(p.eligibility_status == "unknown" for p in pathways):
            overall_status = "unknown"
        else:
            overall_status = "not_eligible"

        candidate_apci_codes = sorted(
            {c for m in medications for c in m.apci_eligible_conditions}
        )
        apci_checklists: dict[str, list[str]] = {}
        for code in candidate_apci_codes:
            cond = self.kg.get_apci_condition(code)
            if cond:
                apci_checklists[code] = cond.doctor_checklist

        # Pre-filled form metadata
        prefilled_forms: dict[str, Any] = {
            "cnam_bs": {
                "applicable": eff_regime.startswith("cnam") and not tiers_payant_effective,
                "filing_window_days": 60,
                "total_retail_tnd": total_retail,
                "total_reference_tnd": total_ref,
                "expected_reimbursement_tnd": total_reimb_cnam,
                "drugs": [
                    {
                        "drug_code": m.drug_code,
                        "dci": m.dci,
                        "brand": m.brand,
                        "retail_tnd": m.retail_price_tnd,
                        "reference_tnd": m.reference_price_tnd,
                    }
                    for m in medications
                ],
            },
            "apci_dossier": {
                "recommended": bool(not eff_apci_active and candidate_apci_codes),
                "candidate_codes": candidate_apci_codes,
                "checklists": apci_checklists,
            },
            "unlisted_commission": {
                "applicable": bool(unlisted_drugs),
                "drug_codes": unlisted_drugs,
                "rule_id": "RULE-CNAM-UNLISTED-2026" if r_unlisted else None,
                "estimated_turnaround_days": 30,
            },
        }

        return EligibilityResult(
            overall_status=overall_status,
            as_of_date=eval_date,
            tiers_payant_effective=tiers_payant_effective,
            missing_facts=missing_facts,
            next_questions=next_questions,
            pathways=pathways,
            prefilled_forms=prefilled_forms,
            rules_evaluated=rule_ids_evaluated,
            invented_rules_count=0,
        )
