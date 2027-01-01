import { Link, Route, Routes } from 'react-router-dom'

function Home() {
  return (
    <main className="mx-auto max-w-2xl p-8">
      <h1 className="text-3xl font-bold">Golden Hour</h1>
      <p className="mt-2 text-slate-600">Stops stolen money before it is cashed out.</p>
      <nav className="mt-6 flex gap-4 text-indigo-700 underline">
        <Link to="/admin">Admin panel</Link>
        <Link to="/bank">Bank portal</Link>
      </nav>
    </main>
  )
}

function NotBuiltYet({ title }: { title: string }) {
  return (
    <main className="mx-auto max-w-2xl p-8">
      <h1 className="text-2xl font-bold">{title}</h1>
      <p className="mt-2 text-slate-600">Not built yet.</p>
    </main>
  )
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/admin" element={<NotBuiltYet title="Admin panel" />} />
      <Route path="/bank" element={<NotBuiltYet title="Bank portal" />} />
    </Routes>
  )
}
