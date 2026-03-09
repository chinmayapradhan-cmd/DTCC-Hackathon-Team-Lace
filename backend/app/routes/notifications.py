import logging
import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, field_validator
from typing import Optional
from datetime import datetime, timezone
from ..database import get_db
from ..models import Notification, AuditLog

logger = logging.getLogger(__name__)

router = APIRouter()


class NotificationCreate(BaseModel):
    sender: str
    subject: str
    body: str
    category: str = "GENERAL"
    priority: str = "NORMAL"

    @field_validator("sender")
    @classmethod
    def sender_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("sender must be non-empty")
        return v

    @field_validator("subject")
    @classmethod
    def subject_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("subject must be non-empty")
        return v

    @field_validator("body")
    @classmethod
    def body_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("body must be non-empty")
        return v


class NotificationDecision(BaseModel):
    accepted: bool
    decided_by: str = "compliance_officer"
    comment: str = ""

    @field_validator("decided_by")
    @classmethod
    def decided_by_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("decided_by must be non-empty")
        return v


@router.get("/notifications")
def list_notifications(status: Optional[str] = None, db: Session = Depends(get_db)):
    try:
        q = db.query(Notification).order_by(Notification.created_at.desc())
        if status:
            q = q.filter(Notification.status == status)
        rows = q.all()
        return [
            {
                "id": n.id,
                "sender": n.sender,
                "subject": n.subject,
                "body": n.body,
                "category": n.category,
                "priority": n.priority,
                "status": n.status,
                "decided_by": n.decided_by,
                "decision_comment": n.decision_comment,
                "created_at": n.created_at.isoformat() if n.created_at else None,
                "decided_at": n.decided_at.isoformat() if n.decided_at else None,
            }
            for n in rows
        ]
    except Exception as e:
        logger.exception("Error listing notifications")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/notifications/count")
def notification_count(db: Session = Depends(get_db)):
    try:
        pending = db.query(Notification).filter(Notification.status == "PENDING").count()
        total = db.query(Notification).count()
        return {"pending": pending, "total": total}
    except Exception as e:
        logger.exception("Error counting notifications")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/notifications")
def create_notification(payload: NotificationCreate, db: Session = Depends(get_db)):
    try:
        n = Notification(
            sender=payload.sender,
            subject=payload.subject,
            body=payload.body,
            category=payload.category,
            priority=payload.priority,
        )
        db.add(n)
        db.commit()
        db.refresh(n)

        db.add(AuditLog(
            actor=payload.sender,
            action="NOTIFICATION_CREATED",
            object_type="NOTIFICATION",
            object_id=n.id,
            metadata_json="{}",
        ))
        db.commit()

        logger.info("Notification created: id=%d subject=%s", n.id, n.subject)
        return {
            "id": n.id,
            "sender": n.sender,
            "subject": n.subject,
            "body": n.body,
            "category": n.category,
            "priority": n.priority,
            "status": n.status,
            "created_at": n.created_at.isoformat() if n.created_at else None,
        }
    except Exception as e:
        db.rollback()
        logger.exception("Error creating notification")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/notifications/{notification_id}/decide")
def decide_notification(notification_id: int, payload: NotificationDecision, db: Session = Depends(get_db)):
    if notification_id <= 0:
        raise HTTPException(status_code=400, detail="notification_id must be positive")
    try:
        n = db.query(Notification).filter(Notification.id == notification_id).first()
        if not n:
            raise HTTPException(status_code=404, detail="Notification not found")
        if n.status != "PENDING":
            raise HTTPException(status_code=400, detail="Notification already decided")

        n.status = "ACCEPTED" if payload.accepted else "REJECTED"
        n.decided_by = payload.decided_by
        n.decision_comment = payload.comment
        n.decided_at = datetime.now(timezone.utc)

        db.add(AuditLog(
            actor=payload.decided_by,
            action="NOTIFICATION_DECIDED",
            object_type="NOTIFICATION",
            object_id=n.id,
            metadata_json=json.dumps({"accepted": payload.accepted, "comment": payload.comment}),
        ))
        db.commit()
        db.refresh(n)

        logger.info("Notification %d decided: %s by %s", notification_id, n.status, payload.decided_by)
        return {
            "id": n.id,
            "status": n.status,
            "decided_by": n.decided_by,
            "decision_comment": n.decision_comment,
            "decided_at": n.decided_at.isoformat() if n.decided_at else None,
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.exception("Error deciding notification %d", notification_id)
        raise HTTPException(status_code=500, detail="Internal server error")
