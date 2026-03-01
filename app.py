"""
Retail Shop Booking App – Main Flask Application
Run:  python app.py
Open:  http://localhost:5000
"""
import os
import uuid
import functools
from datetime import datetime, date, time, timedelta

from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, session, jsonify,
)

from config import Config
from models import db, Service, Booking, ShopSettings, WorkingHours, seed_database

# ─────────────────────────────────────────────
#  APP FACTORY
# ─────────────────────────────────────────────
app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

# Create tables + seed on first run
with app.app_context():
    db.create_all()
    seed_database()


# ─────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────
def generate_reference():
    """Generate a short unique booking reference like 'BK-A3F2C8'."""
    return "BK-" + uuid.uuid4().hex[:6].upper()


def get_shop_info():
    """Load shop settings into a dict (available in every template)."""
    return {
        "shop_name": ShopSettings.get("shop_name", Config.SHOP_NAME),
        "tagline":   ShopSettings.get("tagline", Config.SHOP_TAGLINE),
        "phone":     ShopSettings.get("phone", Config.SHOP_PHONE),
        "email":     ShopSettings.get("email", Config.SHOP_EMAIL),
        "address":   ShopSettings.get("address", Config.SHOP_ADDRESS),
        "currency":  ShopSettings.get("currency", "PKR"),
    }


@app.context_processor
def inject_shop():
    """Make shop info available in ALL templates automatically."""
    return {"shop": get_shop_info()}


def login_required(f):
    """Decorator: redirect to admin login if not authenticated."""
    @functools.wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("admin_logged_in"):
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return decorated


def get_available_slots(target_date, service_duration=30):
    """
    Return a list of available time-slot strings for a given date.
    Considers working hours and existing bookings.
    """
    day_num = target_date.weekday()  # 0=Monday
    wh = WorkingHours.query.filter_by(day=day_num).first()

    if not wh or not wh.is_open:
        return []

    slots = []
    current = datetime.combine(target_date, wh.open_time)
    closing = datetime.combine(target_date, wh.close_time)

    while current + timedelta(minutes=service_duration) <= closing:
        slot_time = current.time()
        # Check if slot is already booked
        existing = Booking.query.filter_by(
            booking_date=target_date,
            booking_time=slot_time,
            status="pending",
        ).count() + Booking.query.filter_by(
            booking_date=target_date,
            booking_time=slot_time,
            status="confirmed",
        ).count()

        if existing < Config.MAX_BOOKINGS_PER_SLOT:
            slots.append(slot_time.strftime("%H:%M"))

        current += timedelta(minutes=Config.SLOT_DURATION_MINUTES)

    return slots


# ═════════════════════════════════════════════
#  PUBLIC ROUTES
# ═════════════════════════════════════════════

@app.route("/")
def index():
    """Landing page – shows shop info and services."""
    services = Service.query.filter_by(is_active=True).all()
    return render_template("index.html", services=services)


@app.route("/book", methods=["GET", "POST"])
def book():
    """Booking form – customer picks service, date, time."""
    services = Service.query.filter_by(is_active=True).all()

    if request.method == "POST":
        # Collect form data
        name    = request.form.get("name", "").strip()
        phone   = request.form.get("phone", "").strip()
        email   = request.form.get("email", "").strip()
        srv_id  = request.form.get("service_id")
        bdate   = request.form.get("booking_date")
        btime   = request.form.get("booking_time")
        notes   = request.form.get("notes", "").strip()

        # Basic validation
        errors = []
        if not name:
            errors.append("Name is required.")
        if not phone:
            errors.append("Phone number is required.")
        if not srv_id:
            errors.append("Please select a service.")
        if not bdate:
            errors.append("Please pick a date.")
        if not btime:
            errors.append("Please pick a time slot.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("book.html", services=services)

        # Parse date & time
        try:
            booking_date = datetime.strptime(bdate, "%Y-%m-%d").date()
            booking_time = datetime.strptime(btime, "%H:%M").time()
        except ValueError:
            flash("Invalid date or time format.", "danger")
            return render_template("book.html", services=services)

        # Don't allow past dates
        if booking_date < date.today():
            flash("Cannot book a date in the past.", "danger")
            return render_template("book.html", services=services)

        # Create booking
        new_booking = Booking(
            reference      = generate_reference(),
            customer_name  = name,
            customer_phone = phone,
            customer_email = email,
            service_id     = int(srv_id),
            booking_date   = booking_date,
            booking_time   = booking_time,
            notes          = notes,
            status         = "pending",
        )
        db.session.add(new_booking)
        db.session.commit()

        return redirect(url_for("booking_success", ref=new_booking.reference))

    return render_template("book.html", services=services)


@app.route("/booking-success/<ref>")
def booking_success(ref):
    """Confirmation page after a successful booking."""
    booking = Booking.query.filter_by(reference=ref).first_or_404()
    return render_template("booking_success.html", booking=booking)


@app.route("/check-booking", methods=["GET", "POST"])
def check_booking():
    """Let customers check their booking status by reference."""
    booking = None
    if request.method == "POST":
        ref = request.form.get("reference", "").strip().upper()
        booking = Booking.query.filter_by(reference=ref).first()
        if not booking:
            flash("No booking found with that reference.", "warning")
    return render_template("check_booking.html", booking=booking)


# ── API: available time slots (called by JS on the booking page) ──
@app.route("/api/slots")
def api_slots():
    """Return available slots as JSON for a given date + service."""
    date_str   = request.args.get("date", "")
    service_id = request.args.get("service_id", "")

    if not date_str:
        return jsonify({"slots": []})

    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"slots": []})

    # Get service duration (default 30)
    duration = 30
    if service_id:
        srv = Service.query.get(int(service_id))
        if srv:
            duration = srv.duration

    slots = get_available_slots(target_date, duration)
    return jsonify({"slots": slots})


# ═════════════════════════════════════════════
#  ADMIN ROUTES
# ═════════════════════════════════════════════

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if (username == Config.ADMIN_USERNAME and
                password == Config.ADMIN_PASSWORD):
            session["admin_logged_in"] = True
            flash("Welcome, Admin!", "success")
            return redirect(url_for("admin_dashboard"))
        flash("Invalid credentials.", "danger")
    return render_template("admin/login.html")


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin_logged_in", None)
    flash("Logged out.", "info")
    return redirect(url_for("index"))


@app.route("/admin")
@login_required
def admin_dashboard():
    """Admin dashboard – list all bookings with filters."""
    status_filter = request.args.get("status", "all")
    date_filter   = request.args.get("date", "")

    query = Booking.query.order_by(Booking.booking_date.desc(), Booking.booking_time.desc())

    if status_filter != "all":
        query = query.filter_by(status=status_filter)
    if date_filter:
        try:
            d = datetime.strptime(date_filter, "%Y-%m-%d").date()
            query = query.filter_by(booking_date=d)
        except ValueError:
            pass

    bookings = query.all()

    # Quick stats
    today = date.today()
    stats = {
        "total":     Booking.query.count(),
        "today":     Booking.query.filter_by(booking_date=today).count(),
        "pending":   Booking.query.filter_by(status="pending").count(),
        "confirmed": Booking.query.filter_by(status="confirmed").count(),
    }

    return render_template("admin/dashboard.html",
                           bookings=bookings, stats=stats,
                           status_filter=status_filter,
                           date_filter=date_filter)


@app.route("/admin/booking/<int:booking_id>/status", methods=["POST"])
@login_required
def admin_update_status(booking_id):
    """Update a booking's status (confirm, complete, cancel)."""
    booking = Booking.query.get_or_404(booking_id)
    new_status = request.form.get("status", "pending")
    if new_status in ("pending", "confirmed", "completed", "cancelled"):
        booking.status = new_status
        db.session.commit()
        flash(f"Booking {booking.reference} → {new_status}.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/booking/<int:booking_id>/delete", methods=["POST"])
@login_required
def admin_delete_booking(booking_id):
    """Delete a booking permanently."""
    booking = Booking.query.get_or_404(booking_id)
    ref = booking.reference
    db.session.delete(booking)
    db.session.commit()
    flash(f"Booking {ref} deleted.", "info")
    return redirect(url_for("admin_dashboard"))


# ── Services management ──

@app.route("/admin/services")
@login_required
def admin_services():
    """List all services."""
    services = Service.query.order_by(Service.id).all()
    return render_template("admin/services.html", services=services)


@app.route("/admin/services/add", methods=["POST"])
@login_required
def admin_add_service():
    svc = Service(
        name        = request.form.get("name", "New Service"),
        description = request.form.get("description", ""),
        duration    = int(request.form.get("duration", 30)),
        price       = float(request.form.get("price", 0)),
        is_active   = True,
    )
    db.session.add(svc)
    db.session.commit()
    flash(f"Service '{svc.name}' added.", "success")
    return redirect(url_for("admin_services"))


@app.route("/admin/services/<int:sid>/toggle", methods=["POST"])
@login_required
def admin_toggle_service(sid):
    svc = Service.query.get_or_404(sid)
    svc.is_active = not svc.is_active
    db.session.commit()
    state = "enabled" if svc.is_active else "disabled"
    flash(f"Service '{svc.name}' {state}.", "info")
    return redirect(url_for("admin_services"))


@app.route("/admin/services/<int:sid>/delete", methods=["POST"])
@login_required
def admin_delete_service(sid):
    svc = Service.query.get_or_404(sid)
    db.session.delete(svc)
    db.session.commit()
    flash(f"Service deleted.", "info")
    return redirect(url_for("admin_services"))


# ── Shop Settings ──

@app.route("/admin/settings", methods=["GET", "POST"])
@login_required
def admin_settings():
    if request.method == "POST":
        for key in ("shop_name", "tagline", "phone", "email", "address", "currency"):
            val = request.form.get(key, "")
            ShopSettings.set(key, val)
        flash("Settings updated.", "success")
        return redirect(url_for("admin_settings"))

    info = get_shop_info()
    hours = WorkingHours.query.order_by(WorkingHours.day).all()
    return render_template("admin/settings.html", info=info, hours=hours)


@app.route("/admin/hours/update", methods=["POST"])
@login_required
def admin_update_hours():
    for day_num in range(7):
        wh = WorkingHours.query.filter_by(day=day_num).first()
        if not wh:
            continue
        wh.is_open = f"open_{day_num}" in request.form
        try:
            wh.open_time  = datetime.strptime(request.form.get(f"start_{day_num}", "09:00"), "%H:%M").time()
            wh.close_time = datetime.strptime(request.form.get(f"end_{day_num}", "18:00"), "%H:%M").time()
        except ValueError:
            pass
    db.session.commit()
    flash("Working hours updated.", "success")
    return redirect(url_for("admin_settings"))


# ─────────────────────────────────────────────
#  RUN
# ─────────────────────────────────────────────
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    print("=" * 50)
    print("  🏪  Retail Shop Booking System")
    print(f"  🌐  http://localhost:{port}")
    print(f"  🔑  Admin: http://localhost:{port}/admin/login")
    print("=" * 50)
    app.run(debug=debug, host="0.0.0.0", port=port)
