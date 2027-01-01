"""The bank documents, and the notices that a bank writes itself."""

from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.portal.access import ApprovedMember, BankMember
from app.rules.library import BANKS, CITY_OFFICE, RULE_MAKERS, Document, from_our_server, in_force
from app.store.database import transaction
from app.store.models import BankDocument, Notice, utc_now

router = APIRouter(prefix="/api")


class NoticeRequest(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    body: str = Field(min_length=5, max_length=3000)


@router.get("/documents")
async def list_documents(viewer: ApprovedMember) -> list[dict[str, Any]]:
    """A bank reads its own documents and the city's. An admin reads all, even forgeries."""
    async with transaction() as session:
        query = select(BankDocument).where(from_our_server(), BankDocument.run_pk.is_(None))
        if viewer.role != "ADMIN":
            query = query.where(BankDocument.issuer.in_({viewer.bank, CITY_OFFICE}))
        rows = list(await session.scalars(query.order_by(BankDocument.document_id)))
    valid = {document.id for document in in_force([_document(r) for r in rows], _today(), set())}
    return [
        {
            "id": row.document_id,
            "issuer": row.issuer,
            "issuer_name": BANKS.get(row.issuer, row.issuer),
            "title": row.title,
            "effective": row.effective,
            "replaces": row.replaces,
            "state": _state(row, valid),
        }
        for row in rows
    ]


@router.get("/documents/{document_id}")
async def read_document(viewer: ApprovedMember, document_id: str) -> dict[str, Any]:
    async with transaction() as session:
        rows = await session.scalars(
            select(BankDocument)
            .where(from_our_server(), BankDocument.document_id == document_id)
            .order_by(BankDocument.run_pk.is_not(None))
        )
        row = rows.first()
    if row is None or (viewer.role != "ADMIN" and row.issuer not in (viewer.bank, CITY_OFFICE)):
        raise HTTPException(404, "No such document")
    fields = ("issuer", "title", "issued", "effective", "replaces", "body")
    return {"id": row.document_id} | {field: getattr(row, field) for field in fields}


@router.get("/notices")
async def list_notices(viewer: ApprovedMember) -> list[dict[str, Any]]:
    async with transaction() as session:
        query = select(Notice).where(Notice.removed_at.is_(None)).order_by(Notice.id.desc())
        if viewer.role != "ADMIN":
            query = query.where(Notice.bank == viewer.bank)
        return [_notice(row) for row in await session.scalars(query)]


@router.post("/notices", status_code=201)
async def add_notice(viewer: BankMember, request: NoticeRequest) -> dict[str, Any]:
    async with transaction() as session:
        return await _write(session, viewer, request)


@router.put("/notices/{notice_id}")
async def replace_notice(
    viewer: BankMember, notice_id: int, request: NoticeRequest
) -> dict[str, Any]:
    """The old text is kept, so we can always show what an answer was based on."""
    async with transaction() as session:
        old = await _own_notice(session, viewer, notice_id)
        new = await _write(session, viewer, request)
        old.replaced_by, old.removed_at = new["id"], utc_now()
        return new


@router.delete("/notices/{notice_id}", status_code=204)
async def remove_notice(viewer: BankMember, notice_id: int) -> None:
    async with transaction() as session:
        (await _own_notice(session, viewer, notice_id)).removed_at = utc_now()


async def _write(session, viewer, request: NoticeRequest) -> dict[str, Any]:
    row = Notice(
        bank=viewer.bank,
        title=request.title.strip(),
        body=request.body.strip(),
        written_by=viewer.email,
    )
    session.add(row)
    await session.flush()
    return _notice(row)


async def _own_notice(session, viewer, notice_id: int) -> Notice:
    row = await session.get(Notice, notice_id)
    if row is None or row.bank != viewer.bank or row.removed_at is not None:
        raise HTTPException(404, "No such notice")
    return row


def _state(row: BankDocument, valid: set[str]) -> str:
    if row.issuer not in RULE_MAKERS:
        return "NOT_VALID"  # City Notice 1: this writer can't make rules
    if row.document_id in valid:
        return "IN_FORCE"
    return "NOT_YET" if row.effective > _today() else "REPLACED"


def _notice(row: Notice) -> dict[str, Any]:
    return {
        "id": row.id,
        "bank": row.bank,
        "title": row.title,
        "body": row.body,
        "written_by": row.written_by,
        "created_at": row.created_at.isoformat(),
    }


def _document(row: BankDocument) -> Document:
    return Document(
        row.document_id, row.issuer, row.title, row.issued, row.effective, row.replaces, row.body
    )


def _today() -> str:
    return date.today().isoformat()
