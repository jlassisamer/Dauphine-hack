"""Operational LLM agents for Sanad; deterministic services remain authoritative."""
from __future__ import annotations
from datetime import datetime, timezone
import os
from typing import Any
import uuid
from .store import SanadStore

class AgentBlockedError(RuntimeError):
    """A real model could not be called; callers must never substitute fake output."""

class PatientSupportAgent:
    role = "patient_support"
    model = os.getenv("SANAD_AGENT_MODEL", "gpt-4.1-mini")
    def __init__(self, store: SanadStore) -> None: self.store = store
    def _patient_context(self, patient_id: str) -> dict[str, Any]:
        patient = self.store.get_patient(patient_id)
        if patient is None: raise KeyError("Patient introuvable")
        return {"patient_id": patient.patient_id, "preferred_language": patient.preferred_language, "governorate": patient.governorate, "regime": patient.regime, "apci_active": patient.apci_active, "apci_codes": patient.apci_codes, "consent_active": patient.has_consent(), "vouchers": [v.model_dump(mode="json") for v in self.store.list_vouchers(patient_id)]}
    def respond(self, patient_id: str, message: str, language: str) -> dict[str, Any]:
        if not os.getenv("OPENAI_API_KEY"): raise AgentBlockedError("OPENAI_API_KEY is not configured; no model call was made.")
        try:
            from openai import OpenAI
        except ImportError as exc: raise AgentBlockedError("OpenAI SDK is not installed; no model call was made.") from exc
        context = self._patient_context(patient_id)  # real backend tool invocation
        run_id = f"RUN-{uuid.uuid4().hex[:12].upper()}"; started = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        system = """You are Sanad's Patient Support Agent for Tunisia medication-access cases. Explain only the verified context in French, Tunisian Derja, or Arabic. Do not diagnose, prescribe, alter medication, promise funding, declare eligibility, or invent rules, deadlines, voucher status, or documents. State uncertainty plainly and keep under 120 words."""
        try:
            response = OpenAI().responses.create(model=self.model, instructions=system, input=[{"role": "user", "content": f"Language: {language}\nVerified context: {context}\nPatient message: {message}"}])
            output = response.output_text.strip()
            if not output: raise RuntimeError("Model returned no text")
            trace = {"run_id": run_id, "agent": self.role, "model": self.model, "status": "completed", "started_at": started, "completed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "provider_response_id": getattr(response, "id", None), "tools_invoked": ["get_patient_context"], "input_patient_id": patient_id}
            self.store.add_agent_run(trace); return {"run": trace, "text": output}
        except Exception as exc:
            trace = {"run_id": run_id, "agent": self.role, "model": self.model, "status": "failed", "started_at": started, "completed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "tools_invoked": ["get_patient_context"], "error": str(exc)}
            self.store.add_agent_run(trace); raise AgentBlockedError(f"Model execution failed: {exc}") from exc
