import logging
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from app.core.config import settings

logger = logging.getLogger(__name__)

class DatabaseManager:
    client: AsyncIOMotorClient = None
    db: AsyncIOMotorDatabase = None

db_manager = DatabaseManager()

async def connect_to_mongo():
    logger.info("Connecting to MongoDB Atlas...")
    db_manager.client = AsyncIOMotorClient(settings.MONGODB_URI)
    db_manager.db = db_manager.client[settings.DATABASE_NAME]
    
    # Initialize indexes
    await init_indexes()
    logger.info(f"Connected to MongoDB Atlas: {settings.DATABASE_NAME}")

async def close_mongo_connection():
    logger.info("Closing MongoDB connection...")
    if db_manager.client:
        db_manager.client.close()
        logger.info("MongoDB connection closed.")

def get_db() -> AsyncIOMotorDatabase:
    if db_manager.db is None and settings.MONGODB_URI:
        db_manager.client = AsyncIOMotorClient(settings.MONGODB_URI)
        db_manager.db = db_manager.client[settings.DATABASE_NAME]
    return db_manager.db

async def init_indexes():
    db = db_manager.db
    if db is None:
        return
        
    try:
        # users
        await db.users.create_index("email", unique=True, sparse=True)
        await db.users.create_index("user_id", unique=True)
        
        # courses
        await db.courses.create_index("course_id", unique=True)
        await db.courses.create_index("user_id")
        
        # youtube_videos
        await db.youtube_videos.create_index("video_id", unique=True)
        
        # transcripts
        await db.transcripts.create_index("video_id", unique=True)
        
        # learning_plans
        await db.learning_plans.create_index("plan_id", unique=True)
        await db.learning_plans.create_index([("user_id", 1), ("course_id", 1)])
        
        # study_days
        await db.study_days.create_index("day_id", unique=True)
        await db.study_days.create_index([("plan_id", 1), ("day_number", 1)])
        
        # video_segments
        await db.video_segments.create_index("segment_id", unique=True)
        await db.video_segments.create_index("day_id")
        await db.video_segments.create_index("video_id")
        
        # student_progress
        await db.student_progress.create_index([("user_id", 1), ("plan_id", 1)], unique=True)
        
        # watch_history
        await db.watch_history.create_index([("user_id", 1), ("video_id", 1)])
        await db.watch_history.create_index("updated_at")
        
        # ai_processing_jobs
        await db.ai_processing_jobs.create_index("job_id", unique=True)
        await db.ai_processing_jobs.create_index("video_id")
        
        logger.info("Database indexes initialized successfully.")
    except Exception as e:
        logger.warning(f"Index initialization warning: {e}")

