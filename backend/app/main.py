import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.database import connect_to_mongo, close_mongo_connection
from app.api.endpoints import youtube, transcripts, ai, plans, progress, auth

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("gyantra")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing Gyantra AI Engine...")
    await connect_to_mongo()
    yield
    logger.info("Shutting down Gyantra AI Engine...")
    await close_mongo_connection()

app = FastAPI(
    title="Gyantra AI Learning Planner",
    description="Core AI Engine for transforming YouTube courses into structured, day-wise learning journeys.",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(auth.router)
app.include_router(youtube.router)
app.include_router(transcripts.router)
app.include_router(ai.router)
app.include_router(plans.router)
app.include_router(progress.router)

@app.get("/")
async def root():
    return {
        "app": "Gyantra",
        "status": "online",
        "description": "AI-Powered YouTube Learning Planner",
        "docs_url": "/docs"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "Gyantra Core AI Engine"}

