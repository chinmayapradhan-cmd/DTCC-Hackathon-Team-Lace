"""
KPI Computation Service: computes 12+ real metrics from DB.
"""

import json
import logging
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models import (
    Customer, Document, Alert, Case, CaseEvent,
    Transaction, Rule, AuditLog, Approval, RegUpdate,
)

logger = logging.getLogger(__name__)


def _parse_dt(dt_str: str | None) -> datetime | None:
    if not dt_str:
        return None
    try:
        return datetime.fromisoformat(dt_str)
    except (ValueError, TypeError):
        return None


def compute_kpis(db: Session, from_dt: datetime | None = None, to_dt: datetime | None = None) -> dict:
    if not from_dt:
        from_dt = datetime(2000, 1, 1, tzinfo=timezone.utc)
    if not to_dt:
        to_dt = datetime(2099, 12, 31, tzinfo=timezone.utc)

    kyc = _compute_kyc_kpis(db, from_dt, to_dt)
    aml = _compute_aml_kpis(db, from_dt, to_dt)
    governance = _compute_governance_kpis(db, from_dt, to_dt)
    impact = _compute_rule_change_impact(db)

    return {
        "period": {
            "from": from_dt.isoformat(),
            "to": to_dt.isoformat(),
        },
        "kyc": kyc,
        "aml": aml,
        "governance": governance,
        "rule_change_impact": impact,
    }


def _compute_kyc_kpis(db: Session, from_dt: datetime, to_dt: datetime) -> dict:
    customers_with_docs = (
        db.query(Customer)
        .join(Document, Document.customer_id == Customer.id)
        .filter(Customer.created_at >= from_dt, Customer.created_at <= to_dt)
        .distinct()
        .all()
    )
    total_with_docs = len(customers_with_docs)

    verified_count = sum(1 for c in customers_with_docs if c.kyc_status == "VERIFIED")
    kyc_stp_rate = (verified_count / total_with_docs) if total_with_docs > 0 else 0.0

    turnaround_seconds = []
    for c in customers_with_docs:
        if c.kyc_status not in ("VERIFIED", "NEEDS_REVIEW"):
            continue
        docs = db.query(Document).filter(Document.customer_id == c.id).order_by(Document.created_at.asc()).all()
        if not docs:
            continue
        first_doc_time = docs[0].created_at
        decision_time = c.updated_at or c.created_at
        if first_doc_time and decision_time:
            delta = (decision_time - first_doc_time).total_seconds()
            if delta >= 0:
                turnaround_seconds.append(delta)

    avg_kyc_turnaround = (sum(turnaround_seconds) / len(turnaround_seconds)) if turnaround_seconds else 0.0

    required_fields = {"full_name", "date_of_birth", "nationality"}
    complete_count = 0
    for c in customers_with_docs:
        docs = db.query(Document).filter(Document.customer_id == c.id).all()
        all_fields: set[str] = set()
        for d in docs:
            extracted = json.loads(d.extracted_json) if d.extracted_json else {}
            all_fields.update(extracted.keys())
        if required_fields.issubset(all_fields):
            complete_count += 1
    extraction_completeness = (complete_count / total_with_docs) if total_with_docs > 0 else 0.0

    refresh_events = (
        db.query(CaseEvent)
        .filter(CaseEvent.event_type == "KYC_REFRESH")
        .all()
    )
    refresh_latencies = []
    for e in refresh_events:
        payload = json.loads(e.payload_json) if e.payload_json else {}
        trigger_time = _parse_dt(payload.get("trigger_time"))
        outcome_time = e.created_at
        if trigger_time and outcome_time:
            delta = (outcome_time - trigger_time).total_seconds()
            if delta >= 0:
                refresh_latencies.append(delta)

    if not refresh_latencies:
        audit_refresh = (
            db.query(AuditLog)
            .filter(AuditLog.action.in_(["KYC_REFRESH_TRIGGERED", "KYC_REFRESH_COMPLETED"]))
            .order_by(AuditLog.created_at.asc())
            .all()
        )
        triggers = [a for a in audit_refresh if "TRIGGER" in a.action]
        outcomes = [a for a in audit_refresh if "COMPLETED" in a.action]
        for t in triggers:
            for o in outcomes:
                if o.created_at and t.created_at and o.created_at >= t.created_at:
                    refresh_latencies.append((o.created_at - t.created_at).total_seconds())
                    break

    avg_refresh_latency = (sum(refresh_latencies) / len(refresh_latencies)) if refresh_latencies else 0.0

    return {
        "kyc_stp_rate": round(kyc_stp_rate, 4),
        "verified_count": verified_count,
        "total_with_docs": total_with_docs,
        "avg_kyc_turnaround_seconds": round(avg_kyc_turnaround, 1),
        "extraction_completeness_rate": round(extraction_completeness, 4),
        "complete_extractions": complete_count,
        "refresh_latency_seconds": round(avg_refresh_latency, 1),
    }


def _compute_aml_kpis(db: Session, from_dt: datetime, to_dt: datetime) -> dict:
    alerts_q = db.query(Alert).filter(Alert.created_at >= from_dt, Alert.created_at <= to_dt)
    alerts_generated = alerts_q.count()

    cases_q = db.query(Case).filter(Case.created_at >= from_dt, Case.created_at <= to_dt)
    cases_list = cases_q.all()
    cases_created = len(cases_list)

    if alerts_generated > 0 and cases_created > 0:
        alert_reduction_rate = max(0.0, 1.0 - (cases_created / alerts_generated))
    else:
        alert_reduction_rate = 0.0

    mttt_seconds_list = []
    mttr_seconds_list = []
    escalated_count = 0

    for case in cases_list:
        if case.status == "ESCALATED":
            escalated_count += 1

        events = (
            db.query(CaseEvent)
            .filter(CaseEvent.case_id == case.id)
            .order_by(CaseEvent.created_at.asc())
            .all()
        )

        first_action = None
        for e in events:
            if e.event_type in ("ADD_NOTE", "ASSIGN", "REQUEST_INFO", "ESCALATE", "CLOSE"):
                first_action = e
                break

        if first_action and case.created_at and first_action.created_at:
            mttt_seconds_list.append((first_action.created_at - case.created_at).total_seconds())

        if case.closed_at and case.created_at:
            mttr_seconds_list.append((case.closed_at - case.created_at).total_seconds())

    avg_mttt = (sum(mttt_seconds_list) / len(mttt_seconds_list)) if mttt_seconds_list else 0.0
    avg_mttr = (sum(mttr_seconds_list) / len(mttr_seconds_list)) if mttr_seconds_list else 0.0
    escalation_rate = (escalated_count / cases_created) if cases_created > 0 else 0.0

    return {
        "alerts_generated": alerts_generated,
        "cases_created": cases_created,
        "alert_reduction_rate": round(alert_reduction_rate, 4),
        "mttt_seconds": round(avg_mttt, 1),
        "mttr_seconds": round(avg_mttr, 1),
        "alert_to_escalation_rate": round(escalation_rate, 4),
        "escalated_cases": escalated_count,
    }


def _compute_governance_kpis(db: Session, from_dt: datetime, to_dt: datetime) -> dict:
    approved = (
        db.query(Approval)
        .filter(Approval.status == "APPROVED", Approval.decided_at.isnot(None))
        .all()
    )

    update_times = []
    for a in approved:
        ref = json.loads(a.artifact_ref_json) if a.artifact_ref_json else {}
        reg_update_id = ref.get("reg_update_id")
        if reg_update_id:
            reg_update = db.query(RegUpdate).filter(RegUpdate.id == reg_update_id).first()
            if reg_update and reg_update.detected_at and a.decided_at:
                delta = (a.decided_at - reg_update.detected_at).total_seconds()
                if delta >= 0:
                    update_times.append(delta)

    avg_time_to_update = (sum(update_times) / len(update_times)) if update_times else 0.0

    cases_all = db.query(Case).filter(Case.created_at >= from_dt, Case.created_at <= to_dt).all()
    complete_cases = 0
    total_cases = len(cases_all)

    for case in cases_all:
        alerts = db.query(Alert).filter(Alert.customer_id == case.customer_id).all()
        case_alerts = []
        for a in alerts:
            ev = json.loads(a.evidence_json) if a.evidence_json else {}
            if ev.get("case_id") == case.id or a.status == "OPEN":
                case_alerts.append(a)

        has_rule_trace = any(a.rule_id is not None for a in case_alerts)

        txn_ids = set()
        for a in case_alerts:
            if a.transaction_id:
                txn_ids.add(a.transaction_id)
            ev = json.loads(a.evidence_json) if a.evidence_json else {}
            for tid in ev.get("txns_involved", []):
                txn_ids.add(int(tid))
        has_txns = len(txn_ids) > 0

        events = db.query(CaseEvent).filter(CaseEvent.case_id == case.id).count()
        has_events = events > 0

        if has_rule_trace and has_txns and has_events:
            complete_cases += 1

    audit_completeness = (complete_cases / total_cases) if total_cases > 0 else 0.0

    return {
        "time_to_update_controls_seconds": round(avg_time_to_update, 1),
        "approvals_measured": len(update_times),
        "audit_completeness_score": round(audit_completeness, 4),
        "complete_cases": complete_cases,
        "total_cases": total_cases,
    }


def _compute_rule_change_impact(db: Session) -> dict | None:
    latest_approved = (
        db.query(Approval)
        .filter(Approval.status == "APPROVED", Approval.decided_at.isnot(None))
        .order_by(Approval.decided_at.desc())
        .first()
    )

    if not latest_approved or not latest_approved.decided_at:
        return None

    change_time = latest_approved.decided_at
    ref = json.loads(latest_approved.artifact_ref_json) if latest_approved.artifact_ref_json else {}

    window_seconds = 7 * 24 * 3600
    before_start = datetime.fromtimestamp(
        change_time.timestamp() - window_seconds, tz=timezone.utc
    )

    alerts_before = (
        db.query(Alert)
        .filter(Alert.created_at >= before_start, Alert.created_at < change_time)
        .count()
    )
    alerts_after = (
        db.query(Alert)
        .filter(Alert.created_at >= change_time)
        .count()
    )

    cases_before = (
        db.query(Case)
        .filter(Case.created_at >= before_start, Case.created_at < change_time)
        .count()
    )
    cases_after = (
        db.query(Case)
        .filter(Case.created_at >= change_time)
        .count()
    )

    return {
        "rule_name": ref.get("affected_rule_name", "unknown"),
        "rule_id": ref.get("affected_rule_id"),
        "change_timestamp": change_time.isoformat(),
        "before": {
            "alerts": alerts_before,
            "cases": cases_before,
        },
        "after": {
            "alerts": alerts_after,
            "cases": cases_after,
        },
        "alert_change_pct": round(((alerts_after - alerts_before) / alerts_before * 100) if alerts_before > 0 else 0.0, 1),
        "case_change_pct": round(((cases_after - cases_before) / cases_before * 100) if cases_before > 0 else 0.0, 1),
    }
