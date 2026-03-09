from contextlib import asynccontextmanager
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routes.health import router as health_router
from app.routes.customers import router as customers_router
from app.routes.aml import router as aml_router
from app.routes.cases import router as cases_router
from app.routes.reg import router as reg_router
from app.routes.approvals import router as approvals_router
from app.routes.copilot import router as copilot_router
from app.routes.kpis import router as kpis_router
from app.routes.notifications import router as notifications_router
import os
from app.database import engine
from app.seed import seed_database

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up LACE API – seeding database")
    seed_database()
    logger.info("Database seeded successfully")
    yield
    logger.info("Shutting down LACE API – disposing engine")
    engine.dispose()
    logger.info("Engine disposed")


app = FastAPI(title="LACE API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

uploads_dir = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(uploads_dir, exist_ok=True)

app.include_router(health_router, prefix="/api")
app.include_router(customers_router, prefix="/api")
app.include_router(aml_router, prefix="/api")
app.include_router(cases_router, prefix="/api")
app.include_router(reg_router, prefix="/api")
app.include_router(approvals_router, prefix="/api")
app.include_router(copilot_router, prefix="/api")
app.include_router(kpis_router, prefix="/api")
app.include_router(notifications_router, prefix="/api")
