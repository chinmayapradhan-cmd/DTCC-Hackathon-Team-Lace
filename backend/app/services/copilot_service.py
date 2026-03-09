"""
Investigator Copilot: citations-only response engine.

Modes:
  1. Template (default fallback): deterministic answers built from case artifacts
  2. LLM (GEMINI_API_KEY set): uses Google Gemini to generate cited answers from evidence

Every paragraph in the response MUST cite at least one artifact reference.
If no evidence is retrievable, the copilot refuses with a standard message.
"""

import logging
import json
import os
from sqlalchemy.orm import Session
from app.models import (
    Case, CaseEvent, Alert, Transaction, Rule, AuditLog, RegUpdate,
)

logger = logging.getLogger(__name__)

REFUSE_MSG = "Insufficient evidence to answer; please select a case artifact."


def _gather_evidence(db: Session, case_id: int) -> dict | None:
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        return None

    alerts = db.query(Alert).filter(Alert.customer_id == case.customer_id).all()
    case_alerts = []
    for a in alerts:
        ev = json.loads(a.evidence_json) if a.evidence_json else {}
        if ev.get("case_id") == case_id or a.status == "OPEN":
            case_alerts.append(a)
    if not case_alerts:
        case_alerts = alerts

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

    case_events = (
        db.query(CaseEvent)
        .filter(CaseEvent.case_id == case_id)
        .order_by(CaseEvent.created_at.asc())
        .all()
    )

    audit_logs = (
        db.query(AuditLog)
        .filter(AuditLog.object_type == "case", AuditLog.object_id == case_id)
        .order_by(AuditLog.created_at.asc())
        .all()
    )

    reg_updates = db.query(RegUpdate).order_by(RegUpdate.detected_at.desc()).limit(5).all()

    return {
        "case": case,
        "alerts": case_alerts,
        "transactions": transactions,
        "rules": rules,
        "case_events": case_events,
        "audit_logs": audit_logs,
        "reg_updates": reg_updates,
    }


def _build_citations(evidence: dict) -> list[dict]:
    citations = []
    for a in evidence["alerts"]:
        ev = json.loads(a.evidence_json) if a.evidence_json else {}
        explanation = ev.get("explanation", f"Alert {a.typology}: severity {a.severity}")
        citations.append({
            "type": "alert",
            "id": a.id,
            "snippet": explanation[:200],
        })
    for t in evidence["transactions"]:
        citations.append({
            "type": "transaction",
            "id": t.id,
            "snippet": f"{t.direction} ${t.amount:,.2f} {t.currency} to/from {t.counterparty}",
        })
    for r in evidence["rules"]:
        params = json.loads(r.params_json) if r.params_json else {}
        citations.append({
            "type": "rule",
            "id": r.id,
            "snippet": f"{r.name} v{r.version}: {json.dumps(params)[:150]}",
        })
    for ru in evidence["reg_updates"]:
        tags = json.loads(ru.tags_json) if ru.tags_json else []
        citations.append({
            "type": "reg_update",
            "id": ru.id,
            "snippet": f"Regulatory update (source #{ru.source_id}): tags={tags}",
        })
    for e in evidence["case_events"]:
        payload = json.loads(e.payload_json) if e.payload_json else {}
        citations.append({
            "type": "case_event",
            "id": e.id,
            "snippet": f"{e.event_type}: {payload.get('note', payload.get('rationale', ''))}",
        })
    return citations


def _template_answer(question: str, evidence: dict) -> tuple[str, list[dict]]:
    case = evidence["case"]
    alerts = evidence["alerts"]
    transactions = evidence["transactions"]
    rules = evidence["rules"]
    case_events = evidence["case_events"]
    reg_updates = evidence["reg_updates"]

    if not alerts and not transactions:
        return REFUSE_MSG, []

    citations = _build_citations(evidence)

    q_lower = question.lower()
    paragraphs: list[str] = []

    if any(kw in q_lower for kw in ["summary", "summarize", "overview", "what happened", "brief", "describe"]):
        paragraphs.append(_summary_paragraph(case, alerts, transactions, rules))
    elif any(kw in q_lower for kw in ["risk", "score", "severity", "threat", "danger"]):
        paragraphs.append(_risk_paragraph(alerts, rules))
    elif any(kw in q_lower for kw in ["transaction", "txn", "payment", "transfer", "money"]):
        paragraphs.append(_transaction_paragraph(transactions, alerts))
    elif any(kw in q_lower for kw in ["rule", "threshold", "parameter", "config"]):
        paragraphs.append(_rule_paragraph(rules, alerts))
    elif any(kw in q_lower for kw in ["timeline", "event", "history", "action", "what was done"]):
        paragraphs.append(_timeline_paragraph(case_events, alerts))
    elif any(kw in q_lower for kw in ["regulation", "regulatory", "compliance", "update"]):
        paragraphs.append(_regulatory_paragraph(reg_updates))
    elif any(kw in q_lower for kw in ["recommend", "suggestion", "next step", "should", "action"]):
        paragraphs.append(_recommendation_paragraph(case, alerts, rules, case_events))
    else:
        paragraphs.append(_summary_paragraph(case, alerts, transactions, rules))
        if rules:
            paragraphs.append(_rule_paragraph(rules, alerts))
        if case_events:
            paragraphs.append(_timeline_paragraph(case_events, alerts))

    answer = "\n\n".join(paragraphs)
    return answer, citations


def _summary_paragraph(case, alerts, transactions, rules) -> str:
    alert_ids = ", ".join(f"Alert #{a.id}" for a in alerts[:5])
    txn_ids = ", ".join(f"Txn #{t.id}" for t in transactions[:5])
    rule_refs = ", ".join(f"Rule #{r.id}/v{r.version}" for r in rules[:3])

    lines = [f"Case #{case.id} involves {len(alerts)} alert(s) ({alert_ids}) across {len(transactions)} transaction(s) ({txn_ids})."]
    if rules:
        lines.append(f"The following rules were triggered: {rule_refs}.")

    for a in alerts[:3]:
        ev = json.loads(a.evidence_json) if a.evidence_json else {}
        explanation = ev.get("explanation", "")
        if explanation:
            lines.append(f"Alert #{a.id} ({a.typology}): {explanation} [Alert #{a.id}]")

    return " ".join(lines)


def _risk_paragraph(alerts, rules) -> str:
    severity_counts = {}
    for a in alerts:
        severity_counts[a.severity] = severity_counts.get(a.severity, 0) + 1

    lines = [f"Risk assessment based on {len(alerts)} alert(s): severity distribution is {json.dumps(severity_counts)}."]
    for a in alerts:
        ev = json.loads(a.evidence_json) if a.evidence_json else {}
        lines.append(f"Alert #{a.id} has severity '{a.severity}' for typology '{a.typology}': {ev.get('explanation', 'no explanation available')} [Alert #{a.id}].")

    if rules:
        for r in rules:
            params = json.loads(r.params_json) if r.params_json else {}
            lines.append(f"Rule #{r.id}/v{r.version} ({r.name}) uses parameters: {json.dumps(params)} [Rule #{r.id}/v{r.version}].")

    return " ".join(lines)


def _transaction_paragraph(transactions, alerts) -> str:
    if not transactions:
        return "No transactions are linked to this case. " + (f"However, {len(alerts)} alert(s) exist: " + ", ".join(f"Alert #{a.id}" for a in alerts[:5]) + "." if alerts else REFUSE_MSG)

    total = sum(t.amount for t in transactions)
    lines = [f"{len(transactions)} transaction(s) totaling ${total:,.2f} are linked to this case."]
    for t in transactions:
        lines.append(f"Txn #{t.id}: {t.direction} ${t.amount:,.2f} {t.currency} with {t.counterparty} at {t.timestamp.isoformat() if t.timestamp else 'unknown time'} [Txn #{t.id}].")

    return " ".join(lines)


def _rule_paragraph(rules, alerts) -> str:
    if not rules:
        alert_refs = ", ".join(f"Alert #{a.id}" for a in alerts[:5])
        return f"No specific rules are linked. Alerts present: {alert_refs}."

    lines = []
    for r in rules:
        params = json.loads(r.params_json) if r.params_json else {}
        desc = params.get("description", "")
        lines.append(f"Rule #{r.id}/v{r.version} '{r.name}' ({r.rule_type}): {desc}. Active: {r.active}. Parameters: threshold_amount={params.get('threshold_amount', 'N/A')}, window_hours={params.get('window_hours', 'N/A')}, min_count={params.get('min_count', 'N/A')} [Rule #{r.id}/v{r.version}].")

    triggered_alerts = [a for a in alerts if a.rule_id in {r.id for r in rules}]
    if triggered_alerts:
        lines.append(f"These rules triggered {len(triggered_alerts)} alert(s): " + ", ".join(f"Alert #{a.id}" for a in triggered_alerts) + ".")

    return " ".join(lines)


def _timeline_paragraph(case_events, alerts) -> str:
    if not case_events and not alerts:
        return REFUSE_MSG

    lines = [f"Timeline contains {len(case_events)} investigator event(s) and {len(alerts)} alert event(s)."]
    for e in case_events[:5]:
        payload = json.loads(e.payload_json) if e.payload_json else {}
        actor = payload.get("actor", "system")
        note = payload.get("note", payload.get("rationale", ""))
        lines.append(f"Event #{e.id} ({e.event_type}) by {actor}: {note} [Event #{e.id}].")

    for a in alerts[:3]:
        ev = json.loads(a.evidence_json) if a.evidence_json else {}
        lines.append(f"Alert #{a.id} ({a.typology}, {a.severity}): {ev.get('explanation', '')} [Alert #{a.id}].")

    return " ".join(lines)


def _regulatory_paragraph(reg_updates) -> str:
    if not reg_updates:
        return "No recent regulatory updates detected in the system. Cannot provide regulatory context without evidence [no reg_update_id available]."

    lines = [f"{len(reg_updates)} recent regulatory update(s) detected:"]
    for ru in reg_updates:
        tags = json.loads(ru.tags_json) if ru.tags_json else []
        lines.append(f"RegUpdate #{ru.id} (source #{ru.source_id}): tags={tags}, detected at {ru.detected_at.isoformat() if ru.detected_at else 'unknown'} [RegUpdate #{ru.id}].")

    return " ".join(lines)


def _recommendation_paragraph(case, alerts, rules, case_events) -> str:
    lines = []
    open_alerts = [a for a in alerts if a.status not in ("SUPPRESSED",)]
    critical = [a for a in open_alerts if a.severity in ("critical", "high")]

    if critical:
        refs = ", ".join(f"Alert #{a.id}" for a in critical)
        lines.append(f"Priority: {len(critical)} high/critical alert(s) require immediate attention ({refs}) [Alert #{critical[0].id}].")
    elif open_alerts:
        refs = ", ".join(f"Alert #{a.id}" for a in open_alerts[:3])
        lines.append(f"{len(open_alerts)} open alert(s) to review ({refs}) [Alert #{open_alerts[0].id}].")

    if rules:
        for r in rules:
            params = json.loads(r.params_json) if r.params_json else {}
            lines.append(f"Review Rule #{r.id}/v{r.version} '{r.name}' parameters ({json.dumps({k: v for k, v in params.items() if k != 'description'})}) to verify detection thresholds are appropriate [Rule #{r.id}/v{r.version}].")

    has_close = any(
        json.loads(e.payload_json).get("action_type") == "CLOSE"
        for e in case_events
        if e.payload_json
    )
    if case.status == "OPEN" and not has_close:
        if not critical:
            lines.append(f"If investigation is complete with no further findings, consider closing Case #{case.id}.")
        else:
            lines.append(f"Consider escalating Case #{case.id} given the high-severity alerts present.")

    if not lines:
        alert_refs = ", ".join(f"Alert #{a.id}" for a in alerts[:3])
        lines.append(f"Review all linked alerts ({alert_refs}) and document findings before proceeding.")

    return " ".join(lines)


def _llm_answer(question: str, evidence: dict) -> tuple[str, list[dict]]:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return _template_answer(question, evidence)

    try:
        from google import genai
        from google.genai import types
    except ImportError:
        return _template_answer(question, evidence)

    citations = _build_citations(evidence)
    if not citations:
        return REFUSE_MSG, []

    evidence_text = "\n".join(
        f"[{c['type']}#{c['id']}] {c['snippet']}" for c in citations
    )

    system_prompt = (
        "You are an Investigator Copilot for a compliance case management system. "
        "You MUST cite evidence in every paragraph using artifact references like "
        "[Alert #ID], [Txn #ID], [Rule #ID/vVERSION], [RegUpdate #ID], [Event #ID]. "
        "If you cannot find supporting evidence in the provided artifacts, respond ONLY with: "
        f'"{REFUSE_MSG}"\n\n'
        "Available evidence artifacts:\n"
        f"{evidence_text}\n\n"
        "Rules:\n"
        "1. Every paragraph must contain at least one citation in [Type #ID] format\n"
        "2. Never speculate beyond the provided evidence\n"
        "3. Be concise and analytical\n"
        "4. Reference specific amounts, dates, and parameters from the evidence"
    )

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[
                types.Content(role="user", parts=[types.Part(text=question)])
            ],
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.2,
                max_output_tokens=1000,
                http_options={"timeout": 30000},
            ),
        )
        answer = response.text or REFUSE_MSG
        logger.info("Gemini LLM response received for copilot query")
        return answer, citations
    except TimeoutError:
        logger.warning("Gemini API call timed out, falling back to template")
        return _template_answer(question, evidence)
    except Exception as e:
        logger.warning("Gemini API call failed: %s, falling back to template", e)
        return _template_answer(question, evidence)


def ask_copilot(db: Session, case_id: int, question: str) -> dict:
    if not question or not question.strip():
        return {"answer_text": REFUSE_MSG, "citations": []}

    evidence = _gather_evidence(db, case_id)
    if evidence is None:
        return {"answer_text": f"Case #{case_id} not found.", "citations": []}

    if not evidence["alerts"] and not evidence["transactions"] and not evidence["case_events"]:
        return {"answer_text": REFUSE_MSG, "citations": []}

    gemini_available = bool(os.environ.get("GEMINI_API_KEY"))

    if gemini_available:
        answer, citations = _llm_answer(question, evidence)
    else:
        answer, citations = _template_answer(question, evidence)

    if not citations:
        return {"answer_text": REFUSE_MSG, "citations": []}

    return {"answer_text": answer, "citations": citations}
