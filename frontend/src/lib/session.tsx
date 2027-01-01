import { createClient, type Session, type SupabaseClient } from '@supabase/supabase-js'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import type { Member } from './types'

interface SignInSettings {
  supabase_url: string
  supabase_key: string
  banks: Record<string, string>
}

interface SessionState {
  auth: SupabaseClient
  session: Session | null
  me: Member | null
  refreshMe: () => Promise<void>
}

const SessionContext = createContext<SessionState | null>(null)
let client: SupabaseClient | undefined

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/** Every call to our backend. The server decides what this person may see. */
export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const token = (await client?.auth.getSession())?.data.session?.access_token
  const response = await fetch(`/api${path}`, {
    method,
    headers: {
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(body ? { 'Content-Type': 'application/json' } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!response.ok) {
    const problem = await response.json().catch(() => null)
    const detail = typeof problem?.detail === 'string' ? problem.detail : 'Please check the form'
    throw new ApiError(response.status, detail)
  }
  return response.status === 204 ? (undefined as T) : response.json()
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const queries = useQueryClient()
  const [session, setSession] = useState<Session | null>()
  const settings = useQuery({
    queryKey: ['sign-in-settings'],
    queryFn: () => api<SignInSettings>('/sign-in-settings'),
    staleTime: Infinity,
    retry: 10,
  })

  useEffect(() => {
    if (!settings.data) return
    client ??= createClient(settings.data.supabase_url, settings.data.supabase_key)
    void client.auth.getSession().then(({ data }) => setSession(data.session))
    const { data } = client.auth.onAuthStateChange((event, next) => {
      setSession(next)
      if (event === 'SIGNED_OUT') queries.removeQueries({ predicate: (q) => q.queryKey[0] !== 'sign-in-settings' })
    })
    return () => data.subscription.unsubscribe()
  }, [settings.data, queries])

  const userId = session?.user.id
  const me = useQuery({
    queryKey: ['me', userId],
    queryFn: () => api<Member | null>('/me'),
    enabled: Boolean(userId),
    // Someone who waits for approval gets in without reloading the page.
    refetchInterval: (query) => (query.state.data?.status === 'APPROVED' ? 30_000 : 5_000),
  })

  if (!client || session === undefined || (session && me.isPending)) {
    const text = settings.isError ? 'The server is not answering. Please reload.' : 'Loading…'
    return <p className="grid min-h-svh place-items-center text-muted-foreground">{text}</p>
  }
  const refreshMe = async () => {
    await queries.invalidateQueries({ queryKey: ['me'] })
  }
  return (
    <SessionContext value={{ auth: client, session, me: me.data ?? null, refreshMe }}>
      {children}
    </SessionContext>
  )
}

export function useSession(): SessionState {
  const state = useContext(SessionContext)
  if (!state) throw new Error('useSession needs a SessionProvider')
  return state
}
