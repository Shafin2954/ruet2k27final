import { isAuthRetryableFetchError, type SupabaseClient } from '@supabase/supabase-js'
import { useState, type FormEvent } from 'react'
import { Logo } from '@/components/logo'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { useSession } from '@/lib/session'

const PROMISES = [
  ['23:01', 'A customer writes that money is gone.'],
  ['23:04', 'The trail is followed across five banks.'],
  ['23:10', 'The stolen part is frozen, with the rule and the evidence on record.'],
]

export function SignIn() {
  return (
    <div className="grid min-h-svh lg:grid-cols-[1.1fr_1fr]">
      <section className="flex flex-col justify-between gap-12 bg-ink px-6 py-8 text-ink-foreground sm:px-12 lg:py-12">
        <Logo />
        <div>
          <h1 className="max-w-[16ch] text-4xl font-semibold tracking-tight text-balance sm:text-5xl">
            Stop stolen money before it turns to cash.
          </h1>
          <ol className="mt-10 max-w-md space-y-4">
            {PROMISES.map(([time, text]) => (
              <li key={time} className="grid grid-cols-[3.5rem_1fr] text-sm">
                <span className="font-mono text-gold">{time}</span>
                <span className="text-ink-foreground/80">{text}</span>
              </li>
            ))}
          </ol>
        </div>
        <p className="text-xs text-ink-foreground/55">For the fraud desks of Byte City’s banks.</p>
      </section>
      <section className="grid place-items-center px-6 py-12">
        <SignInForm />
      </section>
    </div>
  )
}

const NO_CONNECTION = 'We couldn’t reach the sign-in service. Please check your internet and try again.'

/** One lost request shouldn't stop anyone, so try once more before showing a problem. */
async function signIn(auth: SupabaseClient, credentials: { email: string; password: string }) {
  const first = await auth.auth.signInWithPassword(credentials)
  return isAuthRetryableFetchError(first.error) ? auth.auth.signInWithPassword(credentials) : first
}

function SignInForm() {
  const { auth } = useSession()
  const [isNew, setIsNew] = useState(false)
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const credentials = {
      email: String(form.get('email')).trim(),
      password: String(form.get('password')),
    }
    setBusy(true)
    setProblem('')
    const { error } = isNew
      ? await auth.auth.signUp(credentials)
      : await signIn(auth, credentials)
    setBusy(false)
    if (error) setProblem(isAuthRetryableFetchError(error) ? NO_CONNECTION : error.message)
  }

  return (
    <form onSubmit={submit} className="w-full max-w-sm space-y-5">
      <div>
        <h2 className="text-xl font-semibold tracking-tight">
          {isNew ? 'Sign up your bank' : 'Sign in'}
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {isNew
            ? 'An admin approves every new account before it can see anything.'
            : 'For bank officers and the administrator.'}
        </p>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="email">Email</Label>
        <Input id="email" name="email" type="email" autoComplete="email" required />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="password">Password</Label>
        <Input
          id="password"
          name="password"
          type="password"
          minLength={8}
          autoComplete={isNew ? 'new-password' : 'current-password'}
          required
        />
        {isNew && <p className="text-xs text-muted-foreground">At least 8 characters.</p>}
      </div>
      {problem && (
        <Alert variant="destructive">
          <AlertDescription>{problem}</AlertDescription>
        </Alert>
      )}
      <Button type="submit" className="w-full" disabled={busy}>
        {busy ? 'One moment…' : isNew ? 'Sign up' : 'Sign in'}
      </Button>
      <p className="text-center text-sm text-muted-foreground">
        {isNew ? 'Already have an account?' : 'New bank?'}{' '}
        <button
          type="button"
          className="font-medium text-foreground underline decoration-gold decoration-2 underline-offset-4"
          onClick={() => {
            setIsNew(!isNew)
            setProblem('')
          }}
        >
          {isNew ? 'Sign in' : 'Sign up'}
        </button>
      </p>
    </form>
  )
}
