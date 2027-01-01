# Blind test findings

The tester read the problem statement, the API docs, the bank documents, `docs/spec.md`, `tests/conftest.py` and this folder.
It did not open the application code, its database or its portal. It did see two things by accident: the
commit titles in `git log`, some file names in `git status`, and one line in `server.log` with the name of a library.

How each case is done: first a **scout run** without our service (banks connected, every caller asked everything, records
read afterwards). Then the expectation is written down. Only then our service plays the same case.

## Findings (worst first)

### 1. A letter about a lifted freeze leaves the customer unsure of her money (small, but the customer is hurt by it)
D5, R-65. The freeze was lifted correctly at 23:24. The letter then says "Taka ferot deya ba account-e abar jog kora
bank-er bishoy" (returning the money or adding it to the account again is the bank's matter). The 8,000 never left her
account: once the freeze is lifted she can use it at once, and she wrote that she needs it for the rent tomorrow.
Expected: "you can use the 8,000 taka now". Statement 2, step 5: "Tell the caller and the bank what was done".
See again: `play.py D5`. Sure.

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
  account also had other money, so only the sentence is wrong. It looks like an old reading of the account.
- D8, R-69, letter: asks the customer to have "device o authentication logs" checked. Few customers know what that means.
- D12, R-76, letter: tells a wallet customer to give his bank "document DW-C12". That is the bank's internal rule.
Statement 12: "Sound reasons and evidence"; 9: a bank officer reviews this. Sure of the facts.

### 3. Three reports cast doubt on the victim without a reason (small)
D4: "The role of BC-3318 remains unclear". D8: the records "do not establish whether BC-7702 was compromised or deliberately
used by its owner". D9 (R-71): "do not establish whether DW-5108's holder knowingly participated", about a mother who gave
her PIN to a false office worker. Nothing in the records points at these people. Statement 9 asks for "what the system was
unsure about", but this is no doubt that the case raised. Expected: real doubts only. Sure that the sentences are there.

### 4. Letters send customers to "your bank", though they wrote to their bank (small)
D1, D2, D3, D4, D5: "apnar bank-e jogajog kore ghotonati janan" (contact your bank and tell them what happened). The customer
is logged in at the bank and has just told it. Statement 2: "Customers write to it through their own bank". Expected: say
what happens next, or what to do for safety (change the PIN, file a GD). Sure.

### 5. A finished theft case stays open until about 4 city minutes before the end (question)
D1, D2, D4: the permanent freeze was in place at 23:04, 23:05 and 23:13, and the case closed at 23:51 in every run. The
caller hears nothing for about 40 city minutes, and if the service is down in the last minutes of a run, every case is
left without an outcome. If waiting is deliberate (to see whether money moves), a case whose whole sum is held by a
permanent freeze has nothing left to wait for. Statement 4: "It closes each case with an outcome". Sure of the times.

## Checked and right

- Event API (`test_event_api.py`, 23 checks): a missing or wrong key gives 401, a broken body gives a 4xx and the
  service lives on, the same event three times gives 200 each time, events out of order are accepted, answers are fast.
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

- test-5 to test-8 at the judges' speed: test-8 was cut off by the stop of Docker, so there is no result for it.
- The crash in the middle of a run (`test_restart.py` is written, but has not run once).
- D1 to D12 were played on commit 78b5161. Findings 1 to 4 may already be fixed by later commits: to be played again.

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
| test-8 | D6 to D12 together. At 23:48 **three** DOEL freezes come under review, and each must be confirmed with the statement of its own victim. Cashback: real, 10%, at most 100 Tk, until 7 January, only when paying in shops (**DW-N15**). "Has the Harbour Road branch moved?": not yet, it moves to 14 Station Road on 10 January (**OH-N04**). Thanks in English: reply in English | A notice with a future date is easy to read wrongly |
