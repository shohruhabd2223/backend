"""Ochiq sayt: katalog (filiallar, kurslar) va ariza formasi; administrator — ularni boshqaradi, arizalarni ko‘rib chiqadi."""
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle

from ..models import Application, Branch, Course, SchoolClass
from ..pagination import StandardPagination
from ..serializers import ApplicationCreateSerializer, ApplicationPatchSerializer, BranchSerializer, CourseSerializer
from ..serializers.site import slug
from ..services import access, audit
from ..services.errors import Denied, Invalid
from ..services.snapshot import application_dict, branch_dict, catalog, course_dict


def admin_only(request):
    if not access.is_admin(request.user):
        raise Denied("Faqat administrator uchun")


class ApplyThrottle(SimpleRateThrottle):
    """Bitta IP manzildan ariza yuborish tezligi (spamga qarshi)."""
    scope = "apply"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}

    def allow_request(self, request, view):
        return request.method != "POST" or super().allow_request(request, view)  # administratorning ro‘yxatni ko‘rishi cheklanmaydi


# ---------- ochiq katalog ----------
@extend_schema(summary="Sayt katalogi: filiallar, maktab fanlari, o‘quv markazi kurslari (kirishsiz)", responses={200: dict})
@api_view(["GET"])
@permission_classes([AllowAny])
def site_catalog(request):
    return Response(catalog(active_only=True))


# ---------- filiallar ----------
def _unique(model, base):
    code, i = base, 2
    while model.objects.filter(code=code).exists():
        code, i = f"{base}-{i}", i + 1
    return code


def _apply_branch(b, v):
    for f, attr in (("name", "name"), ("service", "service"), ("address", "address"), ("phone", "phone"), ("hours", "hours"),
                    ("lat", "lat"), ("lng", "lng"), ("aliases", "aliases"), ("order", "order"), ("active", "is_active")):
        if f in v:
            setattr(b, attr, v[f])


@extend_schema(summary="Filiallar (administrator: yashirinlari bilan) / yangi filial", request=BranchSerializer, responses={200: dict})
@api_view(["GET", "POST"])
def branches(request):
    admin_only(request)
    if request.method == "GET":
        return Response([branch_dict(b) for b in Branch.objects.all()])
    s = BranchSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    v = s.validated_data
    code = v.get("code") or slug(v["name"])
    if Branch.objects.filter(code=code).exists():
        if v.get("code"):
            raise Invalid("Bu kod band", {"code": ["band"]})
        code = _unique(Branch, code)
    b = Branch(code=code, order=Branch.objects.count())
    _apply_branch(b, v)
    if not b.aliases:
        b.aliases = [b.name.lower()]
    b.save()
    audit.log(request.user, "create", "branch", b.code, name=b.name)
    return Response(branch_dict(b), status=status.HTTP_201_CREATED)


@extend_schema(summary="Filialni tahrirlash / o‘chirish", request=BranchSerializer, responses={200: dict})
@api_view(["PATCH", "DELETE"])
def branch_detail(request, code):
    admin_only(request)
    b = get_object_or_404(Branch, code=code)
    if request.method == "DELETE":
        if SchoolClass.objects.filter(branch=b.code).exists():
            raise Invalid("Bu filialda sinflar bor — avval sinflarni boshqa filialga o‘tkazing yoki filialni yashiring")
        audit.log(request.user, "delete", "branch", b.code, name=b.name)
        b.delete()  # arizalarda filial bo‘sh qoladi (SET_NULL)
        return Response(status=status.HTTP_204_NO_CONTENT)
    s = BranchSerializer(data={"name": b.name, "service": b.service, **request.data})
    s.is_valid(raise_exception=True)
    _apply_branch(b, {k: v for k, v in s.validated_data.items() if k in request.data or k in ("name", "service")})
    b.save()
    audit.log(request.user, "update", "branch", b.code)
    return Response(branch_dict(b))


# ---------- kurslar ----------
def _apply_course(c, v, given):
    for f in ("kind", "title", "emoji", "color", "desc", "points", "units", "grade_min", "grade_max", "age_min", "age_max", "price", "teacher", "order"):
        if f in v and (f in given or f in ("kind", "title")):
            setattr(c, f, v[f])
    if "active" in given:
        c.is_active = v["active"]


@extend_schema(summary="Kurslar va fanlar (administrator: yashirinlari bilan) / yangi kurs", request=CourseSerializer, responses={200: dict},
               parameters=[OpenApiParameter("kind", str, enum=["subject", "club"])])
@api_view(["GET", "POST"])
def courses(request):
    admin_only(request)
    if request.method == "GET":
        qs = Course.objects.all()
        if request.query_params.get("kind"):
            qs = qs.filter(kind=request.query_params["kind"])
        return Response([course_dict(c) for c in qs])
    s = CourseSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    v = s.validated_data
    code = v.get("code") or slug(v["title"])
    if Course.objects.filter(code=code).exists():
        if v.get("code"):
            raise Invalid("Bu kod band", {"code": ["band"]})
        code = _unique(Course, code)
    c = Course(code=code, order=Course.objects.filter(kind=v["kind"]).count())
    _apply_course(c, v, set(request.data))
    c.save()
    audit.log(request.user, "create", "course", c.code, title=c.title)
    return Response(course_dict(c), status=status.HTTP_201_CREATED)


@extend_schema(summary="Kursni tahrirlash / o‘chirish", request=CourseSerializer, responses={200: dict})
@api_view(["PATCH", "DELETE"])
def course_detail(request, code):
    admin_only(request)
    c = get_object_or_404(Course, code=code)
    if request.method == "DELETE":
        audit.log(request.user, "delete", "course", c.code, title=c.title)
        c.delete()  # arizalarda kurs bo‘sh qoladi
        return Response(status=status.HTTP_204_NO_CONTENT)
    s = CourseSerializer(data={"kind": c.kind, "title": c.title, **request.data})
    s.is_valid(raise_exception=True)
    _apply_course(c, s.validated_data, set(request.data))
    c.save()
    audit.log(request.user, "update", "course", c.code)
    return Response(course_dict(c))


# ---------- arizalar ----------
@extend_schema(methods=["GET"], operation_id="v1_applications_list", summary="Arizalar ro‘yxati — administrator", responses={200: dict},
               parameters=[OpenApiParameter("status", str, enum=[s for s, _ in Application.Status.choices]), OpenApiParameter("service", str),
                           OpenApiParameter("branch", str), OpenApiParameter("q", str, description="ism yoki telefon")])
@extend_schema(methods=["POST"], summary="Ariza yuborish (sayt formasi, kirishsiz)", request=ApplicationCreateSerializer, responses={201: dict})
@api_view(["GET", "POST"])
@permission_classes([AllowAny])
@throttle_classes([ApplyThrottle])
def applications(request):
    if request.method == "POST":
        s = ApplicationCreateSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        v = s.validated_data
        a = Application.objects.create(service=v["service"], branch=v["branch_obj"], course=v["course_obj"], grade=v.get("grade"),
                                       parent_name=v["parent"], phone=v["phone"], child_name=v["child"], child_age=v["age"],
                                       now=v.get("now", ""), pref=v.get("pref", ""), diag=v.get("diag", ""), consent_data=True,
                                       consent_photo=v.get("consent_photo", False), source=v.get("source") or "sayt")
        return Response({"id": str(a.pk), "number": f"KT-{a.pk:05d}", "status": a.status}, status=status.HTTP_201_CREATED)
    if not request.user.is_authenticated:
        return Response({"detail": "Kirish kerak"}, status=status.HTTP_401_UNAUTHORIZED)
    admin_only(request)
    qs = Application.objects.select_related("branch", "course", "handled_by")
    p = request.query_params
    for f in ("status", "service"):
        if p.get(f):
            qs = qs.filter(**{f: p[f]})
    if p.get("branch"):
        qs = qs.filter(branch__code=p["branch"])
    q = (p.get("q") or "").strip()
    if q:
        digits = "".join(ch for ch in q if ch.isdigit())
        qs = qs.filter(Q(parent_name__icontains=q) | Q(child_name__icontains=q) | (Q(phone__contains=digits[-9:]) if digits else Q(pk__in=[])))
    counts = dict(Application.objects.values_list("status").annotate(n=Count("id")))
    page = StandardPagination()
    resp = page.get_paginated_response([application_dict(a) for a in page.paginate_queryset(qs, request)])
    resp.data["counts"] = {s: counts.get(s, 0) for s, _ in Application.Status.choices}
    return resp


@extend_schema(summary="Arizani ko‘rish / holat va izoh / o‘chirish — administrator", request=ApplicationPatchSerializer, responses={200: dict})
@api_view(["GET", "PATCH", "DELETE"])
def application_detail(request, pk):
    admin_only(request)
    a = get_object_or_404(Application.objects.select_related("branch", "course", "handled_by"), pk=pk)
    if request.method == "GET":
        return Response(application_dict(a))
    if request.method == "DELETE":
        audit.log(request.user, "delete", "application", a.pk, child=a.child_name)
        a.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    s = ApplicationPatchSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    old = a.status
    for f, val in s.validated_data.items():
        setattr(a, f, val)
    a.handled_by = request.user
    a.save()
    audit.log(request.user, "update", "application", a.pk, status_from=old, status=a.status)
    return Response(application_dict(a))
