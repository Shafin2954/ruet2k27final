import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { useSearchParams } from 'react-router-dom'
import { StateTag } from '@/components/labels'
import { Empty, Loaded, PageHeader } from '@/components/page'
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { api } from '@/lib/session'
import type { DocumentSummary, DocumentText } from '@/lib/types'

export function Documents() {
  const [search, setSearch] = useState('')
  const [params, setParams] = useSearchParams()
  const open = params.get('open')
  const documents = useQuery({
    queryKey: ['documents'],
    queryFn: () => api<DocumentSummary[]>('/documents'),
  })
  return (
    <>
      <PageHeader
        title="Bank documents"
        hint="The rules behind every decision. Only documents in force count; a replaced one is kept for reference."
      >
        <Input
          type="search"
          aria-label="Search documents"
          placeholder="Search by title or number"
          className="w-64"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </PageHeader>
      <Loaded query={documents}>
        {(all) => {
          const wanted = search.trim().toLowerCase()
          const rows = all.filter((d) => `${d.id} ${d.title} ${d.issuer_name}`.toLowerCase().includes(wanted))
          if (!rows.length) return <Empty>No document matches.</Empty>
          return (
            <ul className="divide-y overflow-hidden rounded-xl border bg-card">
              {rows.map((row) => (
                <li key={row.id}>
                  <button
                    type="button"
                    onClick={() => setParams({ open: row.id })}
                    className="grid w-full grid-cols-[6rem_1fr_auto] items-center gap-4 px-5 py-3 text-left text-sm transition-colors hover:bg-muted/60 focus-visible:bg-muted"
                  >
                    <span className="font-mono text-xs">{row.id}</span>
                    <span className="min-w-0">
                      <span className="block truncate font-medium">{row.title}</span>
                      <span className="text-xs text-muted-foreground">
                        {row.issuer_name} · from {row.effective}
                      </span>
                    </span>
                    <StateTag state={row.state} />
                  </button>
                </li>
              ))}
            </ul>
          )
        }}
      </Loaded>
      <Dialog open={Boolean(open)} onOpenChange={(isOpen) => !isOpen && setParams({})}>
        {open && <Reader id={open} />}
      </Dialog>
    </>
  )
}

function Reader({ id }: { id: string }) {
  const document = useQuery({
    queryKey: ['documents', id],
    queryFn: () => api<DocumentText>(`/documents/${encodeURIComponent(id)}`),
    retry: 1,
  })
  return (
    <DialogContent className="max-h-[85svh] overflow-y-auto sm:max-w-2xl">
      <DialogHeader>
        <DialogTitle>{document.data?.title ?? id}</DialogTitle>
        <DialogDescription>
          {id}
          {document.data && ` · in force from ${document.data.effective}`}
          {document.data?.replaces && ` · replaces ${document.data.replaces}`}
        </DialogDescription>
      </DialogHeader>
      <Loaded query={document}>
        {(text) => (
          <div className="document">
            <Markdown remarkPlugins={[remarkGfm]}>{text.body}</Markdown>
          </div>
        )}
      </Loaded>
    </DialogContent>
  )
}
