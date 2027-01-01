import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'
import { Empty, Loaded, PageHeader } from '@/components/page'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { realTime } from '@/lib/format'
import { api } from '@/lib/session'
import type { Notice } from '@/lib/types'

export function Notices() {
  const queries = useQueryClient()
  const notices = useQuery({ queryKey: ['notices'], queryFn: () => api<Notice[]>('/notices') })
  const [editing, setEditing] = useState<Notice | 'new'>()
  const reload = () => queries.invalidateQueries({ queryKey: ['notices'] })
  const remove = useMutation({
    mutationFn: (id: number) => api(`/notices/${id}`, 'DELETE'),
    onSuccess: async () => {
      toast.success('Notice removed')
      await reload()
    },
    onError: (error) => toast.error(error.message),
  })
  return (
    <>
      <PageHeader
        title="Notices"
        hint="News for your customers, such as opening hours or offers. Answers use it from the next message on. A notice can never allow a freeze."
      >
        <Button onClick={() => setEditing('new')}>
          <Plus aria-hidden /> Add notice
        </Button>
      </PageHeader>
      <Loaded query={notices}>
        {(rows) =>
          rows.length ? (
            <ul className="divide-y rounded-xl border bg-card">
              {rows.map((notice) => (
                <li key={notice.id} className="grid gap-4 px-5 py-4 sm:grid-cols-[1fr_auto]">
                  <div>
                    <h2 className="font-medium">{notice.title}</h2>
                    <p className="mt-1 max-w-[70ch] text-sm whitespace-pre-line text-muted-foreground">{notice.body}</p>
                    <p className="mt-2 text-xs text-muted-foreground">
                      {notice.written_by} · {realTime(notice.created_at)}
                    </p>
                  </div>
                  <div className="flex items-start gap-2">
                    <Button variant="outline" size="sm" onClick={() => setEditing(notice)}>
                      Replace
                    </Button>
                    <Button variant="ghost" size="sm" disabled={remove.isPending} onClick={() => remove.mutate(notice.id)}>
                      Remove
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <Empty>No notices yet. Add one when something changes for your customers.</Empty>
          )
        }
      </Loaded>
      <Dialog open={Boolean(editing)} onOpenChange={(open) => !open && setEditing(undefined)}>
        {editing && (
          <NoticeForm
            old={editing === 'new' ? undefined : editing}
            onSaved={async () => {
              setEditing(undefined)
              await reload()
            }}
          />
        )}
      </Dialog>
    </>
  )
}

function NoticeForm({ old, onSaved }: { old?: Notice; onSaved: () => Promise<void> }) {
  const [title, setTitle] = useState(old?.title ?? '')
  const [body, setBody] = useState(old?.body ?? '')
  const save = useMutation({
    mutationFn: () =>
      old
        ? api(`/notices/${old.id}`, 'PUT', { title, body })
        : api('/notices', 'POST', { title, body }),
    onSuccess: async () => {
      toast.success(old ? 'Notice replaced' : 'Notice added')
      await onSaved()
    },
    onError: (error) => toast.error(error.message),
  })
  return (
    <DialogContent>
      <DialogHeader>
        <DialogTitle>{old ? 'Replace notice' : 'Add notice'}</DialogTitle>
        <DialogDescription>Customers may hear this in answers to their questions.</DialogDescription>
      </DialogHeader>
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault()
          save.mutate()
        }}
      >
        <div className="space-y-1.5">
          <Label htmlFor="title">Title</Label>
          <Input id="title" value={title} minLength={3} maxLength={120} required onChange={(e) => setTitle(e.target.value)} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="body">Text</Label>
          <Textarea id="body" rows={5} value={body} minLength={5} maxLength={3000} required onChange={(e) => setBody(e.target.value)} />
        </div>
        <Button type="submit" disabled={save.isPending}>
          {old ? 'Replace' : 'Add'}
        </Button>
      </form>
    </DialogContent>
  )
}
