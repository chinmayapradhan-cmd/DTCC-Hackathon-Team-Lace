"""
KYC Service: deterministic document extraction, risk scoring, screening, continuous refresh.
"""

import json
import hashlib
import logging
import uuid
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models import Customer, Document, UBORelation, Watchlist, AuditLog, Case, CaseEvent, Alert, Transaction
from app.event_schemas import build_event

logger = logging.getLogger(__name__)


HIGH_RISK_COUNTRIES = ["RU", "IR", "KP", "SY", "AF", "MM", "VE", "CU", "SD", "LY"]

REQUIRED_DOC_TYPES = ["business_registration", "ownership", "id_proof"]


def mock_extract(doc_type: str, filename: str) -> tuple[dict, dict]:
    if doc_type == "business_registration":
        extracted = {
            "legal_name": "Acme Corp",
            "reg_id": "REG-2026-" + hashlib.md5(filename.encode()).hexdigest()[:6].upper(),
            "address": "123 Business Ave, Suite 100",
            "incorporation_date": "2020-01-15",
        }
        confidence = {
            "legal_name": 0.95,
            "reg_id": 0.99,
            "address": 0.88,
            "incorporation_date": 0.92,
        }
    elif doc_type == "ownership":
        extracted = {
            "owners": [
                {"name": "John Smith", "ownership_pct": 60.0, "type": "person"},
                {"name": "Holding Co LLC", "ownership_pct": 40.0, "type": "company"},
            ]
        }
        confidence = {
            "owners": 0.90,
        }
    elif doc_type == "id_proof":
        extracted = {
            "name": "Jane Doe",
            "dob": "1990-05-20",
            "id_number": "ID-" + hashlib.md5(filename.encode()).hexdigest()[:8].upper(),
        }
        confidence = {
            "name": 0.97,
            "dob": 0.94,
            "id_number": 0.99,
        }
    else:
        extracted = {"raw_text": f"Unstructured content from {filename}"}
        confidence = {"raw_text": 0.50}

    return extracted, confidence


def screen_customer(db: Session, customer_name: str, ubo_names: list[str]) -> list[dict]:
    hits = []
    watchlists = db.query(Watchlist).all()
    names_to_check = [customer_name.lower()] + [n.lower() for n in ubo_names]

    for wl in watchlists:
        entries = json.loads(wl.entries_json) if wl.entries_json else []
        for entry in entries:
            entry_name = entry.get("name", "").lower()
            for check_name in names_to_check:
                if entry_name == check_name or entry_name in check_name or check_name in entry_name:
                    hits.append({
                        "matched_name": check_name,
                        "watchlist_entry": entry.get("name"),
                        "list_name": wl.list_name,
                        "list_version": wl.version,
                        "entry_country": entry.get("country"),
                        "entry_type": entry.get("type"),
                        "source": entry.get("source", ""),
                    })
    return hits


def compute_kyc_decision(
    db: Session,
    customer: Customer,
) -> dict:
    risk_score = 20
    explanations = []

    docs = db.query(Document).filter(Document.customer_id == customer.id).all()
    doc_types_present = set(d.doc_type for d in docs)

    missing_count = 0
    for req in REQUIRED_DOC_TYPES:
        if req not in doc_types_present:
            missing_count += 1
            explanations.append(f"+15: Missing required document type '{req}'")
    risk_score += missing_count * 15

    if customer.country.upper() in HIGH_RISK_COUNTRIES:
        risk_score += 20
        explanations.append(f"+20: High-risk country ({customer.country})")

    ubos = db.query(UBORelation).filter(UBORelation.customer_id == customer.id).all()
    for ubo in ubos:
        if ubo.ownership_pct >= 25:
            risk_score += 5
            explanations.append(f"+5: UBO complexity, {ubo.owner_name} owns {ubo.ownership_pct}%")

    ubo_names = [u.owner_name for u in ubos]
    screening_hits = screen_customer(db, customer.name, ubo_names)
    for hit in screening_hits:
        risk_score += 30
        explanations.append(f"+30: Screening hit, '{hit['matched_name']}' matched '{hit['watchlist_entry']}' on {hit['list_name']}")

    open_alerts = db.query(Alert).filter(
        Alert.customer_id == customer.id,
        Alert.status == "OPEN",
    ).all()
    if open_alerts:
        alert_penalty = len(open_alerts) * 10
        risk_score += alert_penalty
        typologies = list(set(a.typology for a in open_alerts))
        explanations.append(f"+{alert_penalty}: {len(open_alerts)} open AML alert(s) ({', '.join(typologies)})")

    suspicious_txns = (
        db.query(Transaction)
        .filter(Transaction.customer_id == customer.id)
        .all()
    )
    high_value_count = sum(1 for t in suspicious_txns if t.amount and t.amount >= 50000)
    if high_value_count > 0:
        hv_penalty = min(high_value_count * 5, 20)
        risk_score += hv_penalty
        explanations.append(f"+{hv_penalty}: {high_value_count} high-value transaction(s) (>= $50K)")

    if risk_score >= 60:
        kyc_status = "NEEDS_REVIEW"
    else:
        kyc_status = "VERIFIED"

    explanations.insert(0, "Base score: 20")

    extracted_fields = {}
    for doc in docs:
        try:
            fields = json.loads(doc.extracted_json) if doc.extracted_json else {}
        except (json.JSONDecodeError, TypeError):
            fields = {}
        extracted_fields[doc.doc_type] = {
            "doc_id": doc.id,
            "fields": fields,
            "confidence": json.loads(doc.confidence_json) if doc.confidence_json else {},
        }

    evidence_refs = {
        "document_ids": [d.id for d in docs],
        "watchlist_versions": list(set(h["list_version"] for h in screening_hits)) if screening_hits else [],
        "ubo_count": len(ubos),
    }

    aml_summary = {
        "open_alerts": len(open_alerts),
        "alert_typologies": list(set(a.typology for a in open_alerts)),
        "total_transactions": len(suspicious_txns),
        "high_value_transactions": high_value_count,
        "has_aml_risk": len(open_alerts) > 0 or high_value_count > 0,
    }

    missing_docs = [req for req in REQUIRED_DOC_TYPES if req not in doc_types_present]

    return {
        "kyc_status": kyc_status,
        "risk_score": risk_score,
        "explanations": explanations,
        "extracted_fields": extracted_fields,
        "missing_docs": missing_docs,
        "aml_summary": aml_summary,
        "ubo_relations": [
            {
                "id": u.id,
                "owner_name": u.owner_name,
                "owner_type": u.owner_type,
                "ownership_pct": u.ownership_pct,
            }
            for u in ubos
        ],
        "screening_hits": screening_hits,
        "evidence_refs": evidence_refs,
    }


def get_kyc_status(db: Session, customer_id: int) -> dict:
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise ValueError(f"Customer {customer_id} not found")

    docs = db.query(Document).filter(Document.customer_id == customer_id).all()
    doc_types_present = set(d.doc_type for d in docs)
    missing_docs = [req for req in REQUIRED_DOC_TYPES if req not in doc_types_present]

    ubos = db.query(UBORelation).filter(UBORelation.customer_id == customer_id).all()
    ubo_names = [u.owner_name for u in ubos]
    screening_hits = screen_customer(db, customer.name, ubo_names)

    open_alerts = db.query(Alert).filter(
        Alert.customer_id == customer_id,
        Alert.status == "OPEN",
    ).all()

    suspicious_txns = db.query(Transaction).filter(Transaction.customer_id == customer_id).all()
    high_value_count = sum(1 for t in suspicious_txns if t.amount and t.amount >= 50000)

    extracted_fields = {}
    for doc in docs:
        try:
            fields = json.loads(doc.extracted_json) if doc.extracted_json else {}
        except (json.JSONDecodeError, TypeError):
            fields = {}
        extracted_fields[doc.doc_type] = {
            "doc_id": doc.id,
            "fields": fields,
            "confidence": json.loads(doc.confidence_json) if doc.confidence_json else {},
        }

    evidence_refs = {
        "document_ids": [d.id for d in docs],
        "watchlist_versions": list(set(h["list_version"] for h in screening_hits)) if screening_hits else [],
        "ubo_count": len(ubos),
    }

    aml_summary = {
        "open_alerts": len(open_alerts),
        "alert_typologies": list(set(a.typology for a in open_alerts)),
        "total_transactions": len(suspicious_txns),
        "high_value_transactions": high_value_count,
        "has_aml_risk": len(open_alerts) > 0 or high_value_count > 0,
    }

    return {
        "kyc_status": customer.kyc_status,
        "risk_score": customer.risk_score,
        "explanations": [],
        "extracted_fields": extracted_fields,
        "missing_docs": missing_docs,
        "aml_summary": aml_summary,
        "ubo_relations": [
            {
                "id": u.id,
                "owner_name": u.owner_name,
                "owner_type": u.owner_type,
                "ownership_pct": u.ownership_pct,
            }
            for u in ubos
        ],
        "screening_hits": screening_hits,
        "evidence_refs": evidence_refs,
    }


def run_kyc(db: Session, customer_id: int) -> dict:
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise ValueError(f"Customer {customer_id} not found")

    result = compute_kyc_decision(db, customer)

    customer.risk_score = result["risk_score"]
    customer.kyc_status = result["kyc_status"]
    customer.updated_at = datetime.now(timezone.utc)

    event_type = "KYC_VERIFIED" if result["kyc_status"] == "VERIFIED" else "KYC_NEEDS_REVIEW"
    event_payload = {
        "risk_score": result["risk_score"],
        "checks_passed": len(REQUIRED_DOC_TYPES) - len([e for e in result["explanations"] if "Missing" in e]),
        "rules_applied": [{"rule_name": "deterministic-kyc", "rule_version": "1", "result": result["kyc_status"]}],
    }
    if event_type == "KYC_NEEDS_REVIEW":
        event_payload["failed_checks"] = [
            {"rule_name": "deterministic-kyc", "result": "FAIL", "details": e}
            for e in result["explanations"] if e.startswith("+")
        ]
        event_payload["reason"] = f"Risk score {result['risk_score']} >= 60"

    audit = AuditLog(
        actor="system",
        action=event_type,
        object_type="customer",
        object_id=customer_id,
        metadata_json=json.dumps({
            "risk_score": result["risk_score"],
            "kyc_status": result["kyc_status"],
            "explanations": result["explanations"],
            "screening_hits_count": len(result["screening_hits"]),
        }),
    )
    db.add(audit)
    db.commit()
    db.refresh(customer)

    return result


def upload_document(
    db: Session,
    customer_id: int,
    doc_type: str,
    filename: str,
    file_content: bytes,
) -> Document:
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise ValueError(f"Customer {customer_id} not found")

    checksum = "sha256:" + hashlib.sha256(file_content).hexdigest()[:12]
    file_path = f"/uploads/{customer_id}/{filename}"

    extracted, confidence = mock_extract(doc_type, filename)

    doc = Document(
        customer_id=customer_id,
        doc_type=doc_type,
        file_path=file_path,
        extracted_json=json.dumps(extracted),
        confidence_json=json.dumps(confidence),
        checksum=checksum,
    )
    db.add(doc)

    if doc_type == "ownership":
        db.query(UBORelation).filter(UBORelation.customer_id == customer_id).delete()
        for owner in extracted.get("owners", []):
            ubo = UBORelation(
                customer_id=customer_id,
                owner_name=owner["name"],
                owner_type=owner.get("type", "person"),
                ownership_pct=owner.get("ownership_pct", 0),
            )
            db.add(ubo)

    audit = AuditLog(
        actor="system",
        action="DOCUMENT_UPLOADED",
        object_type="document",
        object_id=0,
        metadata_json=json.dumps({
            "customer_id": customer_id,
            "doc_type": doc_type,
            "filename": filename,
            "checksum": checksum,
        }),
    )
    db.add(audit)
    db.commit()
    db.refresh(doc)

    audit.object_id = doc.id
    db.commit()

    return doc


VALID_REFRESH_REASONS = [
    "WATCHLIST_UPDATED",
    "DOC_EXPIRY_SOON",
    "ADVERSE_MEDIA_HIT",
    "AML_ALERT_RAISED",
    "MANUAL",
]


def trigger_kyc_refresh(db: Session, customer_id: int, reason: str) -> dict:
    if reason not in VALID_REFRESH_REASONS:
        raise ValueError(f"Invalid refresh reason: {reason}")

    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise ValueError(f"Customer {customer_id} not found")

    previous_status = customer.kyc_status
    previous_score = customer.risk_score

    result = compute_kyc_decision(db, customer)

    customer.risk_score = result["risk_score"]
    customer.kyc_status = result["kyc_status"]
    customer.updated_at = datetime.now(timezone.utc)

    status_changed = previous_status != result["kyc_status"]
    score_delta = result["risk_score"] - (previous_score or 0)

    refresh_audit = AuditLog(
        actor="system",
        action="KYC_REFRESH_TRIGGERED",
        object_type="customer",
        object_id=customer_id,
        metadata_json=json.dumps({
            "trigger_reason": reason,
            "previous_status": previous_status,
            "previous_risk_score": previous_score,
            "new_status": result["kyc_status"],
            "new_risk_score": result["risk_score"],
            "score_delta": score_delta,
            "status_changed": status_changed,
        }),
    )
    db.add(refresh_audit)

    case_id = None
    if result["kyc_status"] == "NEEDS_REVIEW" and previous_status != "NEEDS_REVIEW":
        case = Case(
            customer_id=customer_id,
            status="OPEN",
            priority="HIGH" if result["risk_score"] >= 100 else "MED",
        )
        db.add(case)
        db.flush()
        case_id = case.id

        case_event = CaseEvent(
            case_id=case.id,
            event_type="CASE_OPENED",
            payload_json=json.dumps({
                "reason": "KYC_REFRESH",
                "trigger": reason,
                "risk_score": result["risk_score"],
                "previous_status": previous_status,
            }),
        )
        db.add(case_event)

        case_audit = AuditLog(
            actor="system",
            action="CASE_OPENED",
            object_type="case",
            object_id=case.id,
            metadata_json=json.dumps({
                "customer_id": customer_id,
                "reason": "KYC_REFRESH",
                "trigger": reason,
                "priority": case.priority,
            }),
        )
        db.add(case_audit)

    db.commit()
    db.refresh(customer)

    return {
        "customer_id": customer_id,
        "trigger_reason": reason,
        "previous_status": previous_status,
        "previous_risk_score": previous_score,
        "new_status": result["kyc_status"],
        "new_risk_score": result["risk_score"],
        "score_delta": score_delta,
        "status_changed": status_changed,
        "case_opened": case_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def get_refresh_history(db: Session, customer_id: int) -> list[dict]:
    logs = (
        db.query(AuditLog)
        .filter(
            AuditLog.object_type == "customer",
            AuditLog.object_id == customer_id,
            AuditLog.action == "KYC_REFRESH_TRIGGERED",
        )
        .order_by(AuditLog.created_at.desc())
        .limit(50)
        .all()
    )
    results = []
    for log in logs:
        meta = json.loads(log.metadata_json) if log.metadata_json else {}
        results.append({
            "id": log.id,
            "timestamp": log.created_at.isoformat() if log.created_at else None,
            "trigger_reason": meta.get("trigger_reason"),
            "previous_status": meta.get("previous_status"),
            "new_status": meta.get("new_status"),
            "previous_risk_score": meta.get("previous_risk_score"),
            "new_risk_score": meta.get("new_risk_score"),
            "score_delta": meta.get("score_delta"),
            "status_changed": meta.get("status_changed"),
        })
    return results
