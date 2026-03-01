"""
Configuration for the Retail Shop Booking App
"""
import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "retail-shop-secret-key-change-me")
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(BASE_DIR, 'shop.db')}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ----- Default shop settings (overridden from admin panel) -----
    SHOP_NAME = "My Retail Shop"
    SHOP_TAGLINE = "Quality Products & Great Service"
    SHOP_PHONE = "+92 300 1234567"
    SHOP_EMAIL = "info@myretailshop.com"
    SHOP_ADDRESS = "123 Main Street, Lahore, Pakistan"

    # Admin credentials (change these!)
    ADMIN_USERNAME = "admin"
    ADMIN_PASSWORD = "admin123"

    # Booking settings
    SLOT_DURATION_MINUTES = 30       # each time slot length
    MAX_BOOKINGS_PER_SLOT = 1        # how many bookings per slot
