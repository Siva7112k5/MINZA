"""Comprehensive end-to-end tests for all 12 core MINZA workflows."""

from __future__ import annotations

import unittest
from datetime import date, time, timedelta

from app import create_app
from app.extensions import db
from app.models import Booking, Charger, Station, User
from app.seed import ensure_admin_from_env, seed_demo_stations
from app.utils import ist_now_naive


class MinzaWorkflowTests(unittest.TestCase):
    """Test suite covering auth, discovery, booking concurrency rules, profile, and admin RBAC."""

    def setUp(self):
        self.app = create_app("testing")
        self.client = self.app.test_client()
        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()
        seed_demo_stations()

        # Create regular user
        self.user = User(
            full_name="Ananya Krishnan",
            email="ananya@example.com",
            phone="+919842211111",
            role="user",
            is_active_account=True,
        )
        self.user.set_password("UserPass123!")

        # Create second user for authorization boundary checks
        self.other_user = User(
            full_name="Vikram Sethu",
            email="vikram@example.com",
            phone="+919842222222",
            role="user",
            is_active_account=True,
        )
        self.other_user.set_password("OtherPass123!")

        # Create admin user
        self.admin = User(
            full_name="MINZA Operator",
            email="operator@example.com",
            phone="+919842299999",
            role="admin",
            is_active_account=True,
        )
        self.admin.set_password("AdminPass123!")

        db.session.add_all([self.user, self.other_user, self.admin])
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def _login(self, email: str, password: str):
        return self.client.post(
            "/login",
            data={"email": email, "password": password},
            follow_redirects=True,
        )

    def _logout(self):
        return self.client.post("/logout", follow_redirects=True)

    def test_admin_bootstrap_credentials_allow_admin_login(self):
        self.app.config.update(
            MINZA_ADMIN_EMAIL="admin@gmail.com",
            MINZA_ADMIN_PASSWORD="admin@123",
        )

        created, _message = ensure_admin_from_env()

        self.assertTrue(created)
        admin = User.query.filter_by(email="admin@gmail.com").first()
        self.assertIsNotNone(admin)
        self.assertEqual(admin.role, "admin")
        self.assertTrue(admin.check_password("admin@123"))

        response = self._login("admin@gmail.com", "admin@123")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Operator &amp; Admin Console", response.data)

    # 1. User registration
    def test_01_user_registration_and_password_hashing(self):
        resp = self.client.post(
            "/register",
            data={
                "full_name": "Deepak Kumar",
                "email": "deepak@example.com",
                "phone": "+91 98422 55555",
                "password": "StrongPassword1!",
                "confirm_password": "StrongPassword1!",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Welcome back, Deepak Kumar", resp.data)

        created = User.query.filter_by(email="deepak@example.com").first()
        self.assertIsNotNone(created)
        self.assertNotEqual(created.password_hash, "StrongPassword1!")
        self.assertTrue(created.check_password("StrongPassword1!"))

        # Duplicate email rejected
        self._logout()
        dup_resp = self.client.post(
            "/register",
            data={
                "full_name": "Deepak Duplicate",
                "email": "deepak@example.com",
                "phone": "+919842255556",
                "password": "StrongPassword1!",
                "confirm_password": "StrongPassword1!",
            },
        )
        self.assertEqual(dup_resp.status_code, 400)
        self.assertIn(b"already exists", dup_resp.data)

    # 2. User login and logout
    def test_02_login_and_logout(self):
        bad = self.client.post(
            "/login",
            data={"email": "ananya@example.com", "password": "WrongPassword"},
        )
        self.assertEqual(bad.status_code, 401)
        self.assertIn(b"Invalid email address or password", bad.data)

        good = self._login("ananya@example.com", "UserPass123!")
        self.assertEqual(good.status_code, 200)
        self.assertIn(b"Welcome back, Ananya Krishnan", good.data)

        out = self._logout()
        self.assertEqual(out.status_code, 200)
        self.assertIn(b"signed out safely", out.data)

        # Dashboard requires authentication
        unauth_dash = self.client.get("/dashboard")
        self.assertEqual(unauth_dash.status_code, 302)
        self.assertIn("/login", unauth_dash.headers["Location"])

    # 3 & 4. Station search, filtering, sorting, and distance
    def test_03_04_station_search_and_filtering(self):
        # Search by name
        resp = self.client.get("/stations?q=Brookefields")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Brookefields Mall", resp.data)
        self.assertNotIn(b"Prozone Mall", resp.data)

        # Filter by connector + speed + max price + coordinates
        resp_filtered = self.client.get(
            "/stations?connector=CCS2&speed=Ultra-Fast+DC&available_only=1&lat=11.0168&lng=76.9558&sort=distance"
        )
        self.assertEqual(resp_filtered.status_code, 200)
        self.assertIn(b"km away", resp_filtered.data)
        self.assertIn(b"Race Course Road", resp_filtered.data)

        # Low max price excludes expensive ultra-fast stations
        resp_budget = self.client.get("/stations?max_price=11.00")
        self.assertEqual(resp_budget.status_code, 200)
        self.assertIn(b"Saibaba Colony", resp_budget.data)
        self.assertNotIn(b"Race Course Road", resp_budget.data)

    # 5. Station details
    def test_05_station_details(self):
        station = Station.query.first()
        resp = self.client.get(f"/stations/{station.id}")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(station.name.encode(), resp.data)
        self.assertIn(b"Chargers &amp; Specifications", resp.data)

        missing = self.client.get("/stations/99999")
        self.assertEqual(missing.status_code, 404)

    # 6 & 7. Booking creation & double booking prevention
    def test_06_07_booking_creation_and_double_booking_prevention(self):
        self._login("ananya@example.com", "UserPass123!")
        station = Station.query.filter_by(name="MINZA Hub – Brookefields Mall").first()
        avail_charger = next(c for c in station.chargers if c.availability_status == "available")
        occupied_charger = next(c for c in station.chargers if c.availability_status == "occupied")

        tomorrow = (ist_now_naive().date() + timedelta(days=1)).isoformat()

        # Check slots API
        api_resp = self.client.get(
            f"/bookings/api/slots?station_id={station.id}&charger_id={avail_charger.id}&date={tomorrow}&duration=60"
        )
        self.assertEqual(api_resp.status_code, 200)
        api_data = api_resp.get_json()
        self.assertGreater(len(api_data["slots"]), 0)
        self.assertGreater(api_data["estimated_cost"], 0)

        # Past date rejected
        yesterday = (ist_now_naive().date() - timedelta(days=1)).isoformat()
        past_resp = self.client.post(
            f"/book/{station.id}",
            data={
                "charger_id": avail_charger.id,
                "booking_date": yesterday,
                "start_time": "10:00",
                "duration_minutes": 60,
            },
        )
        self.assertEqual(past_resp.status_code, 400)

        # Occupied charger rejected
        occ_resp = self.client.post(
            f"/book/{station.id}",
            data={
                "charger_id": occupied_charger.id,
                "booking_date": tomorrow,
                "start_time": "10:00",
                "duration_minutes": 60,
            },
        )
        self.assertEqual(occ_resp.status_code, 409)

        # Valid booking succeeds
        book_resp = self.client.post(
            f"/book/{station.id}",
            data={
                "charger_id": avail_charger.id,
                "booking_date": tomorrow,
                "start_time": "10:00",
                "duration_minutes": 60,
            },
            follow_redirects=True,
        )
        self.assertEqual(book_resp.status_code, 200)
        self.assertIn(b"Reservation Confirmation", book_resp.data)

        booking = Booking.query.filter_by(user_id=self.user.id).first()
        self.assertIsNotNone(booking)
        self.assertEqual(booking.booking_status, "confirmed")

        # Double booking (exact overlap 10:00–11:00 and partial overlap 10:30–11:30) rejected
        self._logout()
        self._login("vikram@example.com", "OtherPass123!")
        overlap_resp = self.client.post(
            f"/book/{station.id}",
            data={
                "charger_id": avail_charger.id,
                "booking_date": tomorrow,
                "start_time": "10:30",
                "duration_minutes": 60,
            },
        )
        self.assertEqual(overlap_resp.status_code, 409)
        self.assertIn(b"overlaps an existing reservation", overlap_resp.data)

        # Other user cannot view Ananya's confirmation page
        forbid_resp = self.client.get(f"/bookings/{booking.booking_reference}")
        self.assertEqual(forbid_resp.status_code, 403)

    # 8. Booking cancellation
    def test_08_booking_cancellation_rules(self):
        station = Station.query.first()
        charger = next(c for c in station.chargers if c.availability_status == "available")
        tomorrow = ist_now_naive().date() + timedelta(days=1)

        booking = Booking(
            booking_reference=Booking.generate_reference(tomorrow),
            user_id=self.user.id,
            station_id=station.id,
            charger_id=charger.id,
            booking_date=tomorrow,
            start_time=time(14, 0),
            end_time=time(15, 0),
            estimated_cost=500.00,
            booking_status="confirmed",
        )
        db.session.add(booking)
        db.session.commit()

        # Other user cannot cancel Ananya's booking
        self._login("vikram@example.com", "OtherPass123!")
        unauth_cancel = self.client.post(f"/bookings/{booking.id}/cancel")
        self.assertEqual(unauth_cancel.status_code, 403)
        self._logout()

        # Owner cancels booking
        self._login("ananya@example.com", "UserPass123!")
        cancel_resp = self.client.post(
            f"/bookings/{booking.id}/cancel",
            follow_redirects=True,
        )
        self.assertEqual(cancel_resp.status_code, 200)
        db.session.refresh(booking)
        self.assertEqual(booking.booking_status, "cancelled")

    # 9. User profile update & password change
    def test_09_profile_update_and_password_change(self):
        self._login("ananya@example.com", "UserPass123!")

        prof_resp = self.client.post(
            "/profile",
            data={
                "action": "update_profile",
                "full_name": "Ananya K. Rao",
                "phone": "+919842277777",
            },
            follow_redirects=True,
        )
        self.assertEqual(prof_resp.status_code, 200)
        db.session.refresh(self.user)
        self.assertEqual(self.user.full_name, "Ananya K. Rao")
        self.assertEqual(self.user.phone, "+919842277777")

        # Wrong current password fails
        bad_pw = self.client.post(
            "/profile",
            data={
                "action": "change_password",
                "current_password": "WrongPassword",
                "new_password": "NewStrongPass99!",
                "confirm_new_password": "NewStrongPass99!",
            },
        )
        self.assertEqual(bad_pw.status_code, 200)
        self.assertIn(b"Current password is incorrect", bad_pw.data)

        # Valid password change succeeds
        good_pw = self.client.post(
            "/profile",
            data={
                "action": "change_password",
                "current_password": "UserPass123!",
                "new_password": "NewStrongPass99!",
                "confirm_new_password": "NewStrongPass99!",
            },
            follow_redirects=True,
        )
        self.assertEqual(good_pw.status_code, 200)
        db.session.refresh(self.user)
        self.assertTrue(self.user.check_password("NewStrongPass99!"))

    # 10, 11, 12. Admin RBAC, Station/Charger management, Unauthorized prevention
    def test_10_11_12_admin_management_and_rbac(self):
        # Anonymous user blocked from admin
        anon_admin = self.client.get("/admin/")
        self.assertEqual(anon_admin.status_code, 302)

        # Regular user gets 403 on admin routes
        self._login("ananya@example.com", "UserPass123!")
        for route in ["/admin/", "/admin/stations", "/admin/stations/new", "/admin/bookings", "/admin/users"]:
            forbidden = self.client.get(route)
            self.assertEqual(forbidden.status_code, 403, f"Expected 403 on {route}")
        self._logout()

        # Admin logs in and manages stations & chargers
        admin_login = self._login("operator@example.com", "AdminPass123!")
        self.assertEqual(admin_login.status_code, 200)
        self.assertIn(b"Operator &amp; Admin Console", admin_login.data)

        # Create station
        create_st = self.client.post(
            "/admin/stations/new",
            data={
                "name": "MINZA Test Hub – Vadavalli",
                "address": "12 Marudhamalai Road, Vadavalli",
                "city": "Coimbatore",
                "state": "Tamil Nadu",
                "latitude": "11.0230",
                "longitude": "76.9010",
                "description": "Test neighborhood fast charging hub in Vadavalli.",
                "is_24_hours": "y",
                "opening_time": "00:00",
                "closing_time": "23:59",
                "status": "active",
            },
            follow_redirects=True,
        )
        self.assertEqual(create_st.status_code, 200)
        new_station = Station.query.filter_by(name="MINZA Test Hub – Vadavalli").first()
        self.assertIsNotNone(new_station)

        # Add charger to new station
        create_ch = self.client.post(
            f"/admin/stations/{new_station.id}/chargers/new",
            data={
                "charger_name": "VD-DC-01",
                "connector_type": "CCS2",
                "charging_speed": "Fast DC",
                "power_kw": "60",
                "price_per_kwh": "17.50",
                "availability_status": "available",
            },
            follow_redirects=True,
        )
        self.assertEqual(create_ch.status_code, 200)
        new_charger = Charger.query.filter_by(charger_name="VD-DC-01").first()
        self.assertIsNotNone(new_charger)

        # Create active booking on new station to verify safe-delete protection
        tomorrow = ist_now_naive().date() + timedelta(days=1)
        active_booking = Booking(
            booking_reference=Booking.generate_reference(tomorrow),
            user_id=self.user.id,
            station_id=new_station.id,
            charger_id=new_charger.id,
            booking_date=tomorrow,
            start_time=time(11, 0),
            end_time=time(12, 0),
            estimated_cost=450.00,
            booking_status="confirmed",
        )
        db.session.add(active_booking)
        db.session.commit()

        # Safe delete blocks deletion while active booking exists
        blocked_del = self.client.post(
            f"/admin/stations/{new_station.id}/delete",
            follow_redirects=True,
        )
        self.assertEqual(blocked_del.status_code, 200)
        self.assertIn(b"Cannot delete", blocked_del.data)
        self.assertIsNotNone(db.session.get(Station, new_station.id))

        # Admin marks booking completed, then station can be deleted cleanly
        self.client.post(
            f"/admin/bookings/{active_booking.id}/status",
            data={"booking_status": "completed"},
            follow_redirects=True,
        )
        allowed_del = self.client.post(
            f"/admin/stations/{new_station.id}/delete",
            follow_redirects=True,
        )
        self.assertEqual(allowed_del.status_code, 200)
        self.assertIsNone(db.session.get(Station, new_station.id))


if __name__ == "__main__":
    unittest.main(verbosity=2)
