#Handles user registration, login & token refresh 

from fastapi import APIRouter, Depends, HTTPException, status 
from fastapi.security import OAuth2PasswordRequestForm  #Standard OAuth2 form 
from sqlalchemy.ext.asyncio import AsyncSession 
from sqlalchemy import select 
from datetime import datetime, timedelta, timezone 
from jose import JWTError, jwt  #JWT library 
from passlib.context import CryptContext    #pass hashing 
import redis.asyncio as aioredis    #async redis client 

#import from app.py 
from app.database import get_db 
from app.models.user import User 
from app.schemas.user import UserCreate, UserResponse, Token 
from app.config import get_settings 

settings = get_settings() 
router = APIRouter(prefix="/auth", tags=["Authentication"]) 

#pass hashing setup 
pwd_context = CryptContext(schemes=["bcrypt"], deprecated= "auto") 

#hash a plain text pass using crypt 
def hash_password(password: str) -> str: 
    return pwd_context.hash(password) 

#securely comparing a plain pass against its hash
def verify_password(plain_password: str, hashed_password: str) -> bool: 
    return pwd_context.verify(plain_password, hashed_password) 
#constant time comparison to prevent timing attacks 

#signed (ensures the token hasn't been tampered) JWT access token with an expiration created 
def create_access_token(data: dict) -> str: 
    to_encode = data.copy() 
    expire = datetime.now(timezone.utc) + timedelta(
        minutes= settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES #calc expiration time 
    ) 
    to_encode["exp"] = expire 
    to_encode["type"] = "access" 

    #sign the token with secret key 
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM) 

@router.post("/resister", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserCreate, 
    db: AsyncSession = Depends(get_db)
): 
    #creates a new user account 
    result = await db.execute(
        select(User).where(User.email == user_data.email.lower()) 
    ) 
    
    existing_user = result.scalar_one_or_none() #returns user or none 
    if existing_user: 
        raise HTTPException( 
            status_code= status.HTTP_409_CONFLICT,
            detail = "An account with this email already exists"
        ) 
    
    #new user model instance 
    new_user = User(
        email=user_data.email.lower(), 
        password_hash=hash_password(user_data.password), 
        username=user_data.username, 
        timezone=user_data.timezone or "UTC" 
    ) 

    #stage the INSERT 
    db.add(new_user) 
    await db.flush()    #execute INSERT, but don't commit yet 
    return new_user 

@router.post("/login", response_model=Token)
async def login (
    form_data: OAuth2PasswordRequestForm = Depends(), 
    db: AsyncSession = Depends(get_db) 
): 
    result = await db.execute(
        select(User).where(User.email == form_data.username.lower()) 
    ) 

    user = result.scalar_one_or_none() 

if not user or not verify_password(form_data.password, user.password_hash): 
    raise HTTPException( 
        status_code=status.HTTP_401_UNAUTHORIZED, 
        detail="Invalid credentials", 
        headers={"WWW-Authenticate": "Bearer"}
    ) 

if not user.is_active: 
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN, 
        detail="Account is disabled"
    ) 

#generate access short lived token 
access_token = create_access_token(data={"sub": str(user.id)}) 

return {
    "access_token": access_token, 
    "token_type": "bearer", 
    "user_id": str(user.id), 
    "username": user.username
}
