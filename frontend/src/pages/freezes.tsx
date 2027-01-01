import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { StateTag } from '@/components/labels'
import { Empty, Loaded, PageHeader } from '@/components/page'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { realTime, taka } from '@/lib/format'
import { api } from '@/lib/session'
import type { Freeze } from '@/lib/types'

export function Freezes() {
  const freezes = useQuery({
    queryKey: ['freezes'],
    queryFn: () => api<Freeze[]>('/freezes'),
    refetchInterval: 5000,
  })
  return (
    <>
      <PageHeader
        title="Freezes"
        hint="Money held at your bank. A temporary freeze ends by itself unless it is confirmed in time."
      />
      <Loaded query={freezes}>
        {(rows) =>
          rows.length ? (
            <div className="overflow-x-auto rounded-xl border bg-card">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="pl-5">Account</TableHead>
                    <TableHead className="text-right">Amount</TableHead>
                    <TableHead>Kind</TableHead>
                    <TableHead>State</TableHead>
                    <TableHead>Rule</TableHead>
                    <TableHead>Case</TableHead>
                    <TableHead className="pr-5">Updated</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {rows.map((row) => (
                    <TableRow key={`${row.case_id}-${row.freeze_id}`}>
                      <TableCell className="pl-5 font-mono text-xs">{row.account_id}</TableCell>
                      <TableCell className="text-right font-medium tabular-nums">{taka(row.amount)}</TableCell>
                      <TableCell>
                        <StateTag state={row.kind} />
                      </TableCell>
                      <TableCell>
                        <StateTag state={row.status} />
                      </TableCell>
                      <TableCell>{row.basis ?? '–'}</TableCell>
                      <TableCell>
                        <Link className="underline-offset-4 hover:underline" to={`/cases/${row.case_id}`}>
                          {row.city_case_id}
                        </Link>
                      </TableCell>
                      <TableCell className="pr-5 text-muted-foreground">{realTime(row.updated_at)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          ) : (
            <Empty>No money is frozen at your bank.</Empty>
          )
        }
      </Loaded>
    </>
  )
}
