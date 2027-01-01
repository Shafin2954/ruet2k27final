import { useQuery } from '@tanstack/react-query'
import { TriangleAlert } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { BankTag, OutcomeTag, Tag } from '@/components/labels'
import { Empty, Loaded, PageHeader } from '@/components/page'
import { Button } from '@/components/ui/button'
import { dollars, realTime, taka } from '@/lib/format'
import { api, useSession } from '@/lib/session'
import type { CaseSummary } from '@/lib/types'
import { cn } from '@/lib/utils'

const KINDS = { THEFT: 'Theft', RELEASE: 'Release', DETAILS: 'Account details', DUPLICATE: 'Second report' }

const FILTERS: Record<string, (c: CaseSummary) => boolean> = {
  All: () => true,
  'Needs a look': (c) => c.urgent || Boolean(c.doubt),
  Open: (c) => c.status === 'OPEN',
  Closed: (c) => c.status === 'CLOSED',
}

export function Cases() {
  const { me } = useSession()
  const [filter, setFilter] = useState('All')
  const cases = useQuery({
    queryKey: ['cases'],
    queryFn: () => api<CaseSummary[]>('/cases'),
    refetchInterval: 4000,
  })
  const hint =
    me?.role === 'ADMIN'
      ? 'Every case of every bank. Urgent and uncertain ones come first.'
      : 'Cases that concern your bank. Urgent and uncertain ones come first. Nothing waits for you.'
  return (
    <>
      <PageHeader title="Cases" hint={hint}>
        <div className="flex gap-1 rounded-lg bg-muted p-1" role="group" aria-label="Filter cases">
          {Object.entries(FILTERS).map(([name, test]) => (
            <Button
              key={name}
              size="sm"
              variant={filter === name ? 'outline' : 'ghost'}
              aria-pressed={filter === name}
              onClick={() => setFilter(name)}
            >
              {name}
              <span className="text-muted-foreground tabular-nums">
                {cases.data?.filter(test).length ?? ''}
              </span>
            </Button>
          ))}
        </div>
      </PageHeader>
      <Loaded query={cases}>
        {(all) => {
          const shown = [...all.filter(FILTERS[filter])].sort((a, b) => rank(b) - rank(a) || b.id - a.id)
          if (!shown.length) return <Empty>No cases here yet. New ones appear by themselves.</Empty>
          return (
            <ul className="divide-y overflow-hidden rounded-xl border bg-card">
              {shown.map((item) => (
                <CaseRow key={item.id} item={item} />
              ))}
            </ul>
          )
        }}
      </Loaded>
    </>
  )
}

function rank(item: CaseSummary): number {
  return (item.urgent ? 4 : 0) + (item.doubt ? 2 : 0) + (item.status === 'OPEN' ? 1 : 0)
}

function CaseRow({ item }: { item: CaseSummary }) {
  return (
    <li>
      <Link
        to={`/cases/${item.id}`}
        className={cn(
          'grid gap-x-6 gap-y-2 border-l-4 border-l-transparent px-5 py-4 transition-colors hover:bg-muted/60 focus-visible:bg-muted sm:grid-cols-[1fr_auto]',
          item.urgent && 'border-l-destructive',
          !item.urgent && item.doubt && 'border-l-gold',
        )}
      >
        <div className="min-w-0">
          <p className="flex flex-wrap items-center gap-2">
            <span className="text-sm text-muted-foreground">{KINDS[item.kind]}</span>
            <OutcomeTag outcome={item.outcome} />
            {item.urgent && (
              <Tag tone="bad">
                <TriangleAlert aria-hidden /> Urgent
              </Tag>
            )}
            {item.doubt && <Tag tone="warn">Not certain</Tag>}
          </p>
          <p className="mt-1.5 font-medium text-pretty">{item.headline}</p>
          <p className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
            {item.banks.map((bank) => (
              <BankTag key={bank} bank={bank} />
            ))}
            <span className="ml-1">
              {item.run_id} · {item.city_case_id} · {realTime(item.opened_at)}
            </span>
          </p>
        </div>
        <dl className="flex gap-6 text-sm sm:text-right">
          <Amount label="Stolen" value={taka(item.stolen_amount)} />
          <Amount label="Frozen" value={taka(item.frozen_amount)} />
          <Amount label="AI cost" value={dollars(item.llm_cost_usd)} />
        </dl>
      </Link>
    </li>
  )
}

function Amount({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="font-medium tabular-nums">{value}</dd>
    </div>
  )
}
