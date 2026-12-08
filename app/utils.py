"""Shared date/time, distance, cost, and security utility helpers."""

from __future__ import annotations

import math
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import urljoin, urlparse

from flask import request

# India Standard Time (UTC+05:30, no DST) ensures consistent slot validation on Vercel (UTC)
IST = timezone(timedelta(hours=5, minutes=30))


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


def ist_now_naive() -> datetime:
    """Return current wall-clock datetime in IST without tzinfo for date/time comparisons."""
    return datetime.now(IST).replace(tzinfo=None)


def is_safe_redirect_url(target: str | None) -> bool:
    """Validate that a redirect target points only to the current host."""
    if not target:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ("http", "https") and ref_url.netloc == test_url.netloc


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers between two coordinates."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def calculate_estimated_cost(
    power_kw: float,
    price_per_kwh: Decimal | float,
    duration_minutes: int,
    efficiency_factor: float = 0.85,
) -> tuple[Decimal, float]:
    """Compute estimated energy (kWh) and estimated INR cost for a charging session."""
    hours = Decimal(duration_minutes) / Decimal(60)
    estimated_kwh = Decimal(str(power_kw)) * hours * Decimal(str(efficiency_factor))
    rate = Decimal(str(price_per_kwh))
    estimated_cost = (estimated_kwh * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return estimated_cost, float(estimated_kwh.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def generate_time_slots(
    opening_time: time,
    closing_time: time,
    is_24_hours: bool = False,
    step_minutes: int = 30,
) -> list[str]:
    """Generate HH:MM slot start options within station operating hours."""
    start_dt = datetime.combine(datetime.today().date(), time(0, 0) if is_24_hours else opening_time)
    end_dt = datetime.combine(datetime.today().date(), time(23, 59) if is_24_hours else closing_time)
    slots: list[str] = []
    cursor = start_dt
    while cursor + timedelta(minutes=step_minutes) <= end_dt:
        slots.append(cursor.strftime("%H:%M"))
        cursor += timedelta(minutes=step_minutes)
    return slots
