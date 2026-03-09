"""
Event schema reference module.
Maps event types to their required payload fields, derived from /shared/schemas/*.json.
Used by the backend to construct well-formed event payloads.
"""

from datetime import datetime, timezone
import uuid


EVENT_TYPES = {
    "KYC_VERIFIED": {
        "required_payload": ["risk_score", "checks_passed", "rules_applied"],
        "optional_payload": ["checks_total", "documents_verified"],
    },
    "KYC_NEEDS_REVIEW": {
        "required_payload": ["risk_score", "failed_checks", "reason"],
        "optional_payload": ["flagged_fields"],
    },
    "KYC_REFRESH_TRIGGERED": {
        "required_payload": ["trigger_reason", "previous_status"],
        "optional_payload": ["previous_risk_score", "last_verified_at"],
    },
    "TXN_INGESTED": {
        "required_payload": ["transaction_id", "amount", "currency", "direction", "counterparty"],
        "optional_payload": ["country"],
    },
    "AML_RULE_FIRED": {
        "required_payload": ["rule_id", "rule_name", "rule_version", "typology", "severity", "matched_transactions"],
        "optional_payload": ["evidence"],
    },
    "ALERT_RAISED": {
        "required_payload": ["alert_id", "typology", "severity", "rule_id", "transaction_id"],
        "optional_payload": ["rule_name", "evidence_json"],
    },
    "ALERT_CLUSTERED": {
        "required_payload": ["alert_id", "cluster_alerts", "cluster_reason"],
        "optional_payload": ["shared_typology"],
    },
    "ALERT_SUPPRESSED": {
        "required_payload": ["alert_id", "suppression_reason"],
        "optional_payload": ["suppressed_by", "notes"],
    },
    "CASE_OPENED": {
        "required_payload": ["case_id", "priority", "linked_alert_ids"],
        "optional_payload": ["assigned_to"],
    },
    "CASE_ACTION_TAKEN": {
        "required_payload": ["case_id", "action_type"],
        "optional_payload": ["previous_status", "new_status", "notes"],
    },
    "CASE_CLOSED": {
        "required_payload": ["case_id", "resolution", "outcome"],
        "optional_payload": ["sar_filed", "closed_by"],
    },
    "REG_CHANGE_DETECTED": {
        "required_payload": ["source_name", "old_hash", "new_hash", "update_id"],
        "optional_payload": ["source_url", "summary", "tags"],
    },
    "RULE_UPDATE_PROPOSED": {
        "required_payload": ["approval_id", "rule_name", "current_version", "proposed_version", "changes"],
        "optional_payload": ["rule_type", "justification"],
    },
    "RULE_UPDATE_APPROVED": {
        "required_payload": ["approval_id", "rule_name", "new_version", "approved_by"],
        "optional_payload": ["comment"],
    },
    "RULE_ROLLED_BACK": {
        "required_payload": ["rule_name", "rolled_back_from", "rolled_back_to", "reason"],
        "optional_payload": ["initiated_by"],
    },
}

VALID_SEVERITIES = ["low", "medium", "high", "critical"]
VALID_ALERT_STATUSES = ["OPEN", "CLUSTERED", "SUPPRESSED", "CLOSED"]
VALID_CASE_STATUSES = ["OPEN", "ESCALATED", "CLOSED"]
VALID_CASE_PRIORITIES = ["LOW", "MED", "HIGH"]
VALID_APPROVAL_STATUSES = ["PENDING", "APPROVED", "REJECTED"]
VALID_DIRECTIONS = ["IN", "OUT"]
VALID_SUPPRESSION_REASONS = ["FALSE_POSITIVE", "DUPLICATE", "BELOW_THRESHOLD", "MANUAL"]
VALID_CASE_RESOLUTIONS = ["CONFIRMED_SUSPICIOUS", "FALSE_POSITIVE", "INSUFFICIENT_EVIDENCE", "REFERRED_TO_AUTHORITY"]
VALID_CASE_ACTIONS = ["NOTE_ADDED", "ESCALATED", "ASSIGNED", "STATUS_CHANGE", "EVIDENCE_ATTACHED"]
VALID_REFRESH_TRIGGERS = ["PERIODIC", "MANUAL", "RULE_CHANGE", "REG_UPDATE"]


def build_event(event_type: str, actor: str, entity_id: int, payload: dict, correlation_id: str | None = None) -> dict:
    if event_type not in EVENT_TYPES:
        raise ValueError(f"Unknown event type: {event_type}")

    schema = EVENT_TYPES[event_type]
    missing = [f for f in schema["required_payload"] if f not in payload]
    if missing:
        raise ValueError(f"Missing required payload fields for {event_type}: {missing}")

    entity_key = "customer_id"
    if event_type in ("REG_CHANGE_DETECTED", "RULE_UPDATE_PROPOSED", "RULE_UPDATE_APPROVED", "RULE_ROLLED_BACK"):
        entity_key = "entity_id"

    return {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "actor": actor,
        entity_key: entity_id,
        "correlation_id": correlation_id or str(uuid.uuid4()),
        "payload": payload,
    }


def validate_payload(event_type: str, payload: dict) -> list[str]:
    if event_type not in EVENT_TYPES:
        return [f"Unknown event type: {event_type}"]

    schema = EVENT_TYPES[event_type]
    errors = []
    for field in schema["required_payload"]:
        if field not in payload:
            errors.append(f"Missing required field: {field}")
    return errors
