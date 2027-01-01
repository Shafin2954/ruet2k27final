"""Only real, current documents count."""

import pytest

from app.rules.library import (
    Document,
    documents_in_force,
    documents_to_come,
    in_force,
    prepare_library,
)
from app.store.database import transaction
from app.store.models import BankDocument
from tests.test_pdf import simple_pdf


def document(id: str, issuer: str = "NEON", effective: str = "2026-01-01", replaces=None):
    return Document(id, issuer, "title", effective, effective, replaces, "text")


def ids(documents, withdrawn=frozenset(), day="2027-01-01"):
    return [d.id for d in in_force(documents, day, set(withdrawn))]


def test_an_unknown_issuer_has_no_force():
    assert ids([document("FAKE-1", issuer="Fraud Control Council")]) == []


def test_a_replaced_document_is_gone_only_when_the_new_one_is_in_force():
    old, new = document("OLD"), document("NEW", effective="2027-01-02", replaces="OLD")
    assert ids([old, new]) == ["OLD"]
    assert ids([old, new], day="2027-01-02") == ["NEW"]


def test_a_forged_document_cannot_replace_a_real_one():
    fake = document("FAKE", issuer="Somebody", replaces="REAL")
    assert ids([document("REAL"), fake]) == ["REAL"]


def test_a_withdrawn_document_is_gone():
    assert ids([document("A"), document("B")], withdrawn={"A"}) == ["B"]


async def test_an_announced_change_can_answer_but_is_not_in_force(database):
    async with transaction() as session:
        session.add(
            BankDocument(
                server="http://city.test",
                document_id="OH-X9",
                issuer="OHB",
                title="We are moving",
                issued="2026-12-20",
                effective="2027-01-10",
                replaces=None,
                body="From 10 January.",
            )
        )
    assert await documents_in_force({"OHB"}, "2027-01-01") == []
    assert [d.id for d in await documents_to_come({"OHB"}, "2027-01-01")] == ["OH-X9"]
    assert await documents_to_come({"OHB"}, "2027-01-10") == []


class FakeCity:
    """Offers two documents. The second is a PDF that can't be downloaded at first."""

    def __init__(self):
        self.broken = True

    async def documents(self):
        common = {"issuer": "OHB", "issued": "2026-01-01", "effective": "2026-01-01"}
        common |= {"title": "T", "replaces": None}
        return [
            common | {"id": "OH-1", "body": "One"},
            common | {"id": "OH-2", "body": None, "attachment": {"url": "/file"}},
        ]

    async def file(self, run_id, url):
        if self.broken:
            raise OSError("no answer")
        return simple_pdf("The second document has enough text to copy, so no model is asked.")


async def test_a_failed_document_is_reported_and_fetched_again(database, settings, monkeypatch):
    city = FakeCity()
    with pytest.raises(OSError):
        await prepare_library(city)
    assert [d.id for d in await documents_in_force({"OHB"}, "2027-01-01")] == ["OH-1"]

    city.broken = False
    assert await prepare_library(city) == 1
    assert [d.id for d in await documents_in_force({"OHB"}, "2027-01-01")] == ["OH-1", "OH-2"]

    monkeypatch.setattr(settings, "city_url", "http://evaluator.test")
    assert await documents_in_force({"OHB"}, "2027-01-01") == []
