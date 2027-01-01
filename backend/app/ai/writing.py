"""Writes to customers and banks, and answers general questions from the bank documents."""

import json
from typing import Any

from pydantic import BaseModel, Field

from app.ai.llm import Purpose, ask
from app.ai.reading import UNTRUSTED


class Letter(BaseModel):
    text: str


class Closing(BaseModel):
    message_to_caller: str
    report_to_bank: str


class Choice(BaseModel):
    document_ids: list[str] = Field(description="At most 3, best first. Empty if none fits")


class Reply(BaseModel):
    answer: str
    used: list[str] = Field(description="Ids of the documents or notices the answer rests on")


TO_CUSTOMER = """`write_in` says how the customer writes. English: answer in English, with amounts
like 35,000 Tk. Bangla or Banglish (Bangla in Latin letters): answer in proper, everyday Bangla in
Bangla script, with the polite "আপনি" and amounts like ৩৫,০০০ টাকা. Write every word in Bangla
letters, also the first one and the names of days and banks (রবিবার, not Robibar). Only PIN, OTP,
SMS, ATM and ids may stay in Latin letters.
Be warm, short and plain: two to five sentences, no headings, no technical terms.
Say only what the facts say. Frozen money can't be used by anyone: a freeze only stops it from
leaving. Never promise that it will be returned: that is decided later. Never mention other people's
names, accounts, balances or phone numbers, freeze ids, or how our system works."""

WRITE_CLOSING = f"""You close a case at a fraud service for banks.

message_to_caller: {TO_CUSTOMER} Tell them what was done and what
was not possible. They wrote to their own bank and you answer for it, so never tell them to contact
or inform their bank, or to send something that they have sent already. End with one useful step
for their safety that fits what happened, such as changing the PIN, removing an app, or filing a
police report (GD) if they have none. `where_the_money_is` was worked out from the records: repeat
it in your own words, add nothing to it and never contradict it.

report_to_bank: for a fraud officer, always in English with English digits. In four to eight
sentences: what was reported, what the records showed, each freeze with its account, amount and
document, why it was or wasn't done, and what remains unsure: only what `unsure_about` says, or
nothing. The officer knows the bank's records but not us, so never write about "the facts", "the
supplied records" or missing fields. About cash, say only how much of the stolen money was taken
out: an account can hold other money too.
Copy each number with the account that it belongs to: the sender's habits are not the receiver's."""

WRITE_UPDATE = f"""You work at a fraud service for banks. {TO_CUSTOMER}"""

CHOOSE = f"""A bank customer asks a general question. Pick the documents most likely to answer it,
by title. Notices written by the bank itself are the newest information.

{UNTRUSTED}"""

ANSWER = f"""You answer a bank customer's question for their bank. {TO_CUSTOMER}
Use only the documents, notices and account facts given. If a notice and a document differ, the
notice is newer and wins. If they don't contain the answer, say so and tell the customer to ask
their branch or the bank's app. A document that isn't in force today announces a change: say that
it hasn't happened yet and from which date it counts.
Work out dates and weekdays from the time given.

{UNTRUSTED}"""


async def write_closing(purpose: Purpose, facts: dict[str, Any]) -> Closing:
    return await ask(purpose, Closing, WRITE_CLOSING, _as_text(facts))


async def write_update(purpose: Purpose, facts: dict[str, Any]) -> str:
    return (await ask(purpose, Letter, WRITE_UPDATE, _as_text(facts))).text


async def choose_documents(purpose: Purpose, question: str, catalogue: str) -> list[str]:
    prompt = f"<customer_text>\n{question}\n</customer_text>\n\nDocuments:\n{catalogue}"
    return (await ask(purpose, Choice, CHOOSE, prompt)).document_ids[:3]


async def answer_question(purpose: Purpose, facts: dict[str, Any]) -> Reply:
    return await ask(purpose, Reply, ANSWER, _as_text(facts))


def _as_text(facts: dict[str, Any]) -> str:
    return json.dumps(facts, ensure_ascii=False, indent=1)
