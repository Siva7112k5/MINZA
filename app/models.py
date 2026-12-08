"""Normalized SQLAlchemy ORM models for MINZA EV Charging Platform."""

from __future__ import annotations

import secrets
from datetime import datetime, time
from decimal import Decimal

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.utils import ist_now_naive, utc_now


class User(UserMixin, db.Model):
    """Registered EV driver or station administrator."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(20), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user", index=True)
    is_active_account = db.Column("is_active", db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    bookings = db.relationship(
        "Booking",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="Booking.created_at.desc()",
    )

    @property
    def is_active(self) -> bool:
        """Flask-Login active flag."""
        return bool(self.is_active_account)

    @property
    def is_admin(self) -> bool:
        """Check whether the user holds administrative privileges."""
        return self.role == "admin"

    def set_password(self, raw_password: str) -> None:
        """Hash and store a password using Werkzeug PBKDF2/scrypt."""
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Verify a candidate password against the stored hash."""
        return check_password_hash(self.password_hash, raw_password)

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


class Station(db.Model):
    """EV charging station location with operating schedule and metadata."""

    __tablename__ = "stations"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False, index=True)
    address = db.Column(db.String(255), nullable=False)
    city = db.Column(db.String(80), nullable=False, default="Coimbatore", index=True)
    state = db.Column(db.String(80), nullable=False, default="Tamil Nadu")
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    description = db.Column(db.Text, nullable=False)
    opening_time = db.Column(db.Time, nullable=False, default=time(0, 0))
    closing_time = db.Column(db.Time, nullable=False, default=time(23, 59))
    is_24_hours = db.Column(db.Boolean, nullable=False, default=False)
    status = db.Column(db.String(30), nullable=False, default="active", index=True)
    is_demo = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    chargers = db.relationship(
        "Charger",
        back_populates="station",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="Charger.id.asc()",
    )
    bookings = db.relationship(
        "Booking",
        back_populates="station",
        cascade="all, delete-orphan",
    )

    @property
    def total_chargers_count(self) -> int:
        return len(self.chargers)

    @property
    def available_chargers_count(self) -> int:
        if self.status != "active":
            return 0
        return sum(1 for c in self.chargers if c.availability_status == "available")

    @property
    def connector_types(self) -> list[str]:
        return sorted({c.connector_type for c in self.chargers})

    @property
    def charging_speeds(self) -> list[str]:
        order = {"Ultra-Fast DC": 0, "Fast DC": 1, "Standard AC": 2}
        return sorted({c.charging_speed for c in self.chargers}, key=lambda s: order.get(s, 99))

    @property
    def max_power_kw(self) -> float:
        if not self.chargers:
            return 0.0
        return max(c.power_kw for c in self.chargers)

    @property
    def min_price_per_kwh(self) -> Decimal | None:
        if not self.chargers:
            return None
        return min(Decimal(c.price_per_kwh) for c in self.chargers)

    @property
    def max_price_per_kwh(self) -> Decimal | None:
        if not self.chargers:
            return None
        return max(Decimal(c.price_per_kwh) for c in self.chargers)

    @property
    def operating_hours_label(self) -> str:
        if self.is_24_hours:
            return "Open 24 Hours"
        return f"{self.opening_time.strftime('%I:%M %p').lstrip('0')} – {self.closing_time.strftime('%I:%M %p').lstrip('0')}"

    @property
    def availability_label(self) -> str:
        if self.status != "active":
            return self.status.title()
        avail = self.available_chargers_count
        if avail > 0:
            return f"{avail} Available"
        if self.total_chargers_count == 0:
            return "No Chargers"
        return "All Occupied"

    def to_map_dict(self, distance_km: float | None = None) -> dict:
        """Serialize station metadata for Leaflet map markers."""
        return {
            "id": self.id,
            "name": self.name,
            "address": self.address,
            "city": self.city,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "status": self.status,
            "available_chargers": self.available_chargers_count,
            "total_chargers": self.total_chargers_count,
            "min_price": float(self.min_price_per_kwh) if self.min_price_per_kwh is not None else None,
            "connectors": self.connector_types,
            "operating_hours": self.operating_hours_label,
            "distance_km": distance_km,
            "is_demo": self.is_demo,
        }

    def __repr__(self) -> str:
        return f"<Station {self.name}>"


class Charger(db.Model):
    """Individual EVSE charger unit installed at a station."""

    __tablename__ = "chargers"

    id = db.Column(db.Integer, primary_key=True)
    station_id = db.Column(
        db.Integer,
        db.ForeignKey("stations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    charger_name = db.Column(db.String(80), nullable=False)
    connector_type = db.Column(db.String(40), nullable=False, index=True)
    charging_speed = db.Column(db.String(30), nullable=False, index=True)
    power_kw = db.Column(db.Float, nullable=False, default=22.0)
    price_per_kwh = db.Column(db.Numeric(8, 2), nullable=False)
    availability_status = db.Column(
        db.String(30), nullable=False, default="available", index=True
    )

    station = db.relationship("Station", back_populates="chargers")
    bookings = db.relationship(
        "Booking",
        back_populates="charger",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Charger {self.charger_name} ({self.connector_type})>"


class Booking(db.Model):
    """Reserved EV charging time slot on a specific charger."""

    __tablename__ = "bookings"
    __table_args__ = (
        db.Index(
            "ix_bookings_charger_date_status",
            "charger_id",
            "booking_date",
            "booking_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    booking_reference = db.Column(db.String(28), unique=True, nullable=False, index=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    station_id = db.Column(
        db.Integer,
        db.ForeignKey("stations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    charger_id = db.Column(
        db.Integer,
        db.ForeignKey("chargers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    booking_date = db.Column(db.Date, nullable=False, index=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    estimated_cost = db.Column(db.Numeric(10, 2), nullable=False)
    booking_status = db.Column(
        db.String(30), nullable=False, default="confirmed", index=True
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    user = db.relationship("User", back_populates="bookings")
    station = db.relationship("Station", back_populates="bookings")
    charger = db.relationship("Charger", back_populates="bookings")

    @property
    def duration_minutes(self) -> int:
        start_dt = datetime.combine(self.booking_date, self.start_time)
        end_dt = datetime.combine(self.booking_date, self.end_time)
        return int((end_dt - start_dt).total_seconds() // 60)

    @property
    def start_datetime_naive(self) -> datetime:
        return datetime.combine(self.booking_date, self.start_time)

    def can_be_cancelled(self, now: datetime | None = None) -> bool:
        """Allow cancellation only for future confirmed reservations."""
        if self.booking_status != "confirmed":
            return False
        current = now or ist_now_naive()
        return self.start_datetime_naive > current

    @staticmethod
    def generate_reference(booking_date) -> str:
        """Create a readable unique booking reference like MNZ-20261208-7F3A9C."""
        token = secrets.token_hex(3).upper()
        return f"MNZ-{booking_date.strftime('%Y%m%d')}-{token}"

    def __repr__(self) -> str:
        return f"<Booking {self.booking_reference} ({self.booking_status})>"
