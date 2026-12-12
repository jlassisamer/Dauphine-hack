"""Versioned Tunisian Program Knowledge Graph with time-travel & curator sign-off."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
import uuid

from .models import (
    APCICondition,
    ProgramRule,
    RuleCitation,
    TimelineMilestone,
)


DEFAULT_AS_OF_DATE = "2026-11-15"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_seed_apci_conditions() -> list[APCICondition]:
    """Return Tunisia's 24 official CNAM APCI chronic condition codes."""
    raw = [
        ("APCI-01", "Diabète (insulino-dépendant et non insulino-dépendant)", "السكري", "Endocrinologie", ["insuline glargine", "metformine", "gliclazide"]),
        ("APCI-02", "Hypertension artérielle sévère (HTA)", "ارتفاع ضغط الدم الحاد", "Cardiologie", ["amlodipine", "losartan", "ramipril"]),
        ("APCI-03", "Cardiopathies ischémiques et valvulopathies", "أمراض القلب والشرايين", "Cardiologie", ["atorvastatine", "clopidogrel", "bisoprolol"]),
        ("APCI-04", "Insuffisance cardiaque chronique", "قصور القلب المزمن", "Cardiologie", ["furosémide", "sacubitril/valsartan", "carvédilol"]),
        ("APCI-05", "Asthme chronique et BPCO sévère", "الربو المزمن وانسداد الشعب الهوائية", "Pneumologie", ["salbutamol", "budésonide", "fluticasone"]),
        ("APCI-06", "Insuffisance rénale chronique", "القصور الكلوي المزمن", "Néphrologie", ["époétine alfa", "sévélamer"]),
        ("APCI-07", "Affections malignes (Oncologie / Hémopathies)", "الأمراض السرطانية", "Oncologie", ["imatinib", "bevacizumab", "tamoxifène"]),
        ("APCI-08", "Greffe d'organe et suivi post-transplantation", "زراعة الأعضاء", "Transplantation", ["tacrolimus", "mycophénolate", "ciclosporine"]),
        ("APCI-09", "Maladies auto-immunes systémiques (Lupus, sclérodermie)", "أمراض المناعة الذاتية", "Médecine interne", ["hydroxychloroquine", "azathioprine"]),
        ("APCI-10", "Polyarthrite rhumatoïde et spondyloarthrites", "التهاب المفاصل الروماتويدي", "Rhumatologie", ["méthotrexate", "léflunomide", "adalimumab"]),
        ("APCI-11", "Sclérose en plaques", "التصلب اللويحي", "Neurologie", ["interféron bêta", "fingolimod"]),
        ("APCI-12", "Épilepsie grave et pharmacorésistante", "الصرع المزمن", "Neurologie", ["lévétiracétam", "valproate", "carbamazépine"]),
        ("APCI-13", "Psychoses chroniques et troubles psychiatriques graves", "الاضطرابات النفسية المزمنة", "Psychiatrie", ["rispéridone", "olanzapine", "lithium"]),
        ("APCI-14", "Maladie de Parkinson", "مرض باركنسون", "Neurologie", ["lévodopa/carbidopa", "pramipexole"]),
        ("APCI-15", "Maladies inflammatoires chroniques de l'intestin (Crohn / RCH)", "التهاب الأمعاء المزمن", "Gastro-entérologie", ["mésalazine", "infliximab"]),
        ("APCI-16", "Hépatites chroniques actives B et C", "التهاب الكبد المزمن ب وج", "Hépatologie", ["ténofovir", "entécavir"]),
        ("APCI-17", "Déficit immunitaire chronique / VIH", "نقص المناعة المزمن", "Infectiologie", ["antirétroviraux", "immunoglobulines"]),
        ("APCI-18", "Hémophilie et troubles sévères de l'hémostase", "الهيموفيليا واضطرابات التخثر", "Hématologie", ["facteur VIII", "facteur IX"]),
        ("APCI-19", "Mucoviscidose", "التليف الكيسي", "Pneumologie", ["dornase alfa", "pancréatine"]),
        ("APCI-20", "Thalassémie majeure et drépanocytose", "الثلاسيميا وفقر الدم المنجلي", "Hématologie", ["déférasirox", "hydroxyurée"]),
        ("APCI-21", "Glaucome chronique sévère", "الماء الأزرق المزمن", "Ophtalmologie", ["latanoprost", "timolol"]),
        ("APCI-22", "Dysthyroïdies sévères et hypothyroïdie chronique", "اضطرابات الغدة الدرقية المزمنة", "Endocrinologie", ["lévothyroxine", "carbimazole"]),
        ("APCI-23", "Ostéoporose sévère et maladies métaboliques osseuses", "هشاشة العظام الحادة", "Rhumatologie", ["alendronate", "zolédronate"]),
        ("APCI-24", "Tuberculose et affections respiratoires chroniques graves", "السل والأمراض التنفسية الخطيرة", "Pneumologie", ["rifampicine", "isoniazide"]),
    ]
    conditions: list[APCICondition] = []
    for code, name_fr, name_ar, category, dcis in raw:
        conditions.append(
            APCICondition(
                code=code,
                name_fr=name_fr,
                name_ar=name_ar,
                category=category,
                typical_dcis=dcis,
                doctor_checklist=[
                    f"Formulaire CNAM Demande d'Admission APCI ({code} — {name_fr})",
                    "Compte rendu médical détaillé signé par le médecin traitant / spécialiste",
                    "Bilans biologiques / imagerie confirmant le diagnostic chronique",
                    "Copie CIN / Carte d'assuré CNAM (ou Identifiant Unique Santé)",
                    "Ordonnance chronique de renouvellement (DCI et posologie)",
                ],
            )
        )
    return conditions


def build_seed_rules() -> list[ProgramRule]:
    """Return seeded Tunisian program rules with temporal validity and curator sign-off."""
    return [
        ProgramRule(
            rule_id="RULE-TP-PRE-2026-11",
            program_name="CNAM Tiers Payant Officinal (Régime Pré-Suspension)",
            pathway_type="A_ENTITLEMENT",
            title="Tiers payant actif en pharmacie de ville conventionnée (avant 1 nov 2026)",
            description=(
                "Avant le 1er novembre 2026, les pharmacies d'officine conventionnées appliquent "
                "le tiers payant CNAM pour la filière privée et les affections APCI : le patient "
                "ne règle au comptoir que le ticket modérateur et l'éventuel dépassement du tarif de référence."
            ),
            valid_from="2025-10-01",
            valid_to="2026-10-31",
            source_name="Convention CNAM-SPOT (Filière Privée)",
            source_url="https://www.cnam.nat.tn/tiers-payant-officine",
            curator_approved_by="Dr. Amira Ben Salah (Curatrice CNAM)",
            approved_at="2025-10-01T08:00:00Z",
            status="approved",
            conditions={"tiers_payant_default": True, "applies_to": ["cnam_filiere_privee"]},
            required_docs=["Carte CNAM valide", "Ordonnance médicale", "Décision APCI si applicable"],
            reimbursement_rate=0.70,
            turnaround_days=0,
            notes="Remplacé au 2026-11-01 par la suspension du tiers payant en officine privée.",
        ),
        ProgramRule(
            rule_id="RULE-TP-POST-2026-11",
            program_name="Suspension du Tiers Payant Officinal (1er Nov 2026)",
            pathway_type="A_ENTITLEMENT",
            title="Suspension du tiers payant en pharmacie privée — avance au comptoir & BS 60 jours",
            description=(
                "À partir du 1er novembre 2026, le tiers payant est suspendu en pharmacie privée "
                "(filière privée) hors polycliniques CNSS et pharmacies hospitalières : l'assuré "
                "règle le montant intégral au comptoir et dépose un Bulletin de Soins (BS) sous 60 jours."
            ),
            valid_from="2026-11-01",
            valid_to=None,
            source_name="Circulaire CNAM / SPOT — Suspension Tiers Payant Nov 2026",
            source_url="https://www.cnam.nat.tn/circulaire-nov-2026-tiers-payant",
            curator_approved_by="Dr. Amira Ben Salah (Curatrice CNAM)",
            approved_at="2026-10-28T14:30:00Z",
            status="approved",
            conditions={"tiers_payant_default": False, "applies_to": ["cnam_filiere_privee"]},
            required_docs=[
                "Bulletin de Soins (BS) complété et cacheté",
                "Ordonnance originale",
                "Vignettes / codes-barres des médicaments",
                "Facture acquittée / reçu officinal",
            ],
            reimbursement_rate=0.70,
            filing_window_days=60,
            turnaround_days=30,
            notes="Déclenche l'éligibilité au Pont Sanad (Pathway B) pour éviter le renoncement aux soins.",
        ),
        ProgramRule(
            rule_id="RULE-APCI-100",
            program_name="Couverture CNAM APCI 100% (24 Affections Chroniques)",
            pathway_type="A_ENTITLEMENT",
            title="Prise en charge APCI à 100% du tarif de référence CNAM",
            description=(
                "Les assurés titulaires d'une décision APCI active (24 affections lourdes ou chroniques) "
                "bénéficient d'une couverture à 100% sur la base du tarif de référence CNAM. En filière publique/CNSS "
                "ou sous tiers payant actif, l'avance sur tarif de référence est nulle ; sous suspension du tiers payant, "
                "le montant de référence est remboursé à 100% via BS."
            ),
            valid_from="2024-01-01",
            valid_to=None,
            source_name="Décret CNAM APCI — Liste des 24 affections prises en charge intégralement",
            source_url="https://www.cnam.nat.tn/apci-affections-chroniques",
            curator_approved_by="Dr. Amira Ben Salah (Curatrice CNAM)",
            approved_at="2024-01-05T09:00:00Z",
            status="approved",
            conditions={"requires_apci_active": True},
            required_docs=[
                "Attestation / décision APCI en cours de validité",
                "Ordonnance conforme à l'APCI déclarée",
                "Vignettes des boîtes délivrées",
            ],
            reimbursement_rate=1.0,
            filing_window_days=60,
            turnaround_days=21,
        ),
        ProgramRule(
            rule_id="RULE-CNAM-BS-60D",
            program_name="Remboursement CNAM Filière Remboursement & Délai BS 60 Jours",
            pathway_type="A_ENTITLEMENT",
            title="Dépôt Bulletin de Soins sous 60 jours calendaires au tarif de référence",
            description=(
                "Tout assuré CNAM avançant les frais de médicaments remboursables doit déposer son "
                "Bulletin de Soins (BS) dans un délai strict de 60 jours. Le remboursement est calculé "
                "sur min(prix public, tarif de référence) au taux du régime (70% standard, 100% APCI)."
            ),
            valid_from="2024-01-01",
            valid_to=None,
            source_name="Guide Assuré CNAM — Procédure Bulletin de Soins (60 jours)",
            source_url="https://www.cnam.nat.tn/remboursement-bs-60j",
            curator_approved_by="Karim Gharbi (Curateur Social)",
            approved_at="2024-01-10T10:00:00Z",
            status="approved",
            conditions={"filing_window_days": 60},
            required_docs=[
                "Bulletin de Soins (BS) signé",
                "Ordonnance originale datée",
                "Vignettes collées sur le BS",
            ],
            reimbursement_rate=0.70,
            filing_window_days=60,
            turnaround_days=30,
        ),
        ProgramRule(
            rule_id="RULE-CNAM-UNLISTED-2026",
            program_name="Commission Hebdomadaire CNAM Médicaments Hors-Liste (Loi de Finances 2026)",
            pathway_type="A_ENTITLEMENT",
            title="Accord exceptionnel hebdomadaire pour thérapies coûteuses / hors nomenclature",
            description=(
                "La commission médicale hebdomadaire de la CNAM statue dans un délai moyen d'un mois (~30 jours) "
                "sur les médicaments hors-liste ou à autorisation préalable (ex: oncologie, biothérapies), "
                "financés via le compte spécial fiscalisé institué par la Loi de Finances 2026."
            ),
            valid_from="2026-01-01",
            valid_to=None,
            source_name="Loi de Finances Tunisie 2026 — Fonds Médicaments Hors-Liste CNAM",
            source_url="https://www.finances.gov.tn/loi-finances-2026-sante-cnam",
            curator_approved_by="Dr. Amira Ben Salah (Curatrice CNAM)",
            approved_at="2026-01-04T11:00:00Z",
            status="approved",
            conditions={"requires_unlisted_eligible": True},
            required_docs=[
                "Dossier Commission Médicale CNAM Hors-Liste",
                "Rapport circonstancié du médecin hospitalier / oncologue",
                "Devis / facture proforma pharmaceutique",
                "Preuve d'affiliation CNAM active",
            ],
            reimbursement_rate=1.0,
            turnaround_days=30,
        ),
        ProgramRule(
            rule_id="RULE-BRIDGE-VOUCHER-2026",
            program_name="Fonds Pont Sanad (E-Voucher Plafonné Spécifique au Médicament)",
            pathway_type="B_BRIDGE",
            title="E-bon Sanad d'avance sur part remboursable CNAM (jamais en espèces)",
            description=(
                "Lorsque l'assuré subit un choc de trésorerie au comptoir (suspension du tiers payant ou attente BS/commission), "
                "Sanad émet un e-voucher plafonné et affecté exclusivement aux médicaments prescrits, réglé à "
                "l'officine sous 2 jours ouvrés et remboursé au fonds dès liquidation du BS CNAM (< 60 jours)."
            ),
            valid_from="2026-01-01",
            valid_to=None,
            source_name="Charte Opérationnelle Fonds Pont Sanad — Pilote Pharmacie",
            source_url="https://sanad.tn/rules/revolving-bridge-voucher",
            curator_approved_by="Karim Gharbi (Curateur Social)",
            approved_at="2026-01-15T09:30:00Z",
            status="approved",
            conditions={"requires_cnam_reimbursable": True, "never_cash": True},
            required_docs=[
                "Consentement explicite Loi 2004-63",
                "Preuve d'ouverture de droit CNAM / BS déposé",
                "Engagement de cession de remboursement BS au Fonds Pont",
            ],
            reimbursement_rate=1.0,
            filing_window_days=60,
            turnaround_days=0,
        ),
        ProgramRule(
            rule_id="RULE-GENERIC-PARTIAL-7D",
            program_name="Substitution Générique au Tarif de Référence & Délivrance Fractionnée 7 Jours",
            pathway_type="C_LOWER_PRICE",
            title="Générique bioéquivalent sans dépassement ou pont fractionné 7 jours",
            description=(
                "Le pharmacien propose le générique bioéquivalent aligné au tarif de référence CNAM pour "
                "supprimer le dépassement de marque, et peut délivrer un fractionnement de 7 jours (avec "
                "validation prescripteur/cadre réglementaire) pour maintenir l'observance sans avance mensuelle complète."
            ),
            valid_from="2024-01-01",
            valid_to=None,
            source_name="Code de la Pharmacie Tunisie & Tarif de Référence CNAM",
            source_url="https://www.dpm.tn/substitution-generique-fractionnement",
            curator_approved_by="Dr. Mehdi Khelifi (Pharmacien Référent)",
            approved_at="2024-02-01T10:00:00Z",
            status="approved",
            conditions={"supports_generic_substitution": True, "partial_fill_days": 7},
            required_docs=[
                "Accord du patient pour substitution générique bioéquivalente",
                "Validation prescripteur si fractionnement 7 jours sur molécule critique",
            ],
            turnaround_days=0,
        ),
        ProgramRule(
            rule_id="RULE-ACCESS-MINISTRY-NEAPOLIS",
            program_name="Programme d'Accès Ministère de la Santé & Neapolis Pharma Access",
            pathway_type="D_FUND_GAP",
            title="Co-paiement réduit / gratuité ciblée (Oncologie & Spécialités)",
            description=(
                "Pour les thérapies onéreuses éligibles (ex: Imatinib via Neapolis Pharma Access Program "
                "ou molécules du Programme d'Accès du Ministère de la Santé), le reste à charge non couvert "
                "peut être absorbé à hauteur de 80% à 100% selon critère social et clinique."
            ),
            valid_from="2025-06-01",
            valid_to=None,
            source_name="Convention Accès Thérapeutique MSP / Neapolis Pharma",
            source_url="https://www.santetunisie.rns.tn/programmes-acces-medicaments",
            curator_approved_by="Dr. Amira Ben Salah (Curatrice CNAM)",
            approved_at="2025-06-01T09:00:00Z",
            status="approved",
            conditions={"requires_access_program_drug": True},
            required_docs=[
                "Formulaire Programme d'Accès Neapolis / Ministère",
                "Ordonnance spécialisée et attestation sociale",
            ],
            reimbursement_rate=0.85,
            turnaround_days=7,
        ),
        ProgramRule(
            rule_id="RULE-AMG-ASSOC-2026",
            program_name="AMG1 / AMG2 & Subventions Associations de Patients (Mois-Médicaments)",
            pathway_type="D_FUND_GAP",
            title="Prise en charge AMG1/AMG2 et fonds solidaires associatifs pour patients sans couverture",
            description=(
                "Les détenteurs de cartes AMG1 (gratuité) et AMG2 (tarif réduit) sont orientés vers les "
                "structures publiques. Pour les patients à faible revenu ou non assurés confrontés à une urgence "
                "en officine, Sanad mobilise les lignes associatives (ATD Diabète, Espoir Oncologie, Zakat/CSR)."
            ),
            valid_from="2024-01-01",
            valid_to=None,
            source_name="Ministère des Affaires Sociales (AMG1/AMG2) & Réseau Associatif Santé",
            source_url="https://www.social.gov.tn/amg-assistance-medicale",
            curator_approved_by="Karim Gharbi (Curateur Social)",
            approved_at="2024-01-12T12:00:00Z",
            status="approved",
            conditions={"eligible_regimes": ["amg1", "amg2", "uninsured"], "income_bands": ["low", "middle"]},
            required_docs=[
                "Carnet AMG1 ou AMG2 (si applicable)",
                "Consentement explicite Loi 2004-63 pour orientation associative",
            ],
            reimbursement_rate=0.90,
            turnaround_days=3,
        ),
        ProgramRule(
            rule_id="RULE-STOCKOUT-ROUTING",
            program_name="Protocole d'Orientation Honnête — Rupture de Stock & Réserve Hospitalière/CNSS",
            pathway_type="E_ROUTE_AROUND",
            title="Orientation vérifiée vers polyclinique CNSS, pharmacie hospitalière ou officine paire",
            description=(
                "Lorsqu'un médicament est en rupture régionale ou réservé aux pharmacies hospitalières/CNSS, "
                "aucune aide financière en officine privée ne résout la disponibilité immédiate. Sanad signale "
                "honnêtement l'absence de solution monétaire aujourd'hui et oriente vers le point de délivrance actif."
            ),
            valid_from="2024-01-01",
            valid_to=None,
            source_name="Pharmacie Centrale de Tunisie (PCT) & Réseau Polycliniques CNSS",
            source_url="https://www.pct.com.tn/disponibilite-et-circuits",
            curator_approved_by="Dr. Mehdi Khelifi (Pharmacien Référent)",
            approved_at="2024-03-01T08:30:00Z",
            status="approved",
            conditions={"triggers_on": ["stockout", "hospital_or_cnss_only"]},
            required_docs=[
                "Ordonnance originale",
                "Fiche de transfert / appel vérifié au point de délivrance CNSS ou hôpital",
            ],
            turnaround_days=0,
        ),
        ProgramRule(
            rule_id="RULE-DRAFT-ZERO-COPAY-BRAND",
            program_name="BROUILLON : Extension 100% Marque Princeps sans Tarif de Référence",
            pathway_type="A_ENTITLEMENT",
            title="[DRAFT] Proposition d'exonération du dépassement de marque pour l'insuline",
            description=(
                "Règle en attente de validation curateur : proposerait la prise en charge à 100% du prix public "
                "des marques princeps sans plafonnement au tarif de référence. NE DOIT PAS être utilisée avant approbation."
            ),
            valid_from="2026-11-01",
            valid_to=None,
            source_name="Note de proposition interne — En attente validation CNAM",
            source_url="https://sanad.tn/drafts/zero-copay-brand",
            curator_approved_by=None,
            approved_at=None,
            status="draft",
            conditions={"experimental": True},
            required_docs=["Validation curateur requise"],
            reimbursement_rate=1.0,
        ),
        ProgramRule(
            rule_id="RULE-DEP-2023-COPAY",
            program_name="Plafond Ticket Modérateur 2023 (Abrogé)",
            pathway_type="A_ENTITLEMENT",
            title="[DEPRECATED] Ancien plafond annuel forfaitaire 2023",
            description="Ancien barème abrogé fin 2023.",
            valid_from="2023-01-01",
            valid_to="2023-12-31",
            source_name="Archive CNAM 2023",
            source_url="https://www.cnam.nat.tn/archives/2023",
            curator_approved_by="Dr. Amira Ben Salah (Curatrice CNAM)",
            approved_at="2023-01-02T09:00:00Z",
            status="deprecated",
        ),
    ]


def build_seed_timeline() -> list[TimelineMilestone]:
    """Return historical Tunisian health-financing policy milestones."""
    return [
        TimelineMilestone(
            milestone_id="MS-2025-10",
            date="2025-10-01",
            title="Tensions sur le Tiers Payant Officinal",
            summary="Maintien conventionnel précaire en officine privée avec allongement des délais de règlement CNAM.",
            affected_rule_ids=["RULE-TP-PRE-2026-11"],
            impact_tag="pre_suspension",
        ),
        TimelineMilestone(
            milestone_id="MS-2025-12",
            date="2025-12-15",
            title="Renouvellement transitoire CNAM-SPOT",
            summary="Prolongation temporaire des accords d'officine en attendant la réforme de financement 2026.",
            affected_rule_ids=["RULE-TP-PRE-2026-11", "RULE-CNAM-BS-60D"],
            impact_tag="transition",
        ),
        TimelineMilestone(
            milestone_id="MS-2026-01",
            date="2026-01-01",
            title="Loi de Finances 2026 — Fonds Médicaments Hors-Liste & Pilote Pont Sanad",
            summary=(
                "Ouverture du compte fiscalisé pour la commission hebdomadaire CNAM des molécules hors-liste "
                "(délai ~1 mois) et lancement du pilote e-voucher Fonds Pont."
            ),
            affected_rule_ids=["RULE-CNAM-UNLISTED-2026", "RULE-BRIDGE-VOUCHER-2026"],
            impact_tag="new_funding",
        ),
        TimelineMilestone(
            milestone_id="MS-2026-11",
            date="2026-11-01",
            title="Suspension du Tiers Payant en Pharmacie Privée",
            summary=(
                "Bascule nationale vers le paiement intégral au comptoir en officine privée et remboursement "
                "sur dépôt de Bulletin de Soins (BS) sous 60 jours — hausse brutale des besoins de pont de trésorerie."
            ),
            affected_rule_ids=["RULE-TP-PRE-2026-11", "RULE-TP-POST-2026-11", "RULE-BRIDGE-VOUCHER-2026"],
            impact_tag="major_disruption",
        ),
    ]


class KnowledgeGraph:
    """In-memory + store-syncable versioned Knowledge Graph with strict curator gating."""

    def __init__(
        self,
        rules: Optional[list[ProgramRule]] = None,
        apci_conditions: Optional[list[APCICondition]] = None,
        timeline: Optional[list[TimelineMilestone]] = None,
    ) -> None:
        self._rules: dict[str, ProgramRule] = {}
        for r in (rules if rules is not None else build_seed_rules()):
            self._rules[r.rule_id] = r.model_copy(deep=True)

        self._apci: dict[str, APCICondition] = {
            c.code: c.model_copy(deep=True)
            for c in (apci_conditions if apci_conditions is not None else build_seed_apci_conditions())
        }
        self._timeline: list[TimelineMilestone] = [
            m.model_copy(deep=True)
            for m in (timeline if timeline is not None else build_seed_timeline())
        ]

    @staticmethod
    def _is_active_on_date(rule: ProgramRule, as_of_date: str) -> bool:
        if rule.valid_from > as_of_date:
            return False
        if rule.valid_to is not None and as_of_date > rule.valid_to:
            return False
        return True

    def get_rules(
        self,
        as_of_date: Optional[str] = None,
        include_drafts: bool = False,
        include_deprecated: bool = False,
    ) -> list[ProgramRule]:
        """List rules, optionally filtered by temporal validity and draft/deprecated flags."""
        results: list[ProgramRule] = []
        for rule in self._rules.values():
            if rule.status == "draft" and not include_drafts:
                continue
            if rule.status == "deprecated" and not include_deprecated:
                continue
            if as_of_date is not None and not self._is_active_on_date(rule, as_of_date):
                continue
            results.append(rule.model_copy(deep=True))
        results.sort(key=lambda r: (r.pathway_type, r.valid_from, r.rule_id))
        return results

    def get_approved_active_rules(self, as_of_date: str = DEFAULT_AS_OF_DATE) -> list[ProgramRule]:
        """Return ONLY curator-approved rules whose valid_from/valid_to spans as_of_date."""
        active: list[ProgramRule] = []
        for rule in self._rules.values():
            if rule.status != "approved":
                continue
            if not rule.curator_approved_by:
                continue
            if self._is_active_on_date(rule, as_of_date):
                active.append(rule.model_copy(deep=True))
        active.sort(key=lambda r: (r.pathway_type, r.valid_from, r.rule_id))
        return active

    def get_rule(self, rule_id: str) -> Optional[ProgramRule]:
        rule = self._rules.get(rule_id)
        return rule.model_copy(deep=True) if rule else None

    def propose_rule(self, rule_data: ProgramRule | dict[str, Any]) -> ProgramRule:
        """Create a new draft rule. Cannot bypass curator approval."""
        if isinstance(rule_data, ProgramRule):
            payload = rule_data.model_dump()
        else:
            payload = dict(rule_data)
        if not payload.get("rule_id"):
            payload["rule_id"] = f"RULE-DRAFT-{uuid.uuid4().hex[:8].upper()}"
        payload["status"] = "draft"
        payload["curator_approved_by"] = None
        payload["approved_at"] = None
        rule = ProgramRule(**payload)
        self._rules[rule.rule_id] = rule
        return rule.model_copy(deep=True)

    def approve_rule(
        self,
        rule_id: str,
        approved_by: str,
        approved_at: Optional[str] = None,
    ) -> ProgramRule:
        """Curator sign-off activating a draft rule."""
        if not approved_by or not approved_by.strip():
            raise ValueError("Curator name (approved_by) is required to approve a rule.")
        rule = self._rules.get(rule_id)
        if rule is None:
            raise KeyError(f"Rule '{rule_id}' not found")
        if rule.status == "deprecated":
            raise ValueError(f"Deprecated rule '{rule_id}' cannot be re-approved")
        rule.status = "approved"
        rule.curator_approved_by = approved_by.strip()
        rule.approved_at = approved_at or _utc_now_iso()
        self._rules[rule_id] = rule
        return rule.model_copy(deep=True)

    def deprecate_rule(self, rule_id: str, valid_to: Optional[str] = None) -> ProgramRule:
        """Mark an existing rule deprecated."""
        rule = self._rules.get(rule_id)
        if rule is None:
            raise KeyError(f"Rule '{rule_id}' not found")
        rule.status = "deprecated"
        if valid_to:
            rule.valid_to = valid_to
        self._rules[rule_id] = rule
        return rule.model_copy(deep=True)

    def get_apci_conditions(self) -> list[APCICondition]:
        return [c.model_copy(deep=True) for c in sorted(self._apci.values(), key=lambda x: x.code)]

    def get_apci_condition(self, code: str) -> Optional[APCICondition]:
        cond = self._apci.get(code)
        return cond.model_copy(deep=True) if cond else None

    def get_timeline(self) -> list[TimelineMilestone]:
        return [m.model_copy(deep=True) for m in sorted(self._timeline, key=lambda x: x.date)]

    def diff_rules(self, date_a: str, date_b: str) -> dict[str, Any]:
        """Compare approved active rules between two dates for time-travel inspection."""
        rules_a = {r.rule_id: r for r in self.get_approved_active_rules(date_a)}
        rules_b = {r.rule_id: r for r in self.get_approved_active_rules(date_b)}
        only_a = [r.model_dump() for rid, r in rules_a.items() if rid not in rules_b]
        only_b = [r.model_dump() for rid, r in rules_b.items() if rid not in rules_a]
        shared = [r.model_dump() for rid, r in rules_a.items() if rid in rules_b]
        return {
            "date_a": date_a,
            "date_b": date_b,
            "removed_or_expired": only_a,
            "added_or_activated": only_b,
            "unchanged_active": shared,
        }

    @staticmethod
    def to_citation(rule: ProgramRule) -> RuleCitation:
        """Convert an approved ProgramRule to a traceable RuleCitation."""
        if rule.status != "approved" or not rule.curator_approved_by:
            raise ValueError(f"Cannot cite unapproved rule '{rule.rule_id}'")
        return RuleCitation(
            rule_id=rule.rule_id,
            program_name=rule.program_name,
            source_name=rule.source_name,
            source_url=rule.source_url,
            valid_from=rule.valid_from,
            valid_to=rule.valid_to,
            curator_approved_by=rule.curator_approved_by,
        )
