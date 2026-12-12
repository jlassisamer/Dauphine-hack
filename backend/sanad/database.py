"""Normalized SQLAlchemy persistence for SANAD's production operational core."""
from __future__ import annotations
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from typing import Any, Iterator
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker
from .config import Settings

def utcnow() -> datetime: return datetime.now(timezone.utc)
class Base(DeclarativeBase): pass

class UserRow(Base):
    __tablename__ = "users"; user_id: Mapped[str] = mapped_column(String(32), primary_key=True); username: Mapped[str] = mapped_column(String(80), unique=True, index=True); role: Mapped[str] = mapped_column(String(32), index=True); password_hash: Mapped[str] = mapped_column(Text); active: Mapped[bool] = mapped_column(Boolean, default=True); created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
class PharmacyRow(Base):
    __tablename__ = "pharmacies"; pharmacy_id: Mapped[str] = mapped_column(String(64), primary_key=True); name: Mapped[str] = mapped_column(String(200)); governorate: Mapped[str] = mapped_column(String(80), index=True); city: Mapped[str] = mapped_column(String(80)); active: Mapped[bool] = mapped_column(Boolean, default=True)
class MedicationRow(Base):
    __tablename__ = "medications"; drug_code: Mapped[str] = mapped_column(String(64), primary_key=True); brand: Mapped[str] = mapped_column(String(200)); therapeutic_class: Mapped[str] = mapped_column(String(120), default=""); active: Mapped[bool] = mapped_column(Boolean, default=True)
class AssistanceRequestRow(Base):
    __tablename__ = "assistance_requests"; request_id: Mapped[str] = mapped_column(String(32), primary_key=True); beneficiary_id: Mapped[str] = mapped_column(String(64), index=True); pharmacy_id: Mapped[str] = mapped_column(ForeignKey("pharmacies.pharmacy_id"), index=True); drug_code: Mapped[str] = mapped_column(ForeignKey("medications.drug_code"), index=True); governorate: Mapped[str] = mapped_column(String(80), index=True); requested_amount_tnd: Mapped[float] = mapped_column(Numeric(12,2)); verified_gap_tnd: Mapped[float] = mapped_column(Numeric(12,2)); clinical_urgency: Mapped[int] = mapped_column(Integer); financial_need: Mapped[str] = mapped_column(String(16)); access_barrier: Mapped[str] = mapped_column(String(16)); preferred_language: Mapped[str] = mapped_column(String(12)); intake_channel: Mapped[str] = mapped_column(String(32)); consent_granted: Mapped[bool] = mapped_column(Boolean); status: Mapped[str] = mapped_column(String(32), index=True); reviewer_note: Mapped[str] = mapped_column(Text, default=""); submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow); reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True)); priority_score: Mapped[float | None] = mapped_column(Numeric(8,2)); priority_explanation_json: Mapped[str] = mapped_column(Text, default="[]")
    __table_args__ = (CheckConstraint("clinical_urgency BETWEEN 1 AND 5"), CheckConstraint("verified_gap_tnd > 0"), Index("ix_requests_status_priority", "status", "priority_score"))
class DonationRow(Base):
    __tablename__ = "donations"; donation_id: Mapped[str] = mapped_column(String(32), primary_key=True); donor_label: Mapped[str] = mapped_column(String(160)); amount_tnd: Mapped[float] = mapped_column(Numeric(12,2)); remaining_tnd: Mapped[float] = mapped_column(Numeric(12,2)); governorate_preference: Mapped[str | None] = mapped_column(String(80), index=True); medication_category: Mapped[str | None] = mapped_column(String(120)); status: Mapped[str] = mapped_column(String(32), index=True); committed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow); payment_reference: Mapped[str | None] = mapped_column(String(160), unique=True)
    __table_args__ = (CheckConstraint("amount_tnd > 0"), CheckConstraint("remaining_tnd >= 0"), Index("ix_donations_match", "status", "governorate_preference"))
class AllocationRow(Base):
    __tablename__ = "allocations"; allocation_id: Mapped[str] = mapped_column(String(32), primary_key=True); request_id: Mapped[str] = mapped_column(ForeignKey("assistance_requests.request_id"), index=True); donation_id: Mapped[str] = mapped_column(ForeignKey("donations.donation_id"), index=True); amount_tnd: Mapped[float] = mapped_column(Numeric(12,2)); priority_score: Mapped[float] = mapped_column(Numeric(8,2)); rationale_json: Mapped[str] = mapped_column(Text); status: Mapped[str] = mapped_column(String(32), index=True); proposed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow); approved_by: Mapped[str | None] = mapped_column(ForeignKey("users.user_id")); approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True)); pharmacy_confirmation_id: Mapped[str | None] = mapped_column(String(160), unique=True); dispensed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (CheckConstraint("amount_tnd > 0"), Index("ix_allocations_request_status", "request_id", "status"))
class SecurityAuditRow(Base):
    __tablename__ = "security_audit_events"; event_id: Mapped[str] = mapped_column(String(32), primary_key=True); timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True); actor_id: Mapped[str | None] = mapped_column(String(32), index=True); action: Mapped[str] = mapped_column(String(64)); resource_type: Mapped[str] = mapped_column(String(64)); resource_id: Mapped[str | None] = mapped_column(String(64)); outcome: Mapped[str] = mapped_column(String(32)); details_json: Mapped[str] = mapped_column(Text, default="{}")

class Database:
    def __init__(self, settings: Settings):
        settings.validate(); self.engine = create_engine(settings.database_url, future=True, echo=settings.database_echo, pool_pre_ping=True); self.sessions = sessionmaker(self.engine, expire_on_commit=False, future=True)
    @contextmanager
    def transaction(self) -> Iterator[Session]:
        session = self.sessions()
        try:
            with session.begin(): yield session
        finally: session.close()
    def healthcheck(self) -> None:
        with self.engine.connect() as connection: connection.exec_driver_sql("SELECT 1")
