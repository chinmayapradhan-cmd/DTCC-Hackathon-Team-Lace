"""
Case Management Service: timeline builder, actions, evidence export.
"""

import json
import logging
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models import (
    Case, CaseEvent, Alert, Transaction, Rule, AuditLog, Customer,
)

logger = logging.getLogger(__name__)


VALID_ACTIONS = {"ASSIGN", "ADD_NOTE", "REQUEST_INFO", "ESCALATE", "CLOSE"}

PRIORITY_MAP = {"critical": "CRITICAL", "high": "HIGH", "medium": "MED", "low": "LOW"}


def list_cases(
    db: Session,
    status: str | None = None,
    customer_id: int | None = None,
) -> list[dict]:
    q = db.query(Case)
    if status:
        q = q.filter(Case.status == status)
    if customer_id:
        q = q.filter(Case.customer_id == customer_id)
    q = q.order_by(Case.created_at.desc())
    cases = q.all()

    results = []
    for c in cases:
        customer = db.query(Customer).filter(Customer.id == c.customer_id).first()
        alert_count = db.query(Alert).filter(
            Alert.evidence_json.contains(f'"case_id": {c.id}')
        ).count()
        results.append({
            "id": c.id,
            "customer_id": c.customer_id,
            "customer_name": customer.name if customer else "Unknown",
            "status": c.status,
            "priority": c.priority,
            "alert_count": alert_count,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "closed_at": c.closed_at.isoformat() if c.closed_at else None,
        })
    return results


def get_case_detail(db: Session, case_id: int) -> dict | None:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        return None

    customer = db.query(Customer).filter(Customer.id == case.customer_id).first()

    alerts = (
        db.query(Alert)
        .filter(Alert.customer_id == case.customer_id)
        .order_by(Alert.created_at.asc())
        .all()
    )
    case_alerts = [a for a in alerts if _alert_belongs_to_case(a, case_id)]

    txn_ids: set[int] = set()
    for a in case_alerts:
        if a.transaction_id:
            txn_ids.add(a.transaction_id)
        ev = json.loads(a.evidence_json) if a.evidence_json else {}
        for tid in ev.get("txns_involved", []):
            txn_ids.add(int(tid))

    transactions = []
    if txn_ids:
        transactions = (
            db.query(Transaction)
            .filter(Transaction.id.in_(txn_ids))
            .order_by(Transaction.timestamp.asc())
            .all()
        )

    case_events = (
        db.query(CaseEvent)
        .filter(CaseEvent.case_id == case_id)
        .order_by(CaseEvent.created_at.asc())
        .all()
    )

    audit_logs = (
        db.query(AuditLog)
        .filter(
            AuditLog.object_type.in_(["case", "alert"]),
        )
        .order_by(AuditLog.created_at.asc())
        .all()
    )
    relevant_audit = []
    alert_ids = {a.id for a in case_alerts}
    for log in audit_logs:
        if log.object_type == "case" and log.object_id == case_id:
            relevant_audit.append(log)
        elif log.object_type == "alert" and log.object_id in alert_ids:
            relevant_audit.append(log)

    timeline = _build_timeline(case, case_alerts, transactions, case_events, relevant_audit)

    return {
        "id": case.id,
        "customer_id": case.customer_id,
        "customer_name": customer.name if customer else "Unknown",
        "status": case.status,
        "priority": case.priority,
        "created_at": case.created_at.isoformat() if case.created_at else None,
        "closed_at": case.closed_at.isoformat() if case.closed_at else None,
        "alerts": [_serialize_alert(a) for a in case_alerts],
        "transactions": [_serialize_txn(t) for t in transactions],
        "timeline": timeline,
        "audit_logs": [_serialize_audit(a) for a in relevant_audit],
    }


def perform_action(
    db: Session,
    case_id: int,
    action_type: str,
    note: str,
    actor: str,
) -> dict:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        return {"error": "Case not found"}

    if action_type not in VALID_ACTIONS:
        return {"error": f"Invalid action_type. Must be one of: {', '.join(VALID_ACTIONS)}"}

    if action_type == "CLOSE":
        case.status = "CLOSED"
        case.closed_at = datetime.now(timezone.utc)
    elif action_type == "ESCALATE":
        case.priority = "CRITICAL"
        case.status = "ESCALATED"

    event = CaseEvent(
        case_id=case_id,
        event_type=action_type,
        payload_json=json.dumps({
            "actor": actor,
            "note": note,
            "action_type": action_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }),
    )
    db.add(event)

    db.add(AuditLog(
        actor=actor,
        action=f"CASE_{action_type}",
        object_type="case",
        object_id=case_id,
        metadata_json=json.dumps({
            "action_type": action_type,
            "note": note,
        }),
    ))
    db.commit()

    return {
        "case_id": case_id,
        "action_type": action_type,
        "new_status": case.status,
        "new_priority": case.priority,
        "event_id": event.id,
    }


def export_evidence(db: Session, case_id: int) -> dict | None:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        return None

    customer = db.query(Customer).filter(Customer.id == case.customer_id).first()

    alerts = db.query(Alert).filter(Alert.customer_id == case.customer_id).all()
    case_alerts = [a for a in alerts if _alert_belongs_to_case(a, case_id)]

    txn_ids: set[int] = set()
    rule_ids: set[int] = set()
    for a in case_alerts:
        if a.transaction_id:
            txn_ids.add(a.transaction_id)
        if a.rule_id:
            rule_ids.add(a.rule_id)
        ev = json.loads(a.evidence_json) if a.evidence_json else {}
        for tid in ev.get("txns_involved", []):
            txn_ids.add(int(tid))

    transactions = []
    if txn_ids:
        transactions = db.query(Transaction).filter(Transaction.id.in_(txn_ids)).all()

    rules = []
    if rule_ids:
        rules = db.query(Rule).filter(Rule.id.in_(rule_ids)).all()

    case_events = db.query(CaseEvent).filter(CaseEvent.case_id == case_id).order_by(CaseEvent.created_at.asc()).all()

    alert_ids = {a.id for a in case_alerts}
    audit_logs = (
        db.query(AuditLog)
        .filter(
            ((AuditLog.object_type == "case") & (AuditLog.object_id == case_id))
            | ((AuditLog.object_type == "alert") & (AuditLog.object_id.in_(alert_ids)))
        )
        .order_by(AuditLog.created_at.asc())
        .all()
    )

    return {
        "evidence_packet": {
            "version": "1.0",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "case": {
                "id": case.id,
                "customer_id": case.customer_id,
                "customer_name": customer.name if customer else "Unknown",
                "status": case.status,
                "priority": case.priority,
                "created_at": case.created_at.isoformat() if case.created_at else None,
                "closed_at": case.closed_at.isoformat() if case.closed_at else None,
            },
            "alerts": [
                {
                    "id": a.id,
                    "typology": a.typology,
                    "severity": a.severity,
                    "status": a.status,
                    "evidence": json.loads(a.evidence_json) if a.evidence_json else {},
                    "created_at": a.created_at.isoformat() if a.created_at else None,
                }
                for a in case_alerts
            ],
            "rule_traces": [
                {
                    "id": r.id,
                    "name": r.name,
                    "rule_type": r.rule_type,
                    "version": r.version,
                    "params": json.loads(r.params_json) if r.params_json else {},
                    "active": r.active,
                }
                for r in rules
            ],
            "transactions": [
                {
                    "id": t.id,
                    "customer_id": t.customer_id,
                    "counterparty": t.counterparty,
                    "direction": t.direction,
                    "amount": t.amount,
                    "currency": t.currency,
                    "timestamp": t.timestamp.isoformat() if t.timestamp else None,
                }
                for t in transactions
            ],
            "case_events": [
                {
                    "id": e.id,
                    "event_type": e.event_type,
                    "payload": json.loads(e.payload_json) if e.payload_json else {},
                    "created_at": e.created_at.isoformat() if e.created_at else None,
                }
                for e in case_events
            ],
            "audit_trail": [
                {
                    "id": l.id,
                    "actor": l.actor,
                    "action": l.action,
                    "object_type": l.object_type,
                    "object_id": l.object_id,
                    "metadata": json.loads(l.metadata_json) if l.metadata_json else {},
                    "created_at": l.created_at.isoformat() if l.created_at else None,
                }
                for l in audit_logs
            ],
        }
    }


def _alert_belongs_to_case(alert: Alert, case_id: int) -> bool:
    if alert.status == "CLUSTERED":
        ev = json.loads(alert.evidence_json) if alert.evidence_json else {}
        return ev.get("case_id") == case_id
    return False


def _build_timeline(
    case: Case,
    alerts: list[Alert],
    transactions: list[Transaction],
    case_events: list[CaseEvent],
    audit_logs: list[AuditLog],
) -> list[dict]:
    items: list[dict] = []

    for t in transactions:
        items.append({
            "timestamp": t.timestamp.isoformat() if t.timestamp else "",
            "event_type": "TXN_INGESTED",
            "title": f"Transaction #{t.id} ingested",
            "description": f"{t.direction} ${t.amount:,.2f} {t.currency}: {t.counterparty}",
            "variant": "info",
            "details": {
                "txn_id": t.id,
                "direction": t.direction,
                "amount": t.amount,
                "counterparty": t.counterparty,
            },
        })

    for a in alerts:
        ev = json.loads(a.evidence_json) if a.evidence_json else {}
        rule_name = ev.get("rule_name", "Unknown")
        rule_version = ev.get("rule_version", "?")
        params = ev.get("params_used", {})

        items.append({
            "timestamp": a.created_at.isoformat() if a.created_at else "",
            "event_type": "AML_RULE_FIRED",
            "title": f"Rule fired: {rule_name} v{rule_version}",
            "description": f"Parameters: {json.dumps(params)}" if params else "Deterministic rule evaluation",
            "variant": "warning",
            "details": {
                "alert_id": a.id,
                "rule_name": rule_name,
                "rule_version": rule_version,
                "params": params,
            },
        })

        status_map = {
            "CLUSTERED": ("ALERT_CLUSTERED", f"Alert #{a.id} clustered into Case #{case.id}", ev.get("clustering_rationale", ""), "info"),
            "SUPPRESSED": ("ALERT_SUPPRESSED", f"Alert #{a.id} suppressed", ev.get("suppression_rationale", ""), "neutral"),
        }
        if a.status in status_map:
            etype, title, desc, variant = status_map[a.status]
            items.append({
                "timestamp": a.created_at.isoformat() if a.created_at else "",
                "event_type": etype,
                "title": title,
                "description": desc,
                "variant": variant,
                "details": {"alert_id": a.id, "status": a.status, "rationale": desc},
            })
        else:
            items.append({
                "timestamp": a.created_at.isoformat() if a.created_at else "",
                "event_type": "ALERT_RAISED",
                "title": f"Alert #{a.id} raised: {a.typology}",
                "description": f"Severity: {a.severity} | {ev.get('explanation', '')}",
                "variant": "danger",
                "details": {"alert_id": a.id, "severity": a.severity, "typology": a.typology},
            })

    for e in case_events:
        payload = json.loads(e.payload_json) if e.payload_json else {}
        actor = payload.get("actor", "system")
        note = payload.get("note", "")
        action = e.event_type

        variant = "default"
        if action == "CLOSE":
            variant = "success"
        elif action == "ESCALATE":
            variant = "danger"
        elif action in ("ASSIGN", "REQUEST_INFO"):
            variant = "warning"
        elif action == "ADD_NOTE":
            variant = "info"
        elif action == "CASE_OPENED":
            variant = "danger"

        items.append({
            "timestamp": e.created_at.isoformat() if e.created_at else "",
            "event_type": action,
            "title": f"{action.replace('_', ' ').title()}: {actor}",
            "description": note or payload.get("rationale", ""),
            "variant": variant,
            "details": payload,
        })

    items.sort(key=lambda x: x["timestamp"])
    for i, item in enumerate(items):
        item["id"] = i + 1

    return items


def _serialize_alert(a: Alert) -> dict:
    ev = json.loads(a.evidence_json) if a.evidence_json else {}
    return {
        "id": a.id,
        "customer_id": a.customer_id,
        "transaction_id": a.transaction_id,
        "typology": a.typology,
        "severity": a.severity,
        "rule_id": a.rule_id,
        "status": a.status,
        "evidence": ev,
        "created_at": a.created_at.isoformat() if a.created_at else None,
    }


def _serialize_txn(t: Transaction) -> dict:
    return {
        "id": t.id,
        "customer_id": t.customer_id,
        "counterparty": t.counterparty,
        "direction": t.direction,
        "amount": t.amount,
        "currency": t.currency,
        "timestamp": t.timestamp.isoformat() if t.timestamp else None,
    }


def _serialize_audit(a: AuditLog) -> dict:
    return {
        "id": a.id,
        "actor": a.actor,
        "action": a.action,
        "object_type": a.object_type,
        "object_id": a.object_id,
        "metadata": json.loads(a.metadata_json) if a.metadata_json else {},
        "created_at": a.created_at.isoformat() if a.created_at else None,
    }
