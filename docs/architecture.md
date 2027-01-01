# How Golden Hour works

## 1. The parts
One always-on process does everything. The city pushes events to it, and it calls the city back.

```mermaid
flowchart LR
  subgraph city[Byte City]
    EV[Evaluator or Test Runner]
  end
  subgraph render[Render, one process]
    API["Event API<br/>check key, save, answer 200"]
    ENG["Case engine<br/>durable workflows (DBOS)"]
    RULES["Rule library<br/>documents → playbooks"]
    PORTAL["Portal API<br/>who may see what"]
    SITE["Website<br/>React"]
  end
  subgraph supabase[Supabase, Singapore]
    DB[("Postgres<br/>events, cases, steps,<br/>freezes, AI costs, workflows")]
    AUTH[Auth]
  end
  subgraph ai[AI models, tried in this order]
    M1[gpt-5.6-luna] --> M2[gpt-5.6-terra to judge, gpt-5.4-mini for the rest] --> M3[gemini-3.5-flash-lite]
  end
  EV -- events --> API --> DB
  DB --> ENG
  ENG -- look-ups and actions --> EV
  ENG --> RULES
  ENG --> ai
  RULES --> ai
  ENG --> DB
  PORTAL --> DB
  SITE --> PORTAL
  SITE -- sign in --> AUTH
```

## 2. One theft, from message to closed case
**The AI proposes, code disposes.** The AI reads and judges. Code follows the money, checks the bank's rule and sends the
request, so an invented document or amount can't reach a bank.

```mermaid
flowchart TD
  M[Customer message] --> R{"AI: what is it?"}
  R -- question, thanks --> A["Answer from documents and notices<br/>no case"]
  R -- asks about another's account --> I["Full check: code + recent activity"]
  R -- wants money back --> L["Compare the explanation with the records<br/>release or refuse"]
  R -- theft --> D{"Same theft already open?"}
  D -- yes --> J[Join or close as DUPLICATE]
  D -- no --> T["Code: follow the money across banks"]
  T --> Q["Ask the caller how it happened"]
  T --> V{"AI: stolen? who is a criminal?"}
  V -- not shown --> X[REJECTED, with the reason]
  V -- stolen --> W{"Code: signs of an innocent receiver?"}
  W -- yes --> N[Don't freeze this account]
  W -- no --> P["Code: pick the bank's rule,<br/>evidence, amount, channel"]
  P -- rule not met yet --> G["Get approval, statement or police report"] --> P
  P -- rule met --> F[Ask the bank for a freeze]
  F --> K["Renew, confirm, react to new rules<br/>until the run is nearly over"]
  K --> C["RECOVERED, PARTIAL or LOST<br/>letter to the caller, report to the bank"]
```

## 3. When something breaks

```mermaid
sequenceDiagram
  participant C as City
  participant B as Backend
  participant D as Database
  C->>B: event n
  B->>D: save (run, n) once
  B-->>C: 200
  B->>D: each finished step
  Note over B: killed
  C--xB: event n+1
  Note over B: starts again
  B->>D: which workflows are unfinished?
  B->>C: inbox after n
  C-->>B: what we missed
  Note over B: carry on after the last finished step
```

| What goes wrong | What we do |
|---|---|
| The database hiccups | Every step is tried up to five times; a case that still stops is shown to the admin |
| A bank document can't be read | It is reported and fetched again until all are there; cases wait for it for up to 30 seconds |
| A bank says our document isn't valid | We look for newer documents, and never cite that one again for this account |
| The same event comes twice | The database keeps one row for each run and number |
| We are killed mid-run | DBOS continues each case after its last finished step; the inbox gives us what we missed |
| Two copies overlap during a restart | The newest takes over the work of every older one, and looks again every 5 seconds |
| A bank doesn't answer a freeze request | It may have worked. We read the bank's own list until we know, and only then ask again |
| A bank refuses | Its answer beats our reading: we drop that document, or change the channel |
| A temporary freeze may end early | We renew after a quarter of the written time, and freeze again if it lapsed |
| A bank changes a rule | We read the new document and confirm the freezes again under it |
| The AI model fails or is slow | The next model takes over. With none left, simple rules decide and the case is marked unsure |
| Two runs at once, same id | Everything belongs to one run row: server plus run id |
| We were wrong | The freeze can be released, and an officer's correction is read by later judgements |

## 4. Who may see what
| | Not approved or suspended | Bank officer | Admin |
|---|---|---|---|
| Cases | nothing | those that concern their bank | all |
| Freezes and balances | nothing | at their bank | all |
| Customer's text | nothing | written to their bank | all |
| Bank documents | nothing | their bank's and the city's | all |
| Notices | nothing | their bank's | all |
| AI costs | nothing | their cases | all |

The server checks this on every request, in `backend/app/portal/access.py`.
