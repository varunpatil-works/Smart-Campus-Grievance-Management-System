
"""
Django settings for campusresolve project.

Development and Render deployment configuration.
"""

import os
from pathlib import Path

from dotenv import load_dotenv


# --------------------------------------------------
# BASE CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


# --------------------------------------------------
# SECURITY SETTINGS
# --------------------------------------------------

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]

# Local development defaults to True.
# Set DJANGO_DEBUG=False on Render.
DEBUG = os.getenv("DJANGO_DEBUG", "True").strip().lower() in (
    "true",
    "1",
    "yes",
)

# Comma-separated hostnames.
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv(
        "DJANGO_ALLOWED_HOSTS",
        "localhost,127.0.0.1",
    ).split(",")
    if host.strip()
]

# Comma-separated trusted HTTPS origins.
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "DJANGO_CSRF_TRUSTED_ORIGINS",
        "",
    ).split(",")
    if origin.strip()
]


# --------------------------------------------------
# PRODUCTION HTTPS SECURITY
# --------------------------------------------------

if not DEBUG:

    # Render handles HTTPS at its proxy.
    SECURE_PROXY_SSL_HEADER = (
        "HTTP_X_FORWARDED_PROTO",
        "https",
    )

    SECURE_SSL_REDIRECT = True

    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"

    X_FRAME_OPTIONS = "DENY"

    # Keep HSTS disabled until HTTPS is confirmed.
    SECURE_HSTS_SECONDS = int(
        os.getenv("DJANGO_HSTS_SECONDS", "0")
    )

    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_HSTS_PRELOAD = False


# --------------------------------------------------
# APPLICATION DEFINITION
# --------------------------------------------------

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "complaints",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "campusresolve.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "campusresolve.wsgi.application"


# --------------------------------------------------
# DATABASE
# --------------------------------------------------

# Temporary SQLite configuration.
# Supabase PostgreSQL integration will be configured separately.

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}


# --------------------------------------------------
# PASSWORD VALIDATION
# --------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "UserAttributeSimilarityValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "MinimumLengthValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "CommonPasswordValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "NumericPasswordValidator"
        ),
    },
]


# --------------------------------------------------
# INTERNATIONALIZATION
# --------------------------------------------------

LANGUAGE_CODE = "en-us"

TIME_ZONE = "UTC"

USE_I18N = True
USE_TZ = True


# --------------------------------------------------
# STATIC AND PRIVATE MEDIA STORAGE
# --------------------------------------------------

STATIC_URL = "/static/"

STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_ROOT = BASE_DIR / "private_uploads"


# --------------------------------------------------
# EMAIL CONFIGURATION
# --------------------------------------------------

# Temporary console email backend.
# Real email delivery must be configured separately.

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

DEFAULT_FROM_EMAIL = "CampusVoice <noreply@example.com>"


# --------------------------------------------------
# AUTHORITY ACCOUNT ROUTING
# --------------------------------------------------

CAMPUS_AUTHORITY_USERS = {
    "hostel": "hostel_superintendent_demo",
    "canteen": "canteen_manager_demo",
    "infrastructure": "maintenance_demo",
    "library": "librarian_demo",
    "transport": "transport_demo",
    "other": "grievance_officer_demo",
}


# Academic complaints are assigned to the relevant department HOD.

CAMPUS_ACADEMIC_USERS = {
    "CSE": "cse_hod_demo",
    "ISE": "ise_hod_demo",
    "ECE": "ece_hod_demo",
    "ME": "me_hod_demo",
    "CE": "civil_hod_demo",
}


# --------------------------------------------------
# ACKNOWLEDGEMENT AND ESCALATION POLICY
# --------------------------------------------------

CAMPUS_ACKNOWLEDGEMENT_HOURS = 24

CAMPUS_ESCALATION_USERNAME = "principal_demo"

CAMPUS_ESCALATION_EMAIL = os.getenv(
    "CAMPUS_ESCALATION_EMAIL",
    "",
)


# --------------------------------------------------
# DEFAULT PRIMARY KEY
# --------------------------------------------------

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
