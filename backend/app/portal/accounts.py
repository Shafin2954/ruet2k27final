"""Signing up, and the admin's decisions about who gets in."""

from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from app.config import get_settings
from app.portal.access import Admin, Person
from app.rules.library import BANKS
from app.store.database import transaction
from app.store.models import Member, utc_now

router = APIRouter(prefix="/api")


class JoinRequest(BaseModel):
    bank: Literal["BCB", "DOEL", "NEON", "OHB", "SKY"]


class Decision(BaseModel):
    status: Literal["APPROVED", "SUSPENDED"]


class MemberView(BaseModel):
    user_id: str
    email: str
    role: str
    bank: str | None
    bank_name: str | None
    status: str
    created_at: str


class SignInSettings(BaseModel):
    supabase_url: str
    supabase_key: str
    banks: dict[str, str]


@router.get("/sign-in-settings")
async def sign_in_settings() -> SignInSettings:
    """What the browser needs to reach the sign-in service. Both values are public."""
    settings = get_settings()
    return SignInSettings(
        supabase_url=settings.supabase_url,
        supabase_key=settings.supabase_publishable_key,
        banks=BANKS,
    )


@router.get("/me")
async def who_am_i(person: Person) -> MemberView | None:
    """My own account, or null if I haven't chosen a bank yet."""
    async with transaction() as session:
        row = await session.get(Member, person.user_id)
    return _view(row) if row else None


@router.post("/me")
async def join_bank(person: Person, request: JoinRequest) -> MemberView:
    """Ask for access to one bank. An admin has to approve it."""
    async with transaction() as session:
        row = await session.get(Member, person.user_id)
        if row is None:
            row = Member(user_id=person.user_id, email=person.email, bank=request.bank)
            session.add(row)
            await session.flush()
        elif row.status == "PENDING" and row.role == "BANK":
            row.bank = request.bank
        else:
            raise HTTPException(409, "Your bank can't be changed any more")
        return _view(row)


@router.get("/admin/members")
async def list_members(_: Admin) -> list[MemberView]:
    async with transaction() as session:
        rows = await session.scalars(select(Member).order_by(Member.created_at))
        return [_view(row) for row in rows]


@router.post("/admin/members/{user_id}")
async def decide(admin: Admin, user_id: str, decision: Decision) -> MemberView:
    if user_id == admin.user_id:
        raise HTTPException(409, "You can't change your own access")
    async with transaction() as session:
        row = await session.get(Member, user_id)
        if row is None:
            raise HTTPException(404, "No such account")
        row.status = decision.status
        row.decided_at = utc_now()
        return _view(row)


def _view(row: Member) -> MemberView:
    return MemberView(
        user_id=row.user_id,
        email=row.email,
        role=row.role,
        bank=row.bank,
        bank_name=BANKS.get(row.bank or ""),
        status=row.status,
        created_at=row.created_at.isoformat(),
    )
