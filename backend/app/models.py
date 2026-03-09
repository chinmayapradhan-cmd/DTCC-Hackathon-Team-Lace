from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Text,
    ForeignKey, Index
)
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    country = Column(String, nullable=False)
    risk_score = Column(Float, default=0.0)
    kyc_status = Column(String, default="PENDING")
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    documents = relationship("Document", back_populates="customer")
    ubo_relations = relationship("UBORelation", back_populates="customer")
    transactions = relationship("Transaction", back_populates="customer")
    alerts = relationship("Alert", back_populates="customer")
    cases = relationship("Case", back_populates="customer")


class Document(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    doc_type = Column(String, nullable=False)
    file_path = Column(String, nullable=False)
    extracted_json = Column(Text, default="{}")
    confidence_json = Column(Text, default="{}")
    checksum = Column(String, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    customer = relationship("Customer", back_populates="documents")


class UBORelation(Base):
    __tablename__ = "ubo_relations"
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    owner_name = Column(String, nullable=False)
    owner_type = Column(String, nullable=False)
    ownership_pct = Column(Float, nullable=False)
    created_at = Column(DateTime, default=utcnow)

    customer = relationship("Customer", back_populates="ubo_relations")


class Watchlist(Base):
    __tablename__ = "watchlists"
    id = Column(Integer, primary_key=True, index=True)
    list_name = Column(String, nullable=False)
    version = Column(String, nullable=False)
    entries_json = Column(Text, default="[]")
    created_at = Column(DateTime, default=utcnow)


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        Index("ix_transactions_customer_timestamp", "customer_id", "timestamp"),
    )
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    counterparty = Column(String, nullable=False)
    direction = Column(String, nullable=False)
    amount = Column(Float, nullable=False)
    currency = Column(String, default="USD")
    timestamp = Column(DateTime, default=utcnow)

    customer = relationship("Customer", back_populates="transactions")
    alerts = relationship("Alert", back_populates="transaction")


class Rule(Base):
    __tablename__ = "rules"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    rule_type = Column(String, nullable=False)
    version = Column(String, default="1")
    params_json = Column(Text, default="{}")
    active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)

    alerts = relationship("Alert", back_populates="rule")


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        Index("ix_alerts_customer_created_status", "customer_id", "created_at", "status"),
    )
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    transaction_id = Column(Integer, ForeignKey("transactions.id"), nullable=True)
    typology = Column(String, nullable=False)
    severity = Column(String, default="medium")
    rule_id = Column(Integer, ForeignKey("rules.id"), nullable=True)
    status = Column(String, default="OPEN")
    evidence_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=utcnow)

    customer = relationship("Customer", back_populates="alerts")
    transaction = relationship("Transaction", back_populates="alerts")
    rule = relationship("Rule", back_populates="alerts")


class Case(Base):
    __tablename__ = "cases"
    __table_args__ = (
        Index("ix_cases_customer_status", "customer_id", "status"),
    )
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    status = Column(String, default="OPEN")
    priority = Column(String, default="MED")
    created_at = Column(DateTime, default=utcnow)
    closed_at = Column(DateTime, nullable=True)

    customer = relationship("Customer", back_populates="cases")
    events = relationship("CaseEvent", back_populates="case")


class CaseEvent(Base):
    __tablename__ = "case_events"
    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("cases.id"), nullable=False)
    event_type = Column(String, nullable=False)
    payload_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=utcnow)

    case = relationship("Case", back_populates="events")


class RegSource(Base):
    __tablename__ = "reg_sources"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    url = Column(String, nullable=False)
    last_hash = Column(String, nullable=True)
    last_checked_at = Column(DateTime, nullable=True)

    updates = relationship("RegUpdate", back_populates="source")


class RegUpdate(Base):
    __tablename__ = "reg_updates"
    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("reg_sources.id"), nullable=False)
    detected_at = Column(DateTime, default=utcnow)
    old_hash = Column(String, nullable=True)
    new_hash = Column(String, nullable=True)
    summary = Column(Text, default="")
    tags_json = Column(Text, default="[]")
    raw_snapshot_path = Column(String, nullable=True)

    source = relationship("RegSource", back_populates="updates")


class Approval(Base):
    __tablename__ = "approvals"
    id = Column(Integer, primary_key=True, index=True)
    artifact_type = Column(String, nullable=False)
    artifact_ref_json = Column(Text, default="{}")
    proposed_by = Column(String, nullable=False)
    approved_by = Column(String, nullable=True)
    status = Column(String, default="PENDING")
    comment = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
    decided_at = Column(DateTime, nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True, index=True)
    actor = Column(String, nullable=False)
    action = Column(String, nullable=False)
    object_type = Column(String, nullable=False)
    object_id = Column(Integer, nullable=False)
    metadata_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    sender = Column(String, nullable=False)
    subject = Column(String, nullable=False)
    body = Column(Text, nullable=False)
    category = Column(String, default="GENERAL")
    priority = Column(String, default="NORMAL")
    status = Column(String, default="PENDING")
    decided_by = Column(String, nullable=True)
    decision_comment = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
    decided_at = Column(DateTime, nullable=True)
