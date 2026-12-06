"""Standards library: the organisation's register of standards, its clause index, its notes and each user's bookmarks (STD-001 to 003).

No text of a standard is stored unless the organisation enters it (its own summary, or text it holds a licence for). The clauses the
engines cite are not stored: the library reads them from ``domain/cited.py`` so they follow the installed engines. A clause is keyed
by its text as the library files it ("Cl. 26.5.1.1", "Table 19", "Annex D-1.2"); "" is the standard as a whole.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Boolean, Date, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdMixin, JSONDoc, TimestampMixin, UTCDateTime, utcnow


class Standard(IdMixin, TimestampMixin, Base):
    """An edition of a standard in the organisation's register."""

    __tablename__ = "standards"
    __table_args__ = (UniqueConstraint("org_id", "designation", "year"),)

    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    designation: Mapped[str] = mapped_column(String(60))  # "IS 456", "IS 875 (Part 1)"
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)  # the edition; None until confirmed
    title: Mapped[str] = mapped_column(String(300))
    kind: Mapped[str] = mapped_column(String(30), default="code_of_practice")
    body: Mapped[str] = mapped_column(String(120), default="")  # the publisher
    committee: Mapped[str] = mapped_column(String(40), default="")
    status: Mapped[str] = mapped_column(String(20), default="not_checked")
    reaffirmed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    superseded_by: Mapped[str] = mapped_column(String(80), default="")
    amendments: Mapped[list[dict[str, Any]]] = mapped_column(JSONDoc, default=list)  # no, date, note, clauses
    checked_on: Mapped[date | None] = mapped_column(Date, nullable=True)  # when the status was last confirmed
    notes: Mapped[str] = mapped_column(Text, default="")
    used_for: Mapped[str] = mapped_column(Text, default="")  # what CivilLabPro takes from it (built-in entries)
    built_in: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class StandardClause(IdMixin, TimestampMixin, Base):
    """The organisation's entry for a clause: a title and its own summary (or licensed text)."""

    __tablename__ = "standard_clauses"
    __table_args__ = (UniqueConstraint("standard_id", "clause"),)

    standard_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("standards.id", ondelete="CASCADE"), index=True)
    clause: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(300), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    updated_by_name: Mapped[str] = mapped_column(String(200), default="")


class StandardNote(IdMixin, TimestampMixin, Base):
    """A note of the organisation on a clause (or on the standard), signed by its author."""

    __tablename__ = "standard_notes"
    __table_args__ = (Index("ix_standard_notes_standard_clause", "standard_id", "clause"),)

    standard_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("standards.id", ondelete="CASCADE"))
    clause: Mapped[str] = mapped_column(String(40), default="")
    body: Mapped[str] = mapped_column(Text)
    author_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    author_name: Mapped[str] = mapped_column(String(200), default="")


class StandardBookmark(IdMixin, Base):
    """A user's own bookmark of a clause (or a standard), with a private note."""

    __tablename__ = "standard_bookmarks"
    __table_args__ = (UniqueConstraint("user_id", "standard_id", "clause"),)

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)
    standard_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("standards.id", ondelete="CASCADE"), index=True)
    clause: Mapped[str] = mapped_column(String(40), default="")
    note: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
