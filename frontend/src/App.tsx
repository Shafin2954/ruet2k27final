import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { Shell } from '@/components/shell'
import { useSession } from '@/lib/session'
import { ActivityPage, BanksPage, CostsPage, OverviewPage } from '@/pages/admin'
import { Cases } from '@/pages/cases'
import { Documents } from '@/pages/documents'
import { Freezes } from '@/pages/freezes'
import { HowItWorks } from '@/pages/how-it-works'
import { Notices } from '@/pages/notices'
import { SecurityPage } from '@/pages/security'
import { SignIn } from '@/pages/sign-in'
import { Waiting } from '@/pages/waiting'

const CasePage = lazy(() => import('@/pages/case').then((page) => ({ default: page.CasePage })))

export default function App() {
  return (
    <Routes>
      <Route path="/p" element={<HowItWorks />} />
      <Route path="*" element={<Portal />} />
    </Routes>
  )
}

function Portal() {
  const { session, me } = useSession()
  if (!session) return <SignIn />
  if (me?.status !== 'APPROVED') return <Waiting />
  const isAdmin = me.role === 'ADMIN'
  return (
    <Suspense>
      <Routes>
        <Route element={<Shell />}>
          <Route path="/cases" element={<Cases />} />
          <Route path="/cases/:id" element={<CasePage />} />
          <Route path="/documents" element={<Documents />} />
          {isAdmin ? (
            <>
              <Route path="/overview" element={<OverviewPage />} />
              <Route path="/banks" element={<BanksPage />} />
              <Route path="/activity" element={<ActivityPage />} />
              <Route path="/costs" element={<CostsPage />} />
              <Route path="/security" element={<SecurityPage />} />
            </>
          ) : (
            <>
              <Route path="/freezes" element={<Freezes />} />
              <Route path="/notices" element={<Notices />} />
            </>
          )}
          <Route path="*" element={<Navigate to={isAdmin ? '/overview' : '/cases'} replace />} />
        </Route>
      </Routes>
    </Suspense>
  )
}
