"""A client for the blind tests: it talks to the Test Runner and our event API, not our code."""

import os
import time
from pathlib import Path

import httpx

CITY = "http://localhost:12027"
ENV_FILE = Path(__file__).parents[3] / ".env"


def city_key() -> str:
    """The key of the city, from the environment or from `.env`. Never print it."""
    if key := os.environ.get("CITY_KEY"):
        return key
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        if line.startswith("CITY_KEY="):
            return line.split("=", 1)[1].strip().strip("\"'")
    raise RuntimeError("CITY_KEY is not set")


def city_client() -> httpx.Client:
    headers = {"Authorization": f"Bearer {city_key()}"}
    return httpx.Client(base_url=CITY, headers=headers, timeout=15)


def team_url(service_url: str) -> str:
    """The address of our event API as the Test Runner sees it from inside Docker."""
    inside = service_url.replace("127.0.0.1", "host.docker.internal")
    return inside.replace("localhost", "host.docker.internal") + "/events"


def read(client: httpx.Client, path: str, **params) -> dict:
    """Read one thing, and wait a moment when the city says that we are too fast."""
    while (answer := client.get(path, params=params or None)).status_code in (429, 503, 504):
        time.sleep(0.5)
    return answer.json()


def start_run(client: httpx.Client, problem: str, url: str, seconds_per_minute: int) -> str:
    """Start a run, and wait for a free place when the team already has two."""
    body = {"problem": problem, "team_url": url, "seconds_per_minute": seconds_per_minute}
    while (answer := client.post("/v1/runs", json=body)).status_code == 409:
        time.sleep(10)
    answer.raise_for_status()
    return answer.json()["run_id"]


def wait_for_end(client: httpx.Client, run: str) -> None:
    while read(client, f"/v1/runs/{run}")["status"] != "ENDED":
        time.sleep(3)
    time.sleep(2)


def frozen_by(actions: list[dict], case: str) -> set[str]:
    """The freezes that a case made, also those behind a request that the bank never answered."""
    results = [a["result"] or {} for a in actions if a["case_id"] == case]
    made = [r for r in results if r.get("kind")]
    made += [request for r in results for request in r.get("requests", [])]
    return {item["freeze_id"] for item in made if item.get("freeze_id")}


def full_story(client: httpx.Client, run: str, problem: str = "") -> dict:
    """All that the city saw in a run: its events, and every request that changed something."""
    board = read(client, "/dashboard", run=run, after=0, log=0)["run"]
    log = board["log"]
    entries = log["entries"]
    while log["entries"]:
        log = read(client, "/dashboard", run=run, after=0, log=log["next"])["run"]["log"]
        entries = entries + log["entries"]
    calls = [
        entry | {"path": entry["url"].split(f"/runs/{run}", 1)[-1]}
        for entry in entries
        if entry["way"] == "received" and f"/v1/runs/{run}" in entry["url"]
    ]
    cases = [
        case | {"freeze_ids": sorted(frozen_by(board["actions"], case["case_id"]))}
        for case in board["cases"]
    ]
    freezes = {freeze for case in cases for freeze in case["freeze_ids"]}
    return {
        "run": run,
        "problem": problem or board["problem"],
        "events": read(client, f"/v1/runs/{run}/inbox", after=0)["events"],
        "cases": cases,
        "actions": board["actions"],
        "freezes": [read(client, f"/v1/runs/{run}/freezes/{freeze}") for freeze in sorted(freezes)],
        "requests": [
            {key: call[key] for key in ("city_time", "method", "path", "status", "body", "answer")}
            for call in calls
            if call["method"] == "POST" and "/connect" not in call["path"]
        ],
        "refused_reads": [
            (call["path"], call["status"], call["answer"])
            for call in calls
            if call["method"] == "GET" and call["status"] >= 400
        ],
        "accounts": {
            call["answer"]["account_id"]: call["answer"]
            for call in calls
            if call["method"] == "GET" and "monthly" in (call["answer"] or {})
        },
        "deliveries": [entry for entry in entries if entry["way"] == "sent"],
    }
