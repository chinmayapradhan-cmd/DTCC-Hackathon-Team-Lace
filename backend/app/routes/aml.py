import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, field_validator
from app.database import get_db
from app.models import Customer
from app.services.aml_service import (
    start_stream, stop_stream, is_streaming,
    get_transactions, get_alerts, run_triage,
)

logger = logging.getLogger(__name__)

router = APIRouter()


class StreamRequest(BaseModel):
    customer_id: int
    scenario: str

    @field_validator("customer_id")
    @classmethod
    def customer_id_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("customer_id must be positive")
        return v

    @field_validator("scenario")
    @classmethod
    def scenario_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("scenario must be non-empty")
        return v


class StopRequest(BaseModel):
    customer_id: int

    @field_validator("customer_id")
    @classmethod
    def customer_id_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("customer_id must be positive")
        return v


class TriageRequest(BaseModel):
    customer_id: int
    window_minutes: int = 60

    @field_validator("customer_id")
    @classmethod
    def customer_id_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("customer_id must be positive")
        return v

    @field_validator("window_minutes")
    @classmethod
    def window_minutes_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("window_minutes must be positive")
        return v


@router.post("/aml/stream/start")
def aml_start(body: StreamRequest, db: Session = Depends(get_db)):
    try:
        customer = db.query(Customer).filter(Customer.id == body.customer_id).first()
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        result = start_stream(body.customer_id, body.scenario)
        logger.info("AML stream started for customer %d scenario %s", body.customer_id, body.scenario)
        return result
    except HTTPException:
        raise
    except ValueError as e:
        logger.warning("Invalid AML stream request: %s", e)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception("Error starting AML stream for customer %d", body.customer_id)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/aml/stream/stop")
def aml_stop(body: StopRequest, db: Session = Depends(get_db)):
    try:
        customer = db.query(Customer).filter(Customer.id == body.customer_id).first()
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        result = stop_stream(body.customer_id)
        logger.info("AML stream stopped for customer %d", body.customer_id)
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error stopping AML stream for customer %d", body.customer_id)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/aml/stream/status/{customer_id}")
def aml_stream_status(customer_id: int):
    if customer_id <= 0:
        raise HTTPException(status_code=400, detail="customer_id must be positive")
    try:
        return {"customer_id": customer_id, "streaming": is_streaming(customer_id)}
    except Exception as e:
        logger.exception("Error checking stream status for customer %d", customer_id)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/aml/transactions")
def aml_transactions(
    customer_id: int | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    try:
        if customer_id is not None and customer_id <= 0:
            raise HTTPException(status_code=400, detail="customer_id must be positive")
        return get_transactions(db, customer_id=customer_id, limit=limit)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error fetching AML transactions")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/aml/alerts")
def aml_alerts(
    status: str | None = Query(None),
    customer_id: int | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    try:
        if customer_id is not None and customer_id <= 0:
            raise HTTPException(status_code=400, detail="customer_id must be positive")
        return get_alerts(db, status=status, customer_id=customer_id, limit=limit)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error fetching AML alerts")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/aml/triage/run")
def aml_triage_run(body: TriageRequest, db: Session = Depends(get_db)):
    try:
        customer = db.query(Customer).filter(Customer.id == body.customer_id).first()
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        result = run_triage(db, body.customer_id, body.window_minutes)
        logger.info("AML triage completed for customer %d: %s", body.customer_id, result.get("reduction_pct", "N/A"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.exception("Error running AML triage for customer %d", body.customer_id)
        raise HTTPException(status_code=500, detail="Internal server error")
