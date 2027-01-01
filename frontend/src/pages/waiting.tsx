import { useState } from 'react'
import { toast } from 'sonner'
import { Logo } from '@/components/logo'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { BANKS } from '@/lib/format'
import { api, useSession } from '@/lib/session'

/** Signed in, but not let in yet: choose a bank, wait for approval, or learn of a suspension. */
export function Waiting() {
  const { me, session, auth } = useSession()
  return (
    <div className="grid min-h-svh place-items-center px-6">
      <div className="w-full max-w-md space-y-6">
        <Logo />
        {!me ? (
          <ChooseBank />
        ) : me.status === 'PENDING' ? (
          <Message title="Waiting for approval">
            An administrator has to approve your access to {me.bank_name}. This page opens by itself
            as soon as they do.
          </Message>
        ) : (
          <Message title="Access suspended">
            An administrator has suspended your access to {me.bank_name}. Please contact them.
          </Message>
        )}
        <p className="border-t pt-4 text-sm text-muted-foreground">
          Signed in as {session?.user.email}.{' '}
          <button
            type="button"
            className="font-medium text-foreground underline underline-offset-4"
            onClick={() => void auth.auth.signOut()}
          >
            Sign out
          </button>
        </p>
      </div>
    </div>
  )
}

function Message({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
      <p className="mt-2 text-muted-foreground">{children}</p>
    </div>
  )
}

function ChooseBank() {
  const { refreshMe } = useSession()
  const [bank, setBank] = useState('')

  async function join() {
    try {
      await api('/me', 'POST', { bank })
      await refreshMe()
    } catch (error) {
      toast.error((error as Error).message)
    }
  }

  return (
    <div className="space-y-4">
      <Message title="Which bank do you work for?">
        You will see only the cases and freezes of this bank.
      </Message>
      <div className="space-y-1.5">
        <Label htmlFor="bank">Bank</Label>
        <Select value={bank} onValueChange={setBank}>
          <SelectTrigger id="bank" className="w-full">
            <SelectValue placeholder="Choose your bank" />
          </SelectTrigger>
          <SelectContent>
            {Object.entries(BANKS).map(([id, name]) => (
              <SelectItem key={id} value={id}>
                {name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      <Button disabled={!bank} onClick={() => void join()}>
        Ask for access
      </Button>
    </div>
  )
}
