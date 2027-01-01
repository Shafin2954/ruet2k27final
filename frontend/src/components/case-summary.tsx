import type { ReactNode } from 'react'
import { BANKS, cityClock, inPlainWords, minutesBetween, taka } from '@/lib/format'
import type { CaseDetail, Step } from '@/lib/types'
import { cn } from '@/lib/utils'

/** The whole case in ten seconds: what happened, what we did, and why. */
export function CaseSummary({ item }: { item: CaseDetail }) {
  const decides = item.outcome === 'DUPLICATE' ? 'LINK' : 'JUDGE'
  const judgement = item.steps.findLast((step) => step.kind === decides)
  return (
    <section className="grid gap-px overflow-hidden rounded-xl border bg-border md:grid-cols-2">
      <Answer question="What happened">
        <p>{judgement ? judgement.title : 'We are still finding out.'}</p>
        {item.stolen_amount !== null && <Detail>{taka(item.stolen_amount)} was taken from the customer.</Detail>}
      </Answer>
      <Answer question="What we did">
        <p>{whatWeDid(item)}</p>
        <Detail>{howFast(item.steps)}</Detail>
        {item.freezes.map((freeze) => (
          <Detail key={freeze.freeze_id}>
            {taka(freeze.amount)} at {BANKS[freeze.bank] ?? freeze.bank}, account {freeze.account_id}
          </Detail>
        ))}
      </Answer>
      <Answer question="Why" wide>
        <p className="max-w-[80ch] font-normal">{judgement?.reason ? inPlainWords(judgement.reason) : 'No decision yet.'}</p>
      </Answer>
    </section>
  )
}

function Answer({ question, wide, children }: { question: string; wide?: boolean; children: ReactNode }) {
  return (
    <div className={cn('bg-card p-5', wide && 'md:col-span-2')}>
      <h2 className="text-sm text-muted-foreground">{question}</h2>
      <div className="mt-2 space-y-1.5 text-base font-medium text-pretty">{children}</div>
    </div>
  )
}

function Detail({ children }: { children: ReactNode }) {
  return children ? <p className="text-sm font-normal text-muted-foreground">{children}</p> : null
}

function whatWeDid(item: CaseDetail): string {
  const frozen = taka(item.frozen_amount)
  switch (item.outcome) {
    case 'RECOVERED':
      return `Froze all of it: ${frozen}.`
    case 'PARTIAL':
      return `Froze ${frozen}. The rest was already gone.`
    case 'LOST':
      return 'The money was gone before we could freeze it.'
    case 'REJECTED':
      return 'Froze nothing, and told the customer.'
    case 'DUPLICATE':
      return 'Joined it to the case of the same theft.'
    case 'RELEASED':
      return `Lifted the freeze of ${frozen}.`
    case 'RELEASE_REFUSED':
      return `Kept the freeze of ${frozen}.`
    default:
      return item.frozen_amount ? `Froze ${frozen} so far.` : 'Nothing is frozen yet.'
  }
}

function howFast(steps: Step[]): string | null {
  const start = steps.find((step) => step.city_time)?.city_time
  const frozen = steps.find((step) => step.kind === 'FROZEN')?.city_time
  if (!start || !frozen) return null
  return `First freeze at ${cityClock(frozen)}, ${minutesBetween(start, frozen)} minutes after we read the message.`
}
