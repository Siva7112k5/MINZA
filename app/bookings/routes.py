"""Transaction-safe EV charging slot reservation, slot API, and booking history routes."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from flask import (
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required

from app.bookings import bookings_bp
from app.bookings.forms import BookingForm
from app.extensions import db
from app.models import Booking, Charger, Station
from app.utils import calculate_estimated_cost, generate_time_slots, ist_now_naive

ACTIVE_BOOKING_STATUSES = ("confirmed", "in_progress")


def _slot_conflicts(
    charger_id: int,
    target_date: date,
    start_t: time,
    end_t: time,
) -> bool:
    """Return True if an active booking overlaps [start_t, end_t) on target_date."""
    conflict = (
        Booking.query.filter(
            Booking.charger_id == charger_id,
            Booking.booking_date == target_date,
            Booking.booking_status.in_(ACTIVE_BOOKING_STATUSES),
            Booking.start_time < end_t,
            Booking.end_time > start_t,
        )
        .first()
    )
    return conflict is not None


def _within_operating_hours(
    station: Station, target_date: date, start_t: time, end_dt: datetime
) -> bool:
    """Verify reservation stays within same-day station operating hours."""
    if end_dt.date() != target_date:
        return False
    if station.is_24_hours:
        return True
    return start_t >= station.opening_time and end_dt.time() <= station.closing_time


def _build_slot_availability(
    station: Station, charger: Charger, target_date: date, duration_minutes: int
) -> list[dict]:
    """Build all possible start slots for a date with availability & reason flags."""
    now_ist = ist_now_naive()
    raw_slots = generate_time_slots(
        station.opening_time,
        station.closing_time,
        is_24_hours=station.is_24_hours,
        step_minutes=current_app.config.get("SLOT_STEP_MINUTES", 30),
    )
    existing_bookings = Booking.query.filter(
        Booking.charger_id == charger.id,
        Booking.booking_date == target_date,
        Booking.booking_status.in_(ACTIVE_BOOKING_STATUSES),
    ).all()

    slot_items: list[dict] = []
    for slot_str in raw_slots:
        hh, mm = map(int, slot_str.split(":"))
        start_t = time(hh, mm)
        start_dt = datetime.combine(target_date, start_t)
        end_dt = start_dt + timedelta(minutes=duration_minutes)

        if not _within_operating_hours(station, target_date, start_t, end_dt):
            continue

        reason = None
        available = True

        if station.status != "active":
            available = False
            reason = "Station unavailable"
        elif charger.availability_status != "available":
            available = False
            reason = f"Charger {charger.availability_status}"
        elif start_dt <= now_ist:
            available = False
            reason = "Past time"
        else:
            end_t = end_dt.time()
            for existing in existing_bookings:
                if existing.start_time < end_t and existing.end_time > start_t:
                    available = False
                    reason = "Already booked"
                    break

        slot_items.append(
            {
                "time": slot_str,
                "label": f"{start_dt.strftime('%I:%M %p').lstrip('0')} – {end_dt.strftime('%I:%M %p').lstrip('0')}",
                "available": available,
                "reason": reason,
            }
        )
    return slot_items


@bookings_bp.route("/bookings/api/slots")
@login_required
def api_slots():
    """Return slot availability and live cost estimate JSON for a station charger."""
    station_id = request.args.get("station_id", type=int)
    charger_id = request.args.get("charger_id", type=int)
    date_str = (request.args.get("date") or "").strip()
    duration = request.args.get("duration", default=60, type=int)

    station = db.session.get(Station, station_id) if station_id else None
    charger = db.session.get(Charger, charger_id) if charger_id else None

    if not station or not charger or charger.station_id != station.id:
        return jsonify({"error": "Invalid station or charger selection."}), 400

    allowed_durations = current_app.config.get("ALLOWED_DURATIONS", (30, 60, 90, 120, 180))
    if duration not in allowed_durations:
        duration = 60

    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"error": "Invalid date format."}), 400

    if target_date < ist_now_naive().date():
        return jsonify(
            {
                "slots": [],
                "estimated_cost": 0.0,
                "estimated_kwh": 0.0,
                "error": "Past dates cannot be booked.",
            }
        )

    slots = _build_slot_availability(station, charger, target_date, duration)
    est_cost, est_kwh = calculate_estimated_cost(
        charger.power_kw,
        charger.price_per_kwh,
        duration,
        current_app.config.get("CHARGING_EFFICIENCY_FACTOR", 0.85),
    )

    return jsonify(
        {
            "slots": slots,
            "estimated_cost": float(est_cost),
            "estimated_kwh": est_kwh,
            "price_per_kwh": float(charger.price_per_kwh),
            "power_kw": charger.power_kw,
            "charger_status": charger.availability_status,
        }
    )


def _render_booking_page(
    station: Station,
    chargers: list[Charger],
    form: BookingForm,
    selected_charger: Charger,
    selected_date: date,
    selected_duration: int,
    today_ist: date,
    status_code: int = 200,
):
    """Render the booking page with slot availability and estimated cost context."""
    initial_slots = _build_slot_availability(
        station, selected_charger, selected_date, selected_duration
    )
    est_cost, est_kwh = calculate_estimated_cost(
        selected_charger.power_kw,
        selected_charger.price_per_kwh,
        selected_duration,
        current_app.config.get("CHARGING_EFFICIENCY_FACTOR", 0.85),
    )
    return (
        render_template(
            "bookings/book.html",
            station=station,
            chargers=chargers,
            form=form,
            today_iso=today_ist.isoformat(),
            initial_slots=initial_slots,
            selected_charger=selected_charger,
            initial_est_cost=float(est_cost),
            initial_est_kwh=est_kwh,
        ),
        status_code,
    )


@bookings_bp.route("/book/<int:station_id>", methods=["GET", "POST"])
@login_required
def create_booking(station_id: int):
    """Render and process a transaction-safe charging slot reservation."""
    station = db.session.get(Station, station_id)
    if station is None:
        abort(404)

    chargers = station.chargers
    if not chargers:
        flash("This station currently has no chargers configured.", "warning")
        return redirect(url_for("stations.station_detail", station_id=station.id))

    now_ist = ist_now_naive()
    today_ist = now_ist.date()

    form = BookingForm()
    form.charger_id.choices = [
        (
            c.id,
            f"{c.charger_name} · {c.connector_type} · {c.power_kw:g} kW (₹{c.price_per_kwh}/kWh) — {c.availability_status.title()}",
        )
        for c in chargers
    ]

    all_slots = generate_time_slots(
        station.opening_time,
        station.closing_time,
        is_24_hours=station.is_24_hours,
        step_minutes=current_app.config.get("SLOT_STEP_MINUTES", 30),
    )
    form.start_time.choices = [(s, s) for s in all_slots]

    if request.method == "GET":
        requested_charger = request.args.get("charger_id", type=int)
        if requested_charger and any(c.id == requested_charger for c in chargers):
            form.charger_id.data = requested_charger
        else:
            avail_first = next((c for c in chargers if c.availability_status == "available"), chargers[0])
            form.charger_id.data = avail_first.id
        form.booking_date.data = today_ist

    selected_charger = db.session.get(Charger, form.charger_id.data or chargers[0].id) or chargers[0]
    selected_date = form.booking_date.data or today_ist
    selected_duration = form.duration_minutes.data or 60

    if form.validate_on_submit():
        charger_id = form.charger_id.data
        booking_date = form.booking_date.data
        start_time_str = form.start_time.data
        duration_minutes = form.duration_minutes.data

        allowed_durations = current_app.config.get("ALLOWED_DURATIONS", (30, 60, 90, 120, 180))
        if duration_minutes not in allowed_durations:
            flash("Invalid charging duration selected.", "danger")
            return redirect(url_for("bookings.create_booking", station_id=station.id))

        try:
            hh, mm = map(int, start_time_str.split(":"))
            start_t = time(hh, mm)
        except (ValueError, AttributeError):
            flash("Invalid start time format.", "danger")
            return redirect(url_for("bookings.create_booking", station_id=station.id))

        start_dt = datetime.combine(booking_date, start_t)
        end_dt = start_dt + timedelta(minutes=duration_minutes)
        end_t = end_dt.time()

        # Server-side date & time guards
        if booking_date < today_ist:
            flash("Cannot book a charging slot in the past.", "danger")
            return _render_booking_page(
                station, chargers, form, selected_charger, selected_date, selected_duration, today_ist, 400
            )

        if start_dt <= ist_now_naive():
            flash("Please select a future time slot.", "danger")
            return _render_booking_page(
                station, chargers, form, selected_charger, selected_date, selected_duration, today_ist, 400
            )

        if not _within_operating_hours(station, booking_date, start_t, end_dt):
            flash(
                "Selected slot and duration exceed this station's operating hours.",
                "danger",
            )
            return _render_booking_page(
                station, chargers, form, selected_charger, selected_date, selected_duration, today_ist, 400
            )

        # Transaction-safe booking with row lock on charger
        try:
            locked_charger = (
                db.session.execute(
                    db.select(Charger)
                    .where(Charger.id == charger_id, Charger.station_id == station.id)
                    .with_for_update()
                ).scalar_one_or_none()
            )

            if station.status != "active":
                db.session.rollback()
                flash("This charging station is currently unavailable.", "danger")
                return redirect(url_for("stations.station_detail", station_id=station.id))

            if locked_charger is None:
                db.session.rollback()
                flash("Selected charger does not belong to this station.", "danger")
                return redirect(url_for("bookings.create_booking", station_id=station.id))

            if locked_charger.availability_status != "available":
                db.session.rollback()
                flash(
                    f"Charger {locked_charger.charger_name} is currently {locked_charger.availability_status}. Please choose an available charger.",
                    "danger",
                )
                return _render_booking_page(
                    station, chargers, form, locked_charger, booking_date, duration_minutes, today_ist, 409
                )

            if _slot_conflicts(locked_charger.id, booking_date, start_t, end_t):
                db.session.rollback()
                flash(
                    "That time slot overlaps an existing reservation on this charger. Please choose another slot.",
                    "danger",
                )
                return _render_booking_page(
                    station, chargers, form, locked_charger, booking_date, duration_minutes, today_ist, 409
                )

            est_cost, _ = calculate_estimated_cost(
                locked_charger.power_kw,
                locked_charger.price_per_kwh,
                duration_minutes,
                current_app.config.get("CHARGING_EFFICIENCY_FACTOR", 0.85),
            )

            booking_ref = Booking.generate_reference(booking_date)
            while Booking.query.filter_by(booking_reference=booking_ref).first():
                booking_ref = Booking.generate_reference(booking_date)

            booking = Booking(
                booking_reference=booking_ref,
                user_id=current_user.id,
                station_id=station.id,
                charger_id=locked_charger.id,
                booking_date=booking_date,
                start_time=start_t,
                end_time=end_t,
                estimated_cost=est_cost,
                booking_status="confirmed",
            )
            db.session.add(booking)
            db.session.commit()

            flash("Charging slot reserved successfully!", "success")
            return redirect(
                url_for(
                    "bookings.booking_confirmation",
                    booking_reference=booking.booking_reference,
                )
            )
        except Exception:
            db.session.rollback()
            flash("Unable to complete reservation due to a server error. Please try again.", "danger")
            return redirect(url_for("bookings.create_booking", station_id=station.id))

    return _render_booking_page(
        station, chargers, form, selected_charger, selected_date, selected_duration, today_ist, 200
    )


@bookings_bp.route("/bookings/<string:booking_reference>")
@login_required
def booking_confirmation(booking_reference: str):
    """Display booking confirmation and estimated cost summary."""
    booking = Booking.query.filter_by(booking_reference=booking_reference).first_or_404()
    if booking.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    return render_template("bookings/confirmation.html", booking=booking)


@bookings_bp.route("/my-bookings")
@login_required
def my_bookings():
    """List user bookings separated into upcoming, completed, and cancelled views."""
    tab = (request.args.get("tab") or "all").strip().lower()
    now_ist = ist_now_naive()

    all_bookings = (
        Booking.query.filter_by(user_id=current_user.id)
        .order_by(Booking.booking_date.desc(), Booking.start_time.desc())
        .all()
    )

    upcoming = [
        b
        for b in all_bookings
        if b.booking_status in ACTIVE_BOOKING_STATUSES
        and b.start_datetime_naive >= now_ist
    ]
    completed = [b for b in all_bookings if b.booking_status == "completed"]
    cancelled = [b for b in all_bookings if b.booking_status == "cancelled"]

    if tab == "upcoming":
        visible_bookings = upcoming
    elif tab == "completed":
        visible_bookings = completed
    elif tab == "cancelled":
        visible_bookings = cancelled
    else:
        tab = "all"
        visible_bookings = all_bookings

    return render_template(
        "bookings/my_bookings.html",
        bookings=visible_bookings,
        active_tab=tab,
        counts={
            "all": len(all_bookings),
            "upcoming": len(upcoming),
            "completed": len(completed),
            "cancelled": len(cancelled),
        },
        now_ist=now_ist,
    )


@bookings_bp.route("/bookings/<int:booking_id>/cancel", methods=["POST"])
@login_required
def cancel_booking(booking_id: int):
    """Cancel an upcoming confirmed reservation owned by the user (or admin)."""
    booking = db.session.get(Booking, booking_id)
    if booking is None:
        abort(404)

    if booking.user_id != current_user.id and not current_user.is_admin:
        abort(403)

    if not booking.can_be_cancelled():
        flash(
            "This booking cannot be cancelled because it is already completed, cancelled, or in the past.",
            "warning",
        )
        return redirect(url_for("bookings.my_bookings"))

    booking.booking_status = "cancelled"
    db.session.commit()
    flash(f"Reservation {booking.booking_reference} has been cancelled.", "info")
    return redirect(url_for("bookings.my_bookings"))
