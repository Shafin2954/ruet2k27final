"""Crash the service in the middle of a run, and check that nothing is lost or done twice.

Starts its own copy on port 8022, so it needs BLIND_RESTART=1 besides BLIND_URL. BLIND_PROBLEMS says
which problems to play. BLIND_CRASHES lists the crashes as `kind:number:seconds`: `CASE:2:15` kills
the service when the second case is opened and starts it again after 15 real seconds. A kill is a
crash: the service gets no time to tidy up.
"""

import os
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import httpx
import pytest
import test_runs as rules
from blind_city import city_client, full_story, read, start_run, team_url, wait_for_end

HERE = Path(__file__).parent
PORT = 8022
ADDRESS = f"http://127.0.0.1:{PORT}"
ALLOWED = os.environ.get("BLIND_URL") and os.environ.get("BLIND_RESTART")
PROBLEMS = os.environ.get("BLIND_PROBLEMS", "D6").split()
SPEED = int(os.environ.get("BLIND_SPEED", "6"))
CRASHES = os.environ.get("BLIND_CRASHES", "CASE:1:15 REQUEST_FREEZE:1:15 REQUEST_FREEZE:2:15")
pytestmark = pytest.mark.skipif(not ALLOWED, reason="BLIND_URL and BLIND_RESTART are not set")


def start_service() -> subprocess.Popen:
    """Start our own copy, with a database that outlives the crash."""
    environment = os.environ | {
        "PYTHONUTF8": "1",
        "DATABASE_URL": "sqlite+aiosqlite:///tests/blind/restart.db",
    }
    command = [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT)]
    with (HERE / "restart.log").open("a", encoding="utf-8") as log:
        process = subprocess.Popen(
            [*command, "--no-access-log"],
            cwd=HERE.parents[1],
            env=environment,
            stdout=log,
            stderr=log,
        )
    for _ in range(120):
        try:
            if httpx.get(f"{ADDRESS}/health", timeout=2).status_code == 200:
                return process
        except httpx.HTTPError:
            time.sleep(0.5)
    process.kill()
    raise RuntimeError("The service did not start")


def count_of(client: httpx.Client, run: str, kind: str) -> int:
    """How many cases were opened, or actions of one type started, so far."""
    board = read(client, "/dashboard", run=run, after=0, log=0)["run"]
    if kind == "CASE":
        return len(board["cases"])
    return sum(action["type"] == kind for action in board["actions"])


@pytest.fixture(scope="module", params=PROBLEMS)
def story(request) -> dict:
    """One run, with the crashes that BLIND_CRASHES lists."""
    service = start_service()
    time.sleep(60)
    try:
        with city_client() as client:
            run = start_run(client, request.param, team_url(ADDRESS), SPEED)
            for kind, number, down in (crash.split(":") for crash in CRASHES.split()):
                while (
                    count_of(client, run, kind) < int(number)
                    and read(client, f"/v1/runs/{run}")["status"] != "ENDED"
                ):
                    time.sleep(0.3)
                service.kill()
                service.wait()
                time.sleep(int(down))
                service = start_service()
            wait_for_end(client, run)
            return full_story(client, run, request.param)
    finally:
        service.kill()


def test_no_message_is_lost(story):
    rules.test_every_message_is_answered_or_in_one_case(story)


def test_every_case_is_closed(story):
    rules.test_every_case_is_closed_before_the_run_ends(story)


def test_no_action_is_done_twice(story):
    """Only a renewed temporary freeze and a look at the list of requests may come again."""
    sent = Counter(
        (action["case_id"], action["type"], str(sorted(action["request"].items(), key=str)))
        for action in story["actions"]
        if action["type"] != "LIST_REQUESTS" and not (action["result"] or {}).get("renewed")
    )
    assert [what for what, times in sent.items() if times > 1] == []


def test_no_freeze_is_left_loose(story):
    rules.test_no_freeze_is_left_temporary_or_lost(story)


def test_outcomes_are_still_true(story):
    rules.test_outcome_says_what_happened(story)
