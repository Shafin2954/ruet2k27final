import {
  Check,
  Eye,
  FileSearch,
  Gavel,
  GraduationCap,
  Link2,
  MessageCircleQuestion,
  MessageSquareText,
  Scale,
  Snowflake,
  TriangleAlert,
  type LucideIcon,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { BankTag } from '@/components/labels'
import { cityClock } from '@/lib/format'
import type { Step } from '@/lib/types'
import { cn } from '@/lib/utils'

const ICONS: Record<string, LucideIcon> = {
  UNDERSTOOD: MessageSquareText,
  ASK: MessageCircleQuestion,
  ANSWER: MessageSquareText,
  READ: FileSearch,
  JUDGE: Scale,
  LESSON: GraduationCap,
  REQUEST: Snowflake,
  FROZEN: Snowflake,
  CONFIRM: Gavel,
  CONFIRMED: Check,
  RELEASED: Check,
  CLOSE: Check,
  LINK: Link2,
}

const MAIN_MOMENTS = new Set(['LESSON', 'JUDGE', 'FROZEN', 'CONFIRMED', 'RELEASED', 'CLOSE'])

/** Every step of a case, with the reason, the documents and the evidence behind it. */
export function Timeline({ steps }: { steps: Step[] }) {
  return (
    <ol className="relative space-y-6 before:absolute before:inset-y-3 before:left-[4.45rem] before:w-px before:bg-border">
      {steps.map((step) => {
        const Icon = step.ok ? (ICONS[step.kind] ?? Eye) : TriangleAlert
        return (
          <li key={step.id} className="relative grid grid-cols-[2.75rem_1.75rem_1fr] gap-x-3">
            <time className="pt-1 text-right font-mono text-xs text-muted-foreground">
              {cityClock(step.city_time)}
            </time>
            <span
              className={cn(
                'z-10 grid size-7 place-items-center rounded-full border bg-card text-muted-foreground',
                step.ok && MAIN_MOMENTS.has(step.kind) && 'border-ink bg-ink text-gold',
                !step.ok && 'border-destructive/40 text-destructive',
              )}
            >
              <Icon className="size-3.5" aria-hidden />
            </span>
            <div className="min-w-0 pt-0.5">
              <p className="text-sm font-medium">{step.title}</p>
              {step.reason && (
                <p className="mt-1 max-w-[70ch] text-sm whitespace-pre-line text-muted-foreground">
                  {step.reason}
                </p>
              )}
              {step.doubt && (
                <p className="mt-2 max-w-[70ch] rounded-lg bg-gold/15 px-3 py-2 text-sm text-gold-ink">
                  <span className="font-medium">Not certain: </span>
                  {step.doubt}
                </p>
              )}
              <Sources step={step} />
            </div>
          </li>
        )
      })}
    </ol>
  )
}

function Sources({ step }: { step: Step }) {
  if (!step.bank && !step.documents.length && !step.evidence.length) return null
  return (
    <p className="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
      {step.bank && <BankTag bank={step.bank} />}
      {step.documents.map((id) =>
        id.startsWith('NOTICE') ? (
          <span key={id}>{id}</span>
        ) : (
          <Link
            key={id}
            to={`/documents?open=${encodeURIComponent(id)}`}
            className="font-medium text-foreground underline decoration-gold decoration-2 underline-offset-2"
          >
            {id}
          </Link>
        ),
      )}
      {step.evidence.length > 0 && <span className="font-mono">{step.evidence.join('  ')}</span>}
    </p>
  )
}
