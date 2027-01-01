import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'
import { BankTag, OutcomeTag, StateTag } from '@/components/labels'
import { Empty, Figure, Loaded, PageHeader, Panel } from '@/components/page'
import { Button } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { cityClock, dollars, inPlainWords, realTime, taka, words } from '@/lib/format'
import { api, useSession } from '@/lib/session'
import type { Activity, CostRow, Costs, Member, Overview } from '@/lib/types'

export function OverviewPage() {
  const overview = useQuery({
    queryKey: ['overview'],
    queryFn: () => api<Overview>('/admin/overview'),
    refetchInterval: 5000,
  })
  return (
    <>
      <PageHeader title="Overview" hint="What the service did across all five banks." />
      <Loaded query={overview}>
        {(data) => (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Figure label="Reported stolen" value={taka(data.stolen_total)} />
              <Figure label="Frozen in time" value={taka(data.frozen_total)} note={share(data)} />
              <Figure label="Messages" value={data.messages} note={`${data.answered_without_case} answered without a case`} />
              <Figure label="Failed steps" value={data.failures} note="See Activity for each one" />
            </div>
            <div className="grid items-start gap-6 lg:grid-cols-2">
              <Panel title="How cases ended">
                <ul className="space-y-2.5">
                  {Object.entries(data.outcomes).map(([outcome, count]) => (
                    <li key={outcome} className="flex items-center justify-between text-sm">
                      <OutcomeTag outcome={outcome === 'OPEN' ? null : outcome} />
                      <span className="font-medium tabular-nums">{count}</span>
                    </li>
                  ))}
                </ul>
              </Panel>
              <Panel title="Latest runs">
                <ul className="space-y-3">
                  {data.runs.map((run) => (
                    <li key={run.id} className="flex items-center justify-between gap-3 text-sm">
                      <span>
                        <span className="font-medium">{run.run_id}</span>{' '}
                        <span className="text-muted-foreground">{realTime(run.started_at)}</span>
                      </span>
                      <StateTag state={run.status} />
                    </li>
                  ))}
                </ul>
              </Panel>
            </div>
          </div>
        )}
      </Loaded>
    </>
  )
}

function share(data: Overview): string {
  if (!data.stolen_total) return 'Nothing reported yet'
  return `${Math.round((100 * data.frozen_total) / data.stolen_total)}% of what was stolen`
}

export function BanksPage() {
  const { me } = useSession()
  const queries = useQueryClient()
  const members = useQuery({
    queryKey: ['members'],
    queryFn: () => api<Member[]>('/admin/members'),
    refetchInterval: 5000,
  })
  const decide = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      api(`/admin/members/${id}`, 'POST', { status }),
    onSuccess: () => queries.invalidateQueries({ queryKey: ['members'] }),
    onError: (error) => toast.error(error.message),
  })
  return (
    <>
      <PageHeader
        title="Banks"
        hint="A bank sees nothing until you approve it. A suspension works at once, even if they are signed in."
      />
      <Loaded query={members}>
        {(rows) => (
          <ul className="divide-y rounded-xl border bg-card">
            {rows.map((row) => (
              <li key={row.user_id} className="flex flex-wrap items-center justify-between gap-4 px-5 py-4">
                <div>
                  <p className="font-medium">{row.bank_name ?? 'Administrator'}</p>
                  <p className="text-sm text-muted-foreground">
                    {row.email} · signed up {realTime(row.created_at)}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <StateTag state={row.status} />
                  {row.user_id !== me?.user_id && (
                    <Button
                      size="sm"
                      variant={row.status === 'APPROVED' ? 'outline' : 'default'}
                      disabled={decide.isPending}
                      onClick={() =>
                        decide.mutate({
                          id: row.user_id,
                          status: row.status === 'APPROVED' ? 'SUSPENDED' : 'APPROVED',
                        })
                      }
                    >
                      {row.status === 'APPROVED' ? 'Suspend' : 'Approve'}
                    </Button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Loaded>
    </>
  )
}

export function ActivityPage() {
  const [failures, setFailures] = useState(false)
  const activity = useQuery({
    queryKey: ['activity', failures],
    queryFn: () => api<Activity[]>(`/admin/activity?failures=${failures}`),
    refetchInterval: 4000,
  })
  return (
    <>
      <PageHeader title="Activity" hint="The newest steps of every case, across all banks.">
        <div className="flex gap-1 rounded-lg bg-muted p-1" role="group" aria-label="Filter activity">
          <Button size="sm" variant={failures ? 'ghost' : 'outline'} aria-pressed={!failures} onClick={() => setFailures(false)}>
            Everything
          </Button>
          <Button size="sm" variant={failures ? 'outline' : 'ghost'} aria-pressed={failures} onClick={() => setFailures(true)}>
            Failures only
          </Button>
        </div>
      </PageHeader>
      <Loaded query={activity}>
        {(rows) =>
          rows.length ? (
            <ul className="divide-y rounded-xl border bg-card text-sm">
              {rows.map((row) => (
                <li key={row.id} className="grid grid-cols-[3.5rem_1fr] gap-4 px-5 py-3">
                  <time className="pt-0.5 font-mono text-xs text-muted-foreground">{cityClock(row.city_time)}</time>
                  <div className="min-w-0">
                    <p className={row.ok ? '' : 'font-medium text-destructive'}>{inPlainWords(row.title)}</p>
                    {!row.ok && row.reason && <p className="mt-0.5 text-muted-foreground">{inPlainWords(row.reason)}</p>}
                    <p className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                      {row.bank && <BankTag bank={row.bank} />}
                      {row.run_id}
                      {row.case_id ? (
                        <Link className="underline underline-offset-2" to={`/cases/${row.case_id}`}>
                          Open case
                        </Link>
                      ) : (
                        row.message_id
                      )}
                    </p>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <Empty>{failures ? 'Nothing failed.' : 'Nothing happened yet.'}</Empty>
          )
        }
      </Loaded>
    </>
  )
}

export function CostsPage() {
  const costs = useQuery({
    queryKey: ['costs'],
    queryFn: () => api<Costs>('/admin/costs'),
    refetchInterval: 10_000,
  })
  return (
    <>
      <PageHeader title="AI costs" hint="Every call to a language model is recorded with its price. Each case shows its own share." />
      <Loaded query={costs}>
        {(data) => (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-3">
              <Figure label="Total" value={dollars(data.total_usd)} />
              <Figure label="Average for a case" value={data.cases ? dollars(data.total_usd / data.cases) : '–'} />
              <Figure label="Failed calls" value={data.failed_calls} note="The next model took over" />
            </div>
            <CostTable title="By job" rows={data.by_purpose} />
            <CostTable title="By model" rows={data.by_model} />
          </div>
        )}
      </Loaded>
    </>
  )
}

function CostTable({ title, rows }: { title: string; rows: CostRow[] }) {
  return (
    <div className="overflow-x-auto rounded-xl border bg-card">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead className="pl-5">{title}</TableHead>
            <TableHead className="text-right">Cost</TableHead>
            <TableHead className="text-right">Calls</TableHead>
            <TableHead className="text-right">Tokens</TableHead>
            <TableHead className="pr-5 text-right">Seconds each</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row) => (
            <TableRow key={row.name} className="tabular-nums">
              <TableCell className="pl-5 font-medium">{title === 'By job' ? words(row.name) : row.name}</TableCell>
              <TableCell className="text-right">{dollars(row.cost_usd)}</TableCell>
              <TableCell className="text-right">{row.calls}</TableCell>
              <TableCell className="text-right">{row.tokens.toLocaleString()}</TableCell>
              <TableCell className="pr-5 text-right">{row.average_seconds}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}
