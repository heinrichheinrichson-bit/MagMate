"""Calendar recurrence rules shared by the calendar and the overview."""
from calendar import monthrange


RECURRENCES = {
    "": "Keine Wiederholung",
    "weekly": "Wöchentlich am selben Wochentag",
    "monthly": "Monatlich am selben Kalendertag",
    "monthly_weekday": "Monatlich: gleicher Wochentag (1.–5.)",
    "monthly_last": "Monatlich: letzter gleicher Wochentag",
    "yearly": "Jährlich am selben Datum",
}


def occurs_on(first, day, rule):
    if day < first:
        return False
    if not rule:
        return day == first
    if rule == "weekly":
        return day.weekday() == first.weekday()
    if rule == "monthly":
        return day.day == first.day
    if rule == "yearly":
        return (day.month, day.day) == (first.month, first.day)
    if day.weekday() != first.weekday():
        return False
    if rule == "monthly_weekday":
        return (day.day - 1) // 7 == (first.day - 1) // 7
    return day.day + 7 > monthrange(day.year, day.month)[1]
