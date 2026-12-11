"""Ustoz ishi: dars (mavzu, davomat, ota-onaga xabar), baholar, chorak baholari, uy vazifalari, izohlar; o‘quvchi: javob topshirish, mashq natijasi."""
from datetime import date as Date

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from ..models import Attendance, Grade, Homework, Lesson, PracticeResult, Remark, Role, SchoolClass, Subject, Submission, Term, TimetableSlot, User
from ..pagination import StandardPagination
from ..serializers import (AttendanceSerializer, CheckSerializer, FinalGradeSerializer, GradePatchSerializer, GradeSerializer, HomeworkSerializer,
                           LessonPatchSerializer, PracticeSerializer, RemarkSerializer, SubmitSerializer)
from ..services import access, audit, texts
from ..services.errors import Denied, Invalid
from ..services.snapshot import grade_dict, hw_dict, key, practice_dict, remark_dict, sub_dict
from .comms import post_message


# ---------- yordamchilar ----------
def _class(name):
    c = SchoolClass.objects.filter(name=str(name).upper()).first()
    if not c:
        raise Invalid("Sinf topilmadi")
    return c


def _subject(code):
    s = Subject.objects.filter(code=code).first()
    if not s:
        raise Invalid("Fan topilmadi")
    return s


def _student(phone, school_class=None):
    st = User.objects.filter(phone=phone, role=Role.STUDENT).select_related("school_class").first()
    if not st:
        raise Invalid("O‘quvchi topilmadi")
    if school_class and st.school_class_id != school_class.pk:
        raise Invalid(f"{st.name} {school_class.name} sinfida o‘qimaydi")
    return st


def _parse_date(s):
    try:
        return Date.fromisoformat(s)
    except (TypeError, ValueError):
        raise Invalid("Sana noto‘g‘ri (YYYY-MM-DD)")


def _slot(c, day, period):
    """Shu kuni shu soatda jadvalda turgan fan."""
    s = TimetableSlot.objects.filter(school_class=c, weekday=day.isoweekday(), period=period).select_related("subject").first()
    if not s:
        raise Invalid("Bu vaqtda sinfda dars yo‘q")
    return s.subject


def _can_lesson(u, c, sub):
    """Darsni boshqaradi: shu fan ustozi, sinf rahbari yoki administrator."""
    if access.is_admin(u) or (u.role == Role.TEACHER and (access.teaches(u, c, sub) or c.homeroom_id == u.pk)):
        return
    raise Denied("Bu dars sizniki emas")


def _not_future(day):
    if day > timezone.localdate():
        raise Invalid("Kelajakdagi sana uchun belgi qo‘yib bo‘lmaydi")


# ---------- dars ----------
@extend_schema(summary="Dars mavzusi (ustoz)", request=LessonPatchSerializer, responses={200: dict})
@api_view(["PATCH"])
def lesson(request, cls, day, period):
    c, dt = _class(cls), _parse_date(day)
    sub = _slot(c, dt, period)
    _can_lesson(request.user, c, sub)
    s = LessonPatchSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    les, _ = Lesson.objects.get_or_create(school_class=c, date=dt, period=period)
    les.topic, les.teacher = s.validated_data["topic"].strip(), request.user
    les.save()
    return Response({"key": key(c.name, dt, period), "topic": les.topic, "by": request.user.phone, "notified": les.notified})


@extend_schema(summary="Davomat: {\"marks\": {\"telefon\": \"p|l|a|e|null\"}}", request=AttendanceSerializer, responses={200: dict})
@api_view(["PUT"])
def attendance(request, cls, day, period):
    c, dt = _class(cls), _parse_date(day)
    _not_future(dt)
    sub = _slot(c, dt, period)
    _can_lesson(request.user, c, sub)
    s = AttendanceSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    marks = s.validated_data["marks"]
    students = {u.phone: u for u in User.objects.filter(role=Role.STUDENT, school_class=c, phone__in=list(marks))}
    bad = [p for p in marks if p not in students]
    if bad:
        raise Invalid("Bu sinfda yo‘q o‘quvchilar: " + ", ".join(bad))
    with transaction.atomic():
        for ph, v in marks.items():
            if v is None:
                Attendance.objects.filter(student=students[ph], date=dt, period=period).delete()
            else:
                Attendance.objects.update_or_create(student=students[ph], date=dt, period=period,
                                                    defaults={"status": v, "school_class": c, "marked_by": request.user})
                if v in ("a", "e"):  # kelmagan o‘quvchiga shu darsda baho bo‘lmaydi
                    Grade.objects.filter(student=students[ph], date=dt, period=period, subject=sub).exclude(kind="chorak").delete()
    audit.log(request.user, "attendance", "lesson", key(c.name, dt, period), marks=marks)
    cur = {a.student.phone: a.status for a in Attendance.objects.filter(school_class=c, date=dt, period=period).select_related("student")}
    return Response({"key": key(c.name, dt, period), "att": cur})


@extend_schema(summary="Kelmagan / kechikkan o‘quvchilarning ota-onalariga xabar yuborish", request=None, responses={200: dict})
@api_view(["POST"])
def lesson_notify(request, cls, day, period):
    c, dt = _class(cls), _parse_date(day)
    sub = _slot(c, dt, period)
    _can_lesson(request.user, c, sub)
    les, _ = Lesson.objects.get_or_create(school_class=c, date=dt, period=period, defaults={"teacher": request.user})
    sent = []
    rows = Attendance.objects.filter(school_class=c, date=dt, period=period, status__in=["a", "l"]).select_related("student")
    with transaction.atomic():
        for a in rows:
            if a.student.phone in les.notified:
                continue
            for parent in a.student.parents.all():
                what = "kechikib keldi" if a.status == "l" else "kelmadi"
                post_message(parent, request.user, a.student, request.user,
                             f"Assalomu alaykum. {a.student.name} bugun ({texts.fdl(dt)}) {period}-dars — {sub.name} darsiga {what}. "
                             f"Sababini yozib qo‘ysangiz, yaxshi bo‘lardi.")
            sent.append(a.student.phone)
        les.notified = les.notified + sent
        les.save(update_fields=["notified"])
    return Response({"sent": len(sent), "notified": les.notified})


# ---------- baholar ----------
def _grade_access(u, g):
    if access.is_admin(u):
        return
    if u.role != Role.TEACHER or not access.teaches(u, g.school_class, g.subject):
        raise Denied("Bu bahoni faqat fan ustozi o‘zgartiradi")


@extend_schema(summary="Baholar ro‘yxati (rolga qarab) / baho qo‘yish (ustoz)", request=GradeSerializer, responses={200: dict},
               parameters=[OpenApiParameter("student", str), OpenApiParameter("subject", str), OpenApiParameter("cls", str),
                           OpenApiParameter("from", str), OpenApiParameter("to", str)])
@api_view(["GET", "POST"])
def grades(request):
    u = request.user
    if request.method == "GET":
        qs = Grade.objects.filter(student__in=access.visible_students(u)).select_related("student", "school_class", "subject", "teacher")
        if u.role == Role.TEACHER:
            qs = qs.filter(school_class__in=access.teacher_classes(u))
        p = request.query_params
        if p.get("student"):
            qs = qs.filter(student__phone=p["student"])
        if p.get("subject"):
            qs = qs.filter(subject__code=p["subject"])
        if p.get("cls"):
            qs = qs.filter(school_class__name=p["cls"].upper())
        if p.get("from"):
            qs = qs.filter(date__gte=_parse_date(p["from"]))
        if p.get("to"):
            qs = qs.filter(date__lte=_parse_date(p["to"]))
        page = StandardPagination()
        return page.get_paginated_response([grade_dict(g) for g in page.paginate_queryset(qs.order_by("-date", "-created_at"), request)])
    s = GradeSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    v = s.validated_data
    st, sub = _student(v["student"]), _subject(v["subject"])
    if not st.school_class_id:
        raise Invalid("O‘quvchi sinfga biriktirilmagan")
    access.require_teaches(u, st.school_class, sub)
    _not_future(v["date"])
    if v["period"] and Attendance.objects.filter(student=st, date=v["date"], period=v["period"], status__in=["a", "e"]).exists():
        raise Invalid("O‘quvchi bu darsda yo‘q edi")
    g = Grade.objects.create(student=st, school_class=st.school_class, subject=sub, date=v["date"], period=v["period"], value=v["value"],
                             kind=v["kind"], note=v["note"], teacher=u)
    audit.log(u, "create", "grade", g.pk, st=st.phone, sub=sub.code, v=g.value)
    return Response(grade_dict(g), status=status.HTTP_201_CREATED)


@extend_schema(summary="Bahoni o‘zgartirish / o‘chirish (fan ustozi)", request=GradePatchSerializer, responses={200: dict})
@api_view(["PATCH", "DELETE"])
def grade_detail(request, pk):
    g = get_object_or_404(Grade.objects.select_related("student", "school_class", "subject", "teacher"), pk=pk)
    _grade_access(request.user, g)
    if request.method == "DELETE":
        audit.log(request.user, "delete", "grade", g.pk, st=g.student.phone, v=g.value)
        g.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    if g.kind == "chorak":
        raise Invalid("Chorak bahosi /grades/final/ orqali o‘zgartiriladi")
    s = GradePatchSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    old = g.value
    for f, val in s.validated_data.items():
        setattr(g, f, val)
    g.edited_at = timezone.now()
    g.save()
    audit.log(request.user, "update", "grade", g.pk, old=old, new=g.value)
    return Response(grade_dict(g))


@extend_schema(summary="Chorak bahosi qo‘yish (value=null — o‘chirish)", request=FinalGradeSerializer, responses={200: dict})
@api_view(["PUT"])
def grade_final(request):
    s = FinalGradeSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    v = s.validated_data
    st, sub = _student(v["student"]), _subject(v["subject"])
    access.require_teaches(request.user, st.school_class, sub)
    term = Term.objects.filter(n=v["term"]).first()
    if not term:
        raise Invalid("Chorak topilmadi")
    with transaction.atomic():
        Grade.objects.filter(student=st, subject=sub, kind="chorak", term=term.n).delete()
        g = None
        if v["value"]:
            g = Grade.objects.create(student=st, school_class=st.school_class, subject=sub, date=term.end, period=0, value=v["value"],
                                     kind="chorak", term=term.n, teacher=request.user)
    audit.log(request.user, "final", "grade", st.phone, sub=sub.code, term=term.n, v=v["value"])
    return Response(grade_dict(g) if g else {"deleted": True})


# ---------- uy vazifalari ----------
@extend_schema(summary="Uy vazifalari ro‘yxati / yangi vazifa (ustoz)", request=HomeworkSerializer, responses={200: dict},
               parameters=[OpenApiParameter("cls", str), OpenApiParameter("subject", str)])
@extend_schema(methods=["GET"], operation_id="v1_homework_list")
@api_view(["GET", "POST"])
def homework(request):
    u = request.user
    if request.method == "GET":
        if u.role == Role.ADMIN:
            qs = Homework.objects.all()
        elif u.role == Role.TEACHER:
            qs = Homework.objects.filter(school_class__in=access.teacher_classes(u))
        else:
            qs = Homework.objects.filter(school_class__students__in=access.visible_students(u)).distinct()
        p = request.query_params
        if p.get("cls"):
            qs = qs.filter(school_class__name=p["cls"].upper())
        if p.get("subject"):
            qs = qs.filter(subject__code=p["subject"])
        page = StandardPagination()
        return page.get_paginated_response([hw_dict(h) for h in page.paginate_queryset(qs.select_related("school_class", "subject", "teacher"), request)])
    s = HomeworkSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    v = s.validated_data
    c, sub = _class(v["cls"]), _subject(v["subject"])
    access.require_teaches(u, c, sub)
    given = v.get("date") or timezone.localdate()
    if v["due"] < given:
        raise Invalid("Muddat berilgan kundan oldin bo‘lmasin")
    h = Homework.objects.create(school_class=c, subject=sub, teacher=u, title=v["title"].strip(), text=v["text"].strip(), given=given, due=v["due"])
    audit.log(u, "create", "homework", h.pk, cls=c.name, sub=sub.code)
    return Response(hw_dict(h), status=status.HTTP_201_CREATED)


def _hw(pk):
    return get_object_or_404(Homework.objects.select_related("school_class", "subject", "teacher"), pk=pk)


@extend_schema(summary="Vazifani ko‘rish / o‘chirish (javoblari va baholari bilan)", responses={200: dict})
@api_view(["GET", "DELETE"])
def homework_detail(request, pk):
    h, u = _hw(pk), request.user
    if request.method == "GET":
        if u.role == Role.TEACHER and not access.teacher_classes(u).filter(pk=h.school_class_id).exists():
            raise Denied()
        if u.role in (Role.STUDENT, Role.PARENT) and not access.visible_students(u).filter(school_class=h.school_class).exists():
            raise Denied()
        o = hw_dict(h)
        subs = h.submissions.select_related("student")
        if u.role in (Role.STUDENT, Role.PARENT):
            subs = subs.filter(student__in=access.visible_students(u))
        o["subs"] = {s.student.phone: sub_dict(s) for s in subs}
        return Response(o)
    if not access.is_admin(u) and h.teacher_id != u.pk:
        access.require_teaches(u, h.school_class, h.subject)
    audit.log(u, "delete", "homework", h.pk, title=h.title)
    h.delete()  # javoblar va vazifa baholari CASCADE bilan o‘chadi
    return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(summary="Javob topshirish (o‘quvchi)", request=SubmitSerializer, responses={200: dict})
@api_view(["POST"])
def homework_submit(request, pk):
    h, u = _hw(pk), request.user
    if u.role != Role.STUDENT or u.school_class_id != h.school_class_id:
        raise Denied("Javobni faqat shu sinf o‘quvchisi topshiradi")
    s = SubmitSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    sub = Submission.objects.filter(homework=h, student=u).first()
    if sub and sub.status == Submission.Status.CHECKED:
        raise Invalid("Vazifa tekshirilgan — qayta topshirib bo‘lmaydi")
    sub = sub or Submission(homework=h, student=u)
    sub.text, sub.status, sub.submitted_at = s.validated_data["text"].strip(), Submission.Status.SENT, timezone.now()
    sub.value, sub.note, sub.checked_at = None, "", None
    sub.save()
    return Response({"key": f"{h.pk}|{u.phone}", **sub_dict(sub)})


@extend_schema(summary="Javobni tekshirish: baho (uy vazifasi bahosi jurnalga tushadi) yoki value=null — qaytarish", request=CheckSerializer, responses={200: dict})
@api_view(["POST"])
def homework_check(request, pk):
    h, u = _hw(pk), request.user
    access.require_teaches(u, h.school_class, h.subject)
    s = CheckSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    v = s.validated_data
    st = _student(v["student"], h.school_class)
    with transaction.atomic():
        sub, _ = Submission.objects.get_or_create(homework=h, student=st, defaults={"submitted_at": None})
        sub.status = Submission.Status.CHECKED if v["value"] else Submission.Status.RETURNED
        sub.value, sub.note, sub.checked_at = v["value"], v["note"], timezone.now()
        sub.save()
        Grade.objects.filter(homework=h, student=st).delete()
        g = None
        if v["value"]:
            g = Grade.objects.create(student=st, school_class=h.school_class, subject=h.subject, date=timezone.localdate(), value=v["value"], kind="uy",
                                     note=f"Uy vazifasi: {h.title}" + (f" — {v['note']}" if v["note"] else ""), teacher=u, homework=h)
    audit.log(u, "check", "homework", h.pk, st=st.phone, v=v["value"])
    return Response({"key": f"{h.pk}|{st.phone}", "sub": sub_dict(sub), "grade": grade_dict(g) if g else None})


# ---------- izohlar ----------
@extend_schema(summary="O‘quvchiga izoh: yutuq (+) yoki e’tibor (−)", request=RemarkSerializer, responses={201: dict})
@api_view(["POST"])
def remarks(request):
    u = request.user
    s = RemarkSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    v = s.validated_data
    st = _student(v["student"])
    sub = _subject(v["subject"]) if v["subject"] else None
    c = st.school_class
    if not access.is_admin(u):
        if u.role != Role.TEACHER or not c or not ((sub and access.teaches(u, c, sub)) or c.homeroom_id == u.pk):
            raise Denied("Izohni o‘quvchiga dars beradigan ustoz yozadi")
    r = Remark.objects.create(student=st, teacher=u, subject=sub, kind=v["kind"], text=v["text"].strip())
    return Response(remark_dict(r), status=status.HTTP_201_CREATED)


@extend_schema(summary="Izohni o‘chirish (muallif yoki administrator)", responses={204: None})
@api_view(["DELETE"])
def remark_detail(request, pk):
    r = get_object_or_404(Remark, pk=pk)
    if not access.is_admin(request.user) and r.teacher_id != request.user.pk:
        raise Denied()
    r.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


# ---------- mashq natijalari (uy-vazifasi ilovasi) ----------
@extend_schema(summary="Mashq natijalari: o‘quvchi yozadi, ota-ona / ustoz ko‘radi", request=PracticeSerializer, responses={200: dict},
               parameters=[OpenApiParameter("student", str)])
@api_view(["GET", "POST"])
def practice(request):
    u = request.user
    if request.method == "GET":
        ph = request.query_params.get("student") or u.phone
        st = _student(ph)
        access.require_student_access(u, st)
        return Response([practice_dict(p) for p in st.practice.all()[:500]])
    if u.role != Role.STUDENT:
        raise Denied("Mashq natijasini o‘quvchi yuboradi")
    s = PracticeSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    v = s.validated_data
    p = PracticeResult.objects.create(student=u, subject=v["s"], grade=v["g"], topic=v["tp"], score=v["sc"], total=v["tot"], duration=v["dur"])
    return Response(practice_dict(p), status=status.HTTP_201_CREATED)
