"""Before the first run: fetch the bank documents and read the rules, so no case has to wait."""

import asyncio
import logging
from datetime import date

from app.city.gateway import city
from app.rules.library import BANKS, prepare_library
from app.rules.playbook import playbook_for

log = logging.getLogger(__name__)
TRY_AGAIN_SECONDS = 30


async def learn_rules() -> None:
    """Keep trying: the city may start after us."""
    while True:
        try:
            added = await prepare_library(city())
            today = date.today().isoformat()
            await asyncio.gather(*(playbook_for(bank, today) for bank in BANKS))
        except Exception as error:  # whatever it is: without the rules we can't freeze anything
            log.warning("The bank rules aren't ready yet: %s: %s", type(error).__name__, error)
            await asyncio.sleep(TRY_AGAIN_SECONDS)
        else:
            log.info("The bank rules are ready (%d new documents)", added)
            return
