"""Modules 4 & 5: Entitlement-Gap Detector (APCI) & Adherence/Rupture Predictor.

Key privacy & safety guarantees:
- Entitlement-Gap Detector only inspects patients with explicit, non-revoked
  Organic Law 2004-63 consent.
- Adherence & Rupture Predictor strictly enforces `outreach_only=True` and NEVER
  gates or denies financial/medication aid, and outputs regional & age-band
  fairness audit metrics.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any, Optional

from .knowledge_graph import DEFAULT_AS_OF_DATE
from .models import GapAlert, Medication, Patient, RuptureAlert
from .store import SanadStore


def _parse_date(date_str: str) -> datetime:
    return datetime.strptime(date_str[:10], "%Y-%m-%d")


def detect_apci_gaps(
    store: SanadStore,
    patient_id: Optional[str] = None,
    only_consented: bool = True,
) -> list[GapAlert]:
    """Inspect consented pseudonymized refill histories for unfiled APCI candidates.

    Flags patients without active APCI (or missing the relevant APCI code) who have
    repeated chronic-class refills billed at co-pay / full-pay rates.
    """
    meds_by_code = store.get_medications_map()
    patients = [store.get_patient(patient_id)] if patient_id else store.list_patients()
    alerts: list[GapAlert] = []

    for patient in patients:
        if patient is None:
            continue
        consented = patient.has_consent()
        if only_consented and not consented:
            continue

        # Only CNAM-affiliated patients can file an APCI dossier (or flag if CNAM)
        if not patient.regime.startswith("cnam"):
            continue

        # Group non-APCI co-pay refills by candidate APCI code
        code_events: dict[str, list[tuple[Any, Medication]]] = defaultdict(list)
        for ev in patient.refill_history:
            med = meds_by_code.get(ev.drug_code)
            if med is None or not med.apci_eligible_conditions:
                continue
            is_copay_or_full = (not ev.apci_billed) and (ev.copay_rate > 0.0 or ev.paid_tnd > 0.0)
            if not is_copay_or_full:
                continue
            for apci_code in med.apci_eligible_conditions:
                if patient.apci_active and apci_code in patient.apci_codes:
                    continue
                code_events[apci_code].append((ev, med))

        if not code_events:
            continue

        # Pick strongest candidate APCI condition for this patient
        best_code, matched_pairs = max(
            code_events.items(),
            key=lambda kv: (len(kv[1]), sum(ev.paid_tnd for ev, _ in kv[1])),
        )
        # Require chronic signal (>= 2 co-pay refills OR >= 1 high-urgency chronic refill)
        total_refills = len(matched_pairs)
        max_urgency = max(med.clinical_urgency_weight for _, med in matched_pairs)
        if total_refills < 2 and max_urgency < 4.0:
            continue

        cond = store.kg.get_apci_condition(best_code)
        if cond is None:
            continue

        unique_drugs = sorted({ev.drug_code for ev, _ in matched_pairs})
        avg_copay_per_refill = sum(ev.paid_tnd for ev, _ in matched_pairs) / max(1, total_refills)
        # Under APCI 100% reference coverage, only overage above reference price remains
        avg_overage = sum(
            max(0.0, med.retail_price_tnd - med.reference_price_tnd)
            for _, med in matched_pairs
        ) / max(1, total_refills)
        monthly_savings = max(0.0, avg_copay_per_refill - avg_overage)
        # Also include avoided co-pay on standard 30% reference portion if current copay was lower
        if monthly_savings < 1.0:
            monthly_savings = sum(
                min(med.retail_price_tnd, med.reference_price_tnd) * (1.0 - med.cnam_reimbursement_rate)
                for _, med in matched_pairs
            ) / max(1, total_refills)

        estimated_annual_savings = round(monthly_savings * 12.0, 2)
        confidence = min(0.97, round(0.58 + 0.10 * total_refills + 0.04 * len(unique_drugs), 2))

        alerts.append(
            GapAlert(
                alert_id=f"GAP-{patient.patient_id}-{best_code}",
                patient_id=patient.patient_id,
                pseudonym=patient.pseudonym,
                governorate=patient.governorate,
                inferred_apci_code=best_code,
                inferred_condition_name=f"{cond.name_fr} ({cond.name_ar})",
                confidence=confidence,
                consent_verified=consented,
                recent_copay_refills=total_refills,
                estimated_annual_savings_tnd=estimated_annual_savings,
                supporting_drug_codes=unique_drugs,
                doctor_checklist=list(cond.doctor_checklist),
                status="flagged",
            )
        )

    alerts.sort(key=lambda a: (-a.confidence, -a.estimated_annual_savings_tnd, a.patient_id))
    return alerts


def generate_doctor_apci_checklist(
    store: SanadStore,
    patient_id: str,
    apci_code: Optional[str] = None,
) -> dict[str, Any]:
    """Generate a 1-page doctor-ready APCI dossier checklist for a consented patient."""
    patient = store.get_patient(patient_id)
    if patient is None:
        raise KeyError(f"Patient '{patient_id}' not found")
    if not patient.has_consent():
        raise PermissionError(f"Patient '{patient_id}' has not granted active consent (Organic Law 2004-63)")

    gaps = detect_apci_gaps(store, patient_id=patient_id, only_consented=True)
    chosen_gap = gaps[0] if gaps else None
    code = apci_code or (chosen_gap.inferred_apci_code if chosen_gap else "APCI-01")
    cond = store.kg.get_apci_condition(code)
    if cond is None:
        raise KeyError(f"APCI code '{code}' not found")

    return {
        "patient_id": patient.patient_id,
        "pseudonym": patient.pseudonym,
        "governorate": patient.governorate,
        "regime": patient.regime,
        "consent_verified": True,
        "apci_code": cond.code,
        "condition_fr": cond.name_fr,
        "condition_ar": cond.name_ar,
        "category": cond.category,
        "estimated_annual_savings_tnd": chosen_gap.estimated_annual_savings_tnd if chosen_gap else 0.0,
        "supporting_drug_codes": chosen_gap.supporting_drug_codes if chosen_gap else [],
        "checklist_items": cond.doctor_checklist,
        "clinical_note": (
            f"Patient suivi en {patient.governorate} présentant des renouvellements chroniques "
            f"éligibles à l'exonération {cond.code} ({cond.name_fr})."
        ),
    }


def compute_fairness_audit(
    alerts: list[RuptureAlert],
    patients: list[Patient],
) -> dict[str, Any]:
    """Compute regional (governorate) and age-band parity/fairness metrics."""
    patient_by_id = {p.patient_id: p for p in patients}

    def _group_stats(group_fn) -> list[dict[str, Any]]:
        buckets: dict[str, list[RuptureAlert]] = defaultdict(list)
        for al in alerts:
            pat = patient_by_id.get(al.patient_id)
            key = group_fn(al, pat)
            buckets[key].append(al)
        rows: list[dict[str, Any]] = []
        for group_name, items in sorted(buckets.items()):
            high_cnt = sum(1 for i in items if i.risk_level == "high")
            avg_hazard = round(sum(i.hazard_score for i in items) / len(items), 3)
            rows.append(
                {
                    "group": group_name,
                    "count": len(items),
                    "high_risk_count": high_cnt,
                    "high_risk_rate": round(high_cnt / len(items), 3),
                    "avg_hazard_score": avg_hazard,
                }
            )
        return rows

    by_gov = _group_stats(lambda al, _: al.governorate)
    by_age = _group_stats(lambda al, pat: pat.age_band if pat else al.age_band)

    def _disparity(rows: list[dict[str, Any]]) -> float:
        rates = [r["avg_hazard_score"] for r in rows if r["count"] > 0]
        if len(rates) < 2:
            return 0.0
        return round(max(rates) - min(rates), 3)

    return {
        "outreach_only_enforced": True,
        "aid_gating_prohibited": True,
        "by_governorate": by_gov,
        "by_age_band": by_age,
        "regional_hazard_spread": _disparity(by_gov),
        "age_band_hazard_spread": _disparity(by_age),
        "fairness_note": (
            "Les scores de risque servent exclusivement à prioriser l'accompagnement bienveillant "
            "(outreach_only=True) et ne bloquent jamais l'accès aux bons ou subventions."
        ),
    }


def predict_rupture_risks(
    store: SanadStore,
    reference_date: str = DEFAULT_AS_OF_DATE,
) -> dict[str, Any]:
    """Run survival/hazard adherence & rupture scoring across consented patients.

    Signals evaluated:
    - Refill gap (elapsed days since last fill vs quantity_days, plus inter-refill lateness)
    - Partial fills (quantity_days < prescribed_days)
    - Pack downsizing (pack_downsized=True)
    - High out-of-pocket copay shock (copay_rate >= 0.85)
    - Regional stock pressure & clinical urgency weight
    """
    ref_dt = _parse_date(reference_date)
    meds_by_code = store.get_medications_map()
    patients = store.list_patients()
    alerts: list[RuptureAlert] = []

    for patient in patients:
        if not patient.has_consent() or not patient.refill_history:
            continue

        # Group refill events by drug_code to assess per-therapy hazard
        events_by_drug: dict[str, list[Any]] = defaultdict(list)
        for ev in patient.refill_history:
            events_by_drug[ev.drug_code].append(ev)

        for drug_code, events in events_by_drug.items():
            events_sorted = sorted(events, key=lambda e: e.date)
            latest = events_sorted[-1]
            med = meds_by_code.get(drug_code)
            latest_dt = _parse_date(latest.date)
            days_elapsed = max(0, (ref_dt - latest_dt).days)
            days_remaining = latest.quantity_days - days_elapsed

            # Compute historical refill lateness across consecutive events
            lateness_days = 0
            for prev_ev, cur_ev in zip(events_sorted, events_sorted[1:]):
                gap = (_parse_date(cur_ev.date) - _parse_date(prev_ev.date)).days
                if gap > prev_ev.quantity_days:
                    lateness_days = max(lateness_days, gap - prev_ev.quantity_days)

            signals: list[str] = []
            hazard = 0.12

            if days_remaining <= 0:
                hazard += 0.34
                signals.append(f"Retard de renouvellement ({abs(days_remaining)}j au-delà du stock estimé)")
            elif days_remaining <= 7:
                hazard += 0.24
                signals.append(f"Fin de traitement imminente ({days_remaining}j restants)")
            elif days_remaining <= 14:
                hazard += 0.14
                signals.append(f"Marge de sécurité faible ({days_remaining}j restants)")

            if lateness_days >= 5:
                hazard += min(0.20, 0.02 * lateness_days)
                signals.append(f"Historique d'écart de renouvellement (+{lateness_days}j)")

            partial_cnt = sum(1 for e in events_sorted if e.partial_fill or e.quantity_days < e.prescribed_days)
            if partial_cnt > 0:
                hazard += 0.20
                signals.append(f"Délivrance fractionnée détectée ({partial_cnt}x)")

            downsize_cnt = sum(1 for e in events_sorted if e.pack_downsized)
            if downsize_cnt > 0:
                hazard += 0.15
                signals.append("Réduction de taille de boîte (pack downsizing)")

            if latest.copay_rate >= 0.85 and not patient.apci_active:
                hazard += 0.12
                signals.append(f"Choc de reste à charge au comptoir ({int(latest.copay_rate * 100)}%)")

            stock_lvl = med.stock_by_region.get(patient.governorate, "in_stock") if med else "in_stock"
            if stock_lvl == "stockout":
                hazard += 0.16
                signals.append(f"Rupture signalée dans le gouvernorat ({patient.governorate})")
            elif stock_lvl == "low":
                hazard += 0.08
                signals.append(f"Tension de stock à {patient.governorate}")

            if med and med.clinical_urgency_weight >= 4.5:
                hazard += 0.05

            hazard_score = round(min(0.99, max(0.05, hazard)), 2)
            days_to_rupture = max(0, days_remaining)
            if hazard_score >= 0.65 or days_to_rupture <= 3:
                risk_level = "high"
                outreach = (
                    "Appel pharmacien/accompagnant sous 24h + proposition Pont Sanad / fractionnement sécurisé "
                    "(action d'accompagnement uniquement)."
                )
            elif hazard_score >= 0.40 or days_to_rupture <= 10:
                risk_level = "medium"
                outreach = (
                    "Rappel proactif SMS/WhatsApp en langue préférée 5 jours avant épuisement + vérification BS/APCI."
                )
            else:
                risk_level = "low"
                outreach = "Suivi de routine ; rappel préventif standard à J-5."

            alerts.append(
                RuptureAlert(
                    alert_id=f"RUP-{patient.patient_id}-{drug_code}",
                    patient_id=patient.patient_id,
                    pseudonym=patient.pseudonym,
                    governorate=patient.governorate,
                    age_band=patient.age_band,
                    drug_code=drug_code,
                    dci=latest.dci,
                    hazard_score=hazard_score,
                    days_to_rupture=days_to_rupture,
                    risk_level=risk_level,  # type: ignore[arg-type]
                    signals=signals or ["Suivi de cadence nominal"],
                    outreach_only=True,
                    recommended_outreach_action=outreach,
                )
            )

    alerts.sort(key=lambda a: (-a.hazard_score, a.days_to_rupture, a.patient_id))
    fairness = compute_fairness_audit(alerts, patients)

    return {
        "reference_date": reference_date,
        "outreach_only": True,
        "total_monitored_therapies": len(alerts),
        "high_risk_count": sum(1 for a in alerts if a.risk_level == "high"),
        "alerts": alerts,
        "fairness_audit": fairness,
    }
