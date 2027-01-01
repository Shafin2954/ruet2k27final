/** An hourglass whose last grains are still falling: there is time to act. */
export function Logo() {
  return (
    <span className="flex items-center gap-2.5 font-semibold tracking-tight">
      <svg viewBox="0 0 24 24" className="size-6 text-gold" fill="none" aria-hidden>
        <path
          d="M6 3h12M6 21h12M7.5 3v3.2c0 2.6 4.5 4 4.5 5.8s-4.5 3.200-4.500 5.800V21M16.500 3v3.200c0 2.600-4.500 4-4.500 5.800s4.500 3.200 4.500 5.800V21"
          stroke="currentColor"
          strokeWidth="1.7"
          strokeLinecap="round"
        />
        <path d="M9.500 20.200c.4-1.500 1.400-2.200 2.500-2.200s2.100.7 2.500 2.200z" fill="currentColor" />
      </svg>
      Golden Hour
    </span>
  )
}
