// Chart.js only bundles the pieces you register, which keeps the app small.

import {
  ArcElement,
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LinearScale,
  LineElement,
  PointElement,
  Tooltip,
} from 'chart.js'

ChartJS.register(ArcElement, BarElement, CategoryScale, LinearScale, LineElement, PointElement, Filler, Tooltip, Legend)
ChartJS.defaults.font.family = 'ui-sans-serif, system-ui, "Segoe UI", Roboto, sans-serif'
ChartJS.defaults.color = '#475569' // slate-600

// One fixed color per category, so "groceries" is the same color on every chart.
export const CATEGORY_COLORS: Record<string, string> = {
  rent: '#1f8a65',
  groceries: '#3b82f6',
  dining: '#f59e0b',
  transit: '#8b5cf6',
  utilities: '#06b6d4',
  phone: '#ec4899',
  tuition: '#ef4444',
  books: '#84cc16',
  health: '#14b8a6',
  clothing: '#f97316',
  entertainment: '#a855f7',
  fees: '#b45309',
  'family support': '#0ea5e9',
  salary: '#22c55e',
  other: '#94a3b8',
}

export const RATE_COLOR = '#1f8a65'
export const SHORTFALL_COLOR = '#dc2626'
export const INCOME_COLOR = '#1f8a65'
export const EXPENSE_COLOR = '#f59e0b'
