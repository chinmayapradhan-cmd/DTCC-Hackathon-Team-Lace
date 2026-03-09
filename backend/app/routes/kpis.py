import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from datetime import datetime, timezone
from app.database import get_db
from app.services.kpi_service import compute_kpis

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/kpis")
def get_kpis(
    from_dt: str | None = Query(None, alias="from"),
    to_dt: str | None = Query(None, alias="to"),
    db: Session = Depends(get_db),
):
    try:
        from_parsed = None
        to_parsed = None
        if from_dt:
            try:
                from_parsed = datetime.fromisoformat(from_dt)
                if from_parsed.tzinfo is None:
                    from_parsed = from_parsed.replace(tzinfo=timezone.utc)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid 'from' date format. Use ISO 8601.")
        if to_dt:
            try:
                to_parsed = datetime.fromisoformat(to_dt)
                if to_parsed.tzinfo is None:
                    to_parsed = to_parsed.replace(tzinfo=timezone.utc)
            except ValueError:
                raise HTTPException(status_code=400, detail="Invalid 'to' date format. Use ISO 8601.")

        return compute_kpis(db, from_parsed, to_parsed)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error computing KPIs")
        raise HTTPException(status_code=500, detail="Internal server error")
