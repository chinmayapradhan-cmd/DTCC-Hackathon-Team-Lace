import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session
from app.database import get_db
from app.services.copilot_service import ask_copilot

logger = logging.getLogger(__name__)

router = APIRouter()


class CopilotRequest(BaseModel):
    case_id: int
    question: str

    @field_validator("case_id")
    @classmethod
    def case_id_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("case_id must be positive")
        return v

    @field_validator("question")
    @classmethod
    def question_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("question must be non-empty")
        return v


@router.post("/copilot/ask")
def copilot_ask(body: CopilotRequest, db: Session = Depends(get_db)):
    try:
        result = ask_copilot(db, body.case_id, body.question)
        logger.info("Copilot query for case %d", body.case_id)
        return result
    except Exception as e:
        logger.exception("Error in copilot ask for case %d", body.case_id)
        raise HTTPException(status_code=500, detail="Internal server error")
