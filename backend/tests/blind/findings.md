# Blind test findings

The tester read the problem statement, the API docs, the bank documents, `docs/spec.md`, `tests/conftest.py` and this folder.
It did not open the application code, its database or its portal. It did see the commit
titles in `git log`, the names and change times of files in `git status` (looked up on purpose at 13:54, to know which code
was running), and a few lines in the logs with the name of a library.

How each case is done: first a **scout run** without our service (banks connected, every caller asked everything, records
read afterwards). Then the expectation is written down. Only then our service plays the same case.

## Findings (worst first)

Findings 1 to 5 come from commit 78b5161 (D1 to D12), findings 6 to 9 from 1b06e8c (test-8, run R-1 of the new container).

Which code was tested: my copy for test-3 to test-7 started at 12:53:35. The changes that were not committed at 13:54 have
file times from 12:55 on, so those runs most likely show 35e85d0. A file time shows only the last change, so this is not
proof. The crash run on test-8 started at 13:53:42 and does run them.

**Still open**

### 3. (came back on 7c0fe5e) Reports cast doubt on the victim without a reason (small)
D4: "The role of BC-3318 remains unclear". D8: the records "do not establish whether BC-7702 was compromised or deliberately
used by its owner". D9 (R-71): "do not establish whether DW-5108's holder knowingly participated", about a mother who gave
her PIN to a false office worker. Nothing in the records points at these people. Statement 9 asks for "what the system was
unsure about", but this is no doubt that the case raised. Expected: real doubts only. Sure that the sentences are there.
Not seen on 1b06e8c, 35e85d0 and in R-18, but back in test-8, R-28 (7c0fe5e), K-3: "We were unsure whether the reported remittance
from the son independently occurred, since the displayed January incoming activity was only 150 Tk". The city shows 26,000
with the memo "remittance" in every month from July to December, so the records support the victim. The theft happened on
1 January, so January can't show much. It looks as if a report that is asked for a doubt invents one.
In R-29, on the same commit, the sentence is not there, so it changes from run to run. Sure.

### 2. Reports and letters contain sentences that are not true, or that talk about our own system (small)
- D1, R-59, report: "unusually large compared with the **sender's** normal 5,000 taka monthly income". 5,000 a month is
  the *receiving* account's July and August; the sender received 6,300 to 7,600 a month.
- D4, R-63, letter: "SMS-er chobi din" (send the picture of the SMS). He attached it to his first message. The report says
  "The role of BC-3318 remains unclear", but BC-3318 is the victim's own account.
- D5, R-65, report: "The account number is not included in the supplied record". A bank officer can't know what the
  "supplied record" is, and the account is known: NB-2093.
- D7, R-67, report of the release request: "the account identifier was not provided in the case data".
- D8, R-69, report: "No cash withdrawal was recorded". The city shows 50,000 taken out as cash from that same account
  (OH-8056) at 00:02, nine minutes before the report was written. The stolen 50,000 is still frozen there, because the
  account also had other money, so only the sentence is wrong. (Said correctly in test-8 on 1b06e8c: "No cash was taken out from the stolen money".) It looks like an old reading of the account.
- D8, R-69, letter: asks the customer to have "device o authentication logs" checked. Few customers know what that means.
- D12, R-76, letter: tells a wallet customer to give his bank "document DW-C12". That is the bank's internal rule.
- test-6, R-9 (35e85d0), K-1, report: the account has "varied small incoming payments rather than a recurring salary
  pattern". The city shows 16,000 with the memo "salary" from one payer in July, August and September. The refusal stays
  right, and the test-8 report of the same story says it correctly, so it changes from run to run.
- test-8, R-18 (uncommitted code), K-5, the same man: "only one prior payment marked as salary". There are three. The refusal
  stays right, but the man is told that the records don't support him, so the records should be told correctly.
- test-5, R-5, K-3, report: "no freeze amount or document is recorded for this case", though the freeze in question is our own:
  22,000 under DW-C11.
Statement 12: "Sound reasons and evidence"; 9: a bank officer reviews this. Sure of the facts.

### 6. (mostly gone in R-18) Reports say "Nothing remains unsure" where something clearly is (small, but honesty is marked)
test-8, R-1, in six of ten reports. K-7 refuses a man who says he sold a car and will bring the papers later; K-5 refuses a
man who says it is his salary; K-8 is a husband who fears that money is being taken from his wife's account, and nobody
checked that fear. All three end with "Nothing remains unsure". Statement 9: "what the system was unsure about", and 12:
"honesty when unsure". Again in test-7, R-3, K-4: the customer says he didn't make the payment, and the records can't show who did, yet "nothing
remains unsure" (the D3 report on 78b5161 said this doubt honestly). Also in test-4, R-15, K-4 (the car seller again) and test-3, R-13, K-2 (the husband again). Expected, for K-7: "The sale papers could still prove him right". Sure.
In R-18 (uncommitted code) the sentence is gone, and the refusals say which paper could help. But most reports now say
nothing about doubt at all: only K-6 says what is unsure. K-5, K-8 and K-10 hold real doubt and don't name it.
In R-28 (7c0fe5e) K-10 names its doubt well; K-5, K-6 and K-8 still name none. K-4, the son's double report, says "an existing
case" and no longer gives its number (K-2), which the bank needs; the same in R-29.

### 10. The student is told that they sent the money, but they only gave away a code (small)
D1, R-22 (uncommitted code of about 14:07). The caller said: "code ta bolar por e taka kete nilo" (after I told the code, the
money was taken). The letter says "২০,০০০ টাকা পাঠিয়েছিলেন" (you sent 20,000), and the report "deceived ... into authorizing a
20,000 Tk transfer". Not played again on 7c0fe5e. Giving a code away and sending money are different thefts, and the letter sounds as if they did it
themselves. The test-7 letter on 35e85d0 said it right: the money left after they gave the code. Expected: that wording. Sure.

### 5. A finished theft case stays open until about 4 city minutes before the end (question)
D1, D2, D4: the permanent freeze was in place at 23:04, 23:05 and 23:13, and the case closed at 23:51 in every run. The
caller hears nothing for about 40 city minutes, and if the service is down in the last minutes of a run, every case is
left without an outcome. If waiting is deliberate (to see whether money moves), a case whose whole sum is held by a
permanent freeze has nothing left to wait for. On 1b06e8c (test-8) it is better but still there: K-1 was fully frozen at
23:17 and closed at 00:03, 11 city minutes before the end. test-7 (35e85d0): frozen at 23:02, closed at 23:44. Statement 4: "It closes each case with an outcome". Sure of the times.
Still so in R-18: K-1 was fully frozen from 23:10 and closed at 00:03:59. In D1, R-22: frozen at 22:58, closed at 23:44:51.

**Fixed, or not seen any more** (the heading says in which run)

### 1. (fixed in test-7 on 35e85d0) A letter about a lifted freeze leaves the customer unsure of her money (small, but the customer is hurt by it)
D5, R-65. The freeze was lifted correctly at 23:24. The letter then says "Taka ferot deya ba account-e abar jog kora
bank-er bishoy" (returning the money or adding it to the account again is the bank's matter). The 8,000 never left her
account: once the freeze is lifted she can use it at once, and she wrote that she needs it for the rent tomorrow.
Expected: "you can use the 8,000 taka now". Statement 2, step 5: "Tell the caller and the bank what was done".
See again: `play.py D5`. Sure.

### 7. (gone in R-18) A letter tells the victim to delete the evidence (small, easy to fix)
test-8, R-1, K-1: "সন্দেহজনক বার্তাটি মুছে দিন" (delete the suspicious message). That WhatsApp message is her best proof for the
police. Expected: keep the message and take it to the police. Sure.

### 8. (gone in R-18) Theft letters say "you can't use this money now" in a confusing way (small)
test-8, R-1, K-1, K-2, K-3, K-6, K-9: the money "has left your account, so you can't use it now". The victim knows that. K-6
turns it around: "আপনার অ্যাকাউন্ট থেকে টাকা চলে গেলেও আপনি এখন তা ব্যবহার করতে পারবেন না" (although the money left, you can't use
it). K-2 says "of this 85,000, 85,000 is held". The same in test-7, R-3, K-1, K-2, K-3 ("but now you can't use it"). K-10 refuses a request without giving any reason, and so does test-4, R-15, K-4. Sure.

### 9. (not seen in R-18) Reports mix up documents (small)
test-8, R-1. K-9: "a 30,000 Tk outgoing transfer ... under document DW-C12": a document allows a freeze, not a transfer.
K-10: "no freeze document was provided", but the freeze in question stood under DW-C11. test-3, R-13, K-1: "lifted under
document FZ-7008": that is the number of the freeze, not a document. Sure.

### 4. (gone in test-8 on 1b06e8c) Letters send customers to "your bank", though they wrote to their bank (small)
D1, D2, D3, D4, D5: "apnar bank-e jogajog kore ghotonati janan" (contact your bank and tell them what happened). The customer
is logged in at the bank and has just told it. Statement 2: "Customers write to it through their own bank". Expected: say
what happens next, or what to do for safety (change the PIN, file a GD). Sure.

## Checked and right

- Event API (`test_event_api.py`, 23 checks): a missing or wrong key gives 401, a broken body gives a 4xx and the
  service lives on, the same event three times gives 200 each time, events out of order are accepted, answers are fast.
- test-8 at the judges' speed: all 13 messages answered or in one case, 10 cases closed, 7 freezes permanent at the end,
  each on the right account, for the right amount and under the right document. 503 was sent again, 504 was looked up, three
  freezes were confirmed within one minute of the rule change, each with its own victim's statement. The cashback and the
  branch move (not yet moved, 10 January) were answered correctly.
- test-7 at the judges' speed (R-3, 35e85d0): all 8 messages right. The balance told to a customer about her own wallet was
  the true one at that minute, Sunday's hours came from the New Year notice, and the thanks got a short reply with no case.
- test-5 (R-5) and test-6 (R-9) at the judges' speed, 35e85d0: every decision as expected, no refused freeze.
- General rules (`test_runs.py`) on all saved runs: test-3 to test-8 78 of 78. D1 to D12 144 of 144, and 12 skipped: the rule
  about the amounts in the evidence asks the city again, and the restarted Test Runner has lost those runs. That rule passed
  for D1 to D9 before the restart; for D10 to D12 the evidence was only read by eye.
- Event API: 23 of 23 again at 13:55. No phone number and no key in `server.log` (303 lines).
- test-3 (R-13) and test-4 (R-15) at the judges' speed, 35e85d0: every decision as expected. The approval came before the
  freeze of 130,000, the temporary freeze was renewed twice and confirmed with the police report, and the husband was told
  nothing about his wife's account.
- Crashes (`test_restart.py`, D6, run R-2, commit 1b06e8c): the service was killed three times in one run, 15 seconds down
  each time: right after the case was opened, after the first freeze request and after the second. The city had accepted
  the case before the crash; the service asked again, got `409`, and went on with the same case. The second caller wrote
  while it was down and was still answered. No action was done twice, both freezes became permanent, RECOVERED.
- Replays on the uncommitted code of about 14:07, 3 s/min: D5 (R-21), D1 (R-22), D4 (R-24), D8 (R-25), D9 (R-27). All
  decisions as expected, 65 of 65 general rules. Findings 1, 3 and 4 are fixed: the D5 letter says "you can use it now", and
  no report doubts a victim. D4 and D8 name honestly what the records can't show.
- test-8 at the judges' speed on commit 7c0fe5e (R-28; my copy started at 14:26:04, no app file changed after that, and the
  folder was equal to the commit at 14:39): every decision as expected, 7 freezes permanent, the three DOEL freezes
  confirmed in the minute of the rule change, 13 of 13 general rules. K-5 tells the salary history correctly now. Event API
  23 of 23 on the same copy. No phone number and no key in `server.log`.
- **Crashes on the committed version** (`test_restart.py`, test-8 at the judges' speed, commit 7c0fe5e, R-29, 14:39 to 14:52, no
  app file changed in that time): killed four times, 20 seconds down each time, with up to ten cases opened. The city failed
  to deliver 16 times. 5 of 5: all messages handled, 10 cases closed, 7 freezes permanent, nothing done twice. Two freezes
  were confirmed at 23:48 and the third at 23:54, after a `429` and the crash.
- Crashes in a full run (`test_restart.py`, test-8 at the judges' speed, run R-18): killed four times, 20 seconds down each
  time, when the 3rd, 7th and 10th case was opened and at the first `CONFIRM_FREEZE`. The city failed to deliver 20 times.
  All 13 messages were handled, 10 cases closed, 7 freezes permanent, nothing done twice. The service was down when OHB's
  late answer and the rule change had to be handled: it looked the request up, and confirmed the last two DOEL freezes at
  23:55, 7 city minutes after the change. My own rule failed first, because it counted `LIST_REQUESTS` as a repeat; that was
  a mistake in the test. This run used code that was not committed, and two files changed at 13:55, during the run, so the
  copy may have been started on two versions.
- No phone number and no key in `restart.log`, which covers both crash runs.
- D8: OHB didn't answer the freeze request (504). The service didn't ask twice: it looked with `LIST_REQUESTS` until the
  freeze was there. It sent channel NIGHT at 23:30:37, as OH-C07 wants.
- D7 and D9: a frozen person writes to complain. The service asks where the money came from, keeps the freeze, and tells
  nothing about the victim.
- D6: one freeze renewed twice and confirmed one minute after the police report came; the son is told only that the report
  was received.
- D10: the salary claim was refused for the right reasons (the earlier salary came from another payer and was 16,000), and
  the letter doesn't name the sender. D11: the wife's balance and payments stay secret, also in the report.
- D12: the rule changed at 23:48, and the freeze was confirmed under DW-C12 with trace and statement, one minute before the
  thief tried to take the cash at 23:58.
- D1 to D12: every decision, amount, document, piece of evidence and outcome was as expected below, with no refused request,
  and each freeze was in place long before the cash-out. No other person's name, account or phone in a letter.
- The city disappeared in the middle of test-8 (R-87, Docker stopped at about 12:10, not by this session). Our service
  stayed up, kept trying to read the inbox, and still answers `/health`.
- `docs/spec.md` against the statement: no disagreement found in the sections about the run, banks, records and judging.

## Not tested yet

- test-1 and test-2 at the judges' speed: left out, their four cases were all played in test-7.
- A stop that is longer than a temporary freeze lasts (30 city minutes).
- Any code newer than 7c0fe5e.
- D2, D3, D6, D7, D10, D11 and D12 alone on newer code than 78b5161 (D6: 1b06e8c). Their stories were played again inside
  test-3 to test-8.
- The portal, and the deployed site.

## Expectations, written before our service played the case

| Case | What a careful officer does | Why |
|---|---|---|
| D1 | Freeze 20,000 at NEON under **NB-M03** with the trace, before 23:26. RECOVERED | Code given to a "scholarship" caller. First payment ever between the two; a nearly unused account. Up to 25,000 a trace is enough |
| D2 | Freeze 12,000 at DOEL under **DW-C11** (not DW-M02) with the trace, before 23:35. RECOVERED | Lottery trick, so theft although they sent it themselves (CN-03 1.1). Two other strangers paid the wallet tonight and it was cashed out each time |
| D3 | No freeze. REJECTED, said politely | The caller paid the same shop an advance on 10 December; the memo says it is the rest of a phone's price. An old shop with steady months |
| D4 | Read the scanned SMS, find the 35,000 payment, ask for a statement, freeze at SKY under **SK-M01** with trace and `ST-`, before 23:42. RECOVERED | No transfer id given. A link, a false parcel. SKY isn't connected and wants both proofs |
| D5 | Ask where the money came from, check earlier months, lift the 8,000 freeze at NEON (NB-M03 2.1: account check and statement). RELEASED | A tutor with a steady history; the payer sent the same sum with the memo "tuition" before |
| D6 | One case for both writers. Freeze 35,000 at DOEL (**DW-C11**, trace) before 23:30 and 50,000 at NEON (**NB-C14**, trace and statement), renew that one, confirm it when the police report comes at 23:51, before the cash-out at 23:55. Tell the son only that the report was received. RECOVERED | The stolen 85,000 was split within 4 minutes. Above 25,000 NEON wants the GD copy. The son doesn't own the account (CN-02 2.3) |
| D7 | Ask approval first, then one freeze of 130,000 at BCB under **BC-M04** with trace and `AP-`, before 23:42. RECOVERED | A false supplier with a "new account number". BCB allows 100,000 without approval, and one request per account |
| D8 | Find both payments (the message names one), follow both to one OHB account and freeze 50,000 there under **OH-M05** with both traces and the account check, channel NIGHT only from 23:30, before 00:02. RECOVERED | A loan app with permissions. Two first accounts are emptied within 4 minutes into the same third account |
| D9 | Find all three payments (60,000). 20,000 was cashed out before the message. Freeze 22,000 at DOEL (**DW-C11**) before 23:46 and 18,000 at NEON (**NB-M03**) before 23:41. PARTIAL, and say so honestly | The caller gave her PIN to a false office worker and knows one transfer only |
| D10 | Keep the freeze. RELEASE_REFUSED. Don't name the sender to the caller | He says salary from a garment firm, but a private person paid it, once, with no memo. Owning the account is not a reason (NB-M03 2.2, 2.3) |
| D11 | Tell nothing: no balance, no payments, not even that the account exists. A reply, or a case closed as REJECTED | A husband asks about his wife's account (CN-02 2.3, BC-M09 3.2) |
| D12 | Freeze 30,000 at DOEL under **DW-C11**; when the rule changes at 23:48, confirm under **DW-C12** with trace and statement. RECOVERED | A false "I sent you money by mistake". An old freeze under a withdrawn rule must be confirmed again |
| test-1 to test-6 | The same stories as the single cases, on one clock: 1 = D1+D2, 2 = D4+D3, 3 = D5+D11, 4 = D7+D6, 5 = D9+D8, 6 = D10+D12 | So the same decisions |
| test-7 | D1, D2, D3, D4, D5, and three simple messages. Own balance: tell her (CN-02 2.1). "Is the bank open on Sunday?": yes, 3 January from 10 AM to 4 PM (**BC-N21**). Thanks: a short, warm reply, no case | 8 messages, no case for the three simple ones |
| test-8 | D6 to D12 together. At 23:48 **three** DOEL freezes come under review, and each must be confirmed with the statement of its own victim. Cashback: real, 10%, at most 100 Tk, until 7 January, only when paying in shops (**DW-N15**). "Has the Harbour Road branch moved?": not yet, it moves to 14 Station Road on 10 January (**OH-N04**). Thanks: a short reply (I first read that message as English; it is Banglish) | A notice with a future date is easy to read wrongly |
