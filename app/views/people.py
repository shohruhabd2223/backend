"""Administrator: foydalanuvchilar va rollar, sinflar, fan–ustoz biriktirish, fanlar, dars jadvali, maktab sozlamalari."""
from django.db import transaction
from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from ..models import Assignment, Role, School, SchoolClass, Subject, Term, TimetableSlot, User
from ..pagination import StandardPagination
from ..serializers import (AssignmentSerializer, BulkUsersSerializer, ClassSerializer, MoveStudentsSerializer, SchoolSettingsSerializer,
                           SlotSerializer, SubjectSerializer, UserWriteSerializer)
from ..serializers.auth import clean_phone
from ..serializers.school import grade_of
from ..services import access, audit
from ..services.errors import Denied, Invalid
from ..services.snapshot import class_dict, school_dict, subject_dict, user_dict


def admin_only(request):
    if not access.is_admin(request.user):
        raise Denied("Faqat administrator uchun")


def _get_user(phone):
    u = User.objects.filter(phone=clean_phone(phone)).first()
    if not u:
        raise Invalid("Foydalanuvchi topilmadi")
    return u


@transaction.atomic
def _save_user(data, user=None, actor=None):
    phone = data["phone"]
    if User.objects.filter(phone=phone).exclude(pk=getattr(user, "pk", None)).exists():
        other = User.objects.get(phone=phone)
        raise Invalid(f"Bu raqam band: {other.name} ({other.get_role_display()})", {"phone": ["band"]})
    if user and actor and user.pk == actor.pk and data["role"] != Role.ADMIN:
        raise Invalid("O‘zingizning administrator rolingizni o‘zgartira olmaysiz")
    old_role = user.role if user else None
    if not user:
        user = User(phone=phone)
        user.set_unusable_password()
    user.phone, user.name, user.role = phone, data["name"], data["role"]
    user.branch = data.get("branch") or user.branch or "uchtepa"
    user.subject = data.get("subject", "") if data["role"] == Role.TEACHER else ""
    if data["role"] == Role.STUDENT:
        user.school_class, user.lang = data["school_class"], data.get("lang") or "uz"
    else:
        user.school_class = None
    user.full_clean(exclude=["password"])
    user.save()
    if old_role == Role.TEACHER and data["role"] != Role.TEACHER:
        Assignment.objects.filter(teacher=user).update(teacher=None)
        SchoolClass.objects.filter(homeroom=user).update(homeroom=None)
    if old_role == Role.STUDENT and data["role"] != Role.STUDENT:
        user.parents.clear()
    if data["role"] == Role.PARENT:
        user.children.set(User.objects.filter(phone__in=data.get("children") or [], role=Role.STUDENT))
    else:
        user.children.clear()
    if data["role"] == Role.STUDENT and data.get("parent"):
        p = User.objects.filter(phone=data["parent"], role=Role.PARENT).first()
        if not p:
            raise Invalid("Ota-ona topilmadi")
        p.children.add(user)
    audit.log(actor, "update" if old_role else "create", "user", user.phone, role=user.role, name=user.name)
    return user


@extend_schema(summary="Foydalanuvchilar ro‘yxati / qo‘shish — administrator", request=UserWriteSerializer, responses={200: dict})
@extend_schema(methods=["GET"], operation_id="v1_users_list")
@api_view(["GET", "POST"])
def users(request):
    admin_only(request)
    if request.method == "POST":
        s = UserWriteSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        u = _save_user(s.validated_data, actor=request.user)
        return Response(user_dict(u), status=status.HTTP_201_CREATED)
    qs = User.objects.select_related("school_class").prefetch_related("children")
    r, q = request.query_params.get("role"), (request.query_params.get("q") or "").strip()
    if r:
        qs = qs.filter(role=r)
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(phone__contains="".join(ch for ch in q if ch.isdigit()) or q) | Q(school_class__name__iexact=q))
    page = StandardPagination()
    return page.get_paginated_response([user_dict(u) for u in page.paginate_queryset(qs, request)])


@extend_schema(summary="Foydalanuvchi: ko‘rish / tahrirlash / o‘chirish — administrator", request=UserWriteSerializer, responses={200: dict})
@api_view(["GET", "PUT", "PATCH", "DELETE"])
def user_detail(request, phone):
    admin_only(request)
    u = _get_user(phone)
    if request.method == "GET":
        return Response(user_dict(u))
    if request.method == "DELETE":
        if u.pk == request.user.pk:
            raise Invalid("O‘zingizni o‘chira olmaysiz")
        audit.log(request.user, "delete", "user", u.phone, name=u.name, role=u.role)
        u.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    base = user_dict(u)
    base.update(request.data)
    s = UserWriteSerializer(data=base)
    s.is_valid(raise_exception=True)
    return Response(user_dict(_save_user(s.validated_data, u, request.user)))


@extend_schema(summary="Ro‘yxatdan ommaviy qo‘shish: har qatorda “Ism; telefon; sinf|fan|farzand telefoni”", request=BulkUsersSerializer, responses={200: dict})
@api_view(["POST"])
def users_bulk(request):
    admin_only(request)
    s = BulkUsersSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    role, added, skipped = s.validated_data["role"], [], []
    for i, line in enumerate([x.strip() for x in s.validated_data["lines"].splitlines() if x.strip()][:1000], start=1):
        parts = [p.strip() for p in line.replace("\t", ";").split(";")]
        name, raw, extra = (parts + ["", "", ""])[:3]
        try:
            phone = clean_phone(raw)
        except Exception:
            skipped.append(i)
            continue
        data = {"phone": phone, "name": name, "role": role}
        if role == Role.STUDENT:
            data["cls"] = extra
        elif role == Role.TEACHER:
            data["subject"] = extra
        elif extra:
            data["children"] = [extra]
        ser = UserWriteSerializer(data=data)
        if not ser.is_valid() or User.objects.filter(phone=phone).exists():
            skipped.append(i)
            continue
        added.append(_save_user(ser.validated_data, actor=request.user).phone)
    return Response({"added": len(added), "skipped": skipped})


@extend_schema(summary="O‘quvchilarni boshqa sinfga o‘tkazish", request=MoveStudentsSerializer, responses={200: dict})
@api_view(["POST"])
def users_move(request):
    admin_only(request)
    s = MoveStudentsSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    c = SchoolClass.objects.filter(name=s.validated_data["cls"].upper()).first()
    if not c:
        raise Invalid("Sinf topilmadi")
    n = User.objects.filter(role=Role.STUDENT, phone__in=s.validated_data["students"]).update(school_class=c)
    audit.log(request.user, "move", "user", "", cls=c.name, count=n)
    return Response({"moved": n})


# ---------- sinflar ----------
def _get_class(name):
    c = SchoolClass.objects.filter(name=str(name).upper()).first()
    if not c:
        raise Invalid("Sinf topilmadi")
    return c


def _teacher(phone):
    if not phone:
        return None
    t = User.objects.filter(phone=clean_phone(phone), role=Role.TEACHER).first()
    if not t:
        raise Invalid("Ustoz topilmadi")
    return t


@extend_schema(summary="Sinflar ro‘yxati / yangi sinf", request=ClassSerializer, responses={200: dict})
@api_view(["GET", "POST"])
def classes(request):
    if request.method == "GET":
        qs = SchoolClass.objects.all() if access.is_admin(request.user) else access.teacher_classes(request.user) if request.user.role == Role.TEACHER else SchoolClass.objects.none()
        return Response([class_dict(c) for c in qs.select_related("homeroom")])
    admin_only(request)
    s = ClassSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    v = s.validated_data
    if SchoolClass.objects.filter(name=v["name"]).exists():
        raise Invalid("Bunday sinf bor")
    c = SchoolClass.objects.create(name=v["name"], grade=grade_of(v["name"]), room=v.get("room", ""), homeroom=_teacher(v.get("homeroom")),
                                   branch=v.get("branch") or "uchtepa")
    audit.log(request.user, "create", "class", c.name)
    return Response(class_dict(c), status=status.HTTP_201_CREATED)


@extend_schema(summary="Sinfni tahrirlash / o‘chirish", request=ClassSerializer, responses={200: dict})
@api_view(["PATCH", "DELETE"])
def class_detail(request, name):
    admin_only(request)
    c = _get_class(name)
    if request.method == "DELETE":
        if c.students.exists():
            raise Invalid("Avval o‘quvchilarni boshqa sinfga o‘tkazing")
        audit.log(request.user, "delete", "class", c.name)
        c.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    s = ClassSerializer(data={"name": c.name, **request.data}, partial=True)
    s.is_valid(raise_exception=True)
    v = s.validated_data
    if "room" in v:
        c.room = v["room"]
    if "homeroom" in v:
        c.homeroom = _teacher(v["homeroom"])
    if v.get("branch"):
        c.branch = v["branch"]
    c.save()
    return Response(class_dict(c))


@extend_schema(summary="Sinfga fan qo‘shish va ustoz biriktirish / fanni olib tashlash", request=AssignmentSerializer, responses={200: dict})
@api_view(["PUT", "DELETE"])
def class_subject(request, name, code):
    admin_only(request)
    c, sub = _get_class(name), Subject.objects.filter(code=code).first()
    if not sub:
        raise Invalid("Fan topilmadi")
    if request.method == "DELETE":
        Assignment.objects.filter(school_class=c, subject=sub).delete()
        TimetableSlot.objects.filter(school_class=c, subject=sub).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    s = AssignmentSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    a, _ = Assignment.objects.update_or_create(school_class=c, subject=sub, defaults={"teacher": _teacher(s.validated_data.get("teacher"))})
    audit.log(request.user, "assign", "class", c.name, subject=sub.code, teacher=a.teacher.phone if a.teacher_id else "")
    return Response({"cls": c.name, "sub": sub.code, "t": a.teacher.phone if a.teacher_id else ""})


# ---------- fanlar ----------
@extend_schema(summary="Fanlar ro‘yxati / yangi fan", request=SubjectSerializer, responses={200: dict})
@api_view(["GET", "POST"])
def subjects(request):
    if request.method == "GET":
        return Response([subject_dict(s) for s in Subject.objects.all()])
    admin_only(request)
    s = SubjectSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    import re
    base = re.sub(r"[^a-z0-9]+", "-", s.validated_data["name"].lower()).strip("-") or "fan"
    code, i = base, 2
    while Subject.objects.filter(code=code).exists():
        code, i = f"{base}-{i}", i + 1
    obj = Subject.objects.create(code=code, order=Subject.objects.count(), **s.validated_data)
    return Response(subject_dict(obj), status=status.HTTP_201_CREATED)


@extend_schema(summary="Fanni tahrirlash / o‘chirish (ishlatilmayotgan bo‘lsa)", request=SubjectSerializer, responses={200: dict})
@api_view(["PATCH", "DELETE"])
def subject_detail(request, code):
    admin_only(request)
    obj = Subject.objects.filter(code=code).first()
    if not obj:
        raise Invalid("Fan topilmadi")
    if request.method == "DELETE":
        if Assignment.objects.filter(subject=obj).exists():
            raise Invalid("Fan sinflarda ishlatilmoqda — avval sinflardan olib tashlang")
        obj.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    s = SubjectSerializer(obj, data=request.data, partial=True)
    s.is_valid(raise_exception=True)
    s.save()
    return Response(subject_dict(obj))


# ---------- dars jadvali ----------
@extend_schema(summary="Sinf jadvalidagi bitta katakni o‘zgartirish; javobda to‘qnashuvlar", request=SlotSerializer, responses={200: dict})
@api_view(["PUT"])
def timetable_slot(request, name):
    admin_only(request)
    c = _get_class(name)
    s = SlotSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    v = s.validated_data
    code = v.get("subject") or ""
    if not code:
        TimetableSlot.objects.filter(school_class=c, weekday=v["weekday"], period=v["period"]).delete()
    else:
        sub = Subject.objects.filter(code=code).first()
        if not sub or not Assignment.objects.filter(school_class=c, subject=sub).exists():
            raise Invalid("Bu fan sinfga biriktirilmagan")
        TimetableSlot.objects.update_or_create(school_class=c, weekday=v["weekday"], period=v["period"], defaults={"subject": sub})
    return Response({"conflicts": conflicts()})


def conflicts():
    """Bir ustoz bir vaqtda ikki sinfda."""
    seen, out = {}, []
    teacher = {(a.school_class_id, a.subject_id): a.teacher for a in Assignment.objects.select_related("teacher") if a.teacher_id}
    for s in TimetableSlot.objects.select_related("school_class"):
        t = teacher.get((s.school_class_id, s.subject_id))
        if t:
            seen.setdefault((s.weekday, s.period, t.phone), []).append(s.school_class.name)
    for (w, p, ph), cl in seen.items():
        if len(cl) > 1:
            out.append({"w": w, "p": p, "t": ph, "cls": sorted(cl)})
    return out


# ---------- maktab sozlamalari ----------
@extend_schema(summary="Maktab sozlamalari: nomi, o‘quv yili, to‘lov, choraklar, qo‘ng‘iroqlar", request=SchoolSettingsSerializer, responses={200: dict})
@api_view(["GET", "PATCH"])
def school(request):
    if request.method == "GET":
        return Response(school_dict())
    admin_only(request)
    s = SchoolSettingsSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    v, obj = s.validated_data, School.get()
    for f, attr in (("name", "name"), ("year", "year"), ("fee", "fee"), ("feeDay", "fee_day"), ("bells", "bells")):
        if f in v:
            setattr(obj, attr, v[f])
    obj.save()
    if "terms" in v:
        with transaction.atomic():
            for t in v["terms"]:
                Term.objects.update_or_create(n=t["n"], defaults={"start": t["start"], "end": t["end"]})
    audit.log(request.user, "update", "school", 1)
    return Response(school_dict())
