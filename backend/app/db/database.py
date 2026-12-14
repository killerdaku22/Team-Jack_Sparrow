from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.core.config import settings

# PostgreSQL (Supabase) — bounded connect timeout
# SQLite fallback for local dev
if settings.DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        settings.DATABASE_URL,
        connect_args={"check_same_thread": False},
        pool_pre_ping=True,
    )
else:
    engine = create_engine(
        settings.DATABASE_URL,
        connect_args={"connect_timeout": 5},
        pool_pre_ping=True,       # Verify connections are alive before use
        pool_size=5,              # Connection pool size
        max_overflow=10,          # Extra connections beyond pool_size
        pool_recycle=300,         # Recycle connections every 5 minutes
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
