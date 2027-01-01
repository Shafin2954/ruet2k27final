"""The server, not the browser, decides what each person may see."""

import httpx
import pytest

from app.main import app
from app.portal.access import SignedIn, signed_in
from app.rules.library import notices_of
from app.store.database import transaction
from app.store.models import (
    CallerMessage,
    CaseBank,
    CaseRecord,
    CaseStep,
    FreezeRecord,
    Member,
    Run,
)


@pytest.fixture
async def portal(database):
    """A portal with one case of BCB and NEON, and a helper to call it as somebody."""
    async with transaction() as session:
        run = Run(server="http://city.test", run_id="R-1")
        session.add(run)
        await session.flush()
        holdings = [
            {"account_id": account, "bank": bank, "still_there": 700}
            for account, bank in (("BC-1", "BCB"), ("NB-1", "NEON"))
        ]
        case = CaseRecord(
            run_pk=run.id,
            city_case_id="K-1",
            kind="THEFT",
            status="CLOSED",
            money_map={"holdings": holdings},
        )
        session.add(case)
        await session.flush()
        session.add_all([CaseBank(case_pk=case.id, bank=bank) for bank in ("BCB", "NEON")])
        for bank in ("BCB", "NEON"):
            session.add(
                FreezeRecord(
                    run_pk=run.id,
                    case_pk=case.id,
                    freeze_id=f"FZ-{bank}",
                    account_id="BC-1" if bank == "BCB" else "NB-1",
                    bank=bank,
                    amount=1000,
                    kind="PERMANENT",
                    status="ACTIVE",
                )
            )
        people = [("boss", "ADMIN", None, "APPROVED")]
        people += [(bank, "BANK", bank, "APPROVED") for bank in ("BCB", "NEON", "OHB")]
        people += [("new", "BANK", "BCB", "PENDING"), ("out", "BANK", "BCB", "SUSPENDED")]
        session.add_all(
            Member(user_id=name, email=f"{name}@x.test", role=role, bank=bank, status=status)
            for name, role, bank, status in people
        )

    async def call(who: str, method: str, path: str, **options) -> httpx.Response:
        app.dependency_overrides[signed_in] = lambda: SignedIn(who, f"{who}@x.test")
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://x") as client:
            return await client.request(method, f"/api{path}", **options)

    yield call
    app.dependency_overrides.clear()


async def test_a_bank_sees_its_cases_but_only_its_own_freezes(portal):
    assert len((await portal("NEON", "GET", "/cases")).json()) == 1
    case = (await portal("NEON", "GET", "/cases/1")).json()
    assert [freeze["freeze_id"] for freeze in case["freezes"]] == ["FZ-NEON"]


async def test_balances_are_shown_only_to_the_bank_that_holds_them(portal):
    for who, seen in (("NEON", [None, 700]), ("boss", [700, 700])):
        money_map = (await portal(who, "GET", "/cases/1")).json()["money_map"]
        assert [holding["still_there"] for holding in money_map["holdings"]] == seen


async def test_every_bank_of_a_case_sees_what_was_frozen_on_the_map(portal):
    money_map = (await portal("NEON", "GET", "/cases/1")).json()["money_map"]
    assert [holding["frozen"] for holding in money_map["holdings"]] == [1000, 1000]


async def test_a_customers_words_stay_at_their_own_bank(portal):
    async with transaction() as session:
        run = await session.get_one(Run, 1)
        message = CallerMessage(run_pk=run.id, message_id="M-1", bank="BCB", case_pk=1)
        message.text, message.customer_id, message.sent_at = "I gave my PIN", "C-1", "23:00"
        session.add(message)
        session.add(
            CaseStep(
                run_pk=run.id, case_pk=1, key="a", kind="ANSWER", title="Answered", reason="My PIN"
            )
        )
        (await session.get_one(CaseRecord, 1)).message_to_caller = "Dear customer"
    for who, sees in (("BCB", True), ("NEON", False), ("boss", True)):
        case = (await portal(who, "GET", "/cases/1")).json()
        assert (case["steps"][0]["reason"] == "My PIN") is sees
        assert (case["messages"][0]["text"] == "I gave my PIN") is sees
        assert (case["message_to_caller"] == "Dear customer") is sees


async def test_a_bank_that_a_case_does_not_concern_cannot_find_it(portal):
    assert (await portal("OHB", "GET", "/cases")).json() == []
    assert (await portal("OHB", "GET", "/cases/1")).status_code == 404


@pytest.mark.parametrize("who", ["new", "out", "stranger"])
@pytest.mark.parametrize("path", ["/cases", "/cases/1", "/freezes", "/notices", "/documents"])
async def test_nothing_is_shown_before_approval_or_while_suspended(portal, who, path):
    assert (await portal(who, "GET", path)).status_code == 403


@pytest.mark.parametrize("path", ["members", "overview", "activity", "costs"])
async def test_only_the_admin_opens_admin_pages(portal, path):
    assert (await portal("NEON", "GET", f"/admin/{path}")).status_code == 403
    assert (await portal("boss", "GET", f"/admin/{path}")).status_code == 200


async def test_a_suspension_works_at_once(portal):
    await portal("boss", "POST", "/admin/members/NEON", json={"status": "SUSPENDED"})
    assert (await portal("NEON", "GET", "/cases")).status_code == 403


async def test_signing_up_never_gives_access_by_itself(portal):
    joined = await portal("fresh", "POST", "/me", json={"bank": "NEON"})
    assert joined.json()["status"] == "PENDING"
    assert (await portal("NEON", "POST", "/me", json={"bank": "BCB"})).status_code == 409


async def test_a_replaced_notice_is_the_only_one_that_answers_use(portal):
    old = (
        await portal("NEON", "POST", "/notices", json={"title": "Hours", "body": "Open 9-5"})
    ).json()
    new = {"title": "Hours", "body": "Closed on Sunday"}
    assert (await portal("BCB", "PUT", f"/notices/{old['id']}", json=new)).status_code == 404
    await portal("NEON", "PUT", f"/notices/{old['id']}", json=new)
    assert [notice["text"] for notice in await notices_of("NEON")] == ["Closed on Sunday"]


async def test_without_a_token_nobody_gets_in(portal):
    app.dependency_overrides.clear()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://x") as client:
        for headers in ({}, {"Authorization": "Bearer made-up"}):
            assert (await client.get("/api/cases", headers=headers)).status_code == 401
