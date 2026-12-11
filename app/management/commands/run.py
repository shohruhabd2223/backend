"""Bitta buyruq bilan ishga tushirish: migrate → (bo‘sh bo‘lsa) demo ma’lumot → runserver. Port band bo‘lsa — keyingisi."""
import os
import socket

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand

from app.models import User


def free(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


class Command(BaseCommand):
    help = "Loyihani ishga tushiradi: migratsiya, demo ma’lumot (baza bo‘sh bo‘lsa), server."

    def add_arguments(self, parser):
        parser.add_argument("addrport", nargs="?", default=None)
        parser.add_argument("--no-seed", action="store_true")

    def handle(self, *args, **o):
        host, _, port = (o["addrport"] or f"127.0.0.1:{settings.KT_PORT}").rpartition(":")
        host, port = host or "127.0.0.1", int(port)
        if os.environ.get("RUN_MAIN") == "true":  # avto-qayta yuklash jarayoni: tayyorgarlik allaqachon qilingan
            call_command("runserver", os.environ.get("KT_RUN_ADDR", f"{host}:{port}"), use_reloader=True)
            return
        call_command("migrate", interactive=False, verbosity=0)
        if settings.KT_DEMO and not o["no_seed"] and not User.objects.exists():
            self.stdout.write("Baza bo‘sh — demo ma’lumot yaratilmoqda…")
            call_command("seed_demo")
        for p in range(port, port + 20):
            if free(host, p):
                port = p
                break
        os.environ["KT_RUN_ADDR"] = f"{host}:{port}"  # qayta yuklash jarayoni shu portni oladi
        url = f"http://{host}:{port}"
        site = f"  Sayt:     {url}/login.html\n" if settings.KT_SERVE_FRONTEND else "  Sayt:     frontend papkasidagi run_front.bat (http://127.0.0.1:5500/login.html)\n"
        self.stdout.write(self.style.SUCCESS(f"\n  Swagger:  {url}/\n  API:      {url}/api/v1/\n  Admin:    {url}/admin/\n{site}"))
        call_command("runserver", f"{host}:{port}", use_reloader=settings.DEBUG)
