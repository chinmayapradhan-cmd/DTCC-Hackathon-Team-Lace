"""
Regulatory Listening Service: URL fetch, snapshot upload, hash-based change detection,
deterministic summary generation, and tag classification.
"""

import hashlib
import json
import logging
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from app.models import RegSource, RegUpdate, AuditLog
from app.services.impact_service import generate_proposals_for_update

logger = logging.getLogger(__name__)

SNAPSHOT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "reg_snapshots")
os.makedirs(SNAPSHOT_DIR, exist_ok=True)

VALID_TAGS = ["KYC", "AML", "SANCTIONS", "REPORTING", "GOVERNANCE"]

TAG_KEYWORDS: dict[str, list[str]] = {
    "KYC": ["kyc", "know your customer", "customer due diligence", "cdd", "identity verification",
            "beneficial owner", "ubo", "enhanced due diligence", "edd", "simplified due diligence"],
    "AML": ["aml", "anti-money laundering", "money laundering", "suspicious activity",
            "transaction monitoring", "suspicious transaction", "sar", "str", "predicate offence"],
    "SANCTIONS": ["sanction", "ofac", "sdn", "designated", "embargo", "restricted party",
                  "blocked person", "specially designated", "consolidated list", "asset freeze"],
    "REPORTING": ["reporting", "filing", "ctr", "currency transaction report", "threshold",
                  "disclosure", "regulatory report", "suspicious activity report", "annual report"],
    "GOVERNANCE": ["governance", "compliance program", "risk management", "board",
                   "internal controls", "audit", "oversight", "policy", "framework", "guideline"],
}


def _compute_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _save_snapshot(source_id: int, content: str) -> str:
    ts = int(time.time())
    filename = f"source_{source_id}_{ts}.txt"
    filepath = os.path.join(SNAPSHOT_DIR, filename)
    Path(filepath).write_text(content, encoding="utf-8")
    return filepath


def _classify_tags(content: str) -> list[str]:
    content_lower = content.lower()
    matched = []
    for tag, keywords in TAG_KEYWORDS.items():
        for kw in keywords:
            if kw in content_lower:
                matched.append(tag)
                break
    if not matched:
        matched = ["GOVERNANCE"]
    return sorted(set(matched))


def _extract_headings(content: str) -> list[str]:
    headings = []
    for line in content.split("\n"):
        stripped = line.strip()
        if stripped.startswith("#"):
            headings.append(stripped.lstrip("#").strip())
        elif stripped.isupper() and 3 < len(stripped) < 120:
            headings.append(stripped)
        elif re.match(r"^(Article|Section|Chapter|Part|Title|Rule)\s+\d", stripped, re.IGNORECASE):
            headings.append(stripped)
    return headings[:20]


def _extract_keywords(content: str) -> list[str]:
    compliance_terms = [
        "compliance", "regulation", "directive", "threshold", "reporting",
        "screening", "risk", "assessment", "monitoring", "enforcement",
        "penalty", "fine", "suspicious", "transaction", "beneficial owner",
        "due diligence", "sanctions", "embargo", "designation", "prohibition",
    ]
    found = []
    content_lower = content.lower()
    for term in compliance_terms:
        if term in content_lower:
            found.append(term)
    return found[:15]


def _generate_deterministic_summary(content: str, source_name: str) -> str:
    lines = content.strip().split("\n")
    non_empty = [l.strip() for l in lines if l.strip()]

    headings = _extract_headings(content)
    keywords = _extract_keywords(content)

    first_lines = non_empty[:10]
    total_lines = len(non_empty)
    total_chars = len(content)

    parts = [f"Change detected in \"{source_name}\".",
             f"Document: {total_lines} lines, {total_chars:,} characters."]

    if headings:
        parts.append(f"Sections found: {'; '.join(headings[:8])}.")

    if first_lines:
        excerpt = " ".join(first_lines[:3])
        if len(excerpt) > 200:
            excerpt = excerpt[:200] + "..."
        parts.append(f"Opening excerpt: \"{excerpt}\"")

    if keywords:
        parts.append(f"Key compliance terms detected: {', '.join(keywords)}.")

    return " ".join(parts)


def _fetch_url_content(url: str, timeout: float = 15.0) -> str | None:
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            resp = client.get(url, headers={"User-Agent": "LACE-RegListening/1.0"})
            if resp.status_code == 200:
                return resp.text
            logger.warning("HTTP %d fetching %s", resp.status_code, url)
    except httpx.TimeoutException:
        logger.warning("Timeout fetching URL: %s", url)
    except httpx.ConnectError:
        logger.warning("Connection error fetching URL: %s", url)
    except Exception as e:
        logger.warning("Error fetching URL %s: %s", url, e)
    return None


def list_sources(db: Session) -> list[dict]:
    sources = db.query(RegSource).order_by(RegSource.id).all()
    return [
        {
            "id": s.id,
            "name": s.name,
            "url": s.url,
            "last_hash": s.last_hash,
            "last_checked_at": s.last_checked_at.isoformat() if s.last_checked_at else None,
        }
        for s in sources
    ]


def list_updates(db: Session, source_id: int | None = None) -> list[dict]:
    q = db.query(RegUpdate).order_by(RegUpdate.detected_at.desc())
    if source_id:
        q = q.filter(RegUpdate.source_id == source_id)
    updates = q.all()
    results = []
    for u in updates:
        source = db.query(RegSource).filter(RegSource.id == u.source_id).first()
        raw_excerpt = ""
        if u.raw_snapshot_path and os.path.exists(u.raw_snapshot_path):
            try:
                raw = Path(u.raw_snapshot_path).read_text(encoding="utf-8")
                raw_excerpt = raw[:2000]
            except Exception:
                pass
        results.append({
            "id": u.id,
            "source_id": u.source_id,
            "source_name": source.name if source else "Unknown",
            "detected_at": u.detected_at.isoformat() if u.detected_at else None,
            "old_hash": u.old_hash,
            "new_hash": u.new_hash,
            "summary": u.summary,
            "tags": json.loads(u.tags_json) if u.tags_json else [],
            "raw_excerpt": raw_excerpt,
            "has_snapshot": bool(u.raw_snapshot_path),
        })
    return results


def run_listening(db: Session) -> dict:
    sources = db.query(RegSource).all()
    results = []
    changes_detected = 0

    for source in sources:
        content = _fetch_url_content(source.url)
        now = datetime.now(timezone.utc)
        source.last_checked_at = now

        if content is None:
            results.append({
                "source_id": source.id,
                "name": source.name,
                "status": "FETCH_FAILED",
                "message": "Could not reach URL. Use snapshot upload instead.",
            })
            continue

        new_hash = _compute_hash(content)

        if new_hash == source.last_hash:
            results.append({
                "source_id": source.id,
                "name": source.name,
                "status": "NO_CHANGE",
                "hash": new_hash,
            })
            continue

        old_hash = source.last_hash
        snapshot_path = _save_snapshot(source.id, content)
        tags = _classify_tags(content)
        summary = _generate_deterministic_summary(content, source.name)

        update = RegUpdate(
            source_id=source.id,
            detected_at=now,
            old_hash=old_hash,
            new_hash=new_hash,
            summary=summary,
            tags_json=json.dumps(tags),
            raw_snapshot_path=snapshot_path,
        )
        db.add(update)

        source.last_hash = new_hash

        db.add(AuditLog(
            actor="reg_listener",
            action="REG_CHANGE_DETECTED",
            object_type="reg_source",
            object_id=source.id,
            metadata_json=json.dumps({
                "old_hash": old_hash,
                "new_hash": new_hash,
                "tags": tags,
                "source_name": source.name,
            }),
        ))

        changes_detected += 1
        results.append({
            "source_id": source.id,
            "name": source.name,
            "status": "CHANGED",
            "old_hash": old_hash,
            "new_hash": new_hash,
            "tags": tags,
            "summary": summary[:200],
            "update_id": None,
        })

    db.commit()

    for r in results:
        if r["status"] == "CHANGED" and r.get("update_id") is None:
            latest = (
                db.query(RegUpdate)
                .filter(RegUpdate.source_id == r["source_id"])
                .order_by(RegUpdate.detected_at.desc())
                .first()
            )
            if latest:
                r["update_id"] = latest.id
                proposals = generate_proposals_for_update(db, latest.id)
                r["proposals"] = proposals

    return {
        "sources_checked": len(sources),
        "changes_detected": changes_detected,
        "results": results,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def upload_snapshot(db: Session, source_id: int, content: str) -> dict | None:
    source = db.query(RegSource).filter(RegSource.id == source_id).first()
    if not source:
        return None

    now = datetime.now(timezone.utc)
    new_hash = _compute_hash(content)
    old_hash = source.last_hash

    source.last_checked_at = now

    if new_hash == old_hash:
        db.commit()
        return {
            "source_id": source.id,
            "name": source.name,
            "status": "NO_CHANGE",
            "hash": new_hash,
        }

    snapshot_path = _save_snapshot(source.id, content)
    tags = _classify_tags(content)
    summary = _generate_deterministic_summary(content, source.name)

    update = RegUpdate(
        source_id=source.id,
        detected_at=now,
        old_hash=old_hash,
        new_hash=new_hash,
        summary=summary,
        tags_json=json.dumps(tags),
        raw_snapshot_path=snapshot_path,
    )
    db.add(update)

    source.last_hash = new_hash

    db.add(AuditLog(
        actor="reg_listener",
        action="REG_SNAPSHOT_UPLOADED",
        object_type="reg_source",
        object_id=source.id,
        metadata_json=json.dumps({
            "old_hash": old_hash,
            "new_hash": new_hash,
            "tags": tags,
            "source_name": source.name,
            "method": "snapshot_upload",
        }),
    ))

    db.commit()

    proposals = generate_proposals_for_update(db, update.id)

    return {
        "source_id": source.id,
        "name": source.name,
        "status": "CHANGED",
        "old_hash": old_hash,
        "new_hash": new_hash,
        "tags": tags,
        "summary": summary,
        "update_id": update.id,
        "proposals": proposals,
    }
