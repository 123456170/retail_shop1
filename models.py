"""
Database models for the Retail Shop Booking App
Uses Flask-SQLAlchemy with SQLite.
"""
from datetime import datetime, date, time
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


# ─────────────────────────────────────────────
#  SERVICE – things customers can book
# ─────────────────────────────────────────────
class Service(db.Model):
    __tablename__ = "services"

    id          = db.Column(db.Integer, primary_key=True)
    name        = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, default="")
    duration    = db.Column(db.Integer, default=30)       # minutes
    price       = db.Column(db.Float, default=0.0)
    is_active   = db.Column(db.Boolean, default=True)
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)

    bookings = db.relationship("Booking", backref="service", lazy=True)

    def __repr__(self):
        return f"<Service {self.name}>"


# ─────────────────────────────────────────────
#  BOOKING – customer appointments
# ─────────────────────────────────────────────
class Booking(db.Model):
    __tablename__ = "bookings"

    id             = db.Column(db.Integer, primary_key=True)
    reference      = db.Column(db.String(20), unique=True, nullable=False)

    # Customer info
    customer_name  = db.Column(db.String(120), nullable=False)
    customer_phone = db.Column(db.String(30), nullable=False)
    customer_email = db.Column(db.String(120), default="")

    # Appointment details
    service_id     = db.Column(db.Integer, db.ForeignKey("services.id"), nullable=False)
    booking_date   = db.Column(db.Date, nullable=False)
    booking_time   = db.Column(db.Time, nullable=False)
    notes          = db.Column(db.Text, default="")

    # Status: pending / confirmed / completed / cancelled
    status         = db.Column(db.String(20), default="pending")
    created_at     = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<Booking {self.reference} – {self.customer_name}>"


# ─────────────────────────────────────────────
#  SHOP SETTINGS – editable from admin panel
# ─────────────────────────────────────────────
class ShopSettings(db.Model):
    __tablename__ = "shop_settings"

    id          = db.Column(db.Integer, primary_key=True)
    key         = db.Column(db.String(50), unique=True, nullable=False)
    value       = db.Column(db.Text, default="")

    @staticmethod
    def get(key, default=""):
        """Fetch a setting value by key."""
        row = ShopSettings.query.filter_by(key=key).first()
        return row.value if row else default

    @staticmethod
    def set(key, value):
        """Create or update a setting."""
        row = ShopSettings.query.filter_by(key=key).first()
        if row:
            row.value = str(value)
        else:
            row = ShopSettings(key=key, value=str(value))
            db.session.add(row)
        db.session.commit()


# ─────────────────────────────────────────────
#  WORKING HOURS – per day of week
# ─────────────────────────────────────────────
class WorkingHours(db.Model):
    __tablename__ = "working_hours"

    id         = db.Column(db.Integer, primary_key=True)
    day        = db.Column(db.Integer, nullable=False)   # 0=Monday … 6=Sunday
    open_time  = db.Column(db.Time, default=time(9, 0))
    close_time = db.Column(db.Time, default=time(18, 0))
    is_open    = db.Column(db.Boolean, default=True)

    DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday",
                 "Friday", "Saturday", "Sunday"]

    @property
    def day_name(self):
        return self.DAY_NAMES[self.day]


# ─────────────────────────────────────────────
#  SEED DATA – called the first time the app runs
# ─────────────────────────────────────────────
def seed_database():
    """Populate initial services and working hours if the DB is empty."""

    # Default services
    if Service.query.count() == 0:
        defaults = [
            Service(name="General Consultation",
                    description="Walk-in consultation about products & services",
                    duration=30, price=0),
            Service(name="Product Reservation",
                    description="Reserve a product for pickup",
                    duration=15, price=0),
            Service(name="Personal Shopping",
                    description="One-on-one guided shopping experience",
                    duration=60, price=500),
            Service(name="Gift Wrapping",
                    description="Professional gift wrapping service",
                    duration=15, price=200),
            Service(name="Return / Exchange",
                    description="Process a return or exchange",
                    duration=20, price=0),
        ]
        db.session.add_all(defaults)

    # Default working hours (Mon–Sat open, Sun closed)
    if WorkingHours.query.count() == 0:
        for day_num in range(7):
            wh = WorkingHours(
                day=day_num,
                open_time=time(9, 0),
                close_time=time(20, 0) if day_num < 5 else time(18, 0),
                is_open=(day_num < 6),         # Sunday closed
            )
            db.session.add(wh)

    # Default settings
    if ShopSettings.query.count() == 0:
        for k, v in {
            "shop_name":    "My Retail Shop",
            "tagline":      "Quality Products & Great Service",
            "phone":        "+92 300 1234567",
            "email":        "info@myretailshop.com",
            "address":      "123 Main Street, Lahore, Pakistan",
            "currency":     "PKR",
        }.items():
            db.session.add(ShopSettings(key=k, value=v))

    db.session.commit()
