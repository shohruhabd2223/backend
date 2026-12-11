"""Kirish: telefon raqami → SMS kod → JWT. Rol raqamga qarab aniqlanadi (foydalanuvchi rol tanlamaydi)."""
from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from ..models import School, User
from ..serializers import OTPRequestSerializer, OTPVerifySerializer
from ..services import otp
from ..services.snapshot import user_dict


class OTPThrottle(SimpleRateThrottle):
    """IP bo‘yicha cheklov: SMS kod so‘rash — daqiqasiga 5 marta."""
    scope = "otp"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class VerifyThrottle(OTPThrottle):
    scope = "verify"


@extend_schema(summary="Frontend uchun sozlamalar (demo rejim, maktab nomi)", responses={200: dict})
@api_view(["GET"])
@permission_classes([AllowAny])
def config(request):
    data = {"demo": settings.KT_DEMO, "school": School.get().name, "otpLength": 4, "otpTtl": settings.OTP_TTL_SECONDS}
    if settings.KT_DEMO:  # kirish sahifasidagi 4 ta demo tugma: har roldan birinchi foydalanuvchi
        data["demoLogins"] = [{"role": u.role, "phone": u.phone, "name": u.name} for u in
                              (User.objects.filter(role=r, is_active=True).order_by("id").first() for r in ("student", "teacher", "parent", "admin")) if u]
    return Response(data)


@extend_schema(summary="SMS kod so‘rash", request=OTPRequestSerializer, responses={200: dict})
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([OTPThrottle])
def otp_request(request):
    s = OTPRequestSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    phone = s.validated_data["phone"]
    user = User.objects.filter(phone=phone, is_active=True).first()
    if not user:
        return Response({"detail": "Bu raqam ro‘yxatda yo‘q. Raqamni maktab ma’muriyati qo‘shadi."}, status=status.HTTP_404_NOT_FOUND)
    code = otp.issue(phone)
    if code is None:
        return Response({"detail": "Juda ko‘p urinish. 10 daqiqadan keyin qayta urinib ko‘ring."}, status=status.HTTP_429_TOO_MANY_REQUESTS)
    data = {"sent": True, "expiresIn": settings.OTP_TTL_SECONDS}
    if settings.KT_DEMO:
        data["devCode"] = code  # demo rejim: SMS o‘rniga kod javobda
        data["who"] = {"role": user.role, "name": user.name}
    return Response(data)


@extend_schema(summary="SMS kodni tekshirish → JWT tokenlar", request=OTPVerifySerializer, responses={200: dict})
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([VerifyThrottle])
def otp_verify(request):
    s = OTPVerifySerializer(data=request.data)
    s.is_valid(raise_exception=True)
    phone, code = s.validated_data["phone"], s.validated_data["code"]
    user = User.objects.filter(phone=phone, is_active=True).first()
    if not user:
        return Response({"detail": "Bu raqam ro‘yxatda yo‘q"}, status=status.HTTP_404_NOT_FOUND)
    ok, msg = otp.check(phone, code)
    if not ok:
        return Response({"detail": msg}, status=status.HTTP_400_BAD_REQUEST)
    refresh = RefreshToken.for_user(user)
    from django.contrib.auth.models import update_last_login
    update_last_login(None, user)
    return Response({"access": str(refresh.access_token), "refresh": str(refresh), "user": user_dict(user)})


@extend_schema(summary="Joriy foydalanuvchi", responses={200: dict})
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me(request):
    return Response(user_dict(request.user))


@extend_schema(summary="Chiqish (refresh tokenni bekor qilish)", request=dict, responses={204: None})
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout(request):
    try:
        RefreshToken(request.data.get("refresh", "")).blacklist()
    except TokenError:
        pass
    return Response(status=status.HTTP_204_NO_CONTENT)
