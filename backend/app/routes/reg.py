import logging
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from sqlalchemy.orm import Session
from pydantic import BaseModel
from app.database import get_db
from app.services.reg_service import (
    list_sources, list_updates, run_listening, upload_snapshot,
)

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/reg/sources")
def reg_sources(db: Session = Depends(get_db)):
    try:
        return list_sources(db)
    except Exception as e:
        logger.exception("Error listing reg sources")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/reg/updates")
def reg_updates(
    source_id: int | None = Query(None),
    db: Session = Depends(get_db),
):
    try:
        if source_id is not None and source_id <= 0:
            raise HTTPException(status_code=400, detail="source_id must be positive")
        return list_updates(db, source_id=source_id)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error listing reg updates")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/reg/listening/run")
def reg_listening_run(db: Session = Depends(get_db)):
    try:
        result = run_listening(db)
        logger.info("Reg listening completed: %d sources checked, %d changes", result.get("sources_checked", 0), result.get("changes_detected", 0))
        return result
    except Exception as e:
        db.rollback()
        logger.exception("Error running reg listening")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/reg/sources/{source_id}/upload-snapshot")
async def reg_upload_snapshot(
    source_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    if source_id <= 0:
        raise HTTPException(status_code=400, detail="source_id must be positive")
    try:
        content = await file.read()
        text = content.decode("utf-8", errors="replace")
        result = upload_snapshot(db, source_id, text)
        if result is None:
            raise HTTPException(status_code=404, detail="Source not found")
        logger.info("Reg snapshot uploaded for source %d: status=%s", source_id, result.get("status"))
        return result
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.exception("Error uploading reg snapshot for source %d", source_id)
        raise HTTPException(status_code=500, detail="Internal server error")
