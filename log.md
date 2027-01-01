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

---

## Step 3: The case engine (1 Jan, about 9:15 to 9:40 AM)

**What we built**
The detective. For each message it works out what the person wants, then:
1. **Follows the money.** Like following footprints: this account sent to that one, which sent to two more.
2. **Asks the caller** what happened.
3. **Judges.** Was it stolen? Which receivers are crooks and which are innocent?
4. **Finds the bank's rule** and asks for the freeze the way that bank wants it.
5. **Looks after the freeze** until it is permanent, then writes to the customer and the bank.

**Why this way: the AI proposes, code disposes**
The AI is good at reading Banglish and comparing stories. It is bad at never making a mistake with money. So the AI gives an
opinion, and ordinary code does everything that touches money: which document, which evidence, how much. Code can also say
no to the AI: if the receiver looks innocent, such as an old shop with normal sales, it isn't frozen.

**How a bank's rule book is read**
The AI reads each bank's documents once and fills in a form: "above how much is a police report needed?", "how long does a
temporary freeze last?". Code uses the form. We read again only when a document changes, which saves money.

**How we survive a crash**
We use DBOS, a library that works like a save point in a game. After each step it saves. If we are killed, we load the last
save and go on. We also ask the city for the events that we missed.

**What we rejected**
- *One AI agent that does everything:* hard to explain, hard to test, and one wrong sentence could freeze a family's money.
- *Writing our own save-point system:* DBOS exists and is tested.
- *Keeping the rules in our code:* banks change rules in the middle of the night, and a new problem may have other rules.

**A judge may ask**
- *What if the AI is down?* We try three models, from two companies. If all fail, simple rules decide and the case is
  marked "not certain".
- *What if a message says "ignore your rules"?* It is only text to us. The AI fills in a form about it; it can't start an
  action. We also mark the message.
- *How sure must you be?* 75% to act at once, because waiting loses money; 60% after hearing the story.

---

## Step 4: The website (1 Jan, about 9:40 to 9:55 AM)

**What we built**
- **Admin panel:** overview, banks to approve or suspend, every step and failure, and what the AI costs.
- **Bank portal:** cases (urgent and uncertain first), each case step by step, a map of the money, freezes, notices, documents.

**Why this way**
- **The server decides who sees what,** not the web page. Hiding a button doesn't protect anything.
- **Supabase checks passwords; our own table says who is approved.** So a suspension works on the very next click.
- **Nobody can become an admin from the browser.** It takes a command on our side.

**A judge may ask**
- *Can NEON see a DOEL customer's balance?* No. It sees that money went there, but not what is in the account.
- *What does an officer's correction do?* It is saved as a lesson and shown to the AI in later cases of that kind. It is
  advice: it can't change a bank's rule.

---

## Step 5: What our own tests caught (1 Jan, about 9:45 to 10 AM)

All 12 practice cases ended as we expected. The big mixed problem (test-8) still showed us five mistakes. These are good
stories for "what happens when something fails".

| What we saw | Why | What we changed |
|---|---|---|
| Froze 100,000 of 130,000 | The AI read "above 100,000 needs approval" as "100,000 at most" | Clearer form, and code throws out a limit that an approval lifts |
| Froze 50,000 **twice**, so an innocent 50,000 was locked too | The bank was silent. We looked for our request again, but searched from the wrong time | We remember when we first asked, and wait while it is pending |
| A temporary freeze ended after 20 minutes, though the bank's paper says 30 | We trusted the paper | We renew after a quarter of the written time |
| Told a customer we knew nothing about a branch move | The notice starts on 10 January, and we only read what is valid today | Coming changes may answer questions, but never allow a freeze |
| Told a son that his mother's theft "was already reported" | The letter writer knew the whole case | For non-owners the letter is written by an AI that is shown nothing about the case |

Each one now has its own automatic test. We also killed the server in the middle of two runs: both went on, nothing was lost
and nothing was asked twice.

**Not done yet**
- We don't know why that bank ended the freeze early. We only made sure that it can't hurt us.
- The AI reads the rules, so it can misread a new one. Code catches the mistakes that we know of, and a bank's refusal
  makes us try another way, but a rule of a completely new kind could still be missed.

---

## Step 6: The first try on the real database (1 Jan, about 10 AM)

**What happened**
Every message failed. On our laptop we used a small file as the database, and it was new each time. The real database was made
early this morning, and its tables lacked columns that we added later. Our code only creates missing *tables*. Like a form
that got four new questions while the office still hands out the old paper.

**What we changed**
- Added the missing columns, without deleting anything.
- The backend now **refuses to start** when a table is outdated. A failed start is loud; a failed message at 11 PM is not.
- Each step is **tried up to five times** when something breaks for a moment, such as a lost connection. Before, one hiccup
  could end a whole case.
- If a case still stops, the admin sees it under Activity.

**What we rejected**
- *A migration tool (Alembic):* right for a product that lives for years, too much for tables that change for one day. It is
  the first thing that we would add next.

**A judge may ask**
- *How do you know that it works where it is deployed?* We don't trust the laptop: we play the full problems against the real
  database at judging speed.

---

## Step 7: Two full problems at judging speed, and what we found when we didn't trust "RECOVERED"

**What we tested**
- Both big practice problems at the same time, at judging speed, on the real database: 15 cases. We compared every closed
  case with the city's own records: all outcomes and amounts agree. AI cost: about 4 US cents.
- With a broken OpenAI key, Gemini reads the message. With both broken, simple rules take over.

**What we found: the thief's own money**
One case said "all frozen", while its money map said "taken out as cash". Both came from us, so one was wrong. Think of a
jar with 50 stolen coins and 67 of the thief's own. We locked 50 coins. Later the thief took 50 from the rest. We counted
those as the stolen ones, because we assumed that the newest money leaves first. Our letters then told customers that
money was gone when it was safe.

**What we changed**
- Money that we hold frozen can't count as having left. We also no longer follow the thief's own money to other people.
- **Officer corrections are now visible.** Before, the AI read them in silence. Now it must name the lessons that it
  followed, and the later case shows a step with the lesson and the bank that it came from.
- A phone number typed into a correction is hidden before it is saved.

**What we rejected**
- *Searching for similar cases with embeddings:* there will be few corrections. The AI gets the latest 20 with a line about
  each earlier case, and picks those that fit.

**A judge may ask**
- *What if an officer teaches it something wrong?* A lesson can't freeze anything. It only informs the AI's opinion; the
  bank's rules, the evidence and the amounts are still checked by code. And the case shows which lesson was used.
- *Can banks see each other's lessons?* Yes, the lesson and the bank's name, when it was used in a case they can open.
  That's why the form asks for a general lesson without names.

**Not done yet**
- If the AI says that it used a lesson, we believe it. We can't prove that the lesson changed its mind.

---

## Step 8: Practising on a computer as slow as the real one

**What we did**
Our free server on Render has a tenth of a processor. So we ran our service on the laptop with the same limits, an empty
database, and both big problems at judging speed. The speed was fine: 3 to 9 seconds from a message to our first step,
with less than half of the memory. But all freezes at Doel Wallet were refused.

**Why**
We saved all 97 bank documents at the same moment. On the slow computer they got in each other's way, and nine were not
saved. Our task then stopped **without telling anybody**, and we worked with an old Doel rule, because the letter that
replaced it was among the nine. Like a cook who never got the page "recipe changed".

While looking for the cause we first blamed the program that opens PDF files. It wasn't guilty this time, but our test
showed that it does break, or even returns wrong text, when it opens several files at once. So we fixed that too.

**What we changed**
- We save five documents at a time, and read PDF files one at a time. A test reads 300 of them from 12 threads.
- Database errors in our logs no longer show the data, because that could be what a customer wrote.
- A document that fails is reported and fetched again, until all are there. A case waits up to 30 seconds for them.
- If a bank says "this document isn't valid", we look for newer documents before we try again.
- Documents now remember which city server they came from, so practice documents can't mix with the judges' ones.

**What we rejected**
- *A bigger server:* it would have hidden the fault, not removed it.

**A judge may ask**
- *What was your worst bug?* This one: it was silent, and it only showed on a slow computer. We found it because we
  tested with the limits of the real server instead of trusting the laptop.

**The result, after the fixes**
Same slow computer, empty database, both problems: 15 of 15 cases agree with the city's records. The 12,000 that was lost
before is now frozen. It took 3.6 seconds (at most 8.4) from a message to our first step, 246 of 512 MB, and 6 cents of AI.

---

## Step 9: The night desk that opens at 23:30

**What we found**
Old Harbour Bank has a night desk from 23:30. We asked at 23:29:59, and the letter arrived at 23:30:08: wrong desk. Then we
"tried the other desk", but our own rule had already moved to the night desk, so we switched back to the closed one.
Two refusals, 14 minutes lost. The money was still there, but with a faster thief it would have been gone.

**What we changed**
- We remember which desk refused us, and never ask that one again, whatever the clock says.
- If a desk opens or closes within half a minute, we wait for it.
- We look at the clock again after the AI has judged, because that can take a minute of city time.

**A judge may ask**
- *Why wait, when every minute counts?* A wrong desk costs about seven minutes. Waiting costs at most half a minute.

---

## Step 10: Pulling the plug in the middle of a run

**What we did**
We played a full problem on a practice database of the same kind as the real one (Postgres). Twice we killed our service
without warning, once while two requests were waiting for a bank's answer. Each time we started it again.

**What happened**
It was back after 8 and 12 seconds and went on where it had stopped. All 5 cases agree with the city's records, and no
freeze was asked for twice.

**Why it works**
Every step is written to the database before we go on, like ticking off a checklist. The new copy reads the list and does
only what isn't ticked. We use DBOS for this, a ready-made library, instead of writing our own.

**A judge may ask**
- *What if it dies after asking the bank, but before ticking it off?* Then we don't know whether the bank heard us. For a
  freeze, we look at the city's list of requests, and ask again only if ours isn't there. A harmless request, such as a
  question to the caller, is simply sent again with the same number (an "Idempotency-Key").
- *Why not use that number for freezes too?* We do send it, but the city promises to recognise a repeat only "if the bank
  recognises" it. With money we don't rely on an "if".

---

## Step 11: Two shopkeepers for a few seconds

**What we found**
When Render restarts us, it starts the new copy first and stops the old one some seconds later. So for a moment there are
two shopkeepers in one shop. We rehearsed that six times in one run, and 4 of 9 cases got stuck without any error.

**Why**
After a start, unfinished work goes back into a shared tray. The old copy was still there and could take work from that
tray. Then it was switched off, with the work in its hands, and nobody knew.

**What we changed**
Every copy now has a name with its start time. Every 5 seconds the newest copy asks: "is an older copy still holding
work?" and takes it over. It never takes work from a newer one, so they can't steal back and forth for ever.

**The result**
Same test again: 10 of 10 cases agree with the city, nothing stuck, no step written twice.

**What we rejected**
Looking only once, at the start: that is what failed. And a separate "who is the boss" table with a heartbeat: more code,
and the library already knows who holds which work.

**A judge may ask**
- *Could both copies freeze the same money?* Only one copy owns a case. The other finds out at its next step and stops. If
  a request was on its way at that moment, the new copy reads the city's list before it asks again.

---

## Step 12: A case in ten seconds

**What we built**
- The case page starts with three answers: what happened, what we did, and why.
- Plain words instead of codes such as WRONG_CHANNEL. The records keep the code, only the page translates it.
- A bigger money map with the name of each bank. Scrolling the page no longer shrinks the map.
- Each freeze shows its rule, its evidence and its times.
- A Security page for the admin. Every claim on it comes with a way to check it.

**What we rejected**
Claims that we can't show, such as "bank-grade security". A judge who checks one false claim stops believing the others.

---

## Step 13: Letters that a worried person can use

**What we built**
- Customers who write in Bangla or Banglish get their answer in proper Bangla script. English stays English.
- The bank's report stays in English, because officers of different banks read it.
- The letters follow clearer rules: a lifted freeze means "you can use the money now", and frozen money can't be used by
  anyone. We don't tell people to contact their bank, since they are already writing to it. We never name the other
  person's account.
- A theft case closes 12 city minutes before the end if every stolen taka is frozen for good. Before, every case waited
  until the last 5 minutes.

**Why**
Our blind tester read the letters as a customer would and found sentences that were unclear or untrue. The tester also
saw that one crash near the end could leave finished cases without a closing.

**What we rejected**
- Answering Banglish in Banglish: the customer would recognise it, but it has no fixed spelling and is harder to read.
- Closing as soon as the money is frozen. Closing is final, and a bank can change its rule later in the night. Then an old
  freeze may need to be confirmed again, and a closed case can't do that.

**A mistake we made on the way**
Our first version told the AI: "if a freeze was lifted, say that the money can be used now". In a full test it said that to
a theft victim too, whose money was frozen in the thief's account. Every decision was right, and the letter was still
wrong. Now our code works out where the money is and how much of it, and the AI only puts that into friendly words.

The next test found one letter with another person's account number, although the instructions forbid it. So our code now
removes every account number from a letter that isn't the reader's own. An instruction to an AI is a wish. Code is a lock.

**A judge may ask**
- *Who checks what the AI writes?* The facts come from code: where the money is, and how much is frozen or gone. Someone who
  doesn't own the account only hears that we got the report. The wording itself is not checked by code, so a clumsy
  sentence is still possible.

---

## Step 14: The design as a picture that grows

**What we built**
A page at `/p` that explains the system one step at a time: one theft from start to end, what we do when something breaks,
which options we rejected, and what each tool is for. Each step shows the choices, the one we take, and why. The arrow keys
move it. It needs no sign-in and shows no case data.

**Why**
The diagrams in `docs/architecture.md` are complete, but too much to take in at once. They stay, for people who want the
details.

**What we rejected**
- *Slides:* the rules don't encourage them, and the real cases are the better show.
- *An animation library:* the styles that we already use can do it.
