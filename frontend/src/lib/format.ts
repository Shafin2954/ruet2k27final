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

/** The city's codes that can stand in a step. The records keep the code; an officer reads words. */
const PLAIN: Record<string, string> = {
  RECOVERED: 'all the stolen money is frozen',
  PARTIAL: 'part of the stolen money is frozen',
  LOST: 'the money was gone before we could freeze it',
  REJECTED: 'turned down',
  DUPLICATE: 'the same theft was already reported',
  RELEASED: 'the freeze is lifted',
  RELEASE_REFUSED: 'the freeze stays',
  BASIS_INVALID: 'the document we cited does not allow it',
  EVIDENCE_MISSING: 'the rule asks for more evidence',
  POLICE_REPORT_REQUIRED: 'the rule asks for a police report',
  OVER_LIMIT: 'the amount is above the limit of the rule',
  WRONG_CHANNEL: 'it has to go to the other desk, day or night',
  DUPLICATE_REQUEST: 'this account already had a request in this case',
  INSUFFICIENT_BALANCE: 'the money had already left the account',
  FREEZE_ENDED: 'the freeze had already ended',
  BANK_TIMEOUT: 'no answer came, so we check whether it arrived',
  BANK_UNAVAILABLE: 'the bank’s system was down',
  BANK_NOT_CONNECTED: 'this bank is not connected to us',
}

/** "Closed the case: RECOVERED" -> "Closed the case: all the stolen money is frozen" */
export function inPlainWords(text: string): string {
  return text.replace(/\b[A-Z]+(?:_[A-Z]+)*\b/g, (code) => PLAIN[code] ?? code)
}

/** Whole minutes from one city time to another. */
export function minutesBetween(start: string, end: string): number {
  return Math.round((Date.parse(end) - Date.parse(start)) / 60_000)
}
