"""Mini proyecto de evaluación: lista de actividades de un club."""
from datetime import date, timedelta


def upcoming(activities, today: date, days: int = 14):
    limit = today + timedelta(days=days)
    return sorted([a for a in activities if today <= a["date"] <= limit], key=lambda a: a["date"])
