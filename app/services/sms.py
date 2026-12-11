"""SMS yuborish. console — kod server konsoliga yoziladi (demo/dasturchi). Haqiqiy provayder (masalan Eskiz) shu yerga ulanadi."""
import logging

from django.conf import settings

logger = logging.getLogger("katta")


def send(phone, text):
    backend = settings.SMS_BACKEND
    if backend == "console":
        logger.info("SMS → +998%s: %s", phone, text)
        return True
    raise NotImplementedError(f"SMS provayder ulanmagan: {backend}")
