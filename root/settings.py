"""Katta Tanaffus — Django sozlamalari. Maxfiy qiymatlar .env faylidan o‘qiladi (.env.example ga qarang)."""
import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env(path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env(BASE_DIR / ".env")
env = os.environ.get
FRONTEND_DIR = Path(env("KT_FRONTEND_DIR") or BASE_DIR.parent / "frontend")
env_bool = lambda k, d=False: str(env(k, str(d))).lower() in ("1", "true", "yes", "on")

DEBUG = env_bool("DJANGO_DEBUG", False)
SECRET_KEY = env("DJANGO_SECRET_KEY") or ("dev-insecure-katta-tanaffus" if DEBUG else None)
if not SECRET_KEY:
    raise RuntimeError("DJANGO_SECRET_KEY .env faylida berilmagan")
ALLOWED_HOSTS = [h.strip() for h in (env("DJANGO_ALLOWED_HOSTS") or "127.0.0.1,localhost").split(",") if h.strip()]

# Demo rejim: SMS yuborilmaydi, kod javobda qaytadi; demo ma’lumotni tiklash mumkin. Ishga tushirishda — 0.
KT_DEMO = env_bool("KT_DEMO", DEBUG)
OTP_TTL_SECONDS = int((env("OTP_TTL_SECONDS") or "300"))
OTP_MAX_ATTEMPTS = 5
# Cheklovlar: demo rejimda sinash qulay bo‘lishi uchun yumshoqroq
OTP_PER_PHONE_10MIN = int((env("OTP_PER_PHONE_10MIN") or ("30" if KT_DEMO else "5")))
OTP_RATE = (env("OTP_RATE") or ("60/min" if KT_DEMO else "5/min"))
SMS_BACKEND = (env("SMS_BACKEND") or "console")  # console; haqiqiy provayder services/sms.py ga ulanadi

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "drf_spectacular",
    "app",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "root.urls"
WSGI_APPLICATION = "root.wsgi.application"
ASGI_APPLICATION = "root.asgi.application"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
if (env("DATABASE_URL") or "").startswith("postgres"):
    import urllib.parse as _u
    _p = _u.urlparse(env("DATABASE_URL"))
    DATABASES["default"] = {"ENGINE": "django.db.backends.postgresql", "NAME": _p.path.lstrip("/"), "USER": _p.username,
                            "PASSWORD": _p.password, "HOST": _p.hostname, "PORT": _p.port or 5432}

AUTH_USER_MODEL = "app.User"
AUTH_PASSWORD_VALIDATORS = [{"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"}]

LANGUAGE_CODE = "uz"
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static-admin/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Frontend (sayt va kabinetlar) Django orqali shu manzilda beriladi: http://127.0.0.1:8008/
# Backend faqat API beradi: http://127.0.0.1:8008/ — API sahifasi. Frontend alohida ochiladi (kt-config.js → KT_API_URL).
# KT_SERVE_FRONTEND=1 bo‘lsa, frontend ham shu serverdan beriladi (bitta domenga qo‘yish uchun).
KT_SERVE_FRONTEND = env_bool("KT_SERVE_FRONTEND", False)
# Shu loyiha porti (boshqa loyihalar 8000, 8001, 8010 … ni band qilgan bo‘lishi mumkin). Frontend kt-config.js dagi port bilan bir xil bo‘lsin.
KT_PORT = int(env("KT_PORT") or 8008)
WHITENOISE_ROOT = FRONTEND_DIR if KT_SERVE_FRONTEND and FRONTEND_DIR.is_dir() else None
WHITENOISE_INDEX_FILE = True
WHITENOISE_AUTOREFRESH = DEBUG
WHITENOISE_USE_FINDERS = DEBUG
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "app.pagination.StandardPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_THROTTLE_RATES": {"otp": OTP_RATE, "verify": "60/min" if KT_DEMO else "10/min", "apply": (env("APPLY_RATE") or ("60/hour" if KT_DEMO else "10/hour"))},
    "EXCEPTION_HANDLER": "app.services.errors.exception_handler",
    "DATETIME_FORMAT": "%Y-%m-%dT%H:%M:%S%z",
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int((env("JWT_ACCESS_MINUTES") or "60"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int((env("JWT_REFRESH_DAYS") or "30"))),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "USER_ID_FIELD": "id",
    "UPDATE_LAST_LOGIN": True,
}
SPECTACULAR_SETTINGS = {
    "TITLE": "Katta Tanaffus API",
    "DESCRIPTION": ("O‘quvchi, ustoz, ota-ona va administrator kabinetlari uchun API.\n\n"
                    "**Sinash:** Auth → `otp/request` (demo rejimda javobda `devCode`) → `otp/verify` → `access` ni nusxalab, "
                    "**Authorize** tugmasiga qo‘ying. Demo raqamlar: o‘quvchi `900000003`, ustoz `900000002`, ota-ona `900000004`, "
                    "administrator `900000001`.\n\nXatolar bir xil shaklda: `{\"detail\": \"...\", \"errors\": {...}}`."),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {"GradeKindEnum": ["dars", "nazorat", "uy"]},
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    "POSTPROCESSING_HOOKS": ["drf_spectacular.hooks.postprocess_schema_enums", "app.services.schema.tag_by_path"],
    # Swagger’dagi bo‘limlar tartibi (app/services/schema.py — qaysi endpoint qaysi bo‘limda)
    "TAGS": [
        {"name": "Auth", "description": "Kirish: telefon → SMS kod → JWT. Tokenni olib, yuqoridagi **Authorize** tugmasiga `access` ni qo‘ying."},
        {"name": "Kabinet", "description": "Kabinet uchun barcha ma’lumot bitta so‘rovda — rolga qarab (faqat ruxsat etilgani)."},
        {"name": "Foydalanuvchilar", "description": "Administrator: o‘quvchi, ustoz, ota-ona, administrator qo‘shish, rol berish, sinfga o‘tkazish."},
        {"name": "Sinflar", "description": "Administrator: sinflar, sinf rahbari, sinfga fan va ustoz biriktirish."},
        {"name": "Fanlar", "description": "Fanlar ro‘yxati (o‘qish — hamma; o‘zgartirish — administrator)."},
        {"name": "Dars jadvali", "description": "Administrator: haftalik jadval katagi; javobda ustoz to‘qnashuvlari."},
        {"name": "Maktab sozlamalari", "description": "Nomi, o‘quv yili, oylik to‘lov, choraklar, qo‘ng‘iroq vaqtlari."},
        {"name": "Darslar va davomat", "description": "Ustoz: dars mavzusi, davomat, kelmaganlar ota-onasiga xabar."},
        {"name": "Baholar", "description": "Ustoz: baho qo‘yish/o‘zgartirish/o‘chirish, chorak bahosi. Ro‘yxat — rolga qarab."},
        {"name": "Uy vazifalari", "description": "Ustoz beradi va tekshiradi, o‘quvchi topshiradi."},
        {"name": "Izohlar", "description": "Ustozning o‘quvchiga izohi: yutuq (+) yoki e’tibor (−)."},
        {"name": "Mashqlar", "description": "Uy vazifasi ilovasidagi mashq natijalari."},
        {"name": "Xabarlar", "description": "Ota-ona ↔ ustoz yozishmalari (o‘quvchi bo‘yicha)."},
        {"name": "E’lonlar", "description": "Maktab va sinf e’lonlari."},
        {"name": "Sabablar", "description": "Ota-ona farzandi kelmagan kun sababini yozadi."},
        {"name": "To‘lovlar", "description": "Oylik hisoblar: yaratish, to‘landi belgisi (ota-ona va administrator)."},
        {"name": "Sayt katalogi", "description": "Ochiq sayt uchun (kirishsiz): filiallar, maktab fanlari, o‘quv markazi kurslari."},
        {"name": "Arizalar", "description": "Saytdagi “Yozilish” formasi (kirishsiz yuboriladi) va qabul bo‘limi: ko‘rish, holat, izoh."},
        {"name": "Filiallar", "description": "Administrator: filiallar — manzil, telefon, ish vaqti, xaritadagi joy, saytda ko‘rinishi."},
        {"name": "Kurslar", "description": "Administrator: “Yo‘nalishlar” sahifasidagi maktab fanlari va o‘quv markazi kurslari."},
        {"name": "Tizim", "description": "Server holati, eksport, audit jurnali, demo ma’lumotni tiklash."},
    ],
    "SWAGGER_UI_SETTINGS": {"deepLinking": True, "persistAuthorization": True, "docExpansion": "none", "filter": True,
                            "tryItOutEnabled": True, "displayRequestDuration": True},
}

# Frontend boshqa portdan ochilsa (masalan PyCharm’ning 63342 serveri) — ruxsat
CORS_ALLOWED_ORIGIN_REGEXES = [r"^http://(localhost|127\.0\.0\.1)(:\d+)?$"] if DEBUG else []
CORS_ALLOWED_ORIGINS = [o.strip() for o in (env("CORS_ALLOWED_ORIGINS") or "").split(",") if o.strip()]
# Test rejimida frontendni fayldan (index.html ni ikki marta bosib, file://) ochish ham ishlaydi — brauzer origin'ni "null" deb yuboradi
if DEBUG and "null" not in CORS_ALLOWED_ORIGINS:
    CORS_ALLOWED_ORIGINS.append("null")

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = "DENY"

LOGGING = {
    "version": 1, "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"katta": {"handlers": ["console"], "level": "INFO"}},
}
