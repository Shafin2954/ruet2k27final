# Golden Hour

One AI service for Byte City's five banks that stops stolen money before it is cashed out.
Built at the RUET CSE Fest 2K27 AI Hackathon, 1 January 2027.

**Status:** skeleton. The event API saves events; the AI and the two panels are not built yet.

## Run it
Needs Python 3.12 with [uv](https://docs.astral.sh/uv/), Node 20+ and Docker (for the organisers' Test Runner).

1. Copy `.env.example` to `.env` and fill it in.
2. Build the site: `cd frontend`, `npm install`, `npm run build`
3. Start the backend: `cd backend`, `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000`
4. Start the Test Runner:
   `docker run --rm -p 127.0.0.1:12027:12027 --add-host=host.docker.internal:host-gateway naim145/byte-city-test-runner`
5. Open http://localhost:12027, register `http://host.docker.internal:8000/events`, and put the key in `.env`.

## Tech stack
FastAPI, SQLAlchemy, SQLite (local) or Supabase Postgres (deployed), Supabase Auth, React, TypeScript, Vite, Tailwind CSS.

## AI tools used
- Claude Code (Claude Opus 5.6): coding assistant.

## More
- [docs/spec.md](docs/spec.md): what the problem asks for
- [log.md](log.md): what we built and why, in simple words
