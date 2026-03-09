"""
Impact Analyzer & Recommendation Generator: maps regulatory tags to rules,
generates rule update proposals, handles maker-checker approval, and rollback.
"""

import json
import logging
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models import Rule, Approval, AuditLog, RegUpdate

logger = logging.getLogger(__name__)

TAG_RULE_MAPPING: dict[str, list[dict]] = {
    "AML": [
        {
            "rule_name": "structuring",
            "param_adjustments": {
                "threshold_amount": {"direction": "decrease", "factor": 0.9, "reason": "Lower structuring threshold per updated AML guidance"},
                "min_count": {"direction": "decrease", "factor": 0.67, "reason": "Reduce minimum transaction count for tighter detection"},
            },
        },
        {
            "rule_name": "rapid-in-out",
            "param_adjustments": {
                "min_amount": {"direction": "decrease", "factor": 0.8, "reason": "Lower minimum amount threshold per updated AML guidance"},
                "outflow_ratio_min": {"direction": "decrease", "factor": 0.9375, "reason": "Reduce outflow ratio threshold for broader detection"},
            },
        },
    ],
    "KYC": [
        {
            "rule_name": "risk-thresholds",
            "param_adjustments": {
                "auto_approve_below": {"direction": "decrease", "factor": 0.83, "reason": "Tighten auto-approval threshold per new KYC requirements"},
                "manual_review_above": {"direction": "decrease", "factor": 0.93, "reason": "Lower manual review trigger per enhanced due diligence"},
            },
        },
    ],
    "SANCTIONS": [
        {
            "rule_name": "risk-thresholds",
            "param_adjustments": {
                "country_weight": {"direction": "increase", "factor": 1.15, "reason": "Increase country risk weight per updated sanctions guidance"},
            },
        },
    ],
}


def _compute_proposed_params(current_params: dict, adjustments: dict) -> tuple[dict, dict]:
    proposed = dict(current_params)
    diff = {}
    for param_key, adj in adjustments.items():
        if param_key in current_params and isinstance(current_params[param_key], (int, float)):
            old_val = current_params[param_key]
            new_val = round(old_val * adj["factor"], 4)
            if isinstance(old_val, int):
                new_val = max(1, int(round(new_val)))
            proposed[param_key] = new_val
            diff[param_key] = {
                "old": old_val,
                "new": new_val,
                "reason": adj["reason"],
            }
    return proposed, diff


def generate_proposals_for_update(db: Session, reg_update_id: int) -> list[dict]:
    update = db.query(RegUpdate).filter(RegUpdate.id == reg_update_id).first()
    if not update:
        return []

    tags = json.loads(update.tags_json) if update.tags_json else []
    proposals_created = []

    for tag in tags:
        mappings = TAG_RULE_MAPPING.get(tag, [])
        for mapping in mappings:
            rule = (
                db.query(Rule)
                .filter(Rule.name == mapping["rule_name"], Rule.active == True)
                .first()
            )
            if not rule:
                continue

            existing = (
                db.query(Approval)
                .filter(
                    Approval.artifact_type == "RULE_UPDATE",
                    Approval.status == "PENDING",
                )
                .all()
            )
            skip = False
            for e in existing:
                ref = json.loads(e.artifact_ref_json)
                if ref.get("affected_rule_id") == rule.id and ref.get("reg_update_id") == reg_update_id:
                    skip = True
                    break
            if skip:
                continue

            current_params = json.loads(rule.params_json)
            proposed_params, diff = _compute_proposed_params(current_params, mapping["param_adjustments"])

            if not diff:
                continue

            artifact_ref = {
                "affected_rule_id": rule.id,
                "affected_rule_name": rule.name,
                "current_version": rule.version,
                "proposed_params_json": proposed_params,
                "diff": diff,
                "justification": f"Regulatory update #{reg_update_id} tagged [{tag}] triggered review of rule '{rule.name}' v{rule.version}.",
                "reg_update_id": reg_update_id,
                "tag": tag,
            }

            approval = Approval(
                artifact_type="RULE_UPDATE",
                artifact_ref_json=json.dumps(artifact_ref),
                proposed_by="LACE_SYSTEM",
                status="PENDING",
            )
            db.add(approval)

            db.add(AuditLog(
                actor="LACE_SYSTEM",
                action="RULE_UPDATE_PROPOSED",
                object_type="rule",
                object_id=rule.id,
                metadata_json=json.dumps({
                    "approval_type": "RULE_UPDATE",
                    "rule_name": rule.name,
                    "reg_update_id": reg_update_id,
                    "tag": tag,
                    "diff": diff,
                }),
            ))

            proposals_created.append({
                "rule_name": rule.name,
                "rule_id": rule.id,
                "tag": tag,
                "diff": diff,
            })

    db.commit()
    return proposals_created


def list_approvals(db: Session, status: str | None = None) -> list[dict]:
    q = db.query(Approval).order_by(Approval.created_at.desc())
    if status:
        q = q.filter(Approval.status == status)
    approvals = q.all()
    results = []
    for a in approvals:
        ref = json.loads(a.artifact_ref_json) if a.artifact_ref_json else {}
        results.append({
            "id": a.id,
            "artifact_type": a.artifact_type,
            "artifact_ref": ref,
            "proposed_by": a.proposed_by,
            "approved_by": a.approved_by,
            "status": a.status,
            "comment": a.comment,
            "created_at": a.created_at.isoformat() if a.created_at else None,
            "decided_at": a.decided_at.isoformat() if a.decided_at else None,
        })
    return results


def decide_approval(db: Session, approval_id: int, approved: bool, approver: str, comment: str = "") -> dict | None:
    approval = db.query(Approval).filter(Approval.id == approval_id).first()
    if not approval:
        return None
    if approval.status != "PENDING":
        return {"error": f"Approval already decided: {approval.status}"}

    now = datetime.now(timezone.utc)
    ref = json.loads(approval.artifact_ref_json)

    if approved and approval.artifact_type == "RULE_UPDATE":
        rule_id = ref.get("affected_rule_id")
        rule = db.query(Rule).filter(Rule.id == rule_id).first()
        if not rule:
            return {"error": "Referenced rule not found"}

        rule.active = False

        new_version = str(int(rule.version) + 1)
        new_rule = Rule(
            name=rule.name,
            rule_type=rule.rule_type,
            version=new_version,
            params_json=json.dumps(ref.get("proposed_params_json", {})),
            active=True,
        )
        db.add(new_rule)
        db.flush()

        approval.status = "APPROVED"
        approval.approved_by = approver
        approval.comment = comment
        approval.decided_at = now

        db.add(AuditLog(
            actor=approver,
            action="RULE_UPDATE_APPROVED",
            object_type="rule",
            object_id=new_rule.id,
            metadata_json=json.dumps({
                "approval_id": approval.id,
                "old_rule_id": rule.id,
                "old_version": rule.version,
                "new_version": new_version,
                "rule_name": rule.name,
                "diff": ref.get("diff", {}),
            }),
        ))

        db.commit()

        return {
            "status": "APPROVED",
            "approval_id": approval.id,
            "new_rule_id": new_rule.id,
            "new_version": new_version,
            "rule_name": rule.name,
        }
    else:
        approval.status = "REJECTED"
        approval.approved_by = approver
        approval.comment = comment
        approval.decided_at = now

        db.add(AuditLog(
            actor=approver,
            action="RULE_UPDATE_REJECTED",
            object_type="approval",
            object_id=approval.id,
            metadata_json=json.dumps({
                "rule_name": ref.get("affected_rule_name", ""),
                "reason": comment,
            }),
        ))

        db.commit()

        return {
            "status": "REJECTED",
            "approval_id": approval.id,
        }


def get_rule_versions(db: Session, rule_id: int) -> list[dict]:
    rule = db.query(Rule).filter(Rule.id == rule_id).first()
    if not rule:
        return []

    versions = (
        db.query(Rule)
        .filter(Rule.name == rule.name)
        .order_by(Rule.version.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "name": r.name,
            "rule_type": r.rule_type,
            "version": r.version,
            "params": json.loads(r.params_json) if r.params_json else {},
            "active": r.active,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in versions
    ]


def rollback_rule(db: Session, rule_id: int, target_version: str, actor: str) -> dict | None:
    current_rule = db.query(Rule).filter(Rule.id == rule_id).first()
    if not current_rule:
        return None

    target = (
        db.query(Rule)
        .filter(Rule.name == current_rule.name, Rule.version == target_version)
        .first()
    )
    if not target:
        return {"error": f"Version {target_version} not found for rule '{current_rule.name}'"}

    active_rules = (
        db.query(Rule)
        .filter(Rule.name == current_rule.name, Rule.active == True)
        .all()
    )
    for r in active_rules:
        r.active = False

    target.active = True
    now = datetime.now(timezone.utc)

    db.add(AuditLog(
        actor=actor,
        action="RULE_ROLLED_BACK",
        object_type="rule",
        object_id=target.id,
        metadata_json=json.dumps({
            "rule_name": current_rule.name,
            "from_version": current_rule.version,
            "to_version": target_version,
            "rolled_back_at": now.isoformat(),
        }),
    ))

    db.commit()

    return {
        "status": "ROLLED_BACK",
        "rule_name": current_rule.name,
        "active_version": target_version,
        "active_rule_id": target.id,
    }
