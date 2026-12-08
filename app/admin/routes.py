"""Server-protected administrator routes for stations, chargers, bookings, users, and reports."""

from __future__ import annotations

from datetime import time
from decimal import Decimal, InvalidOperation

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func

from app.admin import admin_bp
from app.admin.decorators import admin_required
from app.admin.forms import ChargerForm, StationForm
from app.extensions import db
from app.models import Booking, Charger, Station, User

VALID_CHARGER_STATUSES = ("available", "occupied", "maintenance", "offline")
VALID_BOOKING_STATUSES = ("confirmed", "in_progress", "completed", "cancelled")


@admin_bp.route("/")
@admin_required
def dashboard():
    """Admin overview dashboard with KPI metrics and operational reports."""
    total_users = User.query.count()
    total_stations = Station.query.count()
    active_stations = Station.query.filter_by(status="active").count()
    total_chargers = Charger.query.count()
    available_chargers = Charger.query.filter_by(availability_status="available").count()
    total_bookings = Booking.query.count()
    confirmed_bookings = Booking.query.filter_by(booking_status="confirmed").count()
    completed_bookings = Booking.query.filter_by(booking_status="completed").count()

    est_revenue = (
        db.session.query(func.coalesce(func.sum(Booking.estimated_cost), 0))
        .filter(Booking.booking_status != "cancelled")
        .scalar()
    )

    connector_report = (
        db.session.query(
            Charger.connector_type,
            func.count(Charger.id),
            func.avg(Charger.price_per_kwh),
        )
        .group_by(Charger.connector_type)
        .order_by(func.count(Charger.id).desc())
        .all()
    )

    station_report = (
        db.session.query(
            Station.id,
            Station.name,
            func.count(Booking.id).label("booking_count"),
            func.coalesce(func.sum(Booking.estimated_cost), 0).label("est_total"),
        )
        .outerjoin(Booking, Station.id == Booking.station_id)
        .group_by(Station.id, Station.name)
        .order_by(func.count(Booking.id).desc(), Station.id.asc())
        .limit(6)
        .all()
    )

    recent_bookings = (
        Booking.query.order_by(Booking.created_at.desc()).limit(8).all()
    )

    return render_template(
        "admin/dashboard.html",
        metrics={
            "total_users": total_users,
            "total_stations": total_stations,
            "active_stations": active_stations,
            "total_chargers": total_chargers,
            "available_chargers": available_chargers,
            "total_bookings": total_bookings,
            "confirmed_bookings": confirmed_bookings,
            "completed_bookings": completed_bookings,
            "est_revenue": float(est_revenue or 0),
        },
        connector_report=connector_report,
        station_report=station_report,
        recent_bookings=recent_bookings,
    )


@admin_bp.route("/stations")
@admin_required
def stations():
    """List all charging stations for management."""
    all_stations = Station.query.order_by(Station.id.asc()).all()
    return render_template("admin/stations.html", stations=all_stations)


@admin_bp.route("/stations/new", methods=["GET", "POST"])
@admin_required
def create_station():
    """Add a new charging station."""
    form = StationForm()
    if form.validate_on_submit():
        is_24h = bool(form.is_24_hours.data)
        open_t = time(0, 0) if is_24h else form.opening_time.data
        close_t = time(23, 59) if is_24h else form.closing_time.data

        if not is_24h and open_t >= close_t:
            form.closing_time.errors.append("Closing time must be after opening time.")
            return render_template(
                "admin/station_form.html", form=form, mode="create"
            ), 400

        station = Station(
            name=form.name.data.strip(),
            address=form.address.data.strip(),
            city=form.city.data.strip(),
            state=form.state.data.strip(),
            latitude=form.latitude.data,
            longitude=form.longitude.data,
            description=form.description.data.strip(),
            is_24_hours=is_24h,
            opening_time=open_t,
            closing_time=close_t,
            status=form.status.data,
            is_demo=False,
        )
        db.session.add(station)
        db.session.commit()
        flash(f"Station '{station.name}' created.", "success")
        return redirect(url_for("admin.stations"))

    return render_template("admin/station_form.html", form=form, mode="create")


@admin_bp.route("/stations/<int:station_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_station(station_id: int):
    """Edit an existing charging station."""
    station = db.session.get(Station, station_id)
    if station is None:
        abort(404)

    form = StationForm(obj=station)
    if form.validate_on_submit():
        is_24h = bool(form.is_24_hours.data)
        open_t = time(0, 0) if is_24h else form.opening_time.data
        close_t = time(23, 59) if is_24h else form.closing_time.data

        if not is_24h and open_t >= close_t:
            form.closing_time.errors.append("Closing time must be after opening time.")
            return render_template(
                "admin/station_form.html", form=form, mode="edit", station=station
            ), 400

        station.name = form.name.data.strip()
        station.address = form.address.data.strip()
        station.city = form.city.data.strip()
        station.state = form.state.data.strip()
        station.latitude = form.latitude.data
        station.longitude = form.longitude.data
        station.description = form.description.data.strip()
        station.is_24_hours = is_24h
        station.opening_time = open_t
        station.closing_time = close_t
        station.status = form.status.data

        db.session.commit()
        flash(f"Updated station '{station.name}'.", "success")
        return redirect(url_for("admin.stations"))

    return render_template(
        "admin/station_form.html", form=form, mode="edit", station=station
    )


@admin_bp.route("/stations/<int:station_id>/delete", methods=["POST"])
@admin_required
def delete_station(station_id: int):
    """Safely delete a station only if it has no active confirmed/in-progress bookings."""
    station = db.session.get(Station, station_id)
    if station is None:
        abort(404)

    active_bookings = Booking.query.filter(
        Booking.station_id == station.id,
        Booking.booking_status.in_(("confirmed", "in_progress")),
    ).count()

    if active_bookings > 0:
        flash(
            f"Cannot delete '{station.name}' while {active_bookings} active booking(s) exist. "
            "Cancel or complete those bookings first, or set the station status to Inactive.",
            "danger",
        )
        return redirect(url_for("admin.stations"))

    station_name = station.name
    db.session.delete(station)
    db.session.commit()
    flash(f"Station '{station_name}' deleted.", "info")
    return redirect(url_for("admin.stations"))


@admin_bp.route("/chargers")
@admin_required
def chargers():
    """View and quickly update all chargers across stations."""
    station_id = request.args.get("station_id", type=int)
    query = Charger.query.join(Station).order_by(Station.id.asc(), Charger.id.asc())
    if station_id:
        query = query.filter(Charger.station_id == station_id)

    all_chargers = query.all()
    all_stations = Station.query.order_by(Station.name.asc()).all()
    return render_template(
        "admin/chargers.html",
        chargers=all_chargers,
        stations=all_stations,
        selected_station_id=station_id,
    )


@admin_bp.route("/stations/<int:station_id>/chargers/new", methods=["GET", "POST"])
@admin_required
def create_charger(station_id: int):
    """Add a charger to a specific station."""
    station = db.session.get(Station, station_id)
    if station is None:
        abort(404)

    form = ChargerForm()
    if form.validate_on_submit():
        charger = Charger(
            station_id=station.id,
            charger_name=form.charger_name.data.strip(),
            connector_type=form.connector_type.data,
            charging_speed=form.charging_speed.data,
            power_kw=form.power_kw.data,
            price_per_kwh=form.price_per_kwh.data,
            availability_status=form.availability_status.data,
        )
        db.session.add(charger)
        db.session.commit()
        flash(f"Charger '{charger.charger_name}' added to {station.name}.", "success")
        return redirect(url_for("admin.chargers", station_id=station.id))

    return render_template(
        "admin/charger_form.html", form=form, station=station, mode="create"
    )


@admin_bp.route("/chargers/<int:charger_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_charger(charger_id: int):
    """Edit charger details and tariff."""
    charger = db.session.get(Charger, charger_id)
    if charger is None:
        abort(404)

    form = ChargerForm(obj=charger)
    if form.validate_on_submit():
        charger.charger_name = form.charger_name.data.strip()
        charger.connector_type = form.connector_type.data
        charger.charging_speed = form.charging_speed.data
        charger.power_kw = form.power_kw.data
        charger.price_per_kwh = form.price_per_kwh.data
        charger.availability_status = form.availability_status.data
        db.session.commit()
        flash(f"Updated charger '{charger.charger_name}'.", "success")
        return redirect(url_for("admin.chargers", station_id=charger.station_id))

    return render_template(
        "admin/charger_form.html",
        form=form,
        station=charger.station,
        charger=charger,
        mode="edit",
    )


@admin_bp.route("/chargers/<int:charger_id>/quick-update", methods=["POST"])
@admin_required
def quick_update_charger(charger_id: int):
    """Inline update of charger availability status and price per kWh."""
    charger = db.session.get(Charger, charger_id)
    if charger is None:
        abort(404)

    new_status = (request.form.get("availability_status") or "").strip()
    new_price_raw = (request.form.get("price_per_kwh") or "").strip()

    if new_status in VALID_CHARGER_STATUSES:
        charger.availability_status = new_status
    else:
        flash("Invalid charger status.", "danger")
        return redirect(url_for("admin.chargers"))

    if new_price_raw:
        try:
            price = Decimal(new_price_raw)
            if price <= 0 or price > 200:
                raise InvalidOperation()
            charger.price_per_kwh = price.quantize(Decimal("0.01"))
        except InvalidOperation:
            flash("Price per kWh must be between ₹1 and ₹200.", "danger")
            return redirect(url_for("admin.chargers"))

    db.session.commit()
    flash(f"Updated {charger.charger_name} ({charger.availability_status}, ₹{charger.price_per_kwh}/kWh).", "success")
    return redirect(url_for("admin.chargers"))


@admin_bp.route("/chargers/<int:charger_id>/delete", methods=["POST"])
@admin_required
def delete_charger(charger_id: int):
    """Safely delete a charger if it has no active bookings."""
    charger = db.session.get(Charger, charger_id)
    if charger is None:
        abort(404)

    active_bookings = Booking.query.filter(
        Booking.charger_id == charger.id,
        Booking.booking_status.in_(("confirmed", "in_progress")),
    ).count()
    if active_bookings > 0:
        flash(
            f"Cannot delete '{charger.charger_name}' while {active_bookings} active booking(s) exist.",
            "danger",
        )
        return redirect(url_for("admin.chargers"))

    name = charger.charger_name
    db.session.delete(charger)
    db.session.commit()
    flash(f"Charger '{name}' removed.", "info")
    return redirect(url_for("admin.chargers"))


@admin_bp.route("/bookings")
@admin_required
def bookings():
    """View and update all customer reservations."""
    status_filter = (request.args.get("status") or "").strip()
    query = Booking.query.order_by(Booking.booking_date.desc(), Booking.start_time.desc())
    if status_filter in VALID_BOOKING_STATUSES:
        query = query.filter(Booking.booking_status == status_filter)

    all_bookings = query.all()
    return render_template(
        "admin/bookings.html",
        bookings=all_bookings,
        status_filter=status_filter,
        valid_statuses=VALID_BOOKING_STATUSES,
    )


@admin_bp.route("/bookings/<int:booking_id>/status", methods=["POST"])
@admin_required
def update_booking_status(booking_id: int):
    """Update reservation status from the admin panel."""
    booking = db.session.get(Booking, booking_id)
    if booking is None:
        abort(404)

    new_status = (request.form.get("booking_status") or "").strip()
    if new_status not in VALID_BOOKING_STATUSES:
        flash("Invalid booking status.", "danger")
        return redirect(url_for("admin.bookings"))

    booking.booking_status = new_status
    db.session.commit()
    flash(f"Booking {booking.booking_reference} updated to '{new_status}'.", "success")
    return redirect(url_for("admin.bookings"))


@admin_bp.route("/users")
@admin_required
def users():
    """View registered users and manage account status/roles."""
    all_users = User.query.order_by(User.created_at.desc()).all()
    return render_template("admin/users.html", users=all_users)


@admin_bp.route("/users/<int:user_id>/toggle-active", methods=["POST"])
@admin_required
def toggle_user_active(user_id: int):
    """Activate or deactivate a user account (excluding self)."""
    target_user = db.session.get(User, user_id)
    if target_user is None:
        abort(404)

    if target_user.id == current_user.id:
        flash("You cannot deactivate your own admin account.", "warning")
        return redirect(url_for("admin.users"))

    target_user.is_active_account = not target_user.is_active_account
    db.session.commit()
    state = "activated" if target_user.is_active_account else "deactivated"
    flash(f"Account for {target_user.email} has been {state}.", "info")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/role", methods=["POST"])
@admin_required
def update_user_role(user_id: int):
    """Promote or demote a user role (preventing self-demotion)."""
    target_user = db.session.get(User, user_id)
    if target_user is None:
        abort(404)

    new_role = (request.form.get("role") or "").strip()
    if new_role not in ("user", "admin"):
        flash("Invalid role specified.", "danger")
        return redirect(url_for("admin.users"))

    if target_user.id == current_user.id and new_role != "admin":
        flash("You cannot remove your own admin privileges.", "warning")
        return redirect(url_for("admin.users"))

    target_user.role = new_role
    db.session.commit()
    flash(f"Updated role for {target_user.email} to {new_role}.", "success")
    return redirect(url_for("admin.users"))
