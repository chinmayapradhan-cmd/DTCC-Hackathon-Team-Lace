"""
AML Service: transaction streaming simulator + deterministic rules engine.
"""

import json
import logging
import random
import threading
import time
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import Transaction, Rule, Alert, AuditLog, Customer, Case, CaseEvent

logger = logging.getLogger(__name__)


COUNTERPARTIES_NORMAL = ["Vendor A", "Supplier B", "Payroll Inc", "Utility Co", "Grocery Store"]
COUNTERPARTIES_SUSPICIOUS = ["Shell Corp X", "Shell Corp Y", "Offshore Ltd", "Quick Transfer", "Unknown Wire"]

_active_streams: dict[int, threading.Event] = {}


def _generate_normal_txn(customer_id: int) -> dict:
    return {
        "customer_id": customer_id,
        "counterparty": random.choice(COUNTERPARTIES_NORMAL),
        "direction": random.choice(["IN", "OUT"]),
        "amount": round(random.uniform(100, 5000), 2),
        "currency": "USD",
    }


def _generate_structuring_txn(customer_id: int) -> dict:
    return {
        "customer_id": customer_id,
        "counterparty": random.choice(COUNTERPARTIES_SUSPICIOUS),
        "direction": "OUT",
        "amount": round(random.uniform(8500, 9999), 2),
        "currency": "USD",
    }


def _generate_rapid_inout_txn(customer_id: int, phase: str) -> dict:
    if phase == "in":
        return {
            "customer_id": customer_id,
            "counterparty": random.choice(COUNTERPARTIES_SUSPICIOUS),
            "direction": "IN",
            "amount": round(random.uniform(20000, 60000), 2),
            "currency": "USD",
        }
    else:
        return {
            "customer_id": customer_id,
            "counterparty": random.choice(COUNTERPARTIES_SUSPICIOUS),
            "direction": "OUT",
            "amount": round(random.uniform(18000, 55000), 2),
            "currency": "USD",
        }


def _run_rules_on_customer(db: Session, customer_id: int) -> list[dict]:
    fired_alerts = []
    rules = db.query(Rule).filter(Rule.active == True, Rule.rule_type == "AML").all()

    for rule in rules:
        params = json.loads(rule.params_json) if rule.params_json else {}

        if rule.name == "structuring":
            alert_data = _check_structuring(db, customer_id, rule, params)
            if alert_data:
                fired_alerts.append(alert_data)

        elif rule.name == "rapid-in-out":
            alert_data = _check_rapid_inout(db, customer_id, rule, params)
            if alert_data:
                fired_alerts.append(alert_data)

    return fired_alerts


def _check_structuring(db: Session, customer_id: int, rule: Rule, params: dict) -> dict | None:
    small_txn_threshold = params.get("threshold_amount", 10000)
    window_minutes = params.get("window_hours", 48) * 60
    min_count = params.get("min_count", 3)
    min_total = params.get("min_total", 25000)

    cutoff = datetime.now(timezone.utc) - timedelta(minutes=window_minutes)
    txns = (
        db.query(Transaction)
        .filter(
            Transaction.customer_id == customer_id,
            Transaction.timestamp >= cutoff,
            Transaction.amount < small_txn_threshold,
            Transaction.direction == "OUT",
        )
        .order_by(Transaction.timestamp.desc())
        .all()
    )

    if len(txns) < min_count:
        return None

    total = sum(t.amount for t in txns)
    if total < min_total:
        return None

    txn_ids = [t.id for t in txns]
    existing_alerts = db.query(Alert).filter(
        Alert.customer_id == customer_id,
        Alert.typology == "STRUCTURING",
        Alert.status == "OPEN",
    ).all()

    already_alerted_txns: set[int] = set()
    for ea in existing_alerts:
        ev = json.loads(ea.evidence_json) if ea.evidence_json else {}
        already_alerted_txns.update(ev.get("txns_involved", []))

    new_txn_ids = [t for t in txn_ids if t not in already_alerted_txns]
    if len(new_txn_ids) < min_count:
        return None

    new_txns = [t for t in txns if t.id in new_txn_ids]
    new_total = sum(t.amount for t in new_txns)
    if new_total < min_total:
        return None

    txn_ids = new_txn_ids
    txns_for_evidence = new_txns
    total_for_evidence = new_total

    explanation = (
        f"Structuring detected: {len(txns_for_evidence)} new outbound transactions each below "
        f"${small_txn_threshold:,.0f}, totaling ${total_for_evidence:,.2f} within "
        f"{window_minutes // 60}h window. Min count: {min_count}, min total: ${min_total:,.0f}."
    )

    evidence = {
        "rule_name": rule.name,
        "rule_version": rule.version,
        "params_used": {
            "small_txn_threshold": small_txn_threshold,
            "window_minutes": window_minutes,
            "min_count": min_count,
            "min_total": min_total,
        },
        "txns_involved": txn_ids,
        "computed_features": {
            "count": len(txns_for_evidence),
            "sum": round(total_for_evidence, 2),
            "amounts": [round(t.amount, 2) for t in txns_for_evidence],
            "time_deltas_seconds": _compute_time_deltas(txns_for_evidence),
        },
        "explanation": explanation,
    }

    return {
        "customer_id": customer_id,
        "transaction_id": txns_for_evidence[0].id,
        "typology": "STRUCTURING",
        "severity": "high" if total_for_evidence >= 50000 else "medium",
        "rule_id": rule.id,
        "evidence": evidence,
    }


def _check_rapid_inout(db: Session, customer_id: int, rule: Rule, params: dict) -> dict | None:
    window_minutes = params.get("max_gap_hours", 24) * 60
    min_inbound = params.get("min_amount", 5000)
    min_outflow_ratio = params.get("outflow_ratio_min", 0.80)

    cutoff = datetime.now(timezone.utc) - timedelta(minutes=window_minutes)
    inbound_txns = (
        db.query(Transaction)
        .filter(
            Transaction.customer_id == customer_id,
            Transaction.direction == "IN",
            Transaction.amount >= min_inbound,
            Transaction.timestamp >= cutoff,
        )
        .order_by(Transaction.timestamp.desc())
        .all()
    )

    if not inbound_txns:
        return None

    for inbound in inbound_txns:
        outbound_txns = (
            db.query(Transaction)
            .filter(
                Transaction.customer_id == customer_id,
                Transaction.direction == "OUT",
                Transaction.timestamp >= inbound.timestamp,
                Transaction.timestamp <= inbound.timestamp + timedelta(minutes=window_minutes),
            )
            .all()
        )

        outbound_total = sum(t.amount for t in outbound_txns)
        ratio = outbound_total / inbound.amount if inbound.amount > 0 else 0

        if ratio >= min_outflow_ratio:
            txn_ids = [inbound.id] + [t.id for t in outbound_txns]

            existing_alerts = db.query(Alert).filter(
                Alert.customer_id == customer_id,
                Alert.typology == "RAPID_IN_OUT",
                Alert.status == "OPEN",
            ).all()

            already_alerted_txns: set[int] = set()
            for ea in existing_alerts:
                ev = json.loads(ea.evidence_json) if ea.evidence_json else {}
                already_alerted_txns.update(ev.get("txns_involved", []))

            if inbound.id in already_alerted_txns:
                continue

            explanation = (
                f"Rapid in-out detected: ${inbound.amount:,.2f} inbound, "
                f"${outbound_total:,.2f} outbound ({ratio:.0%} outflow ratio) "
                f"within {window_minutes // 60}h window. "
                f"Min inbound: ${min_inbound:,.0f}, min outflow ratio: {min_outflow_ratio:.0%}."
            )

            evidence = {
                "rule_name": rule.name,
                "rule_version": rule.version,
                "params_used": {
                    "window_minutes": window_minutes,
                    "min_inbound": min_inbound,
                    "min_outflow_ratio": min_outflow_ratio,
                },
                "txns_involved": txn_ids,
                "computed_features": {
                    "inbound_amount": round(inbound.amount, 2),
                    "outbound_total": round(outbound_total, 2),
                    "outflow_ratio": round(ratio, 4),
                    "time_deltas_seconds": _compute_time_deltas([inbound] + outbound_txns),
                },
                "explanation": explanation,
            }

            return {
                "customer_id": customer_id,
                "transaction_id": inbound.id,
                "typology": "RAPID_IN_OUT",
                "severity": "critical" if inbound.amount >= 40000 else "high",
                "rule_id": rule.id,
                "evidence": evidence,
            }

    return None


def _compute_time_deltas(txns: list) -> list[float]:
    if len(txns) < 2:
        return []
    sorted_txns = sorted(txns, key=lambda t: t.timestamp)
    deltas = []
    for i in range(1, len(sorted_txns)):
        delta = (sorted_txns[i].timestamp - sorted_txns[i - 1].timestamp).total_seconds()
        deltas.append(round(delta, 1))
    return deltas


def _create_alert(db: Session, alert_data: dict) -> Alert:
    alert = Alert(
        customer_id=alert_data["customer_id"],
        transaction_id=alert_data["transaction_id"],
        typology=alert_data["typology"],
        severity=alert_data["severity"],
        rule_id=alert_data["rule_id"],
        status="OPEN",
        evidence_json=json.dumps(alert_data["evidence"]),
    )
    db.add(alert)
    db.flush()

    audit = AuditLog(
        actor="system",
        action="AML_RULE_FIRED",
        object_type="alert",
        object_id=alert.id,
        metadata_json=json.dumps({
            "customer_id": alert_data["customer_id"],
            "typology": alert_data["typology"],
            "severity": alert_data["severity"],
            "rule_name": alert_data["evidence"]["rule_name"],
            "rule_version": alert_data["evidence"]["rule_version"],
            "explanation": alert_data["evidence"]["explanation"],
        }),
    )
    db.add(audit)
    db.commit()
    return alert


def _stream_worker(customer_id: int, scenario: str, stop_event: threading.Event):
    step = 0
    rapid_phase = "in"

    while not stop_event.is_set():
        db = SessionLocal()
        try:
            customer = db.query(Customer).filter(Customer.id == customer_id).first()
            if not customer:
                break

            if scenario == "NORMAL":
                txn_data = _generate_normal_txn(customer_id)
            elif scenario == "STRUCTURING":
                if step % 4 == 3:
                    txn_data = _generate_normal_txn(customer_id)
                else:
                    txn_data = _generate_structuring_txn(customer_id)
            elif scenario == "RAPID_INOUT":
                txn_data = _generate_rapid_inout_txn(customer_id, rapid_phase)
                rapid_phase = "out" if rapid_phase == "in" else "in"
            elif scenario == "MIXED":
                r = step % 6
                if r < 3:
                    txn_data = _generate_structuring_txn(customer_id)
                elif r < 5:
                    txn_data = _generate_rapid_inout_txn(customer_id, "in" if r == 3 else "out")
                else:
                    txn_data = _generate_normal_txn(customer_id)
            else:
                txn_data = _generate_normal_txn(customer_id)

            txn = Transaction(
                customer_id=txn_data["customer_id"],
                counterparty=txn_data["counterparty"],
                direction=txn_data["direction"],
                amount=txn_data["amount"],
                currency=txn_data["currency"],
                timestamp=datetime.now(timezone.utc),
            )
            db.add(txn)
            db.commit()

            fired = _run_rules_on_customer(db, customer_id)
            for alert_data in fired:
                _create_alert(db, alert_data)

            step += 1
        except Exception as e:
            logger.exception("Error in AML stream worker for customer %d: %s", customer_id, e)
            try:
                db.rollback()
            except Exception:
                pass
        finally:
            db.close()

        delay = random.uniform(1.0, 2.0)
        stop_event.wait(delay)


def start_stream(customer_id: int, scenario: str) -> dict:
    if scenario not in ["NORMAL", "STRUCTURING", "RAPID_INOUT", "MIXED"]:
        raise ValueError(f"Invalid scenario: {scenario}")

    if customer_id in _active_streams:
        _active_streams[customer_id].set()
        time.sleep(0.2)

    stop_event = threading.Event()
    _active_streams[customer_id] = stop_event

    thread = threading.Thread(
        target=_stream_worker,
        args=(customer_id, scenario, stop_event),
        daemon=True,
    )
    thread.start()

    return {
        "customer_id": customer_id,
        "scenario": scenario,
        "status": "STREAMING",
        "started_at": datetime.now(timezone.utc).isoformat(),
    }


def stop_stream(customer_id: int) -> dict:
    if customer_id in _active_streams:
        _active_streams[customer_id].set()
        del _active_streams[customer_id]
        return {"customer_id": customer_id, "status": "STOPPED"}
    return {"customer_id": customer_id, "status": "NOT_STREAMING"}


def is_streaming(customer_id: int) -> bool:
    return customer_id in _active_streams and not _active_streams[customer_id].is_set()


def get_transactions(db: Session, customer_id: int | None = None, limit: int = 50) -> list[dict]:
    q = db.query(Transaction)
    if customer_id:
        q = q.filter(Transaction.customer_id == customer_id)
    txns = q.order_by(Transaction.timestamp.desc()).limit(limit).all()
    return [
        {
            "id": t.id,
            "customer_id": t.customer_id,
            "counterparty": t.counterparty,
            "direction": t.direction,
            "amount": t.amount,
            "currency": t.currency,
            "timestamp": t.timestamp.isoformat() if t.timestamp else None,
        }
        for t in txns
    ]


SEVERITY_RANK = {"critical": 4, "high": 3, "medium": 2, "low": 1}


def run_triage(db: Session, customer_id: int, window_minutes: int = 60) -> dict:
    open_alerts = (
        db.query(Alert)
        .filter(Alert.customer_id == customer_id, Alert.status == "OPEN")
        .order_by(Alert.created_at.asc())
        .all()
    )
    alerts_open_before = len(open_alerts)

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(minutes=window_minutes)
    cutoff_naive = cutoff.replace(tzinfo=None)

    groups: dict[str, list[Alert]] = {}
    for a in open_alerts:
        groups.setdefault(a.typology, []).append(a)

    dedup_count = 0
    surviving_alerts: list[Alert] = []

    for typology, group in groups.items():
        in_window = [a for a in group if a.created_at and a.created_at.replace(tzinfo=None) >= cutoff_naive]
        out_window = [a for a in group if a.created_at and a.created_at.replace(tzinfo=None) < cutoff_naive]

        if len(in_window) <= 1:
            surviving_alerts.extend(in_window)
            surviving_alerts.extend(out_window)
            continue

        in_window.sort(key=lambda a: (-SEVERITY_RANK.get(a.severity, 1), a.id))
        primary = in_window[0]
        duplicates = in_window[1:]

        primary_ev = json.loads(primary.evidence_json) if primary.evidence_json else {}
        merged_txns = set(primary_ev.get("txns_involved", []))
        merged_features = primary_ev.get("computed_features", {})

        for dup in duplicates:
            dup_ev = json.loads(dup.evidence_json) if dup.evidence_json else {}
            merged_txns.update(dup_ev.get("txns_involved", []))
            dup_features = dup_ev.get("computed_features", {})
            for k, v in dup_features.items():
                if k not in merged_features:
                    merged_features[k] = v

            dup.status = "SUPPRESSED"
            dup_ev["suppression_rationale"] = "DEDUPLICATED"
            dup_ev["merged_into_alert_id"] = primary.id
            dup.evidence_json = json.dumps(dup_ev)

            db.add(AuditLog(
                actor="triage_engine",
                action="ALERT_DEDUPLICATED",
                object_type="alert",
                object_id=dup.id,
                metadata_json=json.dumps({
                    "rationale": "DEDUPLICATED",
                    "merged_into": primary.id,
                    "typology": typology,
                    "customer_id": customer_id,
                }),
            ))
            dedup_count += 1

        primary_ev["txns_involved"] = sorted(merged_txns)
        primary_ev["computed_features"] = merged_features
        primary_ev["dedup_merged_count"] = len(duplicates)
        primary_ev["dedup_primary_rationale"] = (
            f"Selected as primary: highest severity ({primary.severity}), "
            f"absorbed {len(duplicates)} duplicate(s) within {window_minutes}min window"
        )
        primary.evidence_json = json.dumps(primary_ev)

        db.add(AuditLog(
            actor="triage_engine",
            action="ALERT_DEDUP_PRIMARY",
            object_type="alert",
            object_id=primary.id,
            metadata_json=json.dumps({
                "rationale": f"Selected as primary by severity ({primary.severity})",
                "absorbed_alert_ids": [d.id for d in duplicates],
                "typology": typology,
                "customer_id": customer_id,
            }),
        ))

        surviving_alerts.append(primary)
        surviving_alerts.extend(out_window)

    suppressed_count = 0
    recently_closed = (
        db.query(Alert)
        .filter(
            Alert.customer_id == customer_id,
            Alert.status == "CLOSED",
            Alert.created_at >= (now - timedelta(hours=24)).replace(tzinfo=None),
        )
        .all()
    )
    closed_typology_txns: dict[str, set[int]] = {}
    for ca in recently_closed:
        ev = json.loads(ca.evidence_json) if ca.evidence_json else {}
        closed_typology_txns.setdefault(ca.typology, set()).update(ev.get("txns_involved", []))

    still_surviving: list[Alert] = []
    for alert in surviving_alerts:
        if alert.status != "OPEN":
            still_surviving.append(alert)
            continue
        ev = json.loads(alert.evidence_json) if alert.evidence_json else {}
        alert_txns = set(ev.get("txns_involved", []))
        closed_txns = closed_typology_txns.get(alert.typology, set())
        if alert_txns and alert_txns.issubset(closed_txns):
            alert.status = "SUPPRESSED"
            ev["suppression_rationale"] = "REPEAT_NO_NEW_EVIDENCE"
            alert.evidence_json = json.dumps(ev)
            db.add(AuditLog(
                actor="triage_engine",
                action="ALERT_SUPPRESSED",
                object_type="alert",
                object_id=alert.id,
                metadata_json=json.dumps({
                    "rationale": "REPEAT_NO_NEW_EVIDENCE",
                    "typology": alert.typology,
                    "customer_id": customer_id,
                }),
            ))
            suppressed_count += 1
        else:
            still_surviving.append(alert)

    final_open = [a for a in still_surviving if a.status == "OPEN"]

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    cases_created = 0
    case = (
        db.query(Case)
        .filter(
            Case.customer_id == customer_id,
            Case.status == "OPEN",
        )
        .order_by(Case.created_at.desc())
        .first()
    )
    today_case_exists = case and case.created_at and case.created_at.strftime("%Y-%m-%d") == today_str

    if final_open and not today_case_exists:
        max_sev = max(SEVERITY_RANK.get(a.severity, 1) for a in final_open)
        priority_map = {4: "CRITICAL", 3: "HIGH", 2: "MED", 1: "LOW"}
        priority = priority_map.get(max_sev, "MED")
        case = Case(
            customer_id=customer_id,
            status="OPEN",
            priority=priority,
        )
        db.add(case)
        db.flush()
        cases_created = 1

        db.add(CaseEvent(
            case_id=case.id,
            event_type="CASE_OPENED",
            payload_json=json.dumps({
                "source": "triage_engine",
                "alert_count": len(final_open),
                "priority": priority,
                "alert_ids": [a.id for a in final_open],
            }),
        ))
        db.add(AuditLog(
            actor="triage_engine",
            action="CASE_OPENED",
            object_type="case",
            object_id=case.id,
            metadata_json=json.dumps({
                "customer_id": customer_id,
                "priority": priority,
                "alert_ids": [a.id for a in final_open],
            }),
        ))

    for alert in final_open:
        if case:
            ev = json.loads(alert.evidence_json) if alert.evidence_json else {}
            ev["case_id"] = case.id
            ev["clustering_rationale"] = f"Clustered into Case #{case.id} for {today_str}"
            alert.evidence_json = json.dumps(ev)
            alert.status = "CLUSTERED"

            db.add(AuditLog(
                actor="triage_engine",
                action="ALERT_CLUSTERED",
                object_type="alert",
                object_id=alert.id,
                metadata_json=json.dumps({
                    "rationale": f"Clustered into Case #{case.id}",
                    "case_id": case.id,
                    "customer_id": customer_id,
                }),
            ))

            db.add(CaseEvent(
                case_id=case.id,
                event_type="ALERT_ATTACHED",
                payload_json=json.dumps({
                    "alert_id": alert.id,
                    "typology": alert.typology,
                    "severity": alert.severity,
                }),
            ))

    db.commit()

    alerts_after_dedup = alerts_open_before - dedup_count
    alerts_after_suppression = alerts_after_dedup - suppressed_count
    alerts_clustered = len(final_open)

    return {
        "customer_id": customer_id,
        "window_minutes": window_minutes,
        "alerts_open_before": alerts_open_before,
        "alerts_deduplicated": dedup_count,
        "alerts_after_dedup": alerts_after_dedup,
        "alerts_suppressed": suppressed_count,
        "alerts_after_suppression": alerts_after_suppression,
        "alerts_clustered": alerts_clustered,
        "cases_created": cases_created,
        "case_id": case.id if case else None,
        "reduction_pct": round((1 - alerts_after_suppression / alerts_open_before) * 100, 1) if alerts_open_before > 0 else 0,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def get_alerts(db: Session, status: str | None = None, customer_id: int | None = None, limit: int = 50) -> list[dict]:
    q = db.query(Alert)
    if status:
        q = q.filter(Alert.status == status)
    if customer_id:
        q = q.filter(Alert.customer_id == customer_id)
    alerts = q.order_by(Alert.created_at.desc()).limit(limit).all()

    results = []
    for a in alerts:
        evidence = json.loads(a.evidence_json) if a.evidence_json else {}
        results.append({
            "id": a.id,
            "customer_id": a.customer_id,
            "transaction_id": a.transaction_id,
            "typology": a.typology,
            "severity": a.severity,
            "rule_id": a.rule_id,
            "status": a.status,
            "evidence": evidence,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        })
    return results
