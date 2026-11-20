// Display helpers. Like the backend, any money math is done in whole cents (integers),
// never by adding floating-point numbers.

/** "1234.50" -> 123450 */
export function toCents(amount: string): number {
  const negative = amount.startsWith('-')
  const [whole, fraction = ''] = amount.replace('-', '').split('.')
  const cents = Number(whole) * 100 + Number((fraction + '00').slice(0, 2))
  return negative ? -cents : cents
}

/** 123450 -> "1234.50" */
export function fromCents(cents: number): string {
  const sign = cents < 0 ? '-' : ''
  const abs = Math.abs(cents)
  return `${sign}${Math.floor(abs / 100)}.${String(abs % 100).padStart(2, '0')}`
}

/** "1234.5", "CAD" -> "CAD 1,234.50". Number() is only used for display here. */
export function formatMoney(amount: string | null | undefined, currency: string): string {
  if (amount === null || amount === undefined) return '—'
  return new Intl.NumberFormat('en-CA', {
    style: 'currency',
    currency,
    currencyDisplay: 'code',
  }).format(Number(amount))
}

/** Today in the browser's time zone, as "2026-11-19". */
export function todayISO(): string {
  return new Date().toLocaleDateString('en-CA')
}

/** "2026-11" */
export function currentMonth(): string {
  return todayISO().slice(0, 7)
}

/** "2026-11" -> "November 2026" */
export function monthLabel(month: string, style: 'long' | 'short' = 'long'): string {
  const [year, mon] = month.split('-').map(Number)
  return new Date(year, mon - 1, 1).toLocaleDateString('en-CA', {
    month: style,
    year: style === 'long' ? 'numeric' : undefined,
  })
}

/** The `count` months ending at `end`, oldest first: ["2026-06", ..., "2026-11"] */
export function lastMonths(count: number, end: string): string[] {
  const [year, mon] = end.split('-').map(Number)
  return Array.from({ length: count }, (_, i) => {
    const d = new Date(year, mon - 1 - (count - 1 - i), 1)
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
  })
}

/** "2026-11-19" -> "Nov 19, 2026" */
export function formatDate(iso: string): string {
  const [year, mon, day] = iso.split('-').map(Number)
  return new Date(year, mon - 1, day).toLocaleDateString('en-CA', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

/** "groceries" -> "Groceries" */
export function categoryLabel(category: string): string {
  return category.charAt(0).toUpperCase() + category.slice(1)
}
