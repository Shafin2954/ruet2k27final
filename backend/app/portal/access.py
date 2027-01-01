"""Who is asking, and what may they see? Checked on the server for every request.

Supabase signs the token. Our own table says which bank the person works for and whether an admin
approved them, so a suspension works at once, whatever the browser still holds.
"""

import asyncio
from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException

from app.config import get_settings
from app.store.database import transaction
from app.store.models import Member


@lru_cache
def _signing_keys() -> jwt.PyJWKClient:
    url = f"{get_settings().supabase_url}/auth/v1/.well-known/jwks.json"
    return jwt.PyJWKClient(url, cache_keys=True, lifespan=3600)


class SignedIn:
    """Someone with a valid token, who may still be unknown to us."""

    def __init__(self, user_id: str, email: str):
        self.user_id = user_id
        self.email = email


async def signed_in(authorization: Annotated[str, Header()] = "") -> SignedIn:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Please sign in")
    try:
        key = await asyncio.to_thread(_signing_keys().get_signing_key_from_jwt, token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
            issuer=f"{get_settings().supabase_url}/auth/v1",
            leeway=10,
        )
    except jwt.PyJWTError as error:
        raise HTTPException(401, "Your session has ended. Please sign in again") from error
    return SignedIn(claims["sub"], claims.get("email", ""))


async def member(person: Annotated[SignedIn, Depends(signed_in)]) -> Member:
    async with transaction() as session:
        row = await session.get(Member, person.user_id)
    if row is None:
        raise HTTPException(403, "Choose your bank first")
    return row


async def approved(row: Annotated[Member, Depends(member)]) -> Member:
    if row.status != "APPROVED":
        raise HTTPException(403, f"Your access is {row.status.lower()}")
    return row


async def admin_only(row: Annotated[Member, Depends(approved)]) -> Member:
    if row.role != "ADMIN":
        raise HTTPException(403, "Only an admin can do this")
    return row


async def bank_only(row: Annotated[Member, Depends(approved)]) -> Member:
    if row.role != "BANK" or not row.bank:
        raise HTTPException(403, "Only a bank can do this")
    return row


AnyMember = Annotated[Member, Depends(member)]
ApprovedMember = Annotated[Member, Depends(approved)]
Admin = Annotated[Member, Depends(admin_only)]
BankMember = Annotated[Member, Depends(bank_only)]
Person = Annotated[SignedIn, Depends(signed_in)]
