from django.core.management.base import BaseCommand

from app.models import User
from app.services import seed


class Command(BaseCommand):
    help = "Demo maktab ma’lumotlarini yaratadi (mavjud ma’lumot o‘chiriladi). --if-empty — baza bo‘sh bo‘lsagina."

    def add_arguments(self, parser):
        parser.add_argument("--if-empty", action="store_true", help="Foydalanuvchi bo‘lsa, hech narsa qilmaydi")

    def handle(self, *args, **o):
        if o["if_empty"] and User.objects.exists():
            self.stdout.write("Baza bo‘sh emas — demo ma’lumot qo‘shilmadi.")
            return
        info = seed.seed()
        self.stdout.write(self.style.SUCCESS(f"Demo ma’lumot tayyor: {info}"))
