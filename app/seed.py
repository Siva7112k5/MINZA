"""Realistic Coimbatore demonstration dataset and environment-driven admin bootstrap."""

from __future__ import annotations

import os
from datetime import time
from decimal import Decimal

from flask import current_app

from app.extensions import db
from app.models import Charger, Station, User

COIMBATORE_DEMO_STATIONS = [
    {
        "name": "MINZA Hub – Brookefields Mall",
        "address": "67-71, Krishnasamy Mudaliar Road, Brookefields, RS Puram",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "latitude": 11.0085,
        "longitude": 76.9497,
        "description": (
            "Covered multi-bay EV charging hub located in the Brookefields Mall parking level P1. "
            "Equipped with dual-gun CCS2 fast chargers and 22 kW AC units with lounge and café access."
        ),
        "opening_time": time(0, 0),
        "closing_time": time(23, 59),
        "is_24_hours": True,
        "status": "active",
        "chargers": [
            ("BF-DC-01", "CCS2", "Fast DC", 60.0, Decimal("18.50"), "available"),
            ("BF-DC-02", "CCS2", "Fast DC", 60.0, Decimal("18.50"), "occupied"),
            ("BF-AC-01", "Type 2", "Standard AC", 22.0, Decimal("13.00"), "available"),
            ("BF-AC-02", "Type 2", "Standard AC", 7.4, Decimal("11.50"), "available"),
        ],
    },
    {
        "name": "MINZA Supercharge – Race Course Road",
        "address": "142, Race Course Road, Near Thomas Park, Gopalapuram",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "latitude": 10.9986,
        "longitude": 76.9765,
        "description": (
            "Flagship ultra-fast urban charging plaza along Coimbatore's Race Course promenade. "
            "Ideal for rapid 20-minute top-ups on long-range EVs."
        ),
        "opening_time": time(6, 0),
        "closing_time": time(23, 0),
        "is_24_hours": False,
        "status": "active",
        "chargers": [
            ("RC-UFC-01", "CCS2", "Ultra-Fast DC", 120.0, Decimal("21.00"), "available"),
            ("RC-UFC-02", "CCS2", "Ultra-Fast DC", 120.0, Decimal("21.00"), "available"),
            ("RC-CHA-01", "CHAdeMO", "Fast DC", 50.0, Decimal("18.00"), "maintenance"),
        ],
    },
    {
        "name": "MINZA Station – Gandhipuram Central",
        "address": "88, Cross Cut Road, Near Central Bus Stand, Gandhipuram",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "latitude": 11.0183,
        "longitude": 76.9685,
        "description": (
            "High-throughput city-center charging station supporting passenger cars, fleet sedans, "
            "and compact electric SUVs with 24/7 security lighting."
        ),
        "opening_time": time(0, 0),
        "closing_time": time(23, 59),
        "is_24_hours": True,
        "status": "active",
        "chargers": [
            ("GP-DC-01", "CCS2", "Fast DC", 50.0, Decimal("17.50"), "available"),
            ("GP-BDC-01", "Bharat DC-001", "Fast DC", 15.0, Decimal("14.50"), "available"),
            ("GP-AC-01", "Type 2", "Standard AC", 22.0, Decimal("12.50"), "occupied"),
        ],
    },
    {
        "name": "MINZA Express – Peelamedu Tech Corridor",
        "address": "1654, Avinashi Road, Near PSG Tech & Airport Junction, Peelamedu",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "latitude": 11.0247,
        "longitude": 77.0028,
        "description": (
            "Convenient Avinashi Road corridor hub serving daily IT commuters, airport travelers, "
            "and campus visitors with high-speed DC and Type 2 AC bays."
        ),
        "opening_time": time(0, 0),
        "closing_time": time(23, 59),
        "is_24_hours": True,
        "status": "active",
        "chargers": [
            ("PM-DC-01", "CCS2", "Fast DC", 60.0, Decimal("18.00"), "available"),
            ("PM-DC-02", "CCS2", "Ultra-Fast DC", 90.0, Decimal("19.50"), "available"),
            ("PM-AC-01", "Type 2", "Standard AC", 22.0, Decimal("12.80"), "available"),
        ],
    },
    {
        "name": "MINZA Hub – Prozone Mall",
        "address": "SF 201, Sathy Road, Saravanampatti",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "latitude": 11.0548,
        "longitude": 76.9942,
        "description": (
            "Dedicated EV charging zone at Prozone Mall North Entrance. Features wide pull-through "
            "bays for SUVs and multiple connector standards."
        ),
        "opening_time": time(9, 0),
        "closing_time": time(23, 0),
        "is_24_hours": False,
        "status": "active",
        "chargers": [
            ("PZ-DC-01", "CCS2", "Fast DC", 60.0, Decimal("17.90"), "available"),
            ("PZ-CHA-01", "CHAdeMO", "Fast DC", 50.0, Decimal("17.50"), "available"),
            ("PZ-AC-01", "Type 2", "Standard AC", 11.0, Decimal("12.00"), "available"),
            ("PZ-AC-02", "Bharat AC-001", "Standard AC", 3.3, Decimal("10.50"), "occupied"),
        ],
    },
    {
        "name": "MINZA Park – Singanallur Junction",
        "address": "410, Trichy Road, Opposite Singanallur Boat House",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "latitude": 10.9961,
        "longitude": 77.0267,
        "description": (
            "East Coimbatore transit charging hub along Trichy Road connecting Ondipudur and Sulur. "
            "Offers shaded bays and competitive off-peak per-kWh tariffs."
        ),
        "opening_time": time(6, 0),
        "closing_time": time(22, 30),
        "is_24_hours": False,
        "status": "active",
        "chargers": [
            ("SG-DC-01", "CCS2", "Fast DC", 30.0, Decimal("15.50"), "available"),
            ("SG-BDC-01", "Bharat DC-001", "Fast DC", 15.0, Decimal("14.00"), "available"),
            ("SG-AC-01", "Type 2", "Standard AC", 7.4, Decimal("11.50"), "available"),
        ],
    },
    {
        "name": "MINZA Gateway – Neelambur Highway",
        "address": "KM 14, L&T Bypass & Avinashi Highway Junction, Neelambur",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "latitude": 11.0695,
        "longitude": 77.0931,
        "description": (
            "Intercity highway fast-charging oasis on NH-544 for Salem, Erode, and Kochi routes. "
            "24/7 operation with dual 120 kW ultra-fast DC dispensers and restroom facilities."
        ),
        "opening_time": time(0, 0),
        "closing_time": time(23, 59),
        "is_24_hours": True,
        "status": "active",
        "chargers": [
            ("NL-UFC-01", "CCS2", "Ultra-Fast DC", 120.0, Decimal("20.50"), "available"),
            ("NL-UFC-02", "CCS2", "Ultra-Fast DC", 120.0, Decimal("20.50"), "occupied"),
            ("NL-DC-01", "CCS2", "Fast DC", 60.0, Decimal("18.00"), "available"),
        ],
    },
    {
        "name": "MINZA Urban – Saibaba Colony",
        "address": "215, Mettupalayam Road, Near NSR Road Junction, Saibaba Colony",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "latitude": 11.0282,
        "longitude": 76.9458,
        "description": (
            "Quiet neighborhood charging point along Mettupalayam Road en route to Ooty and Mettupalayam. "
            "Ideal for overnight AC charging and quick mid-day DC boosts."
        ),
        "opening_time": time(6, 0),
        "closing_time": time(23, 0),
        "is_24_hours": False,
        "status": "active",
        "chargers": [
            ("SB-DC-01", "CCS2", "Fast DC", 30.0, Decimal("16.00"), "available"),
            ("SB-AC-01", "Type 2", "Standard AC", 22.0, Decimal("12.20"), "available"),
            ("SB-AC-02", "Bharat AC-001", "Standard AC", 3.3, Decimal("10.00"), "available"),
        ],
    },
    {
        "name": "MINZA Point – Ukkadam Lakeside",
        "address": "34, Pollachi Main Road, Near Ukkadam Bus Terminus",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "latitude": 10.9885,
        "longitude": 76.9612,
        "description": (
            "South Coimbatore commuter charging station serving Pollachi and Palakkad highway drivers "
            "with value-priced DC and AC connectors."
        ),
        "opening_time": time(6, 0),
        "closing_time": time(22, 0),
        "is_24_hours": False,
        "status": "active",
        "chargers": [
            ("UK-DC-01", "CCS2", "Fast DC", 30.0, Decimal("15.00"), "available"),
            ("UK-BDC-01", "Bharat DC-001", "Fast DC", 15.0, Decimal("13.80"), "maintenance"),
            ("UK-AC-01", "Type 2", "Standard AC", 7.4, Decimal("11.00"), "available"),
        ],
    },
]


def seed_demo_stations() -> int:
    """Populate Coimbatore demo stations if the stations table is currently empty."""
    existing_count = db.session.query(Station.id).count()
    if existing_count > 0:
        return 0

    created = 0
    for item in COIMBATORE_DEMO_STATIONS:
        station = Station(
            name=item["name"],
            address=item["address"],
            city=item["city"],
            state=item["state"],
            latitude=item["latitude"],
            longitude=item["longitude"],
            description=item["description"],
            opening_time=item["opening_time"],
            closing_time=item["closing_time"],
            is_24_hours=item["is_24_hours"],
            status=item["status"],
            is_demo=True,
        )
        for cname, ctype, speed, kw, price, avail in item["chargers"]:
            station.chargers.append(
                Charger(
                    charger_name=cname,
                    connector_type=ctype,
                    charging_speed=speed,
                    power_kw=kw,
                    price_per_kwh=price,
                    availability_status=avail,
                )
            )
        db.session.add(station)
        created += 1

    db.session.commit()
    return created


def ensure_admin_from_env() -> tuple[bool, str]:
    """Create an initial admin user from active app configuration."""
    email = (
        current_app.config.get("MINZA_ADMIN_EMAIL")
        or os.environ.get("MINZA_ADMIN_EMAIL")
        or ""
    ).strip().lower()
    password = (
        current_app.config.get("MINZA_ADMIN_PASSWORD")
        or os.environ.get("MINZA_ADMIN_PASSWORD")
        or ""
    )
    full_name = (
        current_app.config.get("MINZA_ADMIN_NAME")
        or os.environ.get("MINZA_ADMIN_NAME")
        or "MINZA Administrator"
    ).strip()
    phone = (
        current_app.config.get("MINZA_ADMIN_PHONE")
        or os.environ.get("MINZA_ADMIN_PHONE")
        or "+919842000001"
    ).strip()

    if not email or not password:
        return (
            False,
            "Skipped admin creation: set MINZA_ADMIN_EMAIL and MINZA_ADMIN_PASSWORD in environment.",
        )

    existing = User.query.filter_by(email=email).first()
    if existing:
        return False, f"Admin account {email} already exists."

    admin_user = User(
        full_name=full_name,
        email=email,
        phone=phone,
        role="admin",
        is_active_account=True,
    )
    admin_user.set_password(password)
    db.session.add(admin_user)
    db.session.commit()
    return True, f"Created admin user {email}."
