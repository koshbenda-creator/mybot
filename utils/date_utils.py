from datetime import date, timedelta
from typing import Set


def is_weekend(d: date) -> bool:
    return d.weekday() >= 5  # Saturday=5, Sunday=6


def resolve_date(d: date, holidays: Set[date]) -> date:
    """
    Правило переноса:
    - если суббота → пятница (d - 1)
    - иначе: двигаем вперёд пока не найдём рабочий непраздничный день
    """
    if d.weekday() == 5:  # Saturday
        candidate = d - timedelta(days=1)
        # пятница может тоже оказаться праздником — двигаем назад до рабочего
        while candidate in holidays or candidate.weekday() >= 5:
            candidate -= timedelta(days=1)
        return candidate
    else:
        candidate = d
        while candidate.weekday() >= 5 or candidate in holidays:
            candidate += timedelta(days=1)
        return candidate


def get_visit_dates_for_month(
    year: int,
    month: int,
    days: list[int],
    holidays: Set[date],
    from_date: date | None = None,
) -> list[date]:
    """
    Возвращает список дат визитов для месяца с учётом переноса.
    from_date — если задан, возвращаем только даты >= from_date.
    """
    result = []
    for day in days:
        try:
            raw = date(year, month, day)
        except ValueError:
            continue  # день не существует в этом месяце
        resolved = resolve_date(raw, holidays)
        if from_date and resolved < from_date:
            continue
        result.append(resolved)
    return sorted(set(result))


def get_future_visit_dates(
    visit_days: list[int],
    holidays: Set[date],
    from_date: date,
    months_ahead: int = 3,
) -> list[date]:
    """
    Получить список будущих дат визитов на несколько месяцев вперёд.
    """
    result = []
    current = from_date.replace(day=1)
    for _ in range(months_ahead + 1):
        dates = get_visit_dates_for_month(
            current.year, current.month, visit_days, holidays, from_date=from_date
        )
        result.extend(dates)
        # следующий месяц
        if current.month == 12:
            current = current.replace(year=current.year + 1, month=1)
        else:
            current = current.replace(month=current.month + 1)
    return sorted(set(result))


def parse_visit_days(raw: str) -> list[int] | None:
    """
    Парсит строки "5,10,20" / "5 10 20" / "5.10.20"
    Возвращает None если невалидно.
    """
    import re
    parts = re.split(r"[,\s.]+", raw.strip())
    try:
        days = [int(p) for p in parts if p]
        if not days:
            return None
        if any(d < 1 or d > 31 for d in days):
            return None
        return sorted(set(days))
    except ValueError:
        return None


def parse_coordinates(raw: str) -> tuple[float, float] | None:
    """
    Парсит "lat,lon" или "lat lon"
    """
    import re
    parts = re.split(r"[,\s]+", raw.strip())
    if len(parts) != 2:
        return None
    try:
        lat = float(parts[0])
        lon = float(parts[1])
        if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
            return None
        return lat, lon
    except ValueError:
        return None


def parse_date_ddmmyyyy(raw: str) -> date | None:
    try:
        return date(int(raw[6:10]), int(raw[3:5]), int(raw[0:2]))
    except Exception:
        return None


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance in metres between two WGS84 points."""
    from math import radians, sin, cos, sqrt, atan2
    R = 6_371_000
    phi1, phi2 = radians(lat1), radians(lat2)
    dphi = radians(lat2 - lat1)
    dlambda = radians(lon2 - lon1)
    a = sin(dphi / 2) ** 2 + cos(phi1) * cos(phi2) * sin(dlambda / 2) ** 2
    return 2 * R * atan2(sqrt(a), sqrt(1 - a))
