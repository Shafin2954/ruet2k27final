# Our build log, in simple words

Read this top to bottom before the presentation. Newest entry last.

## The whole idea in one minute
A thief steals money and passes it from bank to bank, like a hot potato, then takes it out as cash. Each bank sees only
its own piece. We are the one helper who can see all the banks: we read the victim's message, follow the money, check
each bank's rule book, and ask the right bank to lock the money before it leaves.

The hard part: **some callers lie**. Lock the wrong account and a family can't pay a hospital. Lock nothing and the
thief wins. So we need proof before we act, and we must say when we are unsure.

## Words to know
| Word | In simple words |
|---|---|
| Event | A letter the city sends us: a new message, or the result of something we asked for |
| Event API (`/events`) | Our letterbox |
| Freeze | A lock on some money. A temporary one opens by itself unless we confirm it |
| Evidence | The id of something that proves our point, such as a transfer |
| City minute | 9 real seconds during judging |
| Monorepo | Backend and website in one GitHub repository |

---

## Step 1: Setup (1 Jan, about 9 AM)

**What we built**
- A letterbox: the city posts an event to `/events`, we check the secret key, save the event, then answer "got it" (200).
- An empty website with places for the admin panel and the bank portal.
- Four small tests: a good key is accepted and saved, a missing or wrong key is refused, and with no key set we refuse
  everyone.

**Why this way**
- **Save first, answer second, work later.** The city wants an answer within 5 seconds, and AI can be slower than that.
  Saving first also means a crash can't lose an event. Like a shop that writes your order down before it cooks.
- **One program that is always on.** A run lasts about 11 minutes and work goes on between events.
- **A database, not memory.** Judges may restart us in the middle of a run, and the records must still be there.

**What we rejected**
- *Vercel (serverless):* it runs code only while a request is open, and our work carries on after the answer.
- *Two separate apps for backend and website:* twice the deployments to keep alive, for no gain today.
- *Our Mission 01 code:* the rules ban code written before the event, so we started from zero.

**Not done yet**
- The same event arriving twice is saved twice. We need the API docs to see which field identifies an event.
- No AI, no deployment, and not yet tested against the Test Runner (it needs Docker).

**A judge may ask**
- *What if you crash right after saying "got it"?* The event is already in the database. The worker that picks up
  unfinished events after a restart is the next thing to build.
- *How do you know an event is really from the city?* It carries our secret key, and we refuse it otherwise.

---

## Step 2: Database, AI keys and the city (1 Jan, about 9:15 AM)

**What we built**
- A new, empty Supabase project, `golden-hour`. It will be our filing cabinet (database) and our door guard (sign-in).
- We locked the cabinet. Supabase normally lets the website's public key open every new drawer. Now only our backend can.
  We checked with a test table: the public key could not read or write it, and the backend could.
- Our OpenAI and Gemini keys both answered a Bangla question. OpenAI is first choice, Gemini is the backup.
- The organisers' Test Runner now runs on this laptop, and we have read its whole API.

**What the API taught us**
- Each event has a run id and a number, like page numbers in a book. That is how we will spot a repeated event.
- Asking a bank for something is like posting a letter: "received" comes at once, the answer comes later.
- We may call the city at most 10 times a second in each run, so we need a queue.
- When a bank doesn't answer, our request may still have worked. We must check before we ask again.

**What we rejected**
- *Writing our own login:* passwords are easy to get wrong, and Supabase Auth already does it well.
- *Using an older Supabase project:* contest data stays apart from everything else.

**Not done yet**
- The backend still uses a local file. It needs the Supabase connection string.
- Repeated events are still saved twice. Run ids such as `R-1` also repeat when the Test Runner restarts, so the fix needs
  more than "run id plus number".

**A judge may ask**
- *Could someone use your website's public key to read the cases?* No. The database refuses that key; all data goes
  through our backend, which will check who is asking.
- *Why was the Supabase project created at 1:41 AM, before the event?* We asked for it at about 9 AM and it was ready at
  once with that earlier time. It had no tables and no users. We think Supabase prepares empty projects in advance.
