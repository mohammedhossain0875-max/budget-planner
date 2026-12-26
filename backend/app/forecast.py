"""When does the money run out? A day-by-day simulation of your balance.

Decisions 35 and 36:
- Everyday spending is assumed to follow your budgets, spread evenly over each month.
- Recurring items happen on their dates, including recurring income.
- A recurring expense uses up its category's budget first, so rent with both a
  budget and a recurring payment is only counted once.
All amounts are in minor units of one currency (the user's local currency).
"""

from dataclasses import dataclass, field
from datetime import date, timedelta

MONTHS_AHEAD = 24


@dataclass
class Flow:
    """One future recurring payment."""

    on: date
    kind: str  # expense or income
    category: str
    amount: int


@dataclass
class Month:
    start: date
    end: date  # exclusive
    budgets: dict[str, int]  # category -> limit
    already_spent: dict[str, int] = field(default_factory=dict)  # only for the current month


@dataclass
class MonthResult:
    start: date
    income: int
    recurring: int
    everyday: int
    lowest_balance: int  # can be below zero even if the month ends above it
    end_balance: int


def simulate(today: date, balance: int, months: list[Month], flows: list[Flow]) -> tuple[date | None, list[MonthResult]]:
    """Returns (first day the balance is below zero, or None) and a row per month,
    ending with the month the money runs out."""
    runs_out_on = today if balance < 0 else None
    tomorrow = today + timedelta(days=1)
    results = []

    for month in months:
        first_day = max(month.start, tomorrow)
        # Anything still waiting from today or earlier is counted tomorrow.
        month_flows = [f for f in flows if first_day <= max(f.on, tomorrow) < month.end]

        recurring_by_category: dict[str, int] = {}
        change_on: dict[date, int] = {}
        income = recurring = 0
        for flow in month_flows:
            day = max(flow.on, tomorrow)
            if flow.kind == "income":
                income += flow.amount
                change_on[day] = change_on.get(day, 0) + flow.amount
            else:
                recurring += flow.amount
                change_on[day] = change_on.get(day, 0) - flow.amount
                recurring_by_category[flow.category] = recurring_by_category.get(flow.category, 0) + flow.amount

        everyday = sum(
            max(0, limit - month.already_spent.get(category, 0) - recurring_by_category.get(category, 0))
            for category, limit in month.budgets.items()
        )
        days = max(0, (month.end - first_day).days)
        if days == 0:
            everyday = 0  # it's the last day of the month

        lowest = balance
        for i in range(days):
            day = first_day + timedelta(days=i)
            # Whole cents each day that add up exactly to `everyday` by the end of the month.
            balance -= everyday * (i + 1) // days - everyday * i // days
            balance += change_on.get(day, 0)
            lowest = min(lowest, balance)
            if balance < 0 and runs_out_on is None:
                runs_out_on = day

        results.append(MonthResult(month.start, income, recurring, everyday, lowest, balance))
        if runs_out_on is not None:
            break

    return runs_out_on, results
