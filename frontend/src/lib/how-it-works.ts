/** The words of the "How it works" page. Every line must be true of the code: judges can ask about any of them. */

export type Actor = 'Customer' | 'AI' | 'Code' | 'Bank' | 'Problem' | 'Tool'

export interface Choice {
  label: string
  chosen?: boolean
}

export interface Step {
  name: string // two or three words, for the picture
  actor: Actor
  says: string // one sentence, large
  choices: Choice[]
  why: string
}

export interface Scene {
  title: string
  choicesTitle: string
  connected: boolean // one step leads to the next
  steps: Step[]
}

export const SCENES: Scene[] = [
  {
    title: 'One theft, step by step',
    choicesTitle: 'What it can be',
    connected: true,
    steps: [
      {
        name: 'A message',
        actor: 'Customer',
        says: '“My 50,000 taka is gone!” We save it first, and start working after that.',
        choices: [],
        why: 'The city waits only 5 seconds for an answer, and AI can be slower. A saved message also survives a crash.',
      },
      {
        name: 'Understand',
        actor: 'AI',
        says: 'What does this person want?',
        choices: [
          { label: 'Money was stolen', chosen: true },
          { label: 'Wants frozen money back' },
          { label: 'Asks about someone’s account' },
          { label: 'Just a question' },
        ],
        why: 'People write in Bangla, Banglish and English, in a panic, with files. The AI fills in a fixed form. It can’t start any action.',
      },
      {
        name: 'Follow the money',
        actor: 'Code',
        says: 'From account to account, and from bank to bank, until it stops.',
        choices: [
          { label: 'Still in an account', chosen: true },
          { label: 'Moved on: keep following' },
          { label: 'Taken out as cash' },
        ],
        why: 'Bank records can’t be talked into a story. Adding up amounts is work for code, not for an AI.',
      },
      {
        name: 'Judge',
        actor: 'AI',
        says: 'Does the story match the records?',
        choices: [
          { label: 'Stolen', chosen: true },
          { label: 'A dispute, not a theft' },
          { label: 'The records don’t show it' },
        ],
        why: 'We act from 88% certainty. Below that, we wait for the customer’s story and judge again. A wrong freeze hurts someone.',
      },
      {
        name: 'Protect the innocent',
        actor: 'Code',
        says: 'Could this account belong to an honest person?',
        choices: [
          { label: 'No sign of that: go on', chosen: true },
          { label: 'The customer paid them before: no freeze' },
          { label: 'An established shop, a normal amount: no freeze' },
        ],
        why: 'A wrong freeze hurts someone. So code can say no, even when the AI is very sure.',
      },
      {
        name: 'The bank’s rule',
        actor: 'Code',
        says: 'What does this bank need before it freezes money?',
        choices: [
          { label: 'We have everything', chosen: true },
          { label: 'Ask for a police report' },
          { label: 'Get the bank’s approval' },
          { label: 'Start with a temporary freeze' },
        ],
        why: 'Each bank has its own rules. The AI has read them beforehand, and code only accepts a document that is valid today.',
      },
      {
        name: 'Freeze',
        actor: 'Bank',
        says: 'The bank locks the stolen amount, and nothing more.',
        choices: [
          { label: 'Frozen', chosen: true },
          { label: 'Refused: fix the reason, ask again' },
          { label: 'No answer: check the bank’s list' },
        ],
        why: 'The account may hold other money too, and that stays usable.',
      },
      {
        name: 'Watch and close',
        actor: 'Code',
        says: 'Keep the freeze alive, then tell the customer and the bank.',
        choices: [
          { label: 'All of it saved', chosen: true },
          { label: 'Part of it saved' },
          { label: 'Too late' },
        ],
        why: 'Closing is final, and a bank can change its rules during the night. So we close near the end, not at the first freeze.',
      },
    ],
  },
  {
    title: 'When something breaks',
    choicesTitle: 'What we could do',
    connected: false,
    steps: [
      {
        name: 'Same event twice',
        actor: 'Problem',
        says: 'The city sends the same event again.',
        choices: [{ label: 'Work on it twice' }, { label: 'Keep one, by its run and number', chosen: true }],
        why: 'The database refuses a second copy, so it can’t be forgotten in the code.',
      },
      {
        name: 'One theft, many callers',
        actor: 'Problem',
        says: 'A mother and her son both report the same theft.',
        choices: [{ label: 'Freeze the money twice' }, { label: 'Link them to one theft', chosen: true }],
        why: 'The son only hears that we got his report. The account isn’t his, so we tell him nothing about it.',
      },
      {
        name: 'No answer',
        actor: 'Problem',
        says: 'A bank doesn’t answer our freeze request.',
        choices: [
          { label: 'Ask again at once' },
          { label: 'Give up' },
          { label: 'Look at the bank’s own list first', chosen: true },
        ],
        why: 'The request may have worked. Asking again blindly could freeze the money twice.',
      },
      {
        name: 'We are switched off',
        actor: 'Problem',
        says: 'Our server stops in the middle of a run.',
        choices: [{ label: 'Start every case again' }, { label: 'Go on after the last finished step', chosen: true }],
        why: 'Each finished step is saved. We pulled the plug twice during a practice run, and every case still ended right.',
      },
      {
        name: 'A new rule',
        actor: 'Problem',
        says: 'A bank changes its rules in the middle of the night.',
        choices: [{ label: 'Trust the old freeze' }, { label: 'Read the new rule and confirm again', chosen: true }],
        why: 'A freeze made under the old rule may need to be confirmed again, or it can end.',
      },
      {
        name: 'The AI is down',
        actor: 'Problem',
        says: 'A model fails or is too slow.',
        choices: [{ label: 'Wait for it' }, { label: 'Use the next model', chosen: true }, { label: 'None left: simple rules, marked unsure' }],
        why: 'We have three models from two companies, so one company’s bad day doesn’t stop us.',
      },
      {
        name: 'We were wrong',
        actor: 'Problem',
        says: 'An honest person’s money is frozen.',
        choices: [{ label: 'Trust whoever complains' }, { label: 'Compare the story with the records', chosen: true }],
        why: 'If the records agree, we lift the freeze. A bank officer can also correct a decision, and later cases use that lesson.',
      },
    ],
  },
  {
    title: 'Our engineering decisions',
    choicesTitle: 'Our options',
    connected: false,
    steps: [
      {
        name: 'Who decides?',
        actor: 'Code',
        says: 'The AI gives an opinion. Code decides what is allowed.',
        choices: [{ label: 'One AI agent does everything' }, { label: 'AI and code share the work', chosen: true }],
        why: 'One agent is hard to test, and one wrong sentence could freeze a family’s money.',
      },
      {
        name: 'Which signs?',
        actor: 'Code',
        says: 'We took the warning signs from the city’s own notice, then added what bank records can show.',
        choices: [{ label: 'Let the AI guess what looks odd' }, { label: 'One list of signs, worked out by code', chosen: true }],
        why: 'The notice names three: money leaves fast, an account is suddenly busy, strangers pay on one night. We added a new SIM, a shared phone, and signs of honesty. One sign never decides.',
      },
      {
        name: 'Where are the rules?',
        actor: 'Code',
        says: 'We read the banks’ rules from their own documents.',
        choices: [{ label: 'Write the rules into our code' }, { label: 'Read the documents', chosen: true }],
        why: 'Banks change their rules, even during the night. Then we read the new document, and our code stays the same.',
      },
      {
        name: 'The checklist',
        actor: 'AI',
        says: 'The AI turns a bank’s documents into one checklist. Code checks it.',
        choices: [{ label: 'Search the documents again for every case' }, { label: 'Read once, then reuse the checklist', chosen: true }],
        why: 'It lists the papers needed, the limits, and how long a freeze lasts. Code throws out anything from a document that isn’t valid today. A new document means a new checklist.',
      },
      {
        name: 'When to close?',
        actor: 'Code',
        says: 'We keep a case open while the freeze can still change.',
        choices: [{ label: 'Close at the first freeze' }, { label: 'Watch, and close near the end', chosen: true }],
        why: 'Closing is final. A closed case can’t confirm a freeze again after a rule change.',
      },
      {
        name: 'Where does it run?',
        actor: 'Code',
        says: 'One program that is always on.',
        choices: [{ label: 'Serverless functions' }, { label: 'One server that stays awake', chosen: true }],
        why: 'A run lasts about 11 minutes, and work goes on between the messages.',
      },
      {
        name: 'Which AI?',
        actor: 'AI',
        says: 'A small, cheap model does the work.',
        choices: [{ label: 'The biggest model' }, { label: 'A small one that passes our tests', chosen: true }],
        why: 'Fifteen practice cases cost about 6 cents in total. Each case shows its own cost.',
      },
    ],
  },
  {
    title: 'The tools',
    choicesTitle: 'Why this one',
    connected: false,
    steps: [
      {
        name: 'Render',
        actor: 'Tool',
        says: 'The computer on the internet where our program runs.',
        choices: [{ label: 'Always on' }, { label: 'Restarts us after a crash' }],
        why: 'We rejected Vercel: it runs code only while a request is open, and our work goes on after the answer.',
      },
      {
        name: 'Supabase',
        actor: 'Tool',
        says: 'The notebook. It keeps every case, step and freeze, and checks passwords.',
        choices: [{ label: 'Postgres database' }, { label: 'Ready-made sign-in' }],
        why: 'The records must still be there after a restart. We rejected writing our own login, because passwords are easy to get wrong.',
      },
      {
        name: 'DBOS',
        actor: 'Tool',
        says: 'The save points, like in a game. After a crash, each case goes on from the last one.',
        choices: [{ label: 'Saves each finished step' }, { label: 'Uses the database we have' }],
        why: 'We rejected writing our own save points: this library exists and is tested.',
      },
      {
        name: 'OpenAI and Gemini',
        actor: 'Tool',
        says: 'The readers. They understand messages, scans and bank documents.',
        choices: [{ label: 'Good at Bangla and scans' }, { label: 'Two companies, in case one fails' }],
        why: 'Each answer must fit a fixed form, so the AI can’t invent a new kind of action.',
      },
      {
        name: 'FastAPI',
        actor: 'Tool',
        says: 'The front desk. It takes events from the city and serves the website’s data.',
        choices: [{ label: 'Answers fast, works later' }, { label: 'Checks every request' }],
        why: 'Python has the best tools for AI and for PDFs, and one program is easier to keep alive than two.',
      },
      {
        name: 'React',
        actor: 'Tool',
        says: 'The website that officers and admins see, including this page.',
        choices: [{ label: 'Updates while cases move' }, { label: 'Ready-made parts' }],
        why: 'Hiding a button protects nothing. The server decides who may see what, not the page.',
      },
    ],
  },
]
