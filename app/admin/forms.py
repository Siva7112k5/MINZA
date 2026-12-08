"""WTForms for admin station and charger management."""

from datetime import time

from flask_wtf import FlaskForm
from wtforms import (
    BooleanField,
    DecimalField,
    FloatField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
    TimeField,
)
from wtforms.validators import DataRequired, Length, NumberRange


class StationForm(FlaskForm):
    """Create or edit an EV charging station."""

    name = StringField(
        "Station Name",
        validators=[DataRequired(), Length(min=3, max=150)],
    )
    address = StringField(
        "Street Address",
        validators=[DataRequired(), Length(min=5, max=255)],
    )
    city = StringField(
        "City",
        default="Coimbatore",
        validators=[DataRequired(), Length(min=2, max=80)],
    )
    state = StringField(
        "State",
        default="Tamil Nadu",
        validators=[DataRequired(), Length(min=2, max=80)],
    )
    latitude = FloatField(
        "Latitude",
        validators=[DataRequired(), NumberRange(min=-90.0, max=90.0)],
    )
    longitude = FloatField(
        "Longitude",
        validators=[DataRequired(), NumberRange(min=-180.0, max=180.0)],
    )
    description = TextAreaField(
        "Description",
        validators=[DataRequired(), Length(min=10, max=2000)],
    )
    is_24_hours = BooleanField("Open 24 Hours")
    opening_time = TimeField(
        "Opening Time",
        default=time(6, 0),
        validators=[DataRequired()],
    )
    closing_time = TimeField(
        "Closing Time",
        default=time(23, 0),
        validators=[DataRequired()],
    )
    status = SelectField(
        "Operational Status",
        choices=[
            ("active", "Active"),
            ("maintenance", "Maintenance"),
            ("inactive", "Inactive"),
        ],
        default="active",
        validators=[DataRequired()],
    )
    submit = SubmitField("Save Station")


class ChargerForm(FlaskForm):
    """Create or edit an individual charger unit."""

    charger_name = StringField(
        "Charger Name / Bay ID",
        validators=[DataRequired(), Length(min=2, max=80)],
    )
    connector_type = SelectField(
        "Connector Type",
        choices=[
            ("CCS2", "CCS2"),
            ("Type 2", "Type 2"),
            ("CHAdeMO", "CHAdeMO"),
            ("Bharat DC-001", "Bharat DC-001"),
            ("Bharat AC-001", "Bharat AC-001"),
        ],
        validators=[DataRequired()],
    )
    charging_speed = SelectField(
        "Charging Speed Tier",
        choices=[
            ("Ultra-Fast DC", "Ultra-Fast DC"),
            ("Fast DC", "Fast DC"),
            ("Standard AC", "Standard AC"),
        ],
        validators=[DataRequired()],
    )
    power_kw = FloatField(
        "Power Output (kW)",
        validators=[DataRequired(), NumberRange(min=1.0, max=500.0)],
    )
    price_per_kwh = DecimalField(
        "Price per kWh (₹)",
        places=2,
        validators=[DataRequired(), NumberRange(min=1, max=200)],
    )
    availability_status = SelectField(
        "Availability Status",
        choices=[
            ("available", "Available"),
            ("occupied", "Occupied"),
            ("maintenance", "Maintenance"),
            ("offline", "Offline"),
        ],
        default="available",
        validators=[DataRequired()],
    )
    submit = SubmitField("Save Charger")
