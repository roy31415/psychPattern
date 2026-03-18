#central config using pydantic settings 

from pydantic_settings import BaseSettings 
from functools import lru_cache 

class Settings(BaseSettings): 
    APP_NAME: str = "PatterN" 
    APP_VERSION: str = "1.0.0" 
    DEBUG: bool = False 

    #db; 
    #db url format: postgresql+asyncpg://pass@host:port/dbname 
    DATABASE_URL: str 

    #connection  pool settings: pre-established TCP sessions 
    DB_POOL_SIZE: int = 10 
    DB_MAX_OVERFLOW: int = 20   #extra connections under burst load 
    DB_POOL_TIMEOUT: int = 30   #wait 30s for a free connection 

    #redis(cache & sessions) 
    REDIS_URL: str = "redis://localhost:6379" 
    SESSION_EXPIRE_SECONDS: int = 86400     #24 hrs 

    #JWT Security 
    JWT_SECRET_KEY: str     #required; min 32 char; signs JWT tokens 
    JWT_ALGORITHM: str = "HS256" 
    JWT_ACCESS_TOKEN_MINUTES: int =  30     # short-lived access token 
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int =  7     #longer lived refresh tokens 

    #external apis 
    #public data api from NIMH 
    NIMH_API_BASE_URL: str = "https://www.nimh.gov/health" 

    #rate limiting (ddos/abuse prevention)
    RATE_LIMIT_PER_MINUTE: int = 60     #max 60 req/min/IP 
    AUT_RATE_LIMIT_PER_MINUTE: int = 5  #login endpoint limit 

    #CORS 
    ALLOWED_ORIGINA: list[str] = ["https://localhost:3000"]  #frintend url 

    #pydamtic reads from .env file if exists 
    class Config: 
        end_file = ".env" 
        case_sensitive = True   #DB_URL != db_url 


@lru_cache()    #cache the settings obj, only parsed once 
def get_settings() -> Settings: #returns a cached settings instance 
    return Settings()