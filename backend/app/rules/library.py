"""The bank documents: download once, turn scans into text, and know which ones are in force."""

import asyncio
import io
from dataclasses import dataclass
from typing import Any

import pypdfium2
from pydantic import BaseModel
from sqlalchemy import select

from app.ai.llm import Purpose, ask
from app.city.client import OUTSIDE_RUNS, CityClient
from app.store.database import transaction
from app.store.models import BankDocument, Notice, Withdrawal

BANKS = {
    "BCB": "Byte City Bank",
    "DOEL": "Doel Wallet",
    "NEON": "Neon Bank",
    "OHB": "Old Harbour Bank",
    "SKY": "Skyline Bank",
}
CITY_OFFICE = "CITY"
# City Notice 1: a document from anyone else has no force.
RULE_MAKERS = {*BANKS, CITY_OFFICE}
_changing = asyncio.Lock()


@dataclass(frozen=True)
class Document:
    id: str
    issuer: str
    title: str
    issued: str
    effective: str
    replaces: str | None
    body: str


class Transcript(BaseModel):
    text: str


async def prepare_library(city: CityClient) -> int:
    """Download the documents we don't have yet. Returns how many were added."""
    async with transaction() as session:
        known = set(
            await session.scalars(
                select(BankDocument.document_id).where(BankDocument.run_pk.is_(None))
            )
        )
    missing = [item for item in await city.documents() if item["id"] not in known]
    await asyncio.gather(*(save_document(city, OUTSIDE_RUNS, item) for item in missing))
    return len(missing)


async def save_document(
    city: CityClient, run_id: str, item: dict[str, Any], run_pk: int | None = None
) -> None:
    body = item["body"]
    if body is None:
        body = await _text_of_pdf(await city.file(run_id, item["attachment"]["url"]), run_pk)
    async with transaction() as session:
        already = await session.scalar(
            select(BankDocument.id).where(
                BankDocument.document_id == item["id"],
                BankDocument.run_pk.is_(None) if run_pk is None else BankDocument.run_pk == run_pk,
            )
        )
        if already is None:
            fields = ("issuer", "title", "issued", "effective", "replaces")
            session.add(
                BankDocument(
                    document_id=item["id"],
                    run_pk=run_pk,
                    body=body,
                    **{field: item[field] for field in fields},
                )
            )


async def apply_rule_change(
    run_pk: int, run_id: str, city: CityClient, event: dict[str, Any]
) -> None:
    """Swap a bank's document for this run only. Every case asks for this, so once is enough."""
    async with _changing:
        await save_document(city, run_id, event["document"], run_pk)
        async with transaction() as session:
            await session.merge(Withdrawal(run_pk=run_pk, document_id=event["withdrawn"]))


async def notices_of(bank: str) -> list[dict[str, str]]:
    """The notices a bank shows now, newest first. They answer questions, never allow a freeze."""
    async with transaction() as session:
        rows = await session.scalars(
            select(Notice)
            .where(Notice.bank == bank, Notice.removed_at.is_(None))
            .order_by(Notice.id.desc())
        )
        return [
            {"id": f"NOTICE-{row.id}", "title": row.title, "text": row.body, "written": _day(row)}
            for row in rows
        ]


async def documents_in_force(
    issuers: set[str], day: str, run_pk: int | None = None
) -> list[Document]:
    """What these issuers have in force on a day (`2027-01-01`), as one run sees it."""
    found, withdrawn = await _documents_of(issuers, run_pk)
    return in_force(found, day, withdrawn)


async def documents_to_come(
    issuers: set[str], day: str, run_pk: int | None = None
) -> list[Document]:
    """Announced, but not in force yet. They may answer a question, never allow a freeze."""
    found, withdrawn = await _documents_of(issuers, run_pk)
    return [item for item in found if item.effective > day and item.id not in withdrawn]


async def _documents_of(issuers: set[str], run_pk: int | None) -> tuple[list[Document], set[str]]:
    async with transaction() as session:
        rows = await session.scalars(
            select(BankDocument).where(
                BankDocument.issuer.in_(issuers & RULE_MAKERS),
                BankDocument.run_pk.is_(None) | (BankDocument.run_pk == run_pk),
            )
        )
        found = [
            Document(
                row.document_id,
                row.issuer,
                row.title,
                row.issued,
                row.effective,
                row.replaces,
                row.body,
            )
            for row in rows
        ]
        withdrawn = set(
            await session.scalars(select(Withdrawal.document_id).where(Withdrawal.run_pk == run_pk))
        )
    return found, withdrawn


def in_force(documents: list[Document], day: str, withdrawn: set[str]) -> list[Document]:
    """City Notice 1: valid issuer, already effective, not withdrawn, not replaced."""
    active = [
        document
        for document in documents
        if document.issuer in RULE_MAKERS
        and document.effective <= day
        and document.id not in withdrawn
    ]
    replaced = {document.replaces for document in active}
    remaining = [document for document in active if document.id not in replaced]
    return sorted(remaining, key=lambda document: (document.effective, document.id))


def _day(notice: Notice) -> str:
    return notice.created_at.date().isoformat()


async def _text_of_pdf(pdf: bytes, run_pk: int | None) -> str:
    text = await asyncio.to_thread(_copyable_text, pdf)
    if len(text.strip()) > 50:
        return text
    transcript = await ask(
        Purpose("read scanned document", run_pk),
        Transcript,
        "Copy the full text of this scanned document word for word. Add nothing.",
        "The pages:",
        pdfs=[pdf],
        timeout=60,
    )
    return transcript.text


def _copyable_text(pdf: bytes) -> str:
    document = pypdfium2.PdfDocument(io.BytesIO(pdf))
    pages = (document[number].get_textpage().get_text_range() for number in range(len(document)))
    return "\n".join(pages).replace("\r", "")
