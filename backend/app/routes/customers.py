import logging
import json
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from pydantic import BaseModel, field_validator
from app.database import get_db
from app.models import Customer, AuditLog
from app.services.kyc_service import run_kyc, get_kyc_status, upload_document, trigger_kyc_refresh, get_refresh_history
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

router = APIRouter()


class CustomerCreate(BaseModel):
    name: str
    country: str

    @field_validator("name")
    @classmethod
    def name_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("name must be non-empty")
        return v

    @field_validator("country")
    @classmethod
    def country_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("country must be non-empty")
        return v


@router.post("/customers")
def create_customer(body: CustomerCreate, db: Session = Depends(get_db)):
    try:
        customer = Customer(
            name=body.name,
            country=body.country.upper(),
            risk_score=0,
            kyc_status="PENDING",
        )
        db.add(customer)
        db.flush()

        audit = AuditLog(
            actor="system",
            action="CUSTOMER_CREATED",
            object_type="customer",
            object_id=customer.id,
            metadata_json=json.dumps({"name": body.name, "country": body.country.upper()}),
        )
        db.add(audit)
        db.commit()
        db.refresh(customer)

        logger.info("Customer created: id=%d name=%s", customer.id, customer.name)
        return {
            "id": customer.id,
            "name": customer.name,
            "country": customer.country,
            "risk_score": customer.risk_score,
            "kyc_status": customer.kyc_status,
            "created_at": customer.created_at.isoformat() if customer.created_at else None,
        }
    except Exception as e:
        db.rollback()
        logger.exception("Error creating customer")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/customers")
def list_customers(db: Session = Depends(get_db)):
    try:
        customers = db.query(Customer).order_by(Customer.id).all()
        return [
            {
                "id": c.id,
                "name": c.name,
                "country": c.country,
                "risk_score": c.risk_score,
                "kyc_status": c.kyc_status,
                "created_at": c.created_at.isoformat() if c.created_at else None,
                "updated_at": c.updated_at.isoformat() if c.updated_at else None,
            }
            for c in customers
        ]
    except Exception as e:
        logger.exception("Error listing customers")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/customers/{customer_id}")
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    if customer_id <= 0:
        raise HTTPException(status_code=400, detail="customer_id must be positive")
    try:
        customer = db.query(Customer).filter(Customer.id == customer_id).first()
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        return {
            "id": customer.id,
            "name": customer.name,
            "country": customer.country,
            "risk_score": customer.risk_score,
            "kyc_status": customer.kyc_status,
            "created_at": customer.created_at.isoformat() if customer.created_at else None,
            "updated_at": customer.updated_at.isoformat() if customer.updated_at else None,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error fetching customer %d", customer_id)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/customers/{customer_id}/documents")
async def upload_doc(
    customer_id: int,
    doc_type: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if customer_id <= 0:
        raise HTTPException(status_code=400, detail="customer_id must be positive")
    if not doc_type or not doc_type.strip():
        raise HTTPException(status_code=400, detail="doc_type must be non-empty")
    try:
        customer = db.query(Customer).filter(Customer.id == customer_id).first()
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")

        content = await file.read()
        doc = upload_document(db, customer_id, doc_type, file.filename or "unknown", content)

        extracted = json.loads(doc.extracted_json) if doc.extracted_json else {}
        confidence = json.loads(doc.confidence_json) if doc.confidence_json else {}

        logger.info("Document uploaded for customer %d: type=%s", customer_id, doc_type)
        return {
            "id": doc.id,
            "customer_id": doc.customer_id,
            "doc_type": doc.doc_type,
            "file_path": doc.file_path,
            "extracted_json": extracted,
            "confidence_json": confidence,
            "checksum": doc.checksum,
            "created_at": doc.created_at.isoformat() if doc.created_at else None,
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.exception("Error uploading document for customer %d", customer_id)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/customers/{customer_id}/kyc/status")
def get_kyc_status_endpoint(customer_id: int, db: Session = Depends(get_db)):
    if customer_id <= 0:
        raise HTTPException(status_code=400, detail="customer_id must be positive")
    try:
        customer = db.query(Customer).filter(Customer.id == customer_id).first()
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        return get_kyc_status(db, customer_id)
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.exception("Error fetching KYC status for customer %d", customer_id)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/customers/{customer_id}/kyc")
def get_kyc(customer_id: int, db: Session = Depends(get_db)):
    if customer_id <= 0:
        raise HTTPException(status_code=400, detail="customer_id must be positive")
    try:
        customer = db.query(Customer).filter(Customer.id == customer_id).first()
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        result = run_kyc(db, customer_id)
        logger.info("KYC run for customer %d: status=%s score=%s", customer_id, result.get("kyc_status"), result.get("risk_score"))
        return result
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        db.rollback()
        logger.exception("Error running KYC for customer %d", customer_id)
        raise HTTPException(status_code=500, detail="Internal server error")


class RefreshRequest(BaseModel):
    customer_id: int
    reason: str

    @field_validator("customer_id")
    @classmethod
    def customer_id_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("customer_id must be positive")
        return v

    @field_validator("reason")
    @classmethod
    def reason_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("reason must be non-empty")
        return v


@router.post("/kyc/trigger-refresh")
def kyc_refresh(body: RefreshRequest, db: Session = Depends(get_db)):
    try:
        result = trigger_kyc_refresh(db, body.customer_id, body.reason)
        logger.info("KYC refresh triggered for customer %d reason=%s", body.customer_id, body.reason)
        return result
    except ValueError as e:
        logger.warning("Invalid KYC refresh request: %s", e)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        db.rollback()
        logger.exception("Error triggering KYC refresh for customer %d", body.customer_id)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/customers/{customer_id}/kyc/refresh-history")
def kyc_refresh_hist(customer_id: int, db: Session = Depends(get_db)):
    if customer_id <= 0:
        raise HTTPException(status_code=400, detail="customer_id must be positive")
    try:
        customer = db.query(Customer).filter(Customer.id == customer_id).first()
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
        return get_refresh_history(db, customer_id)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error fetching KYC refresh history for customer %d", customer_id)
        raise HTTPException(status_code=500, detail="Internal server error")
