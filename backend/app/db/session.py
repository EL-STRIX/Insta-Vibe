"""Database session and engine configuration (TRD §6, Database §12)."""

from collections.abc import Generator
from functools import lru_cache

from sqlalchemy import BigInteger, DateTime, Engine, Integer, SmallInteger, create_engine, event
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.core.config import get_settings


class Base(DeclarativeBase):
    """SQLAlchemy Declarative Base with explicit naming conventions."""


# Portable BigInteger primary key that renders as BIGINT on MySQL and INTEGER on SQLite for autoincrement
BigIntPk = BigInteger().with_variant(Integer, "sqlite")

# Portable TinyInt type that renders as TINYINT on MySQL and SmallInteger on SQLite
TinyIntType = SmallInteger().with_variant(mysql.TINYINT(), "mysql")

# Portable DateTime type that renders with fsp=6 on MySQL and DateTime on SQLite
DateTimeType = DateTime().with_variant(mysql.DATETIME(fsp=6), "mysql")


def configure_sqlite_engine(engine: Engine) -> None:
    """Enable foreign key constraints and WAL journal mode for SQLite connection."""

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=60000")
        cursor.close()


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    settings = get_settings()
    url = settings.database_url

    connect_args = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        connect_args["timeout"] = 60
        engine = create_engine(url, connect_args=connect_args)
        configure_sqlite_engine(engine)
    else:
        # MySQL InnoDB utf8mb4 connection
        engine = create_engine(
            url,
            pool_pre_ping=True,
            pool_recycle=3600,
            echo=settings.APP_ENV == "development",
        )
    return engine


def get_session_factory(engine: Engine | None = None) -> sessionmaker[Session]:
    eng = engine or get_engine()
    return sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)


def create_db_engine(url: str | None = None) -> Engine:
    """Create a database engine with dialect settings and connection pooling."""
    if url is None:
        return get_engine()
    settings = get_settings()
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        connect_args["timeout"] = 60
        engine = create_engine(url, connect_args=connect_args)
        configure_sqlite_engine(engine)
    else:
        engine = create_engine(
            url,
            pool_pre_ping=True,
            pool_recycle=3600,
            echo=settings.APP_ENV == "development",
        )
    return engine


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency for obtaining a database session."""
    factory = get_session_factory()
    db = factory()
    try:
        yield db
    finally:
        db.close()
