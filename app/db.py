from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# PostgreSQL connection string used unless overridden in environment.
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://invoices_user:invoices_pass@localhost:5432/invoices",
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass
