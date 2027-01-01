# Blind test findings

The tester read the problem statement, the API docs, the bank documents, `docs/spec.md`, `tests/conftest.py` and this folder.
It did not open the application code, its database or its portal. It did see two things by accident: the
commit titles in `git log`, and some file names in `git status`.

How each case is done: first a **scout run** without our service (banks connected, every caller asked everything, records
read afterwards). Then the expectation is written down. Only then our service plays the same case.

## Findings (worst first)

None yet.

## Checked and right

- Event API (`test_event_api.py`, 20 checks): a missing or wrong key gives 401, a broken body gives a 4xx and the
  service lives on, the same event three times gives 200 each time, events out of order are accepted, answers are fast.
- `docs/spec.md` against the statement: no disagreement found in the sections about the run, banks, records and judging.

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
