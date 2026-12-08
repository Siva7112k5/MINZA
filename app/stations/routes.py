"""Station discovery, filtering, sorting, and detail view routes."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from flask import abort, render_template, request

from app.extensions import db
from app.models import Charger, Station
from app.stations import stations_bp
from app.utils import generate_time_slots, haversine_km, ist_now_naive


def _parse_float(raw: str | None) -> float | None:
    if not raw:
        return None
    try:
        return float(raw.strip())
    except ValueError:
        return None


@stations_bp.route("/stations")
def list_stations():
    """Discover, search, filter, and sort EV charging stations."""
    q = (request.args.get("q") or "").strip()
    connector = (request.args.get("connector") or "").strip()
    speed = (request.args.get("speed") or "").strip()
    max_price_raw = (request.args.get("max_price") or "").strip()
    available_only = request.args.get("available_only") in {"1", "true", "on", "yes"}
    sort = (request.args.get("sort") or "recommended").strip()

    user_lat = _parse_float(request.args.get("lat"))
    user_lng = _parse_float(request.args.get("lng"))
    has_user_coords = (
        user_lat is not None
        and user_lng is not None
        and -90.0 <= user_lat <= 90.0
        and -180.0 <= user_lng <= 180.0
    )

    max_price: Decimal | None = None
    if max_price_raw:
        try:
            max_price = Decimal(max_price_raw)
        except InvalidOperation:
            max_price = None

    query = Station.query
    if q:
        like_term = f"%{q}%"
        query = query.filter(
            db.or_(
                Station.name.ilike(like_term),
                Station.address.ilike(like_term),
                Station.city.ilike(like_term),
            )
        )

    stations_raw = query.order_by(Station.id.asc()).all()

    filtered_items: list[dict] = []
    for station in stations_raw:
        chargers = station.chargers

        if connector and not any(c.connector_type == connector for c in chargers):
            continue
        if speed and not any(c.charging_speed == speed for c in chargers):
            continue
        if max_price is not None and not any(
            Decimal(c.price_per_kwh) <= max_price for c in chargers
        ):
            continue
        if available_only and station.available_chargers_count <= 0:
            continue

        distance_km = (
            haversine_km(user_lat, user_lng, station.latitude, station.longitude)
            if has_user_coords
            else None
        )
        filtered_items.append({"station": station, "distance_km": distance_km})

    # Sorting
    if sort == "price_asc":
        filtered_items.sort(
            key=lambda item: float(item["station"].min_price_per_kwh or Decimal("9999"))
        )
    elif sort == "price_desc":
        filtered_items.sort(
            key=lambda item: float(item["station"].min_price_per_kwh or Decimal("0")),
            reverse=True,
        )
    elif sort == "available_desc":
        filtered_items.sort(
            key=lambda item: item["station"].available_chargers_count,
            reverse=True,
        )
    elif sort == "speed_desc":
        filtered_items.sort(
            key=lambda item: item["station"].max_power_kw,
            reverse=True,
        )
    elif sort == "distance" and has_user_coords:
        filtered_items.sort(key=lambda item: item["distance_km"] or 999999.0)

    # Filter dropdown options derived from DB
    all_connectors = sorted(
        {row[0] for row in db.session.query(Charger.connector_type).distinct().all()}
    )
    all_speeds = ["Ultra-Fast DC", "Fast DC", "Standard AC"]

    map_stations = [
        item["station"].to_map_dict(distance_km=item["distance_km"])
        for item in filtered_items
    ]

    return render_template(
        "stations/list.html",
        station_items=filtered_items,
        map_stations=map_stations,
        all_connectors=all_connectors,
        all_speeds=all_speeds,
        filters={
            "q": q,
            "connector": connector,
            "speed": speed,
            "max_price": max_price_raw,
            "available_only": available_only,
            "sort": sort,
            "lat": user_lat if has_user_coords else "",
            "lng": user_lng if has_user_coords else "",
        },
        has_user_coords=has_user_coords,
    )


@stations_bp.route("/stations/<int:station_id>")
def station_detail(station_id: int):
    """Display full station specifications, map coordinates, chargers, and booking CTA."""
    station = db.session.get(Station, station_id)
    if station is None:
        abort(404)

    today = ist_now_naive().date()
    preview_slots = generate_time_slots(
        station.opening_time,
        station.closing_time,
        is_24_hours=station.is_24_hours,
        step_minutes=60,
    )[:8]

    return render_template(
        "stations/detail.html",
        station=station,
        map_station=station.to_map_dict(),
        today_iso=today.isoformat(),
        preview_slots=preview_slots,
    )
