#!/usr/bin/env python
"""Django buyruqlari. Birinchi ishga tushirishda .env fayli avtomatik yaratiladi (tasodifiy SECRET_KEY bilan);
`runserver` dan oldin migratsiyalar qo‘llanadi va baza bo‘sh bo‘lsa demo ma’lumot yoziladi."""
import os
import secrets
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent


def ensure_env():
    env, example = BASE / ".env", BASE / ".env.example"
    if env.exists() or not example.exists():
        return
    text = example.read_text(encoding="utf-8").replace("DJANGO_SECRET_KEY=", "DJANGO_SECRET_KEY=" + secrets.token_urlsafe(50), 1)
    env.write_text(text, encoding="utf-8")
    print(".env yaratildi (.env.example asosida).")


def project_port():
    """.env dagi KT_PORT (bo‘lmasa 8008) — shu loyihaning porti."""
    port = os.environ.get("KT_PORT", "")
    env = BASE / ".env"
    if not port and env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("KT_PORT="):
                port = line.split("=", 1)[1].strip()
    return int(port) if port.isdigit() else 8008


def port_busy(port):
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", port)) == 0


def prepare_db():
    """runserver: migrate + bo‘sh bazaga demo ma’lumot (faqat KT_DEMO=1 bo‘lsa). Avto-qayta yuklashda takrorlanmaydi."""
    if os.environ.get("RUN_MAIN") == "true":
        return
    import django
    from django.conf import settings
    from django.core.management import call_command
    django.setup()
    call_command("migrate", interactive=False, verbosity=0)
    from app.models import User
    if settings.KT_DEMO and not User.objects.exists():
        print("Baza bo‘sh — demo ma’lumot yaratilmoqda…")
        call_command("seed_demo")


def main():
    ensure_env()
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "root.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError("Django topilmadi. Virtual muhitni yoqing va o‘rnating:  pip install -r requirements.txt") from exc
    if len(sys.argv) > 1 and sys.argv[1] == "runserver":
        # port ko‘rsatilmasa — loyihaning o‘z porti (8008), boshqa loyihalar bilan to‘qnashmaydi
        if not any(not a.startswith("-") for a in sys.argv[2:]):
            sys.argv.insert(2, f"127.0.0.1:{project_port()}")
        addr = next(a for a in sys.argv[2:] if not a.startswith("-"))
        port = int(addr.rsplit(":", 1)[-1]) if addr.rsplit(":", 1)[-1].isdigit() else None
        if port and os.environ.get("RUN_MAIN") != "true" and port_busy(port):
            print(f"\n  {port}-port band (boshqa dastur ishlayapti). Uni to‘xtating yoki backend/.env dagi KT_PORT ni va"
                  f"\n  frontend/static/js/kt-config.js dagi KT_API_URL portini bir xil yangi raqamga almashtiring.\n")
            sys.exit(1)
        prepare_db()
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
