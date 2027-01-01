"""Make the first admin: `uv run python -m app.portal.make_admin someone@example.com`.

The person signs up on the site first. There is no way to become an admin from the browser.
"""

import asyncio
import sys

from sqlalchemy import select

from app.config import get_settings
from app.store.database import close_database, open_database, transaction
from app.store.models import Member


async def make_admin(email: str) -> bool:
    async with transaction() as session:
        row = await session.scalar(select(Member).where(Member.email == email))
        if row is None:
            return False
        row.role, row.status, row.bank = "ADMIN", "APPROVED", None
        return True


async def main(email: str) -> None:
    await open_database(get_settings().async_database_url)
    done = await make_admin(email)
    await close_database()
    print("Done" if done else "Nobody signed up with this address yet")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
