"""FastAPI application entrypoint for LogiAI - AI-Powered Logistics SQL Assistant."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database.seed import seed_database
from app.routes import chat, schema

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize and seed SQLite database if empty on startup."""
    counts = seed_database(force=False)
    logger.info("Logistics SQLite database ready: %s", counts)
    yield


app = FastAPI(
    title="LogiAI - AI SQL Agent API",
    description=(
        "Dynamic AI SQL Agent for querying relational logistics data "
        "in SQLite using LangGraph, SQLGlot validation, and Groq."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(schema.router)


@app.get("/", tags=["Root"])
def root() -> dict[str, str]:
    return {
        "name": "LogiAI - AI SQL Agent",
        "docs": "/docs",
        "health": "/api/health",
    }
