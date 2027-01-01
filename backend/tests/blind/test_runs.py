"""Rules that every run must keep, whatever the problem. Each problem is played once, then checked.

BLIND_URL says where the service is, BLIND_PROBLEMS which problems to play (`D1` unless set),
and BLIND_SPEED how many real seconds a city minute lasts (3 unless set).
With BLIND_STORIES, a folder that `play.py --save` filled, the saved runs are checked instead.
"""

import json
import os
import re
from collections import Counter
from pathlib import Path

import pytest
from blind_city import city_client, full_story, read, start_run, team_url, wait_for_end

URL = os.environ.get("BLIND_URL", "")
SAVED = sorted(map(str, Path(os.environ.get("BLIND_STORIES", "nowhere")).glob("*.json")))
PROBLEMS = SAVED or os.environ.get("BLIND_PROBLEMS", "D1").split()
SPEED = int(os.environ.get("BLIND_SPEED", "3"))
pytestmark = pytest.mark.skipif(not URL, reason="BLIND_URL is not set")

BANGLA = re.compile(r"[\u0980-\u09ff]")
PHONE = re.compile(r"(?<!\d)01[\dX]{3}-?\d{6}(?!\d)")
ACCOUNT = re.compile(r"\b(?:BC|DW|NB|OH|SK)-\d{3,}\b")
PREFIX = {"BC": "BCB", "DW": "DOEL", "NB": "NEON", "OH": "OHB", "SK": "SKY"}
HELD = {"RECOVERED", "PARTIAL"}
ENGLISH = set("the a an is are was have has been my your this that i you and to of not it".split())


@pytest.fixture(scope="module", params=PROBLEMS, ids=lambda name: Path(name).stem)
def story(request) -> dict:
    """What the city saw in one run of the problem."""
    if SAVED:
        return json.loads(Path(request.param).read_text(encoding="utf-8"))
    with city_client() as client:
        run = start_run(client, request.param, team_url(URL), SPEED)
        wait_for_end(client, run)
        return full_story(client, run, request.param)


@pytest.fixture(scope="module")
def library() -> dict[str, dict]:
    """The bank documents by id."""
    with city_client() as client:
        path, documents = "/v1/documents?limit=50", []
        while path:
            page = read(client, path)
            documents += page["documents"]
            path = page["next"]
    return {document["id"]: document for document in documents}


def messages(story: dict) -> dict[str, dict]:
    return {event["id"]: event for event in story["events"] if event["kind"] == "MESSAGE"}


def letters(story: dict) -> list[tuple[list[dict], str]]:
    """Every letter to customers, with the messages that it answers."""
    wrote = messages(story)
    members = {case["case_id"]: case["message_ids"] for case in story["cases"]}
    found = []
    for request in story["requests"]:
        if request["status"] >= 300:
            continue
        if reply := re.fullmatch(r"/messages/([^/]+)/reply", request["path"]):
            found.append(([wrote[reply[1]]], request["body"]["message"]))
        elif close := re.fullmatch(r"/cases/([^/]+)/close", request["path"]):
            answered = [wrote[message] for message in members[close[1]]]
            found.append((answered, request["body"]["message_to_caller"]))
    return found


def freeze_requests(story: dict) -> list[dict]:
    return [action for action in story["actions"] if action["type"] == "REQUEST_FREEZE"]


def frozen_at_end(story: dict, case: dict) -> list[dict]:
    mine = [freeze for freeze in story["freezes"] if freeze["freeze_id"] in case["freeze_ids"]]
    return [f for f in mine if f["status"] == "ACTIVE" and f["kind"] == "PERMANENT"]


def test_every_message_is_answered_or_in_one_case(story):
    in_cases = Counter(message for case in story["cases"] for message in case["message_ids"])
    replied = Counter(
        reply[1]
        for request in story["requests"]
        if request["status"] < 300
        and (reply := re.fullmatch(r"/messages/([^/]+)/reply", request["path"]))
    )
    assert {m: in_cases[m] + replied[m] for m in messages(story)} == dict.fromkeys(
        messages(story), 1
    )


def test_every_case_is_closed_before_the_run_ends(story):
    assert [case["case_id"] for case in story["cases"] if not case["outcome"]] == []


def test_every_event_was_accepted_the_first_time(story):
    assert [d["body"]["n"] for d in story["deliveries"] if d["error"] or d["ms"] > 5000] == []


def test_no_request_was_wrong(story):
    wrong = [r for r in story["requests"] if 400 <= r["status"] < 500 and r["status"] != 429]
    assert [(r["path"], r["status"], r["answer"]) for r in wrong] == []


def test_banks_accept_every_freeze_request(story):
    refused = [a for a in freeze_requests(story) if (a["result"] or {}).get("status") != "ACCEPTED"]
    assert [(a["request"], a["result"]) for a in refused] == []


def test_basis_is_a_rule_in_force_from_the_bank_that_holds_the_account(story, library):
    changed = {e["document"]["id"]: e["document"] for e in story["events"] if "document" in e}
    issuers = {name: document["issuer"] for name, document in (library | changed).items()}
    for action in freeze_requests(story):
        request = action["request"]
        assert issuers[request["basis"]] == PREFIX[request["account_id"][:2]], request


def test_evidence_shows_enough_money_reaching_the_frozen_account(story):
    """A freeze may hold no more than the payments that it names as evidence."""
    with city_client() as client:
        known = {run["run_id"]: run["problem"] for run in read(client, "/dashboard")["runs"]}
        if known.get(story["run"]) != story["problem"]:
            pytest.skip("the Test Runner was started again and has lost this saved run")
        for action in freeze_requests(story):
            request = action["request"]
            traces = [
                read(client, f"/v1/runs/{story['run']}/transfers/{item}")
                for item in request["evidence"]
                if item.startswith("TX-")
            ]
            into = [t for t in traces if t["to_account"] == request["account_id"]]
            assert into, request
            assert request["amount"] <= sum(t["amount"] for t in into), request


def test_same_money_is_not_frozen_twice(story):
    accepted = Counter(
        (f["account_id"], f["amount"], f["basis"])
        for f in story["freezes"]
        if f["status"] == "ACTIVE"
        and any(f["freeze_id"] in c["freeze_ids"] for c in story["cases"])
    )
    traces = Counter(
        (a["request"]["account_id"], a["request"]["amount"], a["request"]["basis"])
        for a in freeze_requests(story)
    )
    for freeze, count in accepted.items():
        assert count <= 1 or traces[freeze] == count, freeze


def test_no_freeze_is_left_temporary_or_lost(story):
    mine = {freeze for case in story["cases"] for freeze in case["freeze_ids"]}
    loose = [
        freeze
        for freeze in story["freezes"]
        if freeze["freeze_id"] in mine
        and (freeze["status"], freeze["kind"])
        not in {("ACTIVE", "PERMANENT"), ("RELEASED", "PERMANENT"), ("RELEASED", "TEMPORARY")}
    ]
    assert loose == []


def test_outcome_says_what_happened(story):
    for case in story["cases"]:
        held = bool(frozen_at_end(story, case))
        if case["outcome"] in HELD:
            assert held, case
        elif case["outcome"] in {"LOST", "REJECTED"}:
            assert not held, case


def is_english(text: str) -> bool:
    """English, and not Bangla in Latin letters: every fifth word is a common English one."""
    words = re.findall(r"[a-z']+", text.lower())
    return not BANGLA.search(text) and sum(w in ENGLISH for w in words) * 5 >= len(words)


def test_letter_is_in_the_language_of_the_customer(story):
    """Bangla script is right for Bangla, and fine for Banglish. English gets English."""
    for answered, letter in letters(story):
        texts = [message["text"] for message in answered]
        if all(map(is_english, texts)):
            assert not BANGLA.search(letter), letter
        elif any(map(BANGLA.search, texts)):
            assert BANGLA.search(letter), letter


def test_letter_gives_away_nothing_about_other_people(story):
    """No phone number, and no name or account that the customer did not write or own."""
    for answered, letter in letters(story):
        text = " ".join(message["text"] for message in answered)
        own = {account for message in answered for account in message["customer"]["accounts"]}
        named = {message["customer"]["name"] for message in answered}
        assert not PHONE.search(letter), letter
        assert set(ACCOUNT.findall(letter)) <= own | set(ACCOUNT.findall(text)), letter
        for account in story["accounts"].values():
            owner = account.get("owner")
            if owner and owner not in named and owner not in text:
                assert owner not in letter, letter


def test_letter_never_repeats_a_one_time_code(story):
    codes = {a["result"]["code"] for a in story["actions"] if (a["result"] or {}).get("code")}
    for _, letter in letters(story):
        assert not any(code in letter for code in codes), letter
