#define the structure for storing user info in db 
#defines the user and journal_entries tables 

from sqlalchemy import (
    Column, String, Boolean, DateTime, SmallInteger, Text, Numeric, ForeignKey, func
)

from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY   #postgresql specific types 
from sqlalchemy.orm import relationship     #defines relationships between models 
import uuid 
from app.database import Base 

class User(Base):   #maps to the users tables, automatically generates the correct join query 
    __tablename__ = "users"     #actual postgresql table name 
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4) 
    email = Column(String(255), nullable=False, unique=True, index=True) 
    password_hash = Column(String(255), nullable=False) 
    username = Column(String(100), nullable=False) 
    timezone = Column(String(50), default="UTC")    #CHANGE TO EST 
    is_active = Column(Boolean, default=True)

    #func.now() = PostgreSQL's NOW() function aks server side timestamp 
    created_at = Column(DateTime(timezone=True), server_default=func.now()) 
    updated_at = Column(DateTime(timezone=True), server_default=func.now()) 
    journal_entries = relationship("JournalEntry", back_populates="user", lazy="selection") 
    assessments = relationship("Assessment", back_populates="user", lazy="selection") 

class JournalEntry(Base):   #maps to the journal entries table 
    __tablename__ = "journal_entries" 

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4) 
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True) 
    content = Column(Text, nullable=False) 
    mood_score = Column(SmallInteger) 
    sleep_hours = Column(Numeric(4, 2)) 
    exercise_minutes = Column(SmallInteger, default=0) 

    metadata = Column(JSONB, default=dict) 
    sentiment_score = Column(Numeric(4, 3)) 
    detected_tags = Column(ARRAY(String))   #narrative array, stored as text 
    created_at = Column(DateTime(timezone=True), server_default=func.now()) 
    
    #back reference to user enabling entry.user.email in python 
    user = relationship("User", back_populates="journal_entries") 