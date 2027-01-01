"""An officer's correction must reach later cases, and be visible where it was used."""

from app.cases.lessons import lessons_about, show_lessons
from tests.test_portal import portal  # noqa: F401 (a fixture)

LESSON = "A shop that refunds the same day is honest. Call 01712345678"


class FakeDesk:
    def __init__(self):
        self.notes = []

    async def note(self, kind, title, **fields):
        self.notes.append((kind, title, fields["reason"]))


async def test_a_correction_reaches_later_cases_and_shows_where_it_was_used(portal):  # noqa: F811
    body = {"was_right": False, "lesson": LESSON}
    assert (await portal("NEON", "POST", "/cases/1/corrections", json=body)).status_code == 200

    (lesson,) = await lessons_about("THEFT")
    assert (lesson["officer_says"], lesson["officer_of"]) == ("wrong", "NEON")
    assert "01712345678" not in lesson["lesson"]
    assert await lessons_about("RELEASE") == []

    desk = FakeDesk()
    await show_lessons(desk, [lesson], used=[])
    assert desk.notes == []
    await show_lessons(desk, [lesson], used=[lesson["number"], 999])
    assert [(kind, reason) for kind, _, reason in desk.notes] == [("LESSON", lesson["lesson"])]


async def test_only_its_writer_can_take_a_review_back(portal):  # noqa: F811
    await portal("NEON", "POST", "/cases/1/corrections", json={"was_right": True, "lesson": LESSON})
    review = (await portal("NEON", "GET", "/cases/1")).json()["corrections"][0]
    path = f"/cases/1/corrections/{review['id']}"
    assert (await portal("BCB", "DELETE", path)).status_code == 403
    assert (await portal("OHB", "DELETE", path)).status_code == 404
    assert len(await lessons_about("THEFT")) == 1

    assert (await portal("NEON", "DELETE", path)).status_code == 200
    assert await lessons_about("THEFT") == []
