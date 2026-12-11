"""Kabinet uchun ma’lumot to‘plami (GET /api/v1/bootstrap/) va yozuvlarni JSON ga o‘girish.

Har rol faqat ruxsat etilgan ma’lumotni oladi (access.py). Shakl frontend (static/js/kt-school.js) kutgan ko‘rinishda:
sanalar — "YYYY-MM-DD", vaqt — millisekund (ts), odamlar — telefon raqami bilan."""
from collections import defaultdict

from django.conf import settings
from django.db.models import Avg, Q

from ..models import (Announcement, Assignment, Attendance, Excuse, Grade, Homework, Invoice, Lesson, PracticeResult,
                      Remark, Role, School, SchoolClass, Subject, Submission, Term, Thread, TimetableSlot, User)
from . import access


def ms(dt):
    return int(dt.timestamp() * 1000) if dt else None


def d(x):
    return x.isoformat() if x else ""


def key(cls_name, date, period):
    return f"{cls_name}|{d(date)}|{period}"


# ---------- bitta yozuvlar ----------
def user_dict(u, with_children=True):
    o = {"phone": u.phone, "role": u.role, "name": u.name, "branch": u.branch}
    if u.role == Role.STUDENT:
        o.update(cls=u.school_class.name if u.school_class_id else "", grade=u.grade or 0, lang=u.lang)
    elif u.role == Role.TEACHER:
        o["subject"] = u.subject
    elif u.role == Role.PARENT and with_children:
        o["children"] = [c.phone for c in u.children.all()]
    return o


def school_dict():
    s = School.get()
    return {"name": s.name, "year": s.year, "fee": s.fee, "feeDay": s.fee_day, "bells": s.bells,
            "terms": [{"n": t.n, "from": d(t.start), "to": d(t.end)} for t in Term.objects.all()]}


def class_dict(c):
    return {"id": c.name, "grade": c.grade, "homeroom": c.homeroom.phone if c.homeroom_id else "", "room": c.room, "branch": c.branch}


def subject_dict(s):
    return {"id": s.code, "name": s.name, "icon": s.icon, "color": s.color}


def grade_dict(g):
    o = {"id": str(g.pk), "st": g.student.phone, "cls": g.school_class.name, "sub": g.subject.code, "date": d(g.date), "p": g.period,
         "v": g.value, "kind": g.kind, "note": g.note, "by": g.teacher.phone if g.teacher_id else "", "ts": ms(g.created_at)}
    if g.term:
        o["term"] = g.term
    if g.homework_id:
        o["hw"] = str(g.homework_id)
    if g.edited_at:
        o["edited"] = ms(g.edited_at)
    return o


def hw_dict(h):
    return {"id": str(h.pk), "cls": h.school_class.name, "sub": h.subject.code, "by": h.teacher.phone if h.teacher_id else "",
            "title": h.title, "text": h.text, "date": d(h.given), "due": d(h.due)}


def sub_dict(s):
    return {"text": s.text, "ts": ms(s.submitted_at), "status": s.status, "v": s.value, "note": s.note, "checked": ms(s.checked_at)}


def thread_dict(t):
    return {"id": str(t.pk), "parent": t.parent.phone, "teacher": t.teacher.phone, "st": t.student.phone,
            "msgs": [{"f": m.sender.phone, "t": m.text, "ts": ms(m.created_at)} for m in t.messages.all()],
            "read": {r.user.phone: ms(r.read_at) for r in t.reads.all()}}


def ann_dict(a):
    return {"id": str(a.pk), "title": a.title, "text": a.text, "aud": a.audience, "cls": a.school_class.name if a.school_class_id else "",
            "by": a.author.phone if a.author_id else "", "ts": ms(a.created_at)}


def inv_dict(i):
    return {"id": str(i.pk), "st": i.student.phone, "ym": i.month, "amount": i.amount, "due": d(i.due), "paid": ms(i.paid_at), "method": i.method}


def remark_dict(r):
    return {"id": str(r.pk), "st": r.student.phone, "by": r.teacher.phone if r.teacher_id else "", "sub": r.subject.code if r.subject_id else "",
            "kind": r.kind, "text": r.text, "ts": ms(r.created_at)}


def practice_dict(p):
    return {"s": p.subject, "g": p.grade, "tp": p.topic, "sc": p.score, "tot": p.total, "ts": ms(p.created_at), "dur": p.duration}


# ---------- e’lonlar: kim ko‘radi ----------
def announcements_for(u, classes=None):
    qs = Announcement.objects.select_related("author", "school_class")
    if u.role == Role.ADMIN:
        return qs
    aud = {"teacher": ["all", "teachers"], "student": ["all", "students"], "parent": ["all", "parents"]}[u.role]
    q = Q(audience__in=aud) & (Q(school_class__isnull=True) | Q(school_class__in=classes))
    if u.role == Role.TEACHER:
        q |= Q(author=u)
    return qs.filter(q)


# ---------- to‘plam ----------
def bootstrap(u):
    role = u.role
    if role == Role.ADMIN:
        classes = SchoolClass.objects.all()
        students = User.objects.filter(role=Role.STUDENT)
    elif role == Role.TEACHER:
        classes = access.teacher_classes(u)
        students = User.objects.filter(role=Role.STUDENT, school_class__in=classes)
    elif role == Role.PARENT:
        students = u.children.filter(role=Role.STUDENT)
        classes = SchoolClass.objects.filter(students__in=students).distinct()
    else:
        students = User.objects.filter(pk=u.pk)
        classes = SchoolClass.objects.filter(pk=u.school_class_id)
    classes = list(classes.select_related("homeroom"))
    class_ids = [c.pk for c in classes]
    student_ids = list(students.values_list("pk", flat=True))
    own_only = role in (Role.STUDENT, Role.PARENT)  # davomat/baho — faqat o‘z (farzand) yozuvlari

    # odamlar
    people = User.objects.filter(Q(pk=u.pk) | Q(pk__in=student_ids) | Q(role__in=[Role.TEACHER, Role.ADMIN]))
    if role in (Role.ADMIN, Role.TEACHER):
        people = people | User.objects.filter(role=Role.PARENT, children__in=student_ids)
    elif role == Role.STUDENT:
        people = people | u.parents.all()
    users = [user_dict(x, with_children=(role == Role.ADMIN or x.pk == u.pk or role == Role.TEACHER))
             for x in people.distinct().select_related("school_class").prefetch_related("children")]

    out = {"v": 1, "demo": settings.KT_DEMO, "me": user_dict(u), "school": school_dict(), "subjects": [subject_dict(s) for s in Subject.objects.all()],
           "classes": [class_dict(c) for c in classes], "users": users}

    out["assign"] = [{"cls": a.school_class.name, "sub": a.subject.code, "t": a.teacher.phone if a.teacher_id else ""}
                     for a in Assignment.objects.filter(school_class_id__in=class_ids).select_related("school_class", "subject", "teacher")]
    tt = {c.name: {str(w): [] for w in range(1, 7)} for c in classes}
    for s in TimetableSlot.objects.filter(school_class_id__in=class_ids).select_related("school_class", "subject"):
        arr = tt[s.school_class.name][str(s.weekday)]
        while len(arr) < s.period:
            arr.append("")
        arr[s.period - 1] = s.subject.code
    out["tt"] = tt

    att = defaultdict(dict)
    aq = Attendance.objects.filter(school_class_id__in=class_ids)
    if own_only:
        aq = aq.filter(student_id__in=student_ids)
    for a in aq.select_related("school_class", "student"):
        att[key(a.school_class.name, a.date, a.period)][a.student.phone] = a.status
    out["att"] = att
    out["les"] = {key(l.school_class.name, l.date, l.period): {"topic": l.topic, "by": l.teacher.phone if l.teacher_id else "", "notified": l.notified}
                  for l in Lesson.objects.filter(school_class_id__in=class_ids).select_related("school_class", "teacher")}

    gq = Grade.objects.filter(school_class_id__in=class_ids) if not own_only else Grade.objects.filter(student_id__in=student_ids)
    if role == Role.TEACHER:  # o‘z fanlari + rahbar bo‘lgan sinflar
        q = Q(school_class__homeroom=u)
        for a in Assignment.objects.filter(teacher=u):
            q |= Q(school_class_id=a.school_class_id, subject_id=a.subject_id)
        gq = gq.filter(q)
    out["grades"] = [grade_dict(g) for g in gq.select_related("student", "school_class", "subject", "teacher")]

    hq = Homework.objects.filter(school_class_id__in=class_ids).select_related("school_class", "subject", "teacher")
    out["hw"] = [hw_dict(h) for h in hq]
    sq = Submission.objects.filter(homework__in=hq)
    if own_only:
        sq = sq.filter(student_id__in=student_ids)
    elif role == Role.TEACHER:
        sq = sq.filter(homework__teacher=u)
    out["subs"] = {f"{s.homework_id}|{s.student.phone}": sub_dict(s) for s in sq.select_related("student")}

    out["remarks"] = [remark_dict(r) for r in Remark.objects.filter(student_id__in=student_ids).select_related("student", "teacher", "subject")]
    out["excuses"] = {f"{e.student.phone}|{d(e.date)}": {"text": e.text, "by": e.author.phone if e.author_id else "", "ts": ms(e.created_at)}
                      for e in Excuse.objects.filter(student_id__in=student_ids).select_related("student", "author")}
    tq = Thread.objects.none()
    if role == Role.PARENT:
        tq = Thread.objects.filter(parent=u)
    elif role == Role.TEACHER:
        tq = Thread.objects.filter(teacher=u)
    elif role == Role.ADMIN:
        tq = Thread.objects.all()
    out["threads"] = [thread_dict(t) for t in tq.select_related("parent", "teacher", "student").prefetch_related("messages__sender", "reads__user")]
    out["ann"] = [ann_dict(a) for a in announcements_for(u, class_ids)]
    # to‘lovlar — faqat ota-ona va administrator (bolaga qarz ko‘rsatilmaydi, TZ: BR-09)
    iq = Invoice.objects.none()
    if role == Role.ADMIN:
        iq = Invoice.objects.all()
    elif role == Role.PARENT:
        iq = Invoice.objects.filter(student_id__in=student_ids)
    out["inv"] = [inv_dict(i) for i in iq.select_related("student")]
    pr = defaultdict(list)
    for p in PracticeResult.objects.filter(student_id__in=student_ids).select_related("student")[:3000]:
        pr[p.student.phone].append(practice_dict(p))
    out["practice"] = pr
    # filiallar (sinf formasi, sayt) va administrator uchun: yangi arizalar soni
    out["branches"] = catalog(active_only=(role != Role.ADMIN))["branches"]
    if role == Role.ADMIN:
        from ..models import Application
        out["appsNew"] = Application.objects.filter(status="new").count()
    # sinf o‘rtachasi — ismsiz umumiy ko‘rsatkich (ota-ona “o‘zlashtirish” bo‘limi uchun)
    if role == Role.PARENT:
        avg = {}
        for t in Term.objects.all():
            rows = (Grade.objects.filter(school_class_id__in=class_ids, date__gte=t.start, date__lte=t.end).exclude(kind="chorak")
                    .values("school_class__name", "subject__code").annotate(a=Avg("value")))
            for r in rows:
                avg[f"{r['school_class__name']}|{r['subject__code']}|{t.n}"] = round(r["a"], 2)
        out["classAvg"] = avg
    return out


# ---------- ochiq sayt ----------
def branch_dict(b):
    return {"id": b.code, "name": b.name, "service": b.service, "address": b.address or None, "phone": b.phone or None, "hours": b.hours or None,
            "geo": [b.lat, b.lng] if b.lat is not None and b.lng is not None else None, "aliases": b.aliases or [b.name.lower()],
            "order": b.order, "active": b.is_active}


def course_dict(c):
    o = {"id": c.code, "kind": c.kind, "title": c.title, "emoji": c.emoji, "color": c.color, "desc": c.desc, "order": c.order, "active": c.is_active,
         "price": c.price}
    if c.kind == "subject":
        g = f"{c.grade_min}–{c.grade_max}-sinflar" if c.grade_min and c.grade_max else ""
        o.update(grades=g, gMin=c.grade_min, gMax=c.grade_max, teacher=c.teacher, topics=c.points or [], units=c.units or [])
    else:
        o.update(service="markaz", ageMin=c.age_min, ageMax=c.age_max, perks=c.points or [])
    return o


def catalog(active_only=True):
    from ..models import Branch, Course
    bq, cq = Branch.objects.all(), Course.objects.all()
    if active_only:
        bq, cq = bq.filter(is_active=True), cq.filter(is_active=True)
    cs = [course_dict(c) for c in cq]
    return {"branches": [branch_dict(b) for b in bq], "subjects": [c for c in cs if c["kind"] == "subject"],
            "clubs": [c for c in cs if c["kind"] == "club"]}


def application_dict(a):
    return {"id": str(a.pk), "service": a.service, "branch": a.branch.code if a.branch_id else "", "branchName": a.branch.name if a.branch_id else "",
            "course": a.course.code if a.course_id else "", "courseName": a.course.title if a.course_id else "", "grade": a.grade,
            "parent": a.parent_name, "phone": a.phone, "child": a.child_name, "age": a.child_age, "now": a.now, "pref": a.pref, "diag": a.diag,
            "consents": {"data": a.consent_data, "photo": a.consent_photo}, "source": a.source, "status": a.status, "note": a.note,
            "by": a.handled_by.phone if a.handled_by_id else "", "ts": ms(a.created_at), "updated": ms(a.updated_at)}
