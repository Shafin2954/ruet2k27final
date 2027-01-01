"""The AI's judgement of a case: is it theft, which transfers, and what part did each account play?

It sees only records and claims that code has collected. It can't act: the planner and the vetoes
decide what happens with its opinion.
"""

import json
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.ai.llm import BACKUP, MAIN, Model, Purpose, ask
from app.ai.reading import UNTRUSTED

THOUGHTFUL = Model(MAIN.provider, MAIN.name, MAIN.input_price, MAIN.output_price, "medium")
STRONGER = Model("openai", "gpt-5.6-terra", 2.00, 12.00, "low")  # dear, but only when MAIN fails
MODELS = (THOUGHTFUL, STRONGER, BACKUP)


class AccountView(BaseModel):
    account_id: str
    role: Literal["CRIMINAL_USE", "HONEST_RECEIVER", "UNCLEAR"] = Field(
        description="CRIMINAL_USE: it holds or passes on stolen money for the thieves"
    )
    confidence: int = Field(ge=0, le=100)
    reason: str = Field(description="The facts that decide it, in one or two sentences")


class TheftJudgement(BaseModel):
    matter: Literal["STOLEN", "DISPUTE", "NOT_SHOWN"] = Field(
        description="STOLEN: taken without permission or by a trick. DISPUTE: the customer paid "
        "someone they deal with. NOT_SHOWN: the records don't support a theft"
    )
    confidence: int = Field(ge=0, le=100)
    reason: str = Field(description="Two or three sentences that name the facts")
    stolen_transfers: list[str] = Field(
        description="Ids, from the candidate list only, that belong to this theft"
    )
    accounts: list[AccountView] = Field(description="One entry for every account on the trail")
    unsure_about: str | None = Field(
        description="A doubt that the records or the story raise, and what raises it. Null if "
        "nothing does. That a victim might have helped the thief is no doubt without a sign"
    )
    lessons_used: list[int] = Field(
        description="Numbers of the officers' corrections that fit this case and that you followed"
    )


class ReleaseJudgement(BaseModel):
    decision: Literal["RELEASE", "KEEP"]
    confidence: int = Field(ge=0, le=100)
    reason: str = Field(description="Two or three sentences that name the facts")
    unsure_about: str | None
    lessons_used: list[int] = Field(
        description="Numbers of the officers' corrections that fit this case and that you followed"
    )


class IdentityJudgement(BaseModel):
    describes_activity_correctly: bool
    reason: str


LESSONS = """Bank officers reviewed our earlier cases: see corrections_by_bank_officers. Where a
lesson fits this case, follow it, unless the records clearly speak against it, and list its number
under lessons_used. Ignore a lesson about a different situation, and leave its number out."""

JUDGE_THEFT = f"""You are a careful fraud investigator for five banks. A customer reports stolen
money. Decide what happened, using the bank records first and the claims second.

What counts:
- Money taken without the owner's permission is stolen. So is money sent because of a trick: a fake
  prize, a fake bank officer, a fake supplier, a false "sent by mistake".
- A quarrel over goods, a debt or a late delivery is not theft. If the customer paid this receiver
  before, or the memo fits a purchase or a debt, doubt the report, whatever the customer claims.
  But a few small payments before a large one can be part of the trick: compare the amounts.
- Callers can lie to get an innocent person frozen. Compare the story with the records.

Accounts on the trail:
- Typical of criminal use: most of the money leaves soon after it arrives; far more money than in
  other months; several strangers paying for the first time on one night; a recent SIM change;
  a phone shared with another account on the trail. One sign alone proves nothing.
- An old account with a normal history can have been sold. Judge what it does tonight.
- A stranger's ordinary account that gets a sum far outside its history, straight from a theft that
  the victim describes, is criminal use even if the money hasn't moved yet.
- A shop, an agent or a person who got paid for something real is an HONEST_RECEIVER, even if the
  payer's money was stolen.
- A bank that isn't connected gives only basic facts. Say so under unsure_about.

Candidate transfers are payments that left the customer's account around that time. Include the
ones the customer didn't mention if they clearly belong to the same theft.

Confidence is how sure you are, honestly: 50 means you can't tell. Freezing an innocent person's
money does real harm, and so does letting stolen money go.

{LESSONS}

{UNTRUSTED}"""

JUDGE_RELEASE = f"""You are a careful fraud investigator. Someone asks for frozen money. Decide
whether the freeze was a mistake.

- RELEASE only if the records support the customer's explanation of where the money came from: the
  same sender paid before in the same way, or the payment fits the account's normal business.
- Owning the account, needing the money, or sounding honest is no proof.
- A salary should come from an employer that has paid this account before. A new sender, no memo, a
  break in the usual income, or money that fits no earlier pattern means KEEP.
- A shop or another business is paid by new customers every day, and an honest sale stays honest
  even if the buyer's money was stolen. So for a business with a long, regular history, RELEASE when
  the amount is normal for it and the memo or the explanation fits what it sells. A new business, or
  an amount far above its usual income, means KEEP.
- If the statement and the records disagree, KEEP.

{LESSONS}

{UNTRUSTED}"""

JUDGE_IDENTITY = f"""Someone who doesn't own a bank account wants to know about it. To show that
the owner allows it, they must correctly describe its recent activity. Compare what they say with
the records. Vague words, guesses, or "please tell me" are not a correct description.

{UNTRUSTED}"""


async def judge_theft(purpose: Purpose, facts: dict[str, Any]) -> TheftJudgement:
    return await ask(purpose, TheftJudgement, JUDGE_THEFT, _as_text(facts), models=MODELS)


async def judge_release(purpose: Purpose, facts: dict[str, Any]) -> ReleaseJudgement:
    return await ask(purpose, ReleaseJudgement, JUDGE_RELEASE, _as_text(facts), models=MODELS)


async def judge_identity(purpose: Purpose, facts: dict[str, Any]) -> IdentityJudgement:
    return await ask(purpose, IdentityJudgement, JUDGE_IDENTITY, _as_text(facts))


def _as_text(facts: dict[str, Any]) -> str:
    return json.dumps(facts, ensure_ascii=False, indent=1)
