"""Aloqa: ota-ona ↔ ustoz yozishmalari, e’lonlar, qoldirish sabablari, to‘lovlar."""
from calendar import monthrange
from datetime import date as Date, timedelta

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from ..models import Announcement, Assignment, Excuse, Invoice, Message, Role, School, SchoolClass, Thread, ThreadRead, User
from ..pagination import StandardPagination
from ..serializers import (AnnouncementSerializer, ExcuseSerializer, InvoiceGenerateSerializer, MessageSerializer, PaySerializer,
                           ThreadOpenSerializer)
from ..services import access, audit, texts
from ..services.errors import Denied, Invalid
from ..services.snapshot import ann_dict, announcements_for, inv_dict, thread_dict


# ---------- yozishmalar ----------
def _teaches_child(teacher, student):
    c = student.school_class
    return bool(c) and (c.homeroom_id == teacher.pk or Assignment.objects.filter(school_class=c, teacher=teacher).exists())


def open_thread(parent, teacher, student):
    if not parent.children.filter(pk=student.pk).exists():
        raise Invalid("Bu ota-ona shu o‘quvchining ota-onasi emas")
    if not _teaches_child(teacher, student):
        raise Invalid("Bu ustoz o‘quvchiga dars bermaydi")
    t, _ = Thread.objects.get_or_create(parent=parent, teacher=teacher, student=student)
    return t


def post_message(parent, teacher, student, sender, text):
    t = open_thread(parent, teacher, student)
    now = timezone.now()
    Message.objects.create(thread=t, sender=sender, text=text[:2000], created_at=now)
    ThreadRead.objects.update_or_create(thread=t, user=sender, defaults={"read_at": now})
    return t


def _thread_qs():
    return Thread.objects.select_related("parent", "teacher", "student").prefetch_related("messages__sender", "reads__user")


def _my_thread(u, pk):
    t = get_object_or_404(_thread_qs(), pk=pk)
    if u.pk not in (t.parent_id, t.teacher_id) and not access.is_admin(u):
        raise Denied("Bu yozishma sizniki emas")
    return t


@extend_schema(summary="Mening yozishmalarim / yozishma ochish (ota-ona → ustoz yoki ustoz → ota-ona)", request=ThreadOpenSerializer, responses={200: dict})
@extend_schema(methods=["GET"], operation_id="v1_threads_list")
@api_view(["GET", "POST"])
def threads(request):
    u = request.user
    if request.method == "GET":
        qs = _thread_qs() if access.is_admin(u) else _thread_qs().filter(Q(parent=u) | Q(teacher=u))
        return Response([thread_dict(t) for t in qs])
    s = ThreadOpenSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    v = s.validated_data
    st = User.objects.filter(phone=v["student"], role=Role.STUDENT).select_related("school_class").first()
    if not st:
        raise Invalid("O‘quvchi topilmadi")
    if u.role == Role.PARENT:
        teacher = User.objects.filter(phone=v.get("teacher") or "", role=Role.TEACHER).first()
        if not teacher:
            raise Invalid("Ustoz topilmadi")
        parent = u
    elif u.role == Role.TEACHER:
        parent = User.objects.filter(phone=v.get("parent") or "", role=Role.PARENT).first()
        if not parent:
            raise Invalid("Ota-ona topilmadi")
        teacher = u
    else:
        raise Denied("Yozishma ota-ona va ustoz o‘rtasida bo‘ladi")
    t = open_thread(parent, teacher, st)
    return Response(thread_dict(_thread_qs().get(pk=t.pk)), status=status.HTTP_201_CREATED)


@extend_schema(summary="Yozishma xabarlari", responses={200: dict})
@api_view(["GET"])
def thread_detail(request, pk):
    return Response(thread_dict(_my_thread(request.user, pk)))


@extend_schema(summary="Xabar yuborish", request=MessageSerializer, responses={201: dict})
@api_view(["POST"])
def thread_messages(request, pk):
    u = request.user
    t = _my_thread(u, pk)
    if u.pk not in (t.parent_id, t.teacher_id):
        raise Denied("Administrator yozishmaga yozmaydi")
    s = MessageSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    post_message(t.parent, t.teacher, t.student, u, s.validated_data["text"].strip())
    return Response(thread_dict(_thread_qs().get(pk=t.pk)), status=status.HTTP_201_CREATED)


@extend_schema(summary="O‘qildi deb belgilash", request=None, responses={200: dict})
@api_view(["POST"])
def thread_read(request, pk):
    t = _my_thread(request.user, pk)
    ThreadRead.objects.update_or_create(thread=t, user=request.user, defaults={"read_at": timezone.now()})
    return Response({"ok": True})


# ---------- e’lonlar ----------
@extend_schema(summary="Menga tegishli e’lonlar / e’lon berish (ustoz — o‘z sinflariga, administrator — hammaga)", request=AnnouncementSerializer, responses={200: dict})
@api_view(["GET", "POST"])
def announcements(request):
    u = request.user
    if request.method == "GET":
        if u.role == Role.TEACHER:
            classes = access.teacher_classes(u)
        elif u.role in (Role.STUDENT, Role.PARENT):
            classes = SchoolClass.objects.filter(students__in=access.visible_students(u)).distinct()
        else:
            classes = None
        return Response([ann_dict(a) for a in announcements_for(u, classes)])
    if u.role not in (Role.ADMIN, Role.TEACHER):
        raise Denied("E’lonni ustoz yoki administrator beradi")
    s = AnnouncementSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    v = s.validated_data
    c = None
    if v["cls"]:
        c = SchoolClass.objects.filter(name=v["cls"].upper()).first()
        if not c:
            raise Invalid("Sinf topilmadi")
    if u.role == Role.TEACHER:
        if not c or not access.teacher_classes(u).filter(pk=c.pk).exists():
            raise Invalid("Ustoz e’lonni o‘zi dars beradigan sinfga yozadi", {"cls": ["sinfni tanlang"]})
        if v["aud"] == "teachers":
            raise Invalid("Ustozlarga e’lonni administrator beradi")
    a = Announcement.objects.create(title=v["title"].strip(), text=v["text"].strip(), audience=v["aud"], school_class=c, author=u)
    audit.log(u, "create", "announcement", a.pk, aud=a.audience, cls=c.name if c else "")
    return Response(ann_dict(a), status=status.HTTP_201_CREATED)


@extend_schema(summary="E’lonni o‘chirish (muallif yoki administrator)", responses={204: None})
@api_view(["DELETE"])
def announcement_detail(request, pk):
    a = get_object_or_404(Announcement, pk=pk)
    if not access.is_admin(request.user) and a.author_id != request.user.pk:
        raise Denied("Faqat o‘z e’loningizni o‘chira olasiz")
    audit.log(request.user, "delete", "announcement", a.pk, title=a.title)
    a.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


# ---------- qoldirish sababi ----------
@extend_schema(summary="Ota-ona farzandi kelmagan kun sababini yozadi; sinf rahbariga xabar boradi", request=ExcuseSerializer, responses={201: dict})
@api_view(["POST"])
def excuses(request):
    u = request.user
    if u.role != Role.PARENT:
        raise Denied("Sababni ota-ona yozadi")
    s = ExcuseSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    v = s.validated_data
    st = u.children.filter(phone=v["student"]).select_related("school_class__homeroom").first()
    if not st:
        raise Denied("Bu sizning farzandingiz emas")
    if v["date"] > timezone.localdate() + timedelta(days=30):
        raise Invalid("Sana juda uzoq")
    text = v["text"].strip()
    with transaction.atomic():
        e, _ = Excuse.objects.update_or_create(student=st, date=v["date"], defaults={"text": text, "author": u, "created_at": timezone.now()})
        hr = st.school_class.homeroom if st.school_class_id else None
        if hr:
            post_message(u, hr, st, u, f"{st.name} {texts.fdl(v['date'])} kuni darsga kelmadi. Sababi: {text}")
    return Response({"key": f"{st.phone}|{v['date'].isoformat()}", "text": e.text, "by": u.phone, "notified": bool(hr)}, status=status.HTTP_201_CREATED)


# ---------- to‘lovlar ----------
@extend_schema(summary="Hisoblar: administrator — hammasi, ota-ona — farzandlariniki (o‘quvchiga ko‘rsatilmaydi)", responses={200: dict},
               parameters=[OpenApiParameter("month", str), OpenApiParameter("status", str, enum=["paid", "unpaid"])])
@api_view(["GET"])
def invoices(request):
    u = request.user
    if u.role == Role.ADMIN:
        qs = Invoice.objects.all()
    elif u.role == Role.PARENT:
        qs = Invoice.objects.filter(student__in=u.children.all())
    else:
        raise Denied("To‘lovlar ota-ona va administrator uchun")
    p = request.query_params
    if p.get("month"):
        qs = qs.filter(month=p["month"])
    if p.get("status") == "paid":
        qs = qs.filter(paid_at__isnull=False)
    elif p.get("status") == "unpaid":
        qs = qs.filter(paid_at__isnull=True)
    page = StandardPagination()
    return page.get_paginated_response([inv_dict(i) for i in page.paginate_queryset(qs.select_related("student"), request)])


@extend_schema(summary="Oy uchun hisob yaratish (hisobi yo‘q barcha o‘quvchilarga)", request=InvoiceGenerateSerializer, responses={200: dict})
@api_view(["POST"])
def invoices_generate(request):
    if not access.is_admin(request.user):
        raise Denied()
    s = InvoiceGenerateSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    ym, sch = s.validated_data["month"], School.get()
    if not sch.fee:
        raise Invalid("Avval sozlamalarda oylik to‘lov summasini kiriting")
    y, m = map(int, ym.split("-"))
    due = Date(y, m, min(sch.fee_day, monthrange(y, m)[1]))
    have = set(Invoice.objects.filter(month=ym).values_list("student_id", flat=True))
    new = [Invoice(student=st, month=ym, amount=sch.fee, due=due) for st in User.objects.filter(role=Role.STUDENT).exclude(pk__in=have)]
    Invoice.objects.bulk_create(new)
    audit.log(request.user, "generate", "invoice", ym, count=len(new))
    return Response({"created": len(new), "inv": [inv_dict(i) for i in Invoice.objects.filter(month=ym).select_related("student")]})


@extend_schema(summary="To‘landi deb belgilash", request=PaySerializer, responses={200: dict})
@api_view(["POST"])
def invoice_pay(request, pk):
    if not access.is_admin(request.user):
        raise Denied()
    i = get_object_or_404(Invoice.objects.select_related("student"), pk=pk)
    s = PaySerializer(data=request.data)
    s.is_valid(raise_exception=True)
    i.paid_at, i.method, i.marked_by = timezone.now(), s.validated_data["method"], request.user
    i.save()
    audit.log(request.user, "pay", "invoice", i.pk, st=i.student.phone, month=i.month, amount=i.amount, method=i.method)
    return Response(inv_dict(i))


@extend_schema(summary="To‘lov belgisini bekor qilish", request=None, responses={200: dict})
@api_view(["POST"])
def invoice_unpay(request, pk):
    if not access.is_admin(request.user):
        raise Denied()
    i = get_object_or_404(Invoice.objects.select_related("student"), pk=pk)
    i.paid_at, i.method, i.marked_by = None, "", request.user
    i.save()
    audit.log(request.user, "unpay", "invoice", i.pk, st=i.student.phone, month=i.month)
    return Response(inv_dict(i))
