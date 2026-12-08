"""WTForms for EV charging slot reservation."""

from flask_wtf import FlaskForm
from wtforms import DateField, SelectField, SubmitField
from wtforms.validators import DataRequired


class BookingForm(FlaskForm):
    """Reservation form populated dynamically with station chargers and time slots."""

    charger_id = SelectField(
        "Select Charger",
        coerce=int,
        validators=[DataRequired(message="Please select a charger.")],
    )
    booking_date = DateField(
        "Booking Date",
        format="%Y-%m-%d",
        validators=[DataRequired(message="Please choose a booking date.")],
    )
    start_time = SelectField(
        "Time Slot",
        validators=[DataRequired(message="Please choose a start time.")],
    )
    duration_minutes = SelectField(
        "Expected Duration",
        coerce=int,
        choices=[
            (30, "30 minutes"),
            (60, "1 hour"),
            (90, "1 hour 30 minutes"),
            (120, "2 hours"),
            (180, "3 hours"),
        ],
        default=60,
        validators=[DataRequired(message="Please select a duration.")],
    )
    submit = SubmitField("Confirm Reservation")
