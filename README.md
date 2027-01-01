# Golden Hour

One AI fraud desk for Byte City's five banks. It reads a customer's message, follows the stolen money from bank to bank and
freezes it before it turns into cash, or refuses when the story doesn't hold.
Built at the RUET CSE Fest 2K27 AI Hackathon, 1 January 2027.

- [docs/architecture.md](docs/architecture.md): diagrams, and what happens when something breaks
- [log.md](log.md): what we built and why, in simple words
- [docs/spec.md](docs/spec.md): what the problem asks for

## Where to look
| Folder | What is in it |
|---|---|
| `backend/app/events.py`, `engine.py` | Receives events, starts and resumes runs |
| `backend/app/city/` | Talks to the city: rate limit, retries, clock |
| `backend/app/cases/` | One file for each part of a case: tracing, signals, planning, freezing, release, identity |
| `backend/app/rules/` | Bank documents, and the playbooks made from them |
| `backend/app/ai/` | Models, prompts, and the cost of every call |
| `backend/app/portal/` | What the website may read, and for whom |
| `frontend/src/` | Admin panel and bank portal |

## Run it
Needs Python 3.12 with [uv](https://docs.astral.sh/uv/), Node 20+ and Docker (for the organisers' Test Runner).

1. Copy `.env.example` to `.env` and fill it in. Without `DATABASE_URL` it uses a local file.
2. Build the site: `cd frontend`, `npm install`, `npm run build`
3. Start the backend: `cd backend`, `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000`
4. Start the Test Runner:
   `docker run --rm -p 127.0.0.1:12027:12027 --add-host=host.docker.internal:host-gateway naim145/byte-city-test-runner`
5. Open http://localhost:12027, register `http://host.docker.internal:8000/events`, and put the key in `.env`.
6. Checks, in `backend/`: `uv run pytest -q` and `uv run ruff check .`

**First admin:** sign up on the site, then run `uv run python -m app.portal.make_admin you@example.com` in `backend/`.
Nobody can become an admin from the browser.

## Deploy, stop and restart
Live site: https://golden-hour-bw4e.onrender.com. Event API: https://golden-hour-bw4e.onrender.com/events

`render.yaml` describes the service: one Docker image, one instance, next to the database in Singapore. Run **one** instance
only, because each run is worked on by one process. An uptime monitor calls `/health`, so the free plan doesn't sleep.

- Stop: Render dashboard → golden-hour → Suspend. Restart: Resume, or Manual Deploy → Restart service.
- After a restart it continues by itself: nothing needs to be cleaned or started by hand.

**How it works, step by step:** https://golden-hour-bw4e.onrender.com/p (no sign-in needed)

## Optional tasks
| Task | How to check it |
|---|---|
| Linked cases | Open a case whose money meets another's, or a second report of a theft: see "Linked cases" |
| Money map | Open any theft case: "Where the money went" |
| Officer corrections | As a bank officer, open a closed case: "Was this decision right?". A later, similar case then shows the step "Used what an officer of … taught us", with the lesson |
| Private logs | Phone numbers become labels in `backend/app/privacy.py` before anything is stored or logged |

## Built with
[FastAPI](https://fastapi.tiangolo.com/), [DBOS](https://docs.dbos.dev/) (durable workflows), [SQLAlchemy](https://www.sqlalchemy.org/),
[Supabase](https://supabase.com/) (Postgres and Auth), [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) and
[Pillow](https://python-pillow.org/) (PDFs), [PyJWT](https://pyjwt.readthedocs.io/), the OpenAI SDK with OpenAI and Google Gemini models,
[React](https://react.dev/), [Vite](https://vite.dev/), [Tailwind CSS](https://tailwindcss.com/), [shadcn/ui](https://ui.shadcn.com/),
[React Flow](https://reactflow.dev/), [TanStack Query](https://tanstack.com/query), [react-markdown](https://github.com/remarkjs/react-markdown),
[Lucide](https://lucide.dev/) icons, [Sonner](https://sonner.emilkowal.ski/), and the Geist font.

## AI tools used
**To build it**
- Claude Code (Claude Opus 5.6): coding assistant for the code, tests and documents.
- A second Claude Code session, in a teammate's account: writes the blind tests in `backend/tests/blind/` without reading
  our code.

**Inside the product**, each one only if the one before it fails or is too slow:
1. OpenAI `gpt-5.6-luna`: reads messages and attached files, reads the banks' rules, judges thefts and releases, and writes
   the replies.
2. Second choice from OpenAI: `gpt-5.6-terra` for judging, `gpt-5.4-mini` for everything else.
3. Google `gemini-3.5-flash-lite`: backup from another company, for when OpenAI is down.

The models only propose. Our code checks each proposal before any money is frozen or released.
