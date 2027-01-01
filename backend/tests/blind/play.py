"""Play problems against our service and print what the city saw: actions, letters and freezes.

    python tests/blind/play.py D1 D2 --speed 3 --save <folder>

Needs BLIND_URL, the address of the service without `/events`. Our code and database stay unread.
"""

import argparse
import json
import os
from pathlib import Path

from blind_city import city_client, full_story, start_run, team_url, wait_for_end


def show(story: dict) -> None:
    print(f"######## {story['problem']} {story['run']}")
    for event in story["events"]:
        if event["kind"] == "MESSAGE":
            print(
                event["at"][11:16], event["id"], event["customer"]["name"], "wrote:", event["text"]
            )
    for entry in story["requests"]:
        line = [entry["status"], entry["method"], entry["path"]]
        print("  ", *line, json.dumps(entry["body"], ensure_ascii=False) if entry["body"] else "")
    print("   refused reads:", story["refused_reads"][:5])
    for action in story["actions"]:
        result = json.dumps(action["result"], ensure_ascii=False)
        print("  ", action["action_id"], action["type"], action["started_at"][11:16], result)
    for case in story["cases"]:
        print("  ", json.dumps(case, ensure_ascii=False))
    for freeze in story["freezes"]:
        print("  ", json.dumps(freeze, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("problems", nargs="+")
    parser.add_argument("--speed", type=int, default=3)
    parser.add_argument("--save", type=Path)
    options = parser.parse_args()
    with city_client() as client:
        for problem in options.problems:
            run = start_run(client, problem, team_url(os.environ["BLIND_URL"]), options.speed)
            wait_for_end(client, run)
            story = full_story(client, run, problem)
            show(story)
            if options.save:
                text = json.dumps(story, ensure_ascii=False, indent=1)
                (options.save / f"{problem}-{run}.json").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
