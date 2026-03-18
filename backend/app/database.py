#set sup the async SQALchemy engine & session factory 

from sqlalchemy.ext.asyncio import (
    AsyncSession,   #async ver of sqlalchemy session 
    create_async_engine,    #creates the engines 
    async_sessionmaker  #factory that creates session obj 
) 

from sqlalchemy.orm import DeclarativeBase  #base class from orm models 
from app.config import get_settings 

settings = get_settings() 

#create async engine 
engine = create_async_engine(
    settings.DATABASE_URL, 
    pool_size = settings.DB_POOL_SIZE, 
    msx_overflow = settings.DB_MAX_OVERFLOW, 
    pool_timeOUT = settings.DB_POOL_TIMEOUT, 
    pool_pre_ping = True,     #validates connections before using a connection to check if it's alive 
    echo = settings.DEBUG,    #Logs all sql statements when debug=true 
)

#session factory 
AsyncSessionLocal = async_sessionmaker(
    bind = engine, 
    class_ = AsyncSession, 
    expire_on_commit = False,   #keeps obj attributes accessible after commit 
) 

#ORM Base class 
#all sqlalchemy models inherit from this 
class Base(DeclarativeBase): 
    pass 


#dependency injection for FASTAPI 
async def get_db() -> AsyncSession:     #provides a db session to route handlers, automatically handles commit/rollback & session closure 
    async with AsyncSessionLocal() as session: 
        try: 
            yield session   #hand the session to the rout handler 
            await session.commit()  #commit on success 
        except Exception: 
            await session.rollback()    #rollback on any error 
            raise   #re-raise the exception for error 