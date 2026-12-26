import type { Forecast } from '../api/types'
import { formatDate, formatMoney } from './format'

/** The forecast in words, shared by the Forecast page and the dashboard. */
export function forecastHeadline(data: Forecast): { title: string; detail: string; short: boolean } {
  if (data.runs_out_on === null) {
    const years = data.months_checked / 12
    return { title: `Your money lasts more than ${years} years`, detail: 'If you keep to your budgets.', short: false }
  }
  // Compare as UTC so daylight saving can't add or remove a day.
  const days = Math.round((Date.parse(data.runs_out_on) - Date.parse(data.today)) / 86_400_000)
  if (days === 0) return { title: "You're already below zero", detail: 'Your accounts add up to less than nothing.', short: true }
  const time = days < 60 ? `${days} ${days === 1 ? 'day' : 'days'}` : `about ${Math.round(days / 30.4)} months`
  const last = data.months.at(-1)
  if (last && !last.end_balance.startsWith('-')) {
    // Below zero only until income arrives later that month, e.g. rent on the 1st, money from home on the 5th.
    return {
      title: `You'll be short around ${formatDate(data.runs_out_on)}`,
      detail: `That's ${time} from now. Payments come before your income that month, so your balance drops ${formatMoney(last.lowest_balance.replace('-', ''), data.currency)} below zero before it recovers.`,
      short: true,
    }
  }
  return { title: `Your money runs out around ${formatDate(data.runs_out_on)}`, detail: `That's ${time} from now.`, short: true }
}
