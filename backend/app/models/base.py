"""Declarative ORM base shared by migrations and models."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Define the metadata root for Lexidia's typed SQLAlchemy models."""
