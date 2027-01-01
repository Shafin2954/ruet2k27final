"""The event API on its own: who may send events, what a broken one does, and how fast it is."""

import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from blind_city import city_key

URL = os.environ.get("BLIND_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="BLIND_URL is not set")

AT = "2027-01-01T23:10:00+06:00"


def check_event(run: str = "", n: int = 1) -> dict:
    return {
        "run_id": run or f"blind-{uuid.uuid4().hex[:8]}",
        "n": n,
        "at": AT,
        "kind": "CONNECTION_CHECK",
    }


def post(event: dict | None = None, key: str | None = None, **kwargs) -> httpx.Response:
    headers = {"Authorization": f"Bearer {city_key() if key is None else key}"} if key != "" else {}
    if event is not None:
        kwargs["json"] = event
    return httpx.post(
        f"{URL}/events", headers=headers | kwargs.pop("headers", {}), timeout=10, **kwargs
    )


def test_connection_check_is_answered_with_200():
    assert post(check_event()).status_code == 200


def test_missing_key_is_refused():
    assert post(check_event(), key="").status_code == 401


@pytest.mark.parametrize("key", ["wrong", "Bearer", "x" * 5000])
def test_wrong_key_is_refused(key):
    assert post(check_event(), key=key).status_code == 401


def test_key_without_bearer_is_refused():
    answer = httpx.post(
        f"{URL}/events", headers={"Authorization": city_key()}, json=check_event(), timeout=10
    )
    assert answer.status_code == 401


@pytest.mark.parametrize(
    "body", [b"", b"{", b"[]", b"null", b'"text"', b"{}", b"\xff\xfe", b'{"kind": "MESSAGE"}']
)
def test_broken_body_is_a_client_error_and_not_a_crash(body):
    answer = post(content=body, headers={"Content-Type": "application/json"})
    assert 400 <= answer.status_code < 500


def test_error_answer_does_not_repeat_the_key():
    assert city_key() not in post(content=b"{").text


def test_service_still_answers_after_broken_bodies():
    post(content=b"{")
    assert post(check_event()).status_code == 200


def test_same_event_twice_is_answered_with_200_both_times():
    event = check_event()
    assert [post(event).status_code for _ in range(3)] == [200, 200, 200]


def test_events_out_of_order_are_accepted():
    run = f"blind-{uuid.uuid4().hex[:8]}"
    assert [post(check_event(run, n)).status_code for n in (5, 2, 9, 1)] == [200] * 4


def test_answers_well_within_five_seconds():
    started = time.monotonic()
    for _ in range(20):
        assert post(check_event()).status_code == 200
    assert (time.monotonic() - started) / 20 < 1


def test_get_on_the_event_address_is_not_a_server_error():
    assert httpx.get(f"{URL}/events", timeout=10).status_code < 500


def test_unknown_kind_or_extra_field_is_not_a_server_error():
    assert post(check_event() | {"kind": "SOMETHING_NEW"}).status_code < 500
    assert post(check_event() | {"extra": {"deep": [1, 2]}}).status_code == 200


def test_event_of_an_unknown_run_does_not_break_the_service():
    """An event can come from a run that the city no longer has, for example after it restarted."""
    run = f"blind-{uuid.uuid4().hex[:8]}"
    assert post(check_event(run, 7) | {"kind": "RUN_ENDED"}).status_code < 500
    assert post(check_event()).status_code == 200


def test_many_events_at_once_are_all_answered_in_time():
    with ThreadPoolExecutor(20) as pool:
        answers = list(pool.map(lambda _: post(check_event()), range(60)))
    assert {answer.status_code for answer in answers} == {200}
    assert max(answer.elapsed.total_seconds() for answer in answers) < 5
