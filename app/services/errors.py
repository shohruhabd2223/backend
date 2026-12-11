"""Yagona xato formati: {"detail": "...", "errors": {...}} — frontend detail ni foydalanuvchiga ko‘rsatadi."""
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_handler


class Denied(Exception):
    """Ruxsat yo‘q — 403."""
    def __init__(self, detail="Bu amal uchun ruxsatingiz yo‘q"):
        self.detail = detail


class Invalid(Exception):
    """Noto‘g‘ri so‘rov — 400."""
    def __init__(self, detail, errors=None):
        self.detail, self.errors = detail, errors or {}


def exception_handler(exc, context):
    if isinstance(exc, Denied):
        return Response({"detail": exc.detail}, status=status.HTTP_403_FORBIDDEN)
    if isinstance(exc, Invalid):
        return Response({"detail": exc.detail, "errors": exc.errors}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, DjangoValidationError):
        msgs = exc.message_dict if hasattr(exc, "message_dict") else {"non_field_errors": exc.messages}
        first = next(iter(msgs.values()))[0] if msgs else "Ma’lumot noto‘g‘ri"
        return Response({"detail": first, "errors": msgs}, status=status.HTTP_400_BAD_REQUEST)
    resp = drf_handler(exc, context)
    if resp is not None and isinstance(resp.data, dict) and "detail" not in resp.data:
        # serializer xatolari: birinchi xabarni detail ga chiqaramiz
        first = None
        for v in resp.data.values():
            first = (v[0] if isinstance(v, list) and v else v)
            break
        resp.data = {"detail": str(first) if first else "Ma’lumot noto‘g‘ri", "errors": resp.data}
    return resp
