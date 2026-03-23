#FastAPI entry point 

from fastapi import FastAPI 
from fastapi.middleware.cors import CORSMiddleware 
from fastapi.middleware.trustedhost import TrustedHostMiddleware 
from contextlib import asynccontextmanager 
from slowapi import Limiter, _rate_limit_exceeded_handler 
from slowapi.util import get_remote_address 
from slowapi.errors import RateLimitExceeded 

from app.config import get_settings 
from app.database import engine, Base 
from app.routers import auth, journal, assessment, insights 
import structlog 

settings = get_settings() 

#configure logging
structlog.configure(
    processors=[ 
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_log_name,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()     #log as JSON for better parsing in production 
    ]
) 
logger = structlog.get_logger() 

#limits requests per IP address to prevent abuse 
limiter = Limiter(key_func=get_remote_address) 

@asynccontextmanager 

#lifespan function to handle startup and shutdown events 
async def lifespan(app: FastAPI): 

    #startup 
    logger.info("Starting up application", version = settings.app_version) 

    #create database tables on startup 
    async with engine.begin() as conn: 
        await conn.run_sync(Base.metadata.create_all) 

    logger.info("Database tables verified") 
    yield   #app runs here 

    #shutdown 
    await engine.dispose() 
    logger.info("Application shutdown complete")    #close all db connections and log shutdown 


#create FastAPI app with lifespan and middleware 
app = FastAPI(
    title=settings.app_name, 
    description=settings.app_description, 
    version=settings.app_version, 
    lifespan=lifespan, 
    docs_url="/api/docs" if settings.DEBUG else None,   #only enable docs in debug mode for security
    redoc_url="/api/redoc" if settings.DEBUG else None,     #only enable redoc in debug mode for security
) 


#middleware stack 
app.add_middleware(
    CORSMiddleware, 
    allow_origins=settings.ALLOWED_ORIGINS, 
    allow_credentials=True,     #allows cookies and auth headers to be sent across origins 
    allow_methods=["*"], 
    allow_headers=["*"], 
    expose_headers=["Authorization", "Content-Type"] 
) 

#process only requests from allowed hosts to prevent Host header attacks 
app.add_middleware(
    TrustedHostMiddleware, 
    allowed_hosts=["localhost", "127.0.0.1", "psychPatten"] 
) 

#rate limiting middleware to prevent abuse 
app.state.limiter = limiter 
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler) 

#register routers 
#Register API routers for different modules 
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"]) 
app.include_router(journal.router, prefix="/api/journal", tags=["Journal"]) 
app.include_router(assessment.router, prefix="/api/assessment", tags=["Assessment"])
app.include_router(insights.router, prefix="/api/insights", tags=["Insights"]) 

@app.get("/api/health", tags=["Health"])
async def health_check(): 
    """Health check endpoint to verify the API is running""" 
    return {"status": "ok", "version": settings.app_version} 