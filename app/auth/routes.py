"""Authentication and user profile routes."""

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.auth import auth_bp
from app.auth.forms import (
    ChangePasswordForm,
    LoginForm,
    ProfileUpdateForm,
    RegisterForm,
)
from app.extensions import db
from app.models import Booking, User
from app.utils import is_safe_redirect_url


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new EV user account."""
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = RegisterForm()
    if form.validate_on_submit():
        normalized_email = form.email.data.strip().lower()
        existing_user = User.query.filter_by(email=normalized_email).first()
        if existing_user:
            form.email.errors.append("An account with this email already exists.")
            return render_template("auth/register.html", form=form), 400

        user = User(
            full_name=form.full_name.data.strip(),
            email=normalized_email,
            phone=form.phone.data.strip(),
            role="user",
            is_active_account=True,
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()

        login_user(user)
        flash("Welcome to MINZA! Your account has been created.", "success")
        return redirect(url_for("main.dashboard"))

    return render_template("auth/register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing user or administrator."""
    if current_user.is_authenticated:
        if current_user.is_admin:
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("main.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        normalized_email = form.email.data.strip().lower()
        user = User.query.filter_by(email=normalized_email).first()

        if user is None or not user.check_password(form.password.data):
            flash("Invalid email address or password.", "danger")
            return render_template("auth/login.html", form=form), 401

        if not user.is_active:
            flash("Your account has been deactivated. Contact support.", "danger")
            return render_template("auth/login.html", form=form), 403

        login_user(user, remember=form.remember_me.data)
        flash(f"Signed in as {user.full_name}.", "success")

        next_page = request.args.get("next")
        if next_page and is_safe_redirect_url(next_page):
            return redirect(next_page)

        if user.is_admin:
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("main.dashboard"))

    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout", methods=["GET", "POST"])
@login_required
def logout():
    """End the authenticated user session."""
    logout_user()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """View and update personal details and account password."""
    profile_form = ProfileUpdateForm(obj=current_user)
    password_form = ChangePasswordForm()
    action = request.form.get("action")

    if request.method == "POST" and action == "update_profile":
        if profile_form.validate_on_submit():
            current_user.full_name = profile_form.full_name.data.strip()
            current_user.phone = profile_form.phone.data.strip()
            db.session.commit()
            flash("Profile details updated successfully.", "success")
            return redirect(url_for("auth.profile"))

    elif request.method == "POST" and action == "change_password":
        if password_form.validate_on_submit():
            if not current_user.check_password(password_form.current_password.data):
                password_form.current_password.errors.append(
                    "Current password is incorrect."
                )
            else:
                current_user.set_password(password_form.new_password.data)
                db.session.commit()
                flash("Your password has been updated securely.", "success")
                return redirect(url_for("auth.profile"))

    total_bookings = Booking.query.filter_by(user_id=current_user.id).count()
    return render_template(
        "auth/profile.html",
        profile_form=profile_form,
        password_form=password_form,
        total_bookings=total_bookings,
    )
