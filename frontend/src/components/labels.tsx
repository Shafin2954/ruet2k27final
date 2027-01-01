import { Link } from 'react-router-dom'
import { Badge } from '@/components/ui/badge'
import { words } from '@/lib/format'
import { cn } from '@/lib/utils'

const TONES = {
  good: 'bg-good/12 text-good',
  bad: 'bg-destructive/10 text-destructive',
  warn: 'bg-gold/20 text-gold-ink',
  calm: 'bg-muted text-muted-foreground',
} as const

type Tone = keyof typeof TONES

const OUTCOMES: Record<string, [string, Tone]> = {
  RECOVERED: ['All frozen', 'good'],
  PARTIAL: ['Part frozen', 'warn'],
  LOST: ['Lost', 'bad'],
  REJECTED: ['Turned down', 'calm'],
  DUPLICATE: ['Duplicate', 'calm'],
  RELEASED: ['Freeze lifted', 'good'],
  RELEASE_REFUSED: ['Freeze stays', 'calm'],
}

const STATES: Record<string, Tone> = {
  ACTIVE: 'good',
  APPROVED: 'good',
  IN_FORCE: 'good',
  RUNNING: 'good',
  UNDER_REVIEW: 'warn',
  PENDING: 'warn',
  STARTING: 'warn',
  TEMPORARY: 'warn',
  NOT_YET: 'warn',
  LAPSED: 'bad',
  SUSPENDED: 'bad',
  NOT_VALID: 'bad',
}

export function Tag({ tone, children }: { tone: Tone; children: React.ReactNode }) {
  return <Badge className={cn('font-medium', TONES[tone])}>{children}</Badge>
}

export function OutcomeTag({ outcome }: { outcome: string | null }) {
  if (!outcome) return <Tag tone="warn">In progress</Tag>
  const [label, tone] = OUTCOMES[outcome] ?? [words(outcome), 'calm']
  return <Tag tone={tone}>{label}</Tag>
}

export function StateTag({ state }: { state: string }) {
  return <Tag tone={STATES[state] ?? 'calm'}>{words(state)}</Tag>
}

export function BankTag({ bank }: { bank: string }) {
  return (
    <span className="rounded border px-1.5 py-0.5 font-mono text-[11px] text-muted-foreground">
      {bank}
    </span>
  )
}

/** Opens the bank's rule that a step or a freeze rests on. */
export function DocumentLink({ id }: { id: string }) {
  return (
    <Link
      to={`/documents?open=${encodeURIComponent(id)}`}
      className="font-medium text-foreground underline decoration-gold decoration-2 underline-offset-2"
    >
      {id}
    </Link>
  )
}
