"""Landing page and authenticated user dashboard routes."""

from flask import render_template
from flask_login import current_user, login_required

from app.main import main_bp
from app.models import Booking, Charger, Station
from app.utils import ist_now_naive


@main_bp.route("/")
def index():
    """Marketing homepage with featured Coimbatore demo stations and demo stats."""
    featured_stations = (
        Station.query.filter_by(status="active")
        .order_by(Station.id.asc())
        .limit(4)
        .all()
    )
    total_stations = Station.query.filter_by(status="active").count()
    total_chargers = Charger.query.count()
    available_chargers = (
        Charger.query.join(Station)
        .filter(Station.status == "active", Charger.availability_status == "available")
        .count()
    )

    demo_stats = {
        "stations": total_stations,
        "chargers": total_chargers,
        "available_chargers": available_chargers,
        "avg_rating": "4.8 / 5",
    }

    return render_template(
        "main/index.html",
        featured_stations=featured_stations,
        demo_stats=demo_stats,
    )


@main_bp.route("/dashboard")
@login_required
def dashboard():
    """Authenticated user dashboard with booking KPIs and recommended stations."""
    now_ist = ist_now_naive()
    user_bookings = (
        Booking.query.filter_by(user_id=current_user.id)
        .order_by(Booking.booking_date.desc(), Booking.start_time.desc())
        .all()
    )

    total_bookings = len(user_bookings)
    upcoming_bookings = [
        b
        for b in user_bookings
        if b.booking_status in ("confirmed", "in_progress")
        and b.start_datetime_naive >= now_ist
    ]
    completed_bookings = [
        b for b in user_bookings if b.booking_status == "completed"
    ]

    recommended_stations = (
        Station.query.filter_by(status="active")
        .order_by(Station.id.asc())
        .limit(3)
        .all()
    )

    recent_bookings = user_bookings[:5]

    return render_template(
        "main/dashboard.html",
        total_bookings=total_bookings,
        upcoming_count=len(upcoming_bookings),
        completed_count=len(completed_bookings),
        upcoming_bookings=upcoming_bookings[:3],
        recent_bookings=recent_bookings,
        recommended_stations=recommended_stations,
    )
