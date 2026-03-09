import logging
from fastapi import APIRouter, HTTPException
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/health")
def health_check():
    try:
        return {
            "status": "ok",
            "time": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        logger.exception("Health check failed")
        raise HTTPException(status_code=500, detail="Internal server error")
