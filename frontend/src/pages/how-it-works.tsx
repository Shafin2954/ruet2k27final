import {
  ArrowLeft,
  ArrowRight,
  Braces,
  Brain,
  Check,
  Landmark,
  TriangleAlert,
  UserRound,
  Wrench,
  type LucideIcon,
} from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Logo } from '@/components/logo'
import { Button } from '@/components/ui/button'
import { SCENES, type Actor, type Scene, type Step } from '@/lib/how-it-works'
import { cn } from '@/lib/utils'

const ACTORS: Record<Actor, { icon: LucideIcon; look: string; does: string }> = {
  Customer: { icon: UserRound, look: 'bg-muted-foreground text-white', does: 'The customer' },
  AI: { icon: Brain, look: 'bg-gold text-ink', does: 'The AI gives an opinion' },
  Code: { icon: Braces, look: 'bg-ink text-ink-foreground', does: 'Our code decides' },
  Bank: { icon: Landmark, look: 'bg-good text-white', does: 'The bank acts' },
  Problem: { icon: TriangleAlert, look: 'bg-destructive text-white', does: 'Something goes wrong' },
  Tool: { icon: Wrench, look: 'bg-ink text-ink-foreground', does: 'A tool we use' },
}

/** The design as a picture that grows one step at a time. Public, and without any case data. */
export function HowItWorks() {
  const [sceneAt, setSceneAt] = useState(0)
  const [stepAt, setStepAt] = useState(0)
  const scene = SCENES[sceneAt]

  const openScene = useCallback((index: number) => {
    setSceneAt(index)
    setStepAt(0)
  }, [])

  const move = useCallback(
    (by: 1 | -1) => {
      const next = stepAt + by
      if (next >= 0 && next < scene.steps.length) setStepAt(next)
      else if (by === 1 && sceneAt + 1 < SCENES.length) openScene(sceneAt + 1)
      else if (by === -1 && sceneAt > 0) {
        setSceneAt(sceneAt - 1)
        setStepAt(SCENES[sceneAt - 1].steps.length - 1)
      }
    },
    [scene, sceneAt, stepAt, openScene],
  )

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === 'ArrowRight' || event.key === 'PageDown') move(1)
      else if (event.key === 'ArrowLeft' || event.key === 'PageUp') move(-1)
      else if (SCENES[Number(event.key) - 1]) openScene(Number(event.key) - 1)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [move, openScene])

  const first = sceneAt === 0 && stepAt === 0
  const last = sceneAt === SCENES.length - 1 && stepAt === scene.steps.length - 1
  return (
    <div className="flex min-h-svh flex-col">
      <header className="flex flex-wrap items-center gap-x-8 gap-y-3 bg-ink px-5 py-4 text-ink-foreground sm:px-10">
        <Link to="/cases">
          <Logo />
        </Link>
        <nav className="flex flex-wrap gap-1" aria-label="Topics">
          {SCENES.map(({ title }, index) => (
            <button
              key={title}
              type="button"
              aria-current={index === sceneAt}
              onClick={() => openScene(index)}
              className={cn(
                'rounded-lg px-3 py-1.5 text-sm text-ink-foreground/70 hover:bg-white/5 focus-visible:outline-2 focus-visible:outline-gold',
                index === sceneAt && 'bg-white/10 font-medium text-ink-foreground',
              )}
            >
              {title}
            </button>
          ))}
        </nav>
      </header>
      <main className="mx-auto flex w-full max-w-7xl flex-1 flex-col gap-8 px-5 py-8 sm:px-10">
        <Picture key={sceneAt} scene={scene} stepAt={stepAt} onPick={setStepAt} />
        <Explanation key={`${sceneAt}-${stepAt}`} step={scene.steps[stepAt]} choicesTitle={scene.choicesTitle} />
        <footer className="mt-auto flex items-center justify-between gap-4">
          <p className="hidden text-sm text-muted-foreground sm:block">Use the arrow keys, or click a step.</p>
          <div className="flex gap-2">
            <Button variant="outline" size="lg" disabled={first} onClick={() => move(-1)}>
              <ArrowLeft aria-hidden /> Back
            </Button>
            <Button size="lg" disabled={last} onClick={() => move(1)}>
              Next <ArrowRight aria-hidden />
            </Button>
          </div>
        </footer>
      </main>
    </div>
  )
}

/** The steps so far. What comes later stays a dot, so that nobody reads ahead. */
function Picture({ scene, stepAt, onPick }: { scene: Scene; stepAt: number; onPick: (index: number) => void }) {
  return (
    <ol className="flex flex-wrap gap-y-4">
      {scene.steps.map((step, index) => {
        const { icon: Icon, look } = ACTORS[step.actor]
        const reached = index <= stepAt
        return (
          <li key={step.name} className="relative min-w-24 flex-1">
            {scene.connected && index > 0 && (
              <span aria-hidden className="absolute top-7 right-1/2 h-0.5 w-full bg-border">
                <span
                  className={cn(
                    'block h-full origin-left bg-gold transition-transform duration-500 motion-reduce:transition-none',
                    reached ? 'scale-x-100' : 'scale-x-0',
                  )}
                />
              </span>
            )}
            <button
              type="button"
              aria-current={index === stepAt ? 'step' : undefined}
              aria-label={step.name}
              onClick={() => onPick(index)}
              className="relative z-10 flex w-full flex-col items-center gap-2 rounded-lg px-1 text-center focus-visible:outline-2 focus-visible:outline-gold"
            >
              <span
                className={cn(
                  'grid size-14 place-items-center rounded-full transition-all duration-500 motion-reduce:transition-none',
                  reached ? look : 'scale-25 bg-border text-transparent',
                  index === stepAt && 'scale-110 ring-4 ring-gold/40',
                )}
              >
                <Icon className="size-6" aria-hidden />
              </span>
              <span
                className={cn(
                  'text-sm leading-tight transition-opacity duration-500',
                  !reached && 'opacity-0',
                  index === stepAt ? 'font-semibold' : 'text-muted-foreground',
                )}
              >
                {step.name}
              </span>
            </button>
          </li>
        )
      })}
    </ol>
  )
}

function Explanation({ step, choicesTitle }: { step: Step; choicesTitle: string }) {
  return (
    <section
      aria-live="polite"
      className="animate-in rounded-2xl border bg-card p-6 duration-500 fade-in slide-in-from-bottom-3 motion-reduce:animate-none sm:p-10"
    >
      <p className="text-sm text-muted-foreground">{ACTORS[step.actor].does}</p>
      <h1 className="mt-2 max-w-[32ch] text-3xl font-semibold tracking-tight text-balance sm:text-4xl">{step.says}</h1>
      {step.choices.length > 0 && (
        <div className="mt-8">
          <h2 className="text-sm text-muted-foreground">{choicesTitle}</h2>
          <ul className="mt-3 flex flex-wrap gap-3">
            {step.choices.map(({ label, chosen }, index) => (
              <li
                key={label}
                style={{ animationDelay: `${200 + index * 150}ms` }}
                className={cn(
                  'flex animate-in items-center gap-2 rounded-xl border px-4 py-2.5 text-lg duration-500 fill-mode-both fade-in motion-reduce:animate-none',
                  chosen ? 'border-good bg-good/10 font-medium text-good' : 'text-muted-foreground',
                )}
              >
                {chosen && <Check className="size-5" aria-label="Chosen" />}
                {label}
              </li>
            ))}
          </ul>
        </div>
      )}
      <p className="mt-8 max-w-[70ch] border-t pt-5 text-lg text-pretty">
        <span className="font-semibold">Why: </span>
        {step.why}
      </p>
    </section>
  )
}
