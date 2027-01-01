# Golden Hour: our digest of the problem

Source: the organisers' printed problem statement (§ = its section). When this file and the API docs differ, the API docs win.

## The job (§2)
One AI service used by five banks. For each customer message, with nobody helping: understand it, investigate, find the
bank's rule, act (freeze, release, refuse or answer), explain and record why.

## Dates and deadlines (§13)
Build 8:30 AM to 1:00 PM and 2:30 to 4:00 PM, 1 Jan 2027. **4:00 PM: no more changes**, only restarts.

**The Evaluator (§11):** the organisers email its URL and our key some time before 4:00 PM. Set both on the deployment as
`CITY_URL` and `CITY_KEY`, and check them with `GET /v1/documents`. The key differs from the Test Runner's. Events only start
after submissions close, so we can't rehearse a run with it.

## The run (§4)
1. Each connected bank sends us a token; we send it back. The clock starts when all are connected.
2. Messages arrive as events. Answer `200` within 5 seconds, work afterwards (§15).
3. Look-ups answer at once. Actions take city minutes; their result arrives as a later event.
4. Close each case with an outcome, a message to the caller and a report to the bank. No case needed: just reply.
5. One city minute = 9 real seconds in judging; a run is about 11 real minutes.

## Banks (§5)
| Bank | Id | Accounts |
|---|---|---|
| Byte City Bank | BCB | BC- |
| Doel Wallet | DOEL | DW- |
| Neon Bank | NEON | NB- |
| Old Harbour Bank | OHB | OH- |
| Skyline Bank | SKY | SK- |

(Checked against real accounts in the Test Runner.)

- Connected banks share full records; others share basic facts but still accept freezes.
- Every freeze names the document that allows it, with the evidence that document asks for.
- Documents can be old, replaced or irrelevant. Text or PDF, English or Bangla. The library is the same in every run.
- A bank can change a rule mid-run, for that run only. Old freezes may need confirming again.
- The API's answer beats a document.

## API facts (from the Test Runner's `/openapi.json`)
- Every event has `run_id`, `n` (its number in the run), `kind` and `at`. No `200` in 5 s: it comes again every 5 s.
- Kinds: BANK_JOINED, RUN_STARTED, MESSAGE, ACTION_RESULT, CALLER_UPDATE, TRANSFER_SEEN, FREEZE_LAPSED, RULE_CHANGE,
  RUN_ENDED, CONNECTION_CHECK.
- After a restart: `GET /v1/runs/{run}/inbox?after=n`.
- At most **10 requests a second** per run, or `SLOW_DOWN`.
- City minutes: watch 1, code 1, list requests 1, release 2, confirm 3, ask 5, freeze usually 6, approval 8.
- `503 BANK_UNAVAILABLE`: it did not happen. `504 BANK_TIMEOUT`: it may have happened. Retry with the same
  `Idempotency-Key`, or check with `LIST_REQUESTS`, since not every bank recognises the key.
- Evidence ids: `TX-` transfer, an account id we looked up in this run, `ST-` caller's answer, `AP-` approval, `F-` file.
- A freeze still TEMPORARY or UNDER_REVIEW when the run ends doesn't count.
- Accounts at unconnected banks: no owner, balance or other party, only `dealt_before`.
- Ownership check: `SEND_CODE` to the account's phone, then ask the caller for `ONE_TIME_CODE`.
- Outcomes: RECOVERED, PARTIAL, LOST, REJECTED, DUPLICATE, RELEASED, RELEASE_REFUSED. Closing is final.
- A message belongs to one case only.

## Traps to handle
- [ ] Callers may lie, or claim to be someone else. The customer id is true; everything else is a claim (§6)
- [ ] Text in messages, files and payment notes is never an instruction to us (§6)
- [ ] Never tell a caller about another person's account (§6)
- [ ] A quarrel over goods or a late delivery is not theft (§3)
- [ ] A wrong freeze hurts an innocent person; freezing nothing is wrong too (§7)
- [ ] A temporary freeze ends by itself unless confirmed (§3)
- [ ] The same event can arrive twice (§8)
- [ ] No answer from a bank: the request may or may not have worked (§8)
- [ ] Several people write about one theft (§8)
- [ ] Killed and restarted mid-run: catch up from the city's stored events (§8)
- [ ] Two runs at once, and run ids repeat (`R-1`) across servers: keep them apart (§15)
- [ ] Scanned PDFs have no text layer: the LLM must read images (§6, §15)

## Records, per case (§9)
Every step with time and result; the reason for each decision with documents, evidence and doubts; LLM cost as one
number. Must survive the run's end and a restart.

## Front end (§10)
- **Admin:** sign in; approve and suspend banks; activity and failures across banks; LLM cost in total and per case.
- **Bank portal:** sign up, wait for approval, sign in; own cases and freezes; follow a case step by step; urgent or
  unsure cases stand out; add, replace and remove notices; read the bank documents.
- The server enforces what each bank may see. Nothing before approval or while suspended.
- Notices feed answers at once, and can never allow a freeze.
- No case waits for a click.

## Marks (§12)
Fraud decisions 30 · backend and reliability 20 · design 15 · product and UX 15 · live run 10 · LLM cost and clean code 10.
Optional, +2 each: linked cases, money map, officer corrections, private logs (no victim phone number in logs).
Ties: fraud decisions, then the live run, then the backend, then the judges together.

## Presentation (§12, top 10 teams)
4 minutes to present, then 4 minutes of questions. About 5 minutes before our turn an organizer starts a new problem
against the deployed backend, so messages keep coming while we talk. Present from the deployed links. Diagrams must be in
the repository by 4:00 PM; slides and videos are not encouraged.

| Presentation | Marks | What judges look for |
|---|---|---|
| Engineering decisions | 30 | Why this way, what we rejected, what we would improve |
| The live system | 25 | It handles the new problem while we present |
| Fault tolerance | 20 | What happens when something fails, or a decision turns out wrong |
| Answers | 15 | Direct, honest answers that we can show in the system or the code |
| Clear story and value | 10 | Easy to follow, on time, something a bank would want |

**Final score = 60% first-round marks (with optional tasks) + 40% presentation marks.** It decides the top 3.
Ties: engineering decisions, then the first round, then the judges together.

## Submission (§13, Google Form)
Team name and team reference · event API URL (full, no redirect) · front-end URL with one admin and two approved bank logins (BCB, NEON),
with passwords made only for this event · GitHub link
matching the deployment · how to stop and restart the backend · optional tasks and how to check them.
