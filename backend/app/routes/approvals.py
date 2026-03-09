import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, field_validator
from app.database import get_db
from app.services.impact_service import (
    list_approvals, decide_approval, get_rule_versions, rollback_rule,
)

logger = logging.getLogger(__name__)

router = APIRouter()


class DecideRequest(BaseModel):
    approved: bool
    approver: str
    comment: str = ""

    @field_validator("approver")
    @classmethod
    def approver_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("approver must be non-empty")
        return v


class RollbackRequest(BaseModel):
    target_version: str
    actor: str

    @field_validator("target_version")
    @classmethod
    def target_version_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("target_version must be non-empty")
        return v

    @field_validator("actor")
    @classmethod
    def actor_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("actor must be non-empty")
        return v


@router.get("/approvals")
def approvals_list(
    status: str | None = Query(None),
    db: Session = Depends(get_db),
):
    try:
        return list_approvals(db, status=status)
    except Exception as e:
        logger.exception("Error listing approvals")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/approvals/{approval_id}/decide")
def approval_decide(
    approval_id: int,
    body: DecideRequest,
    db: Session = Depends(get_db),
):
    if approval_id <= 0:
        raise HTTPException(status_code=400, detail="approval_id must be positive")
    try:
        result = decide_approval(db, approval_id, body.approved, body.approver, body.comment)
        if result is None:
            raise HTTPException(status_code=404, detail="Approval not found")
        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])
        logger.info("Approval %d decided by %s: %s", approval_id, body.approver, result.get("status"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.exception("Error deciding approval %d", approval_id)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/rules/{rule_id}/versions")
def rule_versions(
    rule_id: int,
    db: Session = Depends(get_db),
):
    if rule_id <= 0:
        raise HTTPException(status_code=400, detail="rule_id must be positive")
    try:
        versions = get_rule_versions(db, rule_id)
        if not versions:
            raise HTTPException(status_code=404, detail="Rule not found")
        return versions
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error fetching rule versions for rule %d", rule_id)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/rules/{rule_id}/rollback")
def rule_rollback(
    rule_id: int,
    body: RollbackRequest,
    db: Session = Depends(get_db),
):
    if rule_id <= 0:
        raise HTTPException(status_code=400, detail="rule_id must be positive")
    try:
        result = rollback_rule(db, rule_id, body.target_version, body.actor)
        if result is None:
            raise HTTPException(status_code=404, detail="Rule not found")
        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])
        logger.info("Rule %d rolled back to version %s by %s", rule_id, body.target_version, body.actor)
        return result
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.exception("Error rolling back rule %d", rule_id)
        raise HTTPException(status_code=500, detail="Internal server error")
