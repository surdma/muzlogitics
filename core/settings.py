import os
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlparse
from django.templatetags.static import static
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
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "djmoney",
    "django_cotton",
    "logistic",
    "compressor",
]

CURRENCIES = ("NGN", "GHS", "KES", "ZAR", "XOF", "USD", "GBP", "EUR")
DEFAULT_CURRENCY = "NGN"

LOGIN_URL = "/dashboard/login/"
LOGIN_REDIRECT_URL = "/dashboard/"

MAPBOX_ACCESS_TOKEN = config("MAPBOX_ACCESS_TOKEN", default="").strip()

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
                "logistic.context_processors.site_config",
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

IS_VERCEL = bool(os.environ.get("VERCEL"))

COMPRESS_ROOT = BASE_DIR / "static"
COMPRESS_ENABLED = not IS_VERCEL
WHITENOISE_USE_FINDERS = IS_VERCEL or DEBUG


UNFOLD = {
    "SITE_TITLE": "On the Go",
    "SITE_HEADER": "On the Go",
    "SITE_SUBHEADER": "OTG Fleet & Logistics",
    "SITE_DROPDOWN": [
        {
            "icon": "diamond",
            "title": "View Site",
            "link": "/",
        },
        # ...
    ],
    "SITE_URL": "/",
    "SITE_ICON": lambda request: static(
        "images/logo-icon.svg"
    ),  # both modes, optimise for 32px height
    # "SITE_LOGO": lambda request: static("images/logo.svg"),  # both modes, optimise for 32px height
    "SITE_SYMBOL": "speed",  # symbol from icon set
    "SITE_FAVICONS": [
        {
            "rel": "icon",
            "sizes": "32x32",
            "type": "image/svg+xml",
            "href": lambda request: static("images/logo-icon.svg"),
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
            "50": "255 247 237",
            "100": "255 237 213",
            "200": "254 215 170",
            "300": "253 186 116",
            "400": "251 146 60",
            "500": "249 115 22",
            "600": "234 88 12",
            "700": "194 65 12",
            "800": "154 52 18",
            "900": "124 45 18",
            "950": "67 20 7",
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
                "title": "Navigation",
                "separator": True,  # Top border
                "collapsible": False,  # Collapsible group of links
                "items": [
                    # {
                    #     "title": "Dashboard",
                    #     "icon": "dashboard",
                    #     "link": "/admin/",
                    #     "permission": lambda request: request.user.is_superuser,
                    # },
                    {
                        "title": "Command Console",
                        "icon": "dashboard",
                        "link": "/dashboard/",
                    },
                    {
                        "title": "Shipments",
                        "icon": "local_shipping",
                        "link": "/admin/logistic/shipment/",
                    },
                    {
                        "title": "Shipment History",
                        "icon": "history",
                        "link": "/admin/logistic/shipmenthistory/",
                    },
                    {
                        "title": "Shippers",
                        "icon": "person",
                        "link": "/admin/logistic/shipper/",
                    },
                    {
                        "title": "Receivers",
                        "icon": "people",
                        "link": "/admin/logistic/receiver/",
                    },
                    {
                        "title": "FAQ",
                        "icon": "help",
                        "link": "/admin/logistic/faq/",
                    },
                    {
                        "title": "Site & Storefront CMS",
                        "icon": "tune",
                        "link": "/admin/logistic/siteconfiguration/",
                    },
                ],
            },
        ],
    },
}


LOGGING = CUSTOM_LOGGER