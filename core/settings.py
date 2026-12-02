from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlparse
from django.templatetags.static import static
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _
from decouple import config
from dotenv import load_dotenv
from .log_config import CUSTOM_LOGGER

load_dotenv(override=True)

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = config("SECRET_KEY")

DEBUG = config(
    "DEBUG",
    cast=bool,
    default=True,
)
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in config(
        "CSRF_TRUSTED_ORIGINS",
        default="http://127.0.0.1:8000,http://localhost:8000",
    ).split(",")
    if origin.strip()
]
CORS_ALLOWED_ORIGINS = CSRF_TRUSTED_ORIGINS
ALLOWED_HOSTS = [
    host.strip()
    for host in config("ALLOWED_HOSTS", default="127.0.0.1,localhost").split(",")
    if host.strip()
]


INSTALLED_APPS = [
    "unfold",  # before django.contrib.admin
    "unfold.contrib.filters",  # optional, if special filters are needed
    "unfold.contrib.forms",  # optional, if special form elements are needed
    "unfold.contrib.inlines",  # optional, if special inlines are needed
    "unfold.contrib.import_export",  # optional, if django-import-export package is used
    "unfold.contrib.guardian",  # optional, if django-guardian package is used
    "unfold.contrib.simple_history",  # optional, if django-simple-history package is used
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_cotton",
    "logistic",
    # "django_browser_reload",
    "compressor",
]

ALLOWED_HOSTS = ["*"]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # "django_browser_reload.middleware.BrowserReloadMiddleware",
]

ROOT_URLCONF = "core.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "core.wsgi.application"

SQLITE_DATABASE = {
    "ENGINE": "django.db.backends.sqlite3",
    "NAME": BASE_DIR / "db.sqlite3",
}


def _postgres_config_from_url(database_url: str) -> dict:
    parsed = urlparse(database_url)
    db_config = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(parsed.path.lstrip("/")),
        "USER": unquote(parsed.username or ""),
        "PASSWORD": unquote(parsed.password or ""),
        "HOST": parsed.hostname or "",
        "PORT": str(parsed.port or 5432),
        "CONN_MAX_AGE": 600,
    }
    query_options = dict(parse_qsl(parsed.query))
    if query_options:
        db_config["OPTIONS"] = query_options
    return db_config


DATABASE_URL = config("DATABASE_URL", default="").strip()

if not DEBUG and DATABASE_URL.startswith(("postgres://", "postgresql://")):
    DATABASES = {"default": _postgres_config_from_url(DATABASE_URL)}
else:
    DATABASES = {"default": SQLITE_DATABASE}

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "assets"
STATICFILES_FINDERS = [
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
    "compressor.finders.CompressorFinder",
]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

COMPRESS_ROOT = BASE_DIR / "static"
COMPRESS_ENABLED = True


UNFOLD = {
    "SITE_TITLE": "MuzLogistics",
    "SITE_HEADER": "MuzLogistics",
    "SITE_SUBHEADER": "OTG",
    "SITE_DROPDOWN": [
        {
            "icon": "diamond",
            "title": _("View Site"),
            "link": "/",
        },
        # ...
    ],
    "SITE_URL": "/",
    "SITE_ICON": lambda request: static(
        "images/logo.png"
    ),  # both modes, optimise for 32px height
    # "SITE_LOGO": lambda request: static("images/logo.png"),  # both modes, optimise for 32px height
    "SITE_SYMBOL": "speed",  # symbol from icon set
    "SITE_FAVICONS": [
        {
            "rel": "icon",
            "sizes": "32x32",
            "type": "image/svg+xml",
            "href": lambda request: static("images/logo.png"),
        },
    ],
    "SHOW_HISTORY": True,  # show/hide "History" button, default: True
    "SHOW_VIEW_ON_SITE": True,  # show/hide "View on site" button, default: True
    "SHOW_BACK_BUTTON": True,  # show/hide "Back" button on changeform in header, default: False
    "ENVIRONMENT": "logistic.callbacks.environment_callback",  # environment name in header
    "ENVIRONMENT_TITLE_PREFIX": "logistic.callbacks.environment_title_prefix_callback",  # environment name prefix in title tag
    "DASHBOARD_CALLBACK": "logistic.callbacks.dashboard_callback",
    "LOGIN": {
        "image": lambda request: static("images/drone.png"),
    },
    "STYLES": [
        lambda request: static("src/input.css"),
    ],
    "SCRIPTS": [
        lambda request: static("js/index.js"),
    ],
    "BORDER_RADIUS": "6px",
    "COLORS": {
        "base": {
            "50": "249 250 251",
            "100": "243 244 246",
            "200": "229 231 235",
            "300": "209 213 219",
            "400": "156 163 175",
            "500": "107 114 128",
            "600": "75 85 99",
            "700": "55 65 81",
            "800": "31 41 55",
            "900": "17 24 39",
            "950": "3 7 18",
        },
        "primary": {
            "50": "250 245 255",
            "100": "243 232 255",
            "200": "233 213 255",
            "300": "216 180 254",
            "400": "192 132 252",
            "500": "168 85 247",
            "600": "147 51 234",
            "700": "126 34 206",
            "800": "107 33 168",
            "900": "88 28 135",
            "950": "59 7 100",
        },
        "font": {
            "subtle-light": "var(--color-base-500)",  # text-base-500
            "subtle-dark": "var(--color-base-400)",  # text-base-400
            "default-light": "var(--color-base-600)",  # text-base-600
            "default-dark": "var(--color-base-300)",  # text-base-300
            "important-light": "var(--color-base-900)",  # text-base-900
            "important-dark": "var(--color-base-100)",  # text-base-100
        },
    },
    "EXTENSIONS": {
        "modeltranslation": {
            "flags": {
                "en": "🇬🇧",
                "fr": "🇫🇷",
                "nl": "🇧🇪",
            },
        },
    },
    "SIDEBAR": {
        "show_search": False,  # Search in applications and models names
        "show_all_applications": False,  # Dropdown with all applications and models
        "navigation": [
            {
                "title": _("Navigation"),
                "separator": True,  # Top border
                "collapsible": False,  # Collapsible group of links
                "items": [
                    # {
                    #     "title": _("Dashboard"),
                    #     "icon": "dashboard",
                    #     "link": reverse_lazy("admin:index"),
                    #     "permission": lambda request: request.user.is_superuser,
                    # },
                    {
                        "title": _("Shipments"),
                        "icon": "local_shipping",
                        "link": reverse_lazy("admin:logistic_shipment_changelist"),
                    },
                    {
                        "title": _("Shipment History"),
                        "icon": "local_shipping",
                        "link": reverse_lazy(
                            "admin:logistic_shipmenthistory_changelist"
                        ),
                    },
                    {
                        "title": _("Shippers"),
                        "icon": "person",
                        "link": reverse_lazy("admin:logistic_shipper_changelist"),
                    },
                    {
                        "title": _("Receivers"),
                        "icon": "people",
                        "link": reverse_lazy("admin:logistic_receiver_changelist"),
                    },
                    {
                        "title": _("FAQ"),
                        # "icon": "questions",
                        "link": reverse_lazy("admin:logistic_faq_changelist"),
                    },
                ],
            },
        ],
    },
}


LOGGING = CUSTOM_LOGGER