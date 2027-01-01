import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, TriangleAlert } from 'lucide-react'
import { Fragment, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { toast } from 'sonner'
import { CaseSummary } from '@/components/case-summary'
import { BankTag, DocumentLink, OutcomeTag, StateTag, Tag } from '@/components/labels'
import { MoneyMap } from '@/components/money-map'
import { Empty, Loaded, Panel } from '@/components/page'
import { Timeline } from '@/components/timeline'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { cityClock, dollars, taka, words } from '@/lib/format'
import { api, useSession } from '@/lib/session'
import type { CaseDetail, Freeze, Step } from '@/lib/types'

export function CasePage() {
  const { id } = useParams()
  const query = useQuery({
    queryKey: ['cases', id],
    queryFn: () => api<CaseDetail>(`/cases/${id}`),
    refetchInterval: (q) => (q.state.data?.status === 'CLOSED' ? 15_000 : 3_000),
    retry: 1,
  })
  return (
    <>
      <Link
        to="/cases"
        className="mb-5 inline-flex items-center gap-1.5 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden /> All cases
      </Link>
      <Loaded query={query}>{(item) => <CaseBody item={item} />}</Loaded>
    </>
  )
}

function CaseBody({ item }: { item: CaseDetail }) {
  const { me } = useSession()
  return (
    <div className="space-y-6">
      <header>
        <p className="flex flex-wrap items-center gap-2">
          <OutcomeTag outcome={item.outcome} />
          {item.urgent && (
            <Tag tone="bad">
              <TriangleAlert aria-hidden /> Urgent
            </Tag>
          )}
          {item.banks.map((bank) => (
            <BankTag key={bank} bank={bank} />
          ))}
          <span className="text-xs text-muted-foreground">
            {item.run_id} · {item.city_case_id} · AI cost {dollars(item.llm_cost_usd)}
          </span>
        </p>
        <h1 className="mt-3 max-w-[50ch] text-2xl font-semibold tracking-tight text-pretty">
          {item.headline}
        </h1>
      </header>
      <CaseSummary item={item} />
      {item.doubt && (
        <p className="rounded-xl bg-gold/15 px-5 py-4 text-sm text-gold-ink">
          <span className="font-semibold">Worth a second look. </span>
          {item.doubt}
        </p>
      )}
      {Boolean(item.money_map.hops?.length) && (
        <Panel title="Where the money went">
          <MoneyMap map={item.money_map} />
        </Panel>
      )}
      <div className="grid items-start gap-6 xl:grid-cols-[1fr_21rem]">
        <Panel title="Step by step" aside={<span className="text-xs text-muted-foreground">City time</span>}>
          <Timeline steps={item.steps} />
        </Panel>
        <div className="space-y-6">
          <Panel title="What the customer wrote">
            <ul className="space-y-4">
              {item.messages.map((message) => (
                <li key={message.id}>
                  <p className="text-sm">{message.text}</p>
                  <p className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                    <BankTag bank={message.bank} /> {cityClock(message.sent_at)}
                    {!message.is_owner && ' · doesn’t own the account'}
                  </p>
                </li>
              ))}
            </ul>
          </Panel>
          <Panel title="Freezes">
            <Freezes item={item} />
          </Panel>
          {item.linked.length > 0 && (
            <Panel title="Linked cases">
              <ul className="space-y-3">
                {item.linked.map((other) => (
                  <li key={other.id} className="text-sm">
                    <Link to={`/cases/${other.id}`} className="font-medium underline-offset-4 hover:underline">
                      {other.city_case_id}: {other.headline}
                    </Link>
                    <p className="mt-0.5 text-xs text-muted-foreground">{other.why}</p>
                  </li>
                ))}
              </ul>
            </Panel>
          )}
        </div>
      </div>
      {item.status === 'CLOSED' && (
        <div className="grid items-start gap-6 lg:grid-cols-2">
          <Panel title="Told the customer">
            <p className="text-sm whitespace-pre-line">{item.message_to_caller}</p>
          </Panel>
          <Panel title="Report to the bank">
            <p className="text-sm whitespace-pre-line">{item.report_to_bank}</p>
          </Panel>
        </div>
      )}
      {item.status === 'CLOSED' && (me?.role === 'BANK' || item.corrections.length > 0) && (
        <Panel title="Was this decision right?">
          <Review item={item} />
        </Panel>
      )}
    </div>
  )
}

function Freezes({ item }: { item: CaseDetail }) {
  if (!item.freezes.length) {
    return <p className="text-sm text-muted-foreground">No freeze at your bank in this case.</p>
  }
  return (
    <ul className="space-y-4">
      {item.freezes.map((freeze) => (
        <li key={freeze.freeze_id} className="text-sm">
          <p className="flex items-center justify-between gap-2">
            <span className="font-medium tabular-nums">{taka(freeze.amount)}</span>
            <StateTag state={freeze.status === 'ACTIVE' ? freeze.kind : freeze.status} />
          </p>
          <p className="mt-1 font-mono text-xs text-muted-foreground">{freeze.account_id}</p>
          <FreezeTrail freeze={freeze} steps={item.steps} />
        </li>
      ))}
    </ul>
  )
}

const FREEZE_MOMENTS: Record<string, string> = { FROZEN: 'Frozen', CONFIRMED: 'Confirmed', RELEASED: 'Lifted' }

/** The audit trail of one freeze: when, under which rule, and with which evidence. */
function FreezeTrail({ freeze, steps }: { freeze: Freeze; steps: Step[] }) {
  const moments = steps.filter(
    (step) =>
      step.kind in FREEZE_MOMENTS &&
      (step.title.includes(freeze.account_id) || step.title.includes(freeze.freeze_id)),
  )
  const evidence = [...new Set(moments.flatMap((step) => step.evidence))]
  return (
    <dl className="mt-2 grid grid-cols-[4.5rem_1fr] gap-x-2 gap-y-1 text-xs [&_dt]:text-muted-foreground">
      <dt>Rule</dt>
      <dd>{freeze.basis ? <DocumentLink id={freeze.basis} /> : 'None given'}</dd>
      {evidence.length > 0 && (
        <>
          <dt>Evidence</dt>
          <dd className="font-mono break-words">{evidence.join('  ')}</dd>
        </>
      )}
      {moments.map((step) => (
        <Fragment key={step.id}>
          <dt>{FREEZE_MOMENTS[step.kind]}</dt>
          <dd>{cityClock(step.city_time)}</dd>
        </Fragment>
      ))}
    </dl>
  )
}

function Review({ item }: { item: CaseDetail }) {
  const { me } = useSession()
  const queries = useQueryClient()
  const [wasRight, setWasRight] = useState<boolean>()
  const [lesson, setLesson] = useState('')
  const save = useMutation({
    mutationFn: () => api(`/cases/${item.id}/corrections`, 'POST', { was_right: wasRight, lesson }),
    onSuccess: async () => {
      setLesson('')
      setWasRight(undefined)
      toast.success('Saved. Later cases will take it into account.')
      await queries.invalidateQueries({ queryKey: ['cases', String(item.id)] })
    },
    onError: (error) => toast.error(error.message),
  })
  const takeBack = useMutation({
    mutationFn: (id: number) => api(`/cases/${item.id}/corrections/${id}`, 'DELETE'),
    onSuccess: async () => {
      toast.success('Taken back. Later cases will no longer use it.')
      await queries.invalidateQueries({ queryKey: ['cases', String(item.id)] })
    },
    onError: (error) => toast.error(error.message),
  })
  return (
    <div className="space-y-5">
      {item.corrections.map((correction) => (
        <p key={correction.id} className="text-sm">
          <Tag tone={correction.was_right ? 'good' : 'bad'}>{words(correction.was_right ? 'RIGHT' : 'WRONG')}</Tag>{' '}
          {correction.lesson} <span className="text-muted-foreground">({correction.by})</span>{' '}
          {correction.by === me?.email && (
            <Button variant="outline" size="sm" disabled={takeBack.isPending} onClick={() => takeBack.mutate(correction.id)}>
              Take back
            </Button>
          )}
        </p>
      ))}
      {me?.role === 'BANK' ? (
        <form
          className="max-w-xl space-y-3"
          onSubmit={(event) => {
            event.preventDefault()
            save.mutate()
          }}
        >
          <div className="flex gap-2" role="group" aria-label="Verdict">
            <Button type="button" variant={wasRight === true ? 'default' : 'outline'} aria-pressed={wasRight === true} onClick={() => setWasRight(true)}>
              Yes, right
            </Button>
            <Button type="button" variant={wasRight === false ? 'default' : 'outline'} aria-pressed={wasRight === false} onClick={() => setWasRight(false)}>
              No, wrong
            </Button>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="lesson">What should we learn from it?</Label>
            <Textarea
              id="lesson"
              value={lesson}
              maxLength={500}
              onChange={(event) => setLesson(event.target.value)}
              placeholder="A general lesson, without names or account numbers"
            />
          </div>
          <Button type="submit" disabled={wasRight === undefined || lesson.trim().length < 5 || save.isPending}>
            Save review
          </Button>
        </form>
      ) : (
        !item.corrections.length && <Empty>No officer has reviewed this case yet.</Empty>
      )}
    </div>
  )
}
