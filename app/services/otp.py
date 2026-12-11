"""Bir martalik SMS kod: yaratish va tekshirish. Kod bazada ochiq saqlanmaydi (sha256 + SECRET_KEY)."""
import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from ..models import OTPCode
from . import sms


def _hash(phone, code):
    return hashlib.sha256(f"{settings.SECRET_KEY}|{phone}|{code}".encode()).hexdigest()


def issue(phone):
    now = timezone.now()
    recent = OTPCode.objects.filter(phone=phone, created_at__gte=now - timedelta(minutes=10)).count()
    if recent >= settings.OTP_PER_PHONE_10MIN:
        return None  # juda ko‘p so‘rov
    OTPCode.objects.filter(phone=phone, used=False).update(used=True)
    code = f"{secrets.randbelow(10000):04d}"
    OTPCode.objects.create(phone=phone, code_hash=_hash(phone, code), expires_at=now + timedelta(seconds=settings.OTP_TTL_SECONDS))
    sms.send(phone, f"Katta Tanaffus: kirish kodi {code}. Kodni hech kimga aytmang.")
    return code


def check(phone, code):
    """Natija: (ok, xabar)."""
    otp = OTPCode.objects.filter(phone=phone, used=False).order_by("-created_at").first()
    if not otp or otp.expires_at < timezone.now():
        return False, "Kod eskirgan yoki so‘ralmagan. Yangi kod oling."
    if otp.attempts >= settings.OTP_MAX_ATTEMPTS:
        otp.used = True
        otp.save(update_fields=["used"])
        return False, "Urinishlar ko‘p bo‘ldi. Yangi kod oling."
    if not secrets.compare_digest(otp.code_hash, _hash(phone, str(code).strip())):
        otp.attempts += 1
        otp.save(update_fields=["attempts"])
        return False, "Kod noto‘g‘ri"
    otp.used = True
    otp.save(update_fields=["used"])
    return True, ""
