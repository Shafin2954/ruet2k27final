# Golden Hour (RUET Byte City AI Hackathon, onsite final)

Read `docs/spec.md` first. The Test Runner's API docs (http://localhost:12027/docs) are the authority on the API.

## Rules that can cost us the contest
- All code is written today. Never copy from older projects, including `ruetHackathon2k27`.
- Use the Test Runner only through its API and dashboard. Never open files inside its Docker image.
- Nothing hard-coded for one problem, person or account.
- Never commit keys, the team reference or the planning notes. No victim phone numbers in logs.
- No changes to the deployment after 4:00 PM.

## Layout
- `backend/`: FastAPI, Python 3.12, uv. One process: event API, AI worker, portal API, built site.
- `frontend/`: React, TypeScript, Vite, Tailwind.
- `docs/spec.md`: what we must build. `log.md`: what we built and why.

## Commands
- Backend, in `backend/`: `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000`
- Checks, in `backend/`: `uv run pytest -q`, `uv run ruff check .`, `uv run ruff format .`
- Front end, in `frontend/`: `npm run dev`, `npm run build`, `npm run lint`

## LLM budget
- The OpenAI account had $25.81 at 9 AM on 1 Jan, and judging runs need some of it. Record the cost of every call, use the
  cheapest model that passes our tests, and ask before any test that could cost more than about $1.
- Gemini is the backup: its key is on the free tier, so it can run out mid-run.

## Working style
- Use prebuilt things first: check for an existing skill, library or tool before writing our own, and credit it in the
  README. Write our own only when nothing fits. Our own older code is never an option (see above).
- Clean code is marked: small modules, clear names, no dead code.
- After each meaningful step, add an entry to `log.md` in simple words (ELI5): what we built, why, what we rejected,
  and a question a judge may ask with its answer. Say honestly what does not work yet.
