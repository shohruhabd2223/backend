"""Kabinet ma’lumotlari to‘plami, sog‘liq tekshiruvi, eksport, demo tiklash, audit jurnali."""
from django.conf import settings
from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from ..models import AuditLog
from ..pagination import StandardPagination
from ..services import access, seed, snapshot
from ..services.errors import Denied


@extend_schema(summary="Server holati", responses={200: dict})
@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    with connection.cursor() as c:
        c.execute("SELECT 1")
    return Response({"ok": True})


@extend_schema(summary="Kabinet uchun barcha ruxsat etilgan ma’lumot (rolga qarab)", responses={200: dict})
@api_view(["GET"])
def bootstrap(request):
    return Response(snapshot.bootstrap(request.user))


@extend_schema(summary="To‘liq zaxira nusxa (JSON) — administrator", responses={200: dict})
@api_view(["GET"])
def export(request):
    if not access.is_admin(request.user):
        raise Denied()
    data = snapshot.bootstrap(request.user)
    resp = Response({"app": "katta-tanaffus", "v": 1, **data})
    resp["Content-Disposition"] = 'attachment; filename="katta_tanaffus_zaxira.json"'
    return resp


@extend_schema(summary="Demo ma’lumotni qayta yaratish (faqat demo rejimda) — administrator", request=None, responses={200: dict})
@api_view(["POST"])
def demo_reset(request):
    if not access.is_admin(request.user):
        raise Denied()
    if not settings.KT_DEMO:
        return Response({"detail": "Demo rejim o‘chirilgan"}, status=status.HTTP_400_BAD_REQUEST)
    return Response(seed.seed())


@extend_schema(summary="Audit jurnali — administrator", responses={200: dict})
@api_view(["GET"])
def audit(request):
    if not access.is_admin(request.user):
        raise Denied()
    qs = AuditLog.objects.select_related("actor")
    if request.query_params.get("entity"):
        qs = qs.filter(entity=request.query_params["entity"])
    page = StandardPagination()
    items = page.paginate_queryset(qs, request)
    return page.get_paginated_response([{"id": a.pk, "actor": a.actor.name if a.actor_id else "", "action": a.action, "entity": a.entity,
                                         "entityId": a.entity_id, "data": a.data, "at": snapshot.ms(a.created_at)} for a in items])
