import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel, field_validator
from app.database import get_db
from app.services.case_service import (
    list_cases, get_case_detail, perform_action, export_evidence,
)

logger = logging.getLogger(__name__)

router = APIRouter()


class ActionRequest(BaseModel):
    action_type: str
    note: str = ""
    actor: str = "investigator"

    @field_validator("action_type")
    @classmethod
    def action_type_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("action_type must be non-empty")
        return v


@router.get("/cases")
def cases_list(
    status: str | None = Query(None),
    customer_id: int | None = Query(None),
    db: Session = Depends(get_db),
):
    try:
        if customer_id is not None and customer_id <= 0:
            raise HTTPException(status_code=400, detail="customer_id must be positive")
        return list_cases(db, status=status, customer_id=customer_id)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error listing cases")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/cases/{case_id}")
def case_detail(case_id: int, db: Session = Depends(get_db)):
    if case_id <= 0:
        raise HTTPException(status_code=400, detail="case_id must be positive")
    try:
        result = get_case_detail(db, case_id)
        if not result:
            raise HTTPException(status_code=404, detail="Case not found")
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error fetching case detail for case %d", case_id)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/cases/{case_id}/actions")
def case_action(case_id: int, body: ActionRequest, db: Session = Depends(get_db)):
    if case_id <= 0:
        raise HTTPException(status_code=400, detail="case_id must be positive")
    try:
        result = perform_action(db, case_id, body.action_type, body.note, body.actor)
        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])
        logger.info("Case %d action %s by %s", case_id, body.action_type, body.actor)
        return result
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.exception("Error performing action on case %d", case_id)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/cases/{case_id}/export")
def case_export(case_id: int, db: Session = Depends(get_db)):
    if case_id <= 0:
        raise HTTPException(status_code=400, detail="case_id must be positive")
    try:
        result = export_evidence(db, case_id)
        if not result:
            raise HTTPException(status_code=404, detail="Case not found")
        return JSONResponse(
            content=result,
            headers={"Content-Disposition": f"attachment; filename=evidence_case_{case_id}.json"},
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error exporting evidence for case %d", case_id)
        raise HTTPException(status_code=500, detail="Internal server error")
