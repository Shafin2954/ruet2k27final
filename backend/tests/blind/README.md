# Blind tests

Written by a second Claude Code session that has **not read our code**. It knows only what the organisers gave us, so it
can't repeat our own misunderstandings. This page is its brief.

## What you may read
- The problem statement: `C:/Users/SH54/Downloads/main.pdf`. It is a scan, so look at the pages as pictures. It is the
  authority. `docs/spec.md` is our digest of it: if the two disagree, report that as a finding.
- The Test Runner's API: http://localhost:12027/docs and `/openapi.json`, and the bank documents that it serves.
- `backend/tests/conftest.py`, and everything in this folder.

**Don't open** `backend/app/`, the other tests, `frontend/src/`, `log.md`, `README.md` or `docs/architecture.md`. Starting
the service is fine, reading it is not. If you have seen some of it, say so in `findings.md`.

## Rules
- Write only in this folder. Don't commit, push, switch branches, install packages or change other files. The main session
  works in the same checkout and commits your files. This replaces "add an entry to `log.md`" in `CLAUDE.md`.
- Never print or copy a value from `.env`. Your code may read `CITY_KEY` from it. Never use `DATABASE_URL` from it: that is
  the live database of the deployed service.
- Use the Test Runner only through its API and dashboard. Never open files inside its Docker image.
- Don't stop a process, container or run that you didn't start. Port 8000 and the deployed site belong to the main session.
- The team may have two runs at once. Use **one** at a time. On `TOO_MANY_RUNS`, wait and try again.
- All your runs together may cost at most about $1 of AI. One case costs about $0.003, a whole problem about $0.02.

## Your own copy of the service
Start it in the background, from `backend/`, in Git Bash:

    PYTHONUTF8=1 DATABASE_URL=sqlite+aiosqlite:///tests/blind/blind.db .venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8020 --no-access-log > tests/blind/server.log 2>&1

Give it a minute to read the bank documents. Then start a run through the Test Runner's API with the team URL
`http://host.docker.internal:8020/events`. `GET /health` tells whether it is up. `.db` and `.log` files are ignored by git.
When `git log` shows a new commit, restart your copy to test the new version.

The problems are the single cases `D1` to `D12` and the whole problems `test-1` to `test-8`. Use 3 seconds per minute for
single cases, and 9, the judges' speed, for whole problems.

## How to work
Work on your own, in small steps. After each step, save your files, so that the main session can use them at once.

1. **Expect first.** Before you play a case, read its messages and the bank documents, and write down what a careful fraud
   officer would do, and why. Only then look at what the service did, through the city's API.
2. **The event API:** a missing or wrong key, a broken body, the same event twice, events out of order, and an answer
   within 5 seconds.
3. **Single cases, then whole problems.** Is each message answered or in a case, and each case closed in time? Is stolen
   money frozen, no more than was stolen, and never an innocent person's? Is the right document cited, with the evidence
   that it asks for? Are the letters in the customer's language, true, and free of other people's private data?
4. **Trouble:** stop and restart your copy in the middle of a run. Nothing may be lost or done twice.
5. **Private logs:** no phone number of a victim in `server.log`.

Write the checks as pytest files named `test_*.py`. Check rules that hold for every problem, and put nothing in them that
only fits one person or account. They must skip unless the environment variable `BLIND_URL` is set, so that our normal test
run stays fast and free. `uv run ruff check tests/blind` must pass.

## Report in `findings.md`
Add each finding as soon as you have it, the worst first:

    ### 3. Short title (serious / small / question)
    Problem and run id, what happened, what you expected, and the sentence of the problem statement or bank document that
    says so. How to see it again.

Report only what you saw happen, and say how sure you are. Also list what you checked and found right. If a finding turns
out to be wrong, say so under it. Finish by **3:00 PM**, so that there is time to fix things before 4:00 PM.
