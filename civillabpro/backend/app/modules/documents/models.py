"""Document control (PLAT-013): the register's documents and their revisions, and the transmittals that send them.

Every foreign key below cascades. A project's deletion reaches the transmittal items by two paths (through the transmittals and
through the documents); with a key that refused instead, the order the database takes them in would decide whether the deletion
fails. What may not be deleted (a file, a revision or a document that was sent) is refused by the services before it is.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import Date, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, IdMixin, JSONDoc, TimestampMixin, UTCDateTime, utcnow


class Document(IdMixin, TimestampMixin, Base):
    """One document of a project's register: a drawing, calculation, report, specification or schedule under its number."""

    __tablename__ = "documents"
    __table_args__ = (UniqueConstraint("project_id", "number"),)

    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    number: Mapped[str] = mapped_column(String(60))
    title: Mapped[str] = mapped_column(String(300))
    kind: Mapped[str] = mapped_column(String(20))  # domain.register.KINDS
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_by_name: Mapped[str] = mapped_column(String(200), default="")


class DocumentRevision(IdMixin, Base):
    """A revision of a document: a file of the project, issued with a status. ``seq`` orders them (0 first); the highest is current."""

    __tablename__ = "document_revisions"
    __table_args__ = (UniqueConstraint("document_id", "code", name="uq_document_revisions_code"),
                      UniqueConstraint("document_id", "seq", name="uq_document_revisions_seq"))

    document_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    code: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(20))  # domain.register.STATUSES
    revised_on: Mapped[date] = mapped_column(Date)
    note: Mapped[str] = mapped_column(Text, default="")  # what changed
    file_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("files.id", ondelete="CASCADE"), index=True)
    # {"kind": "file"}, or {"kind": "design", "design_id", "label", "revision", "review_status", "approved_by_name"}: a design's
    # calculation report, rendered and kept as the file when the revision was recorded
    source: Mapped[dict[str, Any]] = mapped_column(JSONDoc)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_by_name: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Transmittal(IdMixin, TimestampMixin, Base):
    """Documents sent to someone outside the office. A draft lists documents; an issued one is kept as it went out (``sent``)."""

    __tablename__ = "transmittals"
    __table_args__ = (UniqueConstraint("project_id", "number"),)

    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("organizations.id", ondelete="CASCADE"), index=True)
    project_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(Integer)  # 1, 2, ... in the project
    reference: Mapped[str] = mapped_column(String(80))  # "<project code>-TR-001", fixed when it is made
    to_name: Mapped[str] = mapped_column(String(200), default="")
    to_organisation: Mapped[str] = mapped_column(String(200), default="")
    address: Mapped[str] = mapped_column(Text, default="")
    purpose: Mapped[str] = mapped_column(String(20))  # domain.register.PURPOSES
    remarks: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(12), default="draft")  # draft, issued
    # issued: the project, the recipient and each document as sent (number, title, kind, code, status, file, copies)
    sent: Mapped[dict[str, Any]] = mapped_column(JSONDoc, default=dict)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    prepared_by_name: Mapped[str] = mapped_column(String(200), default="")
    issued_by_name: Mapped[str] = mapped_column(String(200), default="")
    issued_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    received_by: Mapped[str] = mapped_column(String(200), default="")  # who signed for it at the other end
    received_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    receipt_recorded_by_name: Mapped[str] = mapped_column(String(200), default="")


class TransmittalItem(Base):
    """A document a transmittal lists, with its printed copies; ``revision_id`` is the revision it sent, set when it is issued."""

    __tablename__ = "transmittal_items"
    __table_args__ = (Index("ix_transmittal_items_document_id", "document_id"), Index("ix_transmittal_items_revision_id", "revision_id"))

    transmittal_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("transmittals.id", ondelete="CASCADE"), primary_key=True)
    document_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer)
    copies: Mapped[int] = mapped_column(Integer, default=0)  # printed copies; 0 when it goes by electronic copy only
    revision_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("document_revisions.id", ondelete="CASCADE"), nullable=True)
