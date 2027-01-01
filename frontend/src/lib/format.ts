export const BANKS: Record<string, string> = {
  BCB: 'Byte City Bank',
  DOEL: 'Doel Wallet',
  NEON: 'Neon Bank',
  OHB: 'Old Harbour Bank',
  SKY: 'Skyline Bank',
}

export function taka(amount: number | null | undefined): string {
  return amount == null ? '–' : `৳${amount.toLocaleString('en-IN')}`
}

export function dollars(amount: number): string {
  return `$${amount.toFixed(amount >= 1 ? 2 : 4)}`
}

/** City time comes as text with its own zone: show its clock as it is. */
export function cityClock(time: string | null): string {
  return time ? time.slice(11, 16) : ''
}

export function realTime(time: string): string {
  const utc = /[zZ]|[+-]\d\d:\d\d$/.test(time) ? time : `${time}Z`
  return new Date(utc).toLocaleString('en-GB', {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
}

/** "NOT_VALID" -> "Not valid" */
export function words(code: string): string {
  const text = code.toLowerCase().replaceAll('_', ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}
