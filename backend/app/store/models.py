"""Database tables: everything an officer must be able to see after the run and after a restart."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    type_annotation_map = {
        dict[str, Any]: JSON,
        list[str]: JSON,
        list[Any]: JSON,
        datetime: DateTime(timezone=True),
        float: Float(),
    }


class Run(Base):
    """One play of a problem. `R-1` can come back on a new server, so we keep our own id."""

    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    server: Mapped[str] = mapped_column(String(200))
    run_id: Mapped[str] = mapped_column(String(40), index=True)
    status: Mapped[str] = mapped_column(String(20), default="JOINING")
    connected_banks: Mapped[list[str]] = mapped_column(default=list)
    city_start: Mapped[str | None] = mapped_column(String(40))
    city_end: Mapped[str | None] = mapped_column(String(40))
    seconds_per_minute: Mapped[float | None]
    clock_started_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class InboxEvent(Base):
    """An event from Byte City, saved before we answer 200 so a crash can't lose it."""

    __tablename__ = "inbox_events"
    __table_args__ = (UniqueConstraint("run_pk", "n"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_pk: Mapped[int] = mapped_column(ForeignKey("runs.id"))
    n: Mapped[int]
    kind: Mapped[str] = mapped_column(String(30))
    payload: Mapped[dict[str, Any]]
    received_at: Mapped[datetime] = mapped_column(default=utc_now)


class CaseRecord(Base):
    """Our file on one matter."""

    __tablename__ = "cases"
    __table_args__ = (UniqueConstraint("run_pk", "city_case_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_pk: Mapped[int] = mapped_column(ForeignKey("runs.id"), index=True)
    city_case_id: Mapped[str] = mapped_column(String(40))
    kind: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), default="OPEN")
    outcome: Mapped[str | None] = mapped_column(String(30))
    headline: Mapped[str] = mapped_column(Text, default="")
    claim: Mapped[dict[str, Any]] = mapped_column(default=dict)
    victim_account: Mapped[str | None] = mapped_column(String(40))
    stolen_amount: Mapped[int | None]
    frozen_amount: Mapped[int] = mapped_column(default=0)
    urgent: Mapped[bool] = mapped_column(default=False)
    doubt: Mapped[str | None] = mapped_column(Text)
    money_map: Mapped[dict[str, Any]] = mapped_column(default=dict)
    message_to_caller: Mapped[str | None] = mapped_column(Text)
    report_to_bank: Mapped[str | None] = mapped_column(Text)
    opened_at: Mapped[datetime] = mapped_column(default=utc_now)
    closed_at: Mapped[datetime | None]


class CaseBank(Base):
    """Which banks a case concerns. The portal shows a case only to these banks."""

    __tablename__ = "case_banks"

    case_pk: Mapped[int] = mapped_column(ForeignKey("cases.id"), primary_key=True)
    bank: Mapped[str] = mapped_column(String(10), primary_key=True)


class CallerMessage(Base):
    """A customer's message, what the AI understood, and how it was handled."""

    __tablename__ = "caller_messages"
    __table_args__ = (UniqueConstraint("run_pk", "message_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_pk: Mapped[int] = mapped_column(ForeignKey("runs.id"))
    message_id: Mapped[str] = mapped_column(String(40))
    bank: Mapped[str] = mapped_column(String(10))
    customer_id: Mapped[str] = mapped_column(String(40))
    accounts: Mapped[list[str]] = mapped_column(default=list)
    attachments: Mapped[list[Any]] = mapped_column(default=list)
    sent_at: Mapped[str] = mapped_column(String(40), default="")
    is_owner: Mapped[bool] = mapped_column(default=True)
    case_pk: Mapped[int | None] = mapped_column(ForeignKey("cases.id"))
    text: Mapped[str] = mapped_column(Text)
    reading: Mapped[dict[str, Any]] = mapped_column(default=dict)
    reply: Mapped[str | None] = mapped_column(Text)
    received_at: Mapped[datetime] = mapped_column(default=utc_now)


class CaseStep(Base):
    """One line of the audit trail. `key` stops a step that runs again from writing twice."""

    __tablename__ = "case_steps"
    __table_args__ = (UniqueConstraint("run_pk", "key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_pk: Mapped[int] = mapped_column(ForeignKey("runs.id"))
    case_pk: Mapped[int | None] = mapped_column(ForeignKey("cases.id"), index=True)
    message_id: Mapped[str | None] = mapped_column(String(40), index=True)
    key: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text)
    doubt: Mapped[str | None] = mapped_column(Text)
    ok: Mapped[bool] = mapped_column(default=True)
    bank: Mapped[str | None] = mapped_column(String(10))
    documents: Mapped[list[str]] = mapped_column(default=list)
    evidence: Mapped[list[str]] = mapped_column(default=list)
    detail: Mapped[dict[str, Any]] = mapped_column(default=dict)
    city_time: Mapped[str | None] = mapped_column(String(40))
    at: Mapped[datetime] = mapped_column(default=utc_now)


class FreezeRecord(Base):
    """A freeze we asked for, or one we were asked to lift."""

    __tablename__ = "freezes"
    __table_args__ = (UniqueConstraint("run_pk", "freeze_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_pk: Mapped[int] = mapped_column(ForeignKey("runs.id"))
    case_pk: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    freeze_id: Mapped[str] = mapped_column(String(40))
    account_id: Mapped[str] = mapped_column(String(40))
    bank: Mapped[str] = mapped_column(String(10), index=True)
    amount: Mapped[int]
    kind: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))
    basis: Mapped[str | None] = mapped_column(String(40))
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now)


class LlmCall(Base):
    """One model call and what it cost. Summed per case for the portal."""

    __tablename__ = "llm_calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    run_pk: Mapped[int | None] = mapped_column(ForeignKey("runs.id"))
    case_pk: Mapped[int | None] = mapped_column(ForeignKey("cases.id"), index=True)
    message_id: Mapped[str | None] = mapped_column(String(40), index=True)
    purpose: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(60))
    input_tokens: Mapped[int] = mapped_column(default=0)
    output_tokens: Mapped[int] = mapped_column(default=0)
    cost_usd: Mapped[float] = mapped_column(Numeric(12, 6, asdecimal=False), default=0)
    seconds: Mapped[float] = mapped_column(default=0)
    ok: Mapped[bool] = mapped_column(default=True)
    at: Mapped[datetime] = mapped_column(default=utc_now)


class BankDocument(Base):
    """A bank document as text. `run_pk` is set for a document that only one run received.

    The Test Runner and the Evaluator can use one id for different texts, so `server` tells whose.
    """

    __tablename__ = "bank_documents"
    __table_args__ = (UniqueConstraint("server", "document_id", "run_pk"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    server: Mapped[str] = mapped_column(String(200))
    document_id: Mapped[str] = mapped_column(String(40), index=True)
    run_pk: Mapped[int | None] = mapped_column(ForeignKey("runs.id"))
    issuer: Mapped[str] = mapped_column(String(80), index=True)
    title: Mapped[str] = mapped_column(Text)
    issued: Mapped[str] = mapped_column(String(10))
    effective: Mapped[str] = mapped_column(String(10))
    replaces: Mapped[str | None] = mapped_column(String(40))
    body: Mapped[str] = mapped_column(Text)


class Withdrawal(Base):
    """A document that a bank withdrew during one run."""

    __tablename__ = "withdrawals"

    run_pk: Mapped[int] = mapped_column(ForeignKey("runs.id"), primary_key=True)
    document_id: Mapped[str] = mapped_column(String(40), primary_key=True)


class PlaybookRecord(Base):
    """A bank's freeze rules as the AI read them, kept under a fingerprint of their source texts."""

    __tablename__ = "playbooks"

    fingerprint: Mapped[str] = mapped_column(String(64), primary_key=True)
    bank: Mapped[str] = mapped_column(String(10))
    sources: Mapped[list[str]]
    playbook: Mapped[dict[str, Any]]
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class ActionRecord(Base):
    """A request to the city, saved before it is sent, so a crash can't send it blindly twice."""

    __tablename__ = "actions"
    __table_args__ = (UniqueConstraint("run_pk", "key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    run_pk: Mapped[int] = mapped_column(ForeignKey("runs.id"))
    case_pk: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    key: Mapped[str] = mapped_column(String(200))
    body: Mapped[dict[str, Any]]
    status: Mapped[str] = mapped_column(String(20), default="SENDING")
    action_id: Mapped[str | None] = mapped_column(String(40))
    ready_at: Mapped[str | None] = mapped_column(String(40))
    error: Mapped[str | None] = mapped_column(String(60))
    at: Mapped[datetime] = mapped_column(default=utc_now)


class Notice(Base):
    """News from a bank, written in the portal. It feeds answers and can never allow a freeze."""

    __tablename__ = "notices"

    id: Mapped[int] = mapped_column(primary_key=True)
    bank: Mapped[str] = mapped_column(String(10), index=True)
    title: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    written_by: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    replaced_by: Mapped[int | None] = mapped_column(ForeignKey("notices.id"))
    removed_at: Mapped[datetime | None]


class Correction(Base):
    """An officer's verdict on one of our decisions. Later judgements read the lesson."""

    __tablename__ = "corrections"

    id: Mapped[int] = mapped_column(primary_key=True)
    case_pk: Mapped[int] = mapped_column(ForeignKey("cases.id"), index=True)
    bank: Mapped[str] = mapped_column(String(10))
    kind: Mapped[str] = mapped_column(String(30))
    was_right: Mapped[bool]
    lesson: Mapped[str] = mapped_column(Text)
    written_by: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class Member(Base):
    """A person who can sign in. Supabase checks the password; this row says what they may see."""

    __tablename__ = "members"

    user_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    email: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(10), default="BANK")  # BANK or ADMIN
    bank: Mapped[str | None] = mapped_column(String(10), index=True)
    status: Mapped[str] = mapped_column(String(10), default="PENDING")
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    decided_at: Mapped[datetime | None]
