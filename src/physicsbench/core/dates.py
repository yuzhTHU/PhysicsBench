"""Date arithmetic shared by fetchers and catalogue reporting."""
import calendar
from datetime import date


def three_months_before(day: date) -> date:
    month = (day.month - 4) % 12 + 1
    year = day.year - (day.month <= 3)
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))
